from __future__ import annotations

import json
import re
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable
from zoneinfo import ZoneInfo

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.tools import CALCULATION_VERSION, ToolValidationError, execute_tool
from app.core.auth_context import RequestContext
from app.core.config import settings
from app.core.enums import ConversationRole, InvoiceStatus, PaymentStatus, SettlementStatus, VerificationStatus
from app.core.errors import APIError
from app.core.version import APP_VERSION
from app.knowledge.chunking import extract_financial_refs
from app.knowledge.rag import RAGGenerationService
from app.knowledge.financial_answer import format_paise, payment_fact_rows
from app.knowledge.retrieval import RAGRetrievalService
from app.models.ai import (
    AIConversation,
    AICitation,
    AIMessage,
    AssistantAuditEvent,
    AssistantMessageFeedback,
    AssistantResponseVersion,
    AssistantSavedResponse,
)
from app.models.document import Document
from app.models.invoice import Invoice, InvoiceAllocation
from app.models.knowledge import RAGRetrievalResult
from app.models.refund import Refund
from app.models.reporting import GeneratedReport
from app.models.settlement import Settlement
from app.models.transaction import Transaction
from app.schemas.assistant import (
    ASSISTANT_SYNTHETIC_NOTICE,
    AssistantCalculationEntryOut,
    AssistantCalculationTraceOut,
    AssistantCancelOut,
    AssistantChartOut,
    AssistantContextIn,
    AssistantConversationListOut,
    AssistantConversationOut,
    AssistantConversationPatch,
    AssistantDiagnosticsOut,
    AssistantEvidenceOut,
    AssistantExportOut,
    AssistantFeedbackOut,
    AssistantMessageIn,
    AssistantMessageListOut,
    AssistantMessageOut,
    AssistantSaveOut,
    AssistantStructuredResponse,
    AssistantSummaryOut,
)
from app.schemas.rag import CitationOut, EvidenceOut, RetrievalFiltersIn, RetrievalOut, RetrievalRequestIn
from app.schemas.financial_answer import FinancialFact
from app.services.ai import AIRequest
from app.services.financial import EventService, utcnow
from app.services.guard import GuardService
from app.services.response_composition import compose_response
from app.services.conversation_intelligence import CalculationSnapshot, ConversationState, IST, PROMPT_VERSION, Period, normalize, plan
from app.schemas.guard import GUARD_NOTICE
from app.models.common import new_id


CONTEXT_LIMIT = settings.assistant_context_turns
REQUEST_LIMIT = 20
REQUEST_WINDOW_SECONDS = 60
CANCEL_EVENTS: dict[str, threading.Event] = {}
CANCEL_LOCK = threading.Lock()


class _RateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: dict[str, deque[float]] = {}

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            bucket = self._events.setdefault(key, deque())
            while bucket and now - bucket[0] > REQUEST_WINDOW_SECONDS:
                bucket.popleft()
            if len(bucket) >= REQUEST_LIMIT:
                raise APIError(
                    429,
                    "assistant_rate_limited",
                    "Too many assistant requests. Try again shortly.",
                    {"retry_after_seconds": max(1, int(REQUEST_WINDOW_SECONDS - (now - bucket[0])))},
                )
            bucket.append(now)


_RATE_LIMITER = _RateLimiter()


@dataclass
class PreparedMessage:
    conversation_id: str
    user_message: AIMessage
    assistant_message: AIMessage
    request_id: str
    content: str
    context: dict[str, Any]
    period: dict[str, Any]
    strategy: str
    memory: list[dict[str, Any]] = field(default_factory=list)
    state: ConversationState | None = None
    clarification: str | None = None
    planning_ms: int = 0
    memory_ms: int = 0
    calculation_changed: bool = False
    prior_amount_paise: int | None = None


def register_cancel(request_id: str) -> threading.Event:
    event = threading.Event()
    with CANCEL_LOCK:
        CANCEL_EVENTS[request_id] = event
    return event


def cancel_request(request_id: str) -> bool:
    with CANCEL_LOCK:
        event = CANCEL_EVENTS.get(request_id)
    if event is None:
        return False
    event.set()
    return True


def clear_cancel(request_id: str) -> None:
    with CANCEL_LOCK:
        CANCEL_EVENTS.pop(request_id, None)


class AssistantService:
    def __init__(self, db: Session, context: RequestContext | None = None) -> None:
        self.db = db
        self.context = context

    def _audit(
        self,
        action: str,
        conversation_id: str | None = None,
        message_id: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        user_id = self.context.user_id if self.context else "system"
        merchant_id = self.context.merchant_id if self.context else ""
        self.db.add(
            AssistantAuditEvent(
                id=new_id(),
                merchant_id=merchant_id,
                user_id=user_id,
                conversation_id=conversation_id,
                message_id=message_id,
                action=action,
                payload=payload or {},
            )
        )

    def _outbox(
        self,
        event_type: str,
        entity_id: str,
        payload: dict[str, Any],
        conversation_id: str | None = None,
    ) -> None:
        if self.context is None:
            return
        EventService().record(
            self.db,
            event_type,
            entity_id,
            {
                **payload,
                "conversation_id": conversation_id,
                "notice": ASSISTANT_SYNTHETIC_NOTICE,
            },
            merchant_id=self.context.merchant_id,
        )

    def _merchant_id(self) -> str:
        if self.context is None:
            raise APIError(401, "authentication_required", "An authenticated session is required.")
        return self.context.merchant_id

    def _user_id(self) -> str:
        if self.context is None:
            raise APIError(401, "authentication_required", "An authenticated session is required.")
        return self.context.user_id

    def _conversation(self, conversation_id: str) -> AIConversation:
        row = self.db.scalar(
            select(AIConversation).where(
                AIConversation.id == conversation_id,
                AIConversation.merchant_id == self._merchant_id(),
            )
        )
        if row is None or row.user_id != self._user_id():
            raise APIError(404, "conversation_not_found", "Conversation was not found.")
        return row

    def _message(self, message_id: str) -> AIMessage:
        row = self.db.scalar(
            select(AIMessage).where(AIMessage.id == message_id, AIMessage.merchant_id == self._merchant_id())
        )
        if row is None:
            raise APIError(404, "message_not_found", "Message was not found.")
        self._conversation(row.conversation_id)
        return row

    def list_conversations(
        self,
        page: int,
        page_size: int,
        search: str | None = None,
        archived: bool = False,
    ) -> AssistantConversationListOut:
        merchant_id = self._merchant_id()
        conditions = [
            AIConversation.merchant_id == merchant_id, AIConversation.user_id == self._user_id(),
            AIConversation.archived.is_(archived),
        ]
        if search and search.strip():
            term = f"%{search.strip()}%"
            conditions.append(AIConversation.title.ilike(term))
        total = int(self.db.scalar(select(func.count(AIConversation.id)).where(*conditions)) or 0)
        rows = list(
            self.db.scalars(
                select(AIConversation)
                .where(*conditions)
                .order_by(AIConversation.pinned.desc(), AIConversation.last_message_at.desc().nullslast(), AIConversation.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return AssistantConversationListOut(
            items=[self._conversation_out(row) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    def _conversation_out(self, row: AIConversation) -> AssistantConversationOut:
        count = int(
            self.db.scalar(
                select(func.count(AIMessage.id)).where(
                    AIMessage.merchant_id == row.merchant_id,
                    AIMessage.conversation_id == row.id,
                )
            )
            or 0
        )
        return AssistantConversationOut(
            id=row.id,
            title=row.title,
            pinned=bool(row.pinned),
            archived=bool(row.archived),
            context=dict(row.context or {}),
            preferences=dict(row.preferences or {}),
            message_count=count,
            last_message_at=row.last_message_at,
            data_cutoff=row.data_cutoff,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def create_conversation(self, payload: AssistantConversationPatch) -> AssistantConversationOut:
        merchant_id = self._merchant_id()
        context = self._validate_context(AssistantContextIn.model_validate(payload.context or {}))
        title = (payload.title or "New financial question").strip()[:200] or "New financial question"
        row = AIConversation(
            id=new_id(),
            merchant_id=merchant_id,
            user_id=self._user_id(),
            title=title,
            pinned=False,
            archived=False,
            context=context,
            preferences={},
            data_cutoff=utcnow(),
            version=1,
        )
        self.db.add(row)
        self.db.flush()
        self._audit("assistant.conversation.created", row.id, payload={"title": title})
        self._outbox("assistant.conversation.created", row.id, {"title": title}, row.id)
        self.db.commit()
        return self._conversation_out(row)

    def get_conversation(self, conversation_id: str) -> AssistantConversationOut:
        return self._conversation_out(self._conversation(conversation_id))

    def patch_conversation(self, conversation_id: str, payload: AssistantConversationPatch) -> AssistantConversationOut:
        row = self._conversation(conversation_id)
        changes: dict[str, Any] = {}
        if payload.title is not None:
            row.title = payload.title.strip()[:200] or row.title
            changes["title"] = row.title
        if payload.pinned is not None:
            row.pinned = payload.pinned
            changes["pinned"] = row.pinned
        if payload.archived is not None:
            row.archived = payload.archived
            changes["archived"] = row.archived
        if payload.context is not None:
            row.context = self._validate_context(payload.context)
            changes["context"] = row.context
        if payload.reset_context:
            row.context = {}
            changes["context_reset"] = True
        if payload.response_depth is not None:
            row.preferences = {**(row.preferences or {}), "response_depth": payload.response_depth}
            changes["response_depth"] = payload.response_depth
        row.version += 1
        self._audit("assistant.conversation.updated", row.id, payload=changes)
        self._outbox("assistant.conversation.updated", row.id, {"changes": changes}, row.id)
        self.db.commit()
        return self._conversation_out(row)

    def delete_conversation(self, conversation_id: str) -> dict[str, str]:
        row = self._conversation(conversation_id)
        message_ids = list(
            self.db.scalars(
                select(AIMessage.id).where(
                    AIMessage.merchant_id == row.merchant_id, AIMessage.conversation_id == row.id
                )
            )
        )
        self.db.query(AssistantAuditEvent).filter(
            AssistantAuditEvent.merchant_id == row.merchant_id,
            AssistantAuditEvent.conversation_id == row.id,
        ).delete(synchronize_session=False)
        for model, column in (
            (AssistantMessageFeedback, AssistantMessageFeedback.message_id),
            (AssistantSavedResponse, AssistantSavedResponse.message_id),
            (AssistantResponseVersion, AssistantResponseVersion.message_id),
            (AICitation, AICitation.message_id),
        ):
            if message_ids:
                self.db.query(model).filter(column.in_(message_ids), model.merchant_id == row.merchant_id).delete(
                    synchronize_session=False
                )
        self.db.query(AIMessage).filter(
            AIMessage.merchant_id == row.merchant_id, AIMessage.conversation_id == row.id
        ).delete(synchronize_session=False)
        self.db.delete(row)
        self._audit(
            "assistant.conversation.deleted",
            None,
            None,
            {"conversation_id": conversation_id, "messages_deleted": len(message_ids)},
        )
        self._outbox("assistant.conversation.deleted", conversation_id, {}, conversation_id)
        self.db.commit()
        return {"notice": ASSISTANT_SYNTHETIC_NOTICE, "conversation_id": conversation_id, "status": "deleted"}

    def list_messages(
        self,
        conversation_id: str,
        limit: int = 50,
        cursor: str | None = None,
    ) -> AssistantMessageListOut:
        conversation = self._conversation(conversation_id)
        conditions = [
            AIMessage.merchant_id == conversation.merchant_id,
            AIMessage.conversation_id == conversation.id,
        ]
        if cursor:
            cursor_row = self.db.scalar(
                select(AIMessage).where(AIMessage.id == cursor, AIMessage.merchant_id == conversation.merchant_id)
            )
            if cursor_row is None:
                raise APIError(400, "invalid_cursor", "Message cursor was not found.")
            conditions.append(AIMessage.created_at < cursor_row.created_at)
        total = int(self.db.scalar(select(func.count(AIMessage.id)).where(*conditions)) or 0)
        rows = list(
            self.db.scalars(
                select(AIMessage)
                .where(*conditions)
                .order_by(AIMessage.created_at.desc(), AIMessage.id.desc())
                .limit(limit + 1)
            )
        )
        next_cursor = rows[limit].id if len(rows) > limit else None
        ordered = list(reversed(rows[:limit]))
        return AssistantMessageListOut(
            conversation_id=conversation_id,
            items=[self._message_out(row) for row in ordered],
            total=total,
            next_cursor=next_cursor,
        )

    def _guard_trust(self, result: dict[str, Any]) -> dict[str, Any]:
        return {
            "validation_id": result.get("validation_id"),
            "final_decision": result.get("final_decision"),
            "evidence_coverage_bps": int(result.get("evidence_coverage_bps") or 0),
            "metrics": dict(result.get("metrics") or {}),
            "limitations": list(result.get("limitations") or []),
            "repaired_response": dict(result.get("repaired_response") or {}),
            "policy_version": result.get("policy_version"),
            "evaluated_by_current_policy": bool(result.get("evaluated_by_current_policy", True)),
        }

    def _message_out(self, row: AIMessage) -> AssistantMessageOut:
        response: AssistantStructuredResponse | None = None
        if row.role == ConversationRole.ASSISTANT and row.structured_response:
            try:
                stored = dict(row.structured_response)
                composition = stored.get("composition")
                if isinstance(composition, dict) and composition.get("schema_version") != "1":
                    stored.pop("composition")
                response = AssistantStructuredResponse.model_validate(stored)
            except Exception:
                response = None
        evidence: list[Any] = []
        if response is not None:
            evidence = list(response.evidence)
        return AssistantMessageOut(
            id=row.id,
            conversation_id=row.conversation_id,
            role=str(row.role.value if hasattr(row.role, "value") else row.role),
            content=row.content,
            status=row.status,
            structured_response=response,
            evidence=evidence,
            retrieval_request_id=row.retrieval_request_id,
            financial_period=dict(row.financial_period or {}),
            data_cutoff=row.data_cutoff,
            model_id=row.model_id,
            usage=dict(row.usage or {}),
            latency=dict(row.latency or {}),
            response_version=row.response_version,
            parent_message_id=row.parent_message_id,
            saved=bool(row.saved),
            created_at=row.created_at,
        )

    def _validate_context(self, context: AssistantContextIn) -> dict[str, Any]:
        merchant_id = self._merchant_id()
        clean = context.model_dump(mode="json", exclude_none=True, exclude_unset=True)
        for key, model, column in (
            ("settlement_id", Settlement, Settlement.id),
            ("transaction_id", Transaction, Transaction.id),
            ("payment_id", Transaction, Transaction.payment_id),
            ("invoice_id", Invoice, Invoice.id),
            ("refund_id", Refund, Refund.id),
            ("document_id", Document, Document.id),
            ("report_id", GeneratedReport, GeneratedReport.id),
        ):
            value = clean.get(key)
            if not value:
                continue
            exists = self.db.scalar(select(func.count()).select_from(model).where(column == value, model.merchant_id == merchant_id))
            if not exists:
                raise APIError(422, "invalid_context_reference", f"The selected {key} is not available for this merchant.", {"field": key})
        references: list[str] = []
        for reference in context.references:
            ref = str(reference).strip()[:120]
            if not ref:
                continue
            found = self.db.scalar(
                select(func.count())
                .select_from(Settlement)
                .where(Settlement.merchant_id == merchant_id, Settlement.settlement_reference == ref)
            )
            if not found:
                found = self.db.scalar(
                    select(func.count())
                    .select_from(Transaction)
                    .where(Transaction.merchant_id == merchant_id, Transaction.payment_id == ref)
                )
            if not found:
                found = self.db.scalar(
                    select(func.count())
                    .select_from(Invoice)
                    .where(Invoice.merchant_id == merchant_id, Invoice.invoice_number == ref)
                )
            if not found:
                found = self.db.scalar(
                    select(func.count())
                    .select_from(Refund)
                    .where(Refund.merchant_id == merchant_id, Refund.refund_reference == ref)
                )
            if found:
                references.append(ref)
        if "references" in context.model_fields_set:
            clean["references"] = references
        return clean

    def _memory(self, conversation_id: str) -> list[dict[str, Any]]:
        rows = list(
            self.db.scalars(
                select(AIMessage)
                .where(
                    AIMessage.merchant_id == self._merchant_id(),
                    AIMessage.conversation_id == conversation_id,
                    AIMessage.status.notin_(["processing", "cancelled"]),
                    AIMessage.role == ConversationRole.ASSISTANT,
                )
                .order_by(AIMessage.created_at.desc())
                .limit(CONTEXT_LIMIT)
            )
        )
        memory: list[dict[str, Any]] = []
        for row in reversed(rows):
            response = row.structured_response or {}
            memory.append(
                {
                    "references": list(dict.fromkeys(
                        ref for item in response.get("evidence", []) if isinstance(item, dict) and item.get("verification_status") == "verified"
                        for ref in item.get("financial_refs", []) if isinstance(ref, str)
                    ))[:8],
                    "context_version": (response.get("validation") or {}).get("conversation_intelligence", {}).get("context_version"),
                    "status": row.status,
                }
            )
        return memory

    def _resolve_period(self, question: str, context: dict[str, Any], memory: list[dict[str, Any]]) -> dict[str, Any]:
        if context.get("period_start") and context.get("period_end"):
            start = date.fromisoformat(str(context["period_start"]))
            end = date.fromisoformat(str(context["period_end"]))
            return {"label": "selected_range", "start": start.isoformat(), "end": end.isoformat(), "fallback": False}
        for item in reversed(memory):
            period = item.get("period") or {}
            if re.search(r"previous week|last week|prior week|previous month|last month", question, re.I) and period.get("start"):
                try:
                    start = date.fromisoformat(str(period["start"]))
                    end = date.fromisoformat(str(period["end"]))
                    length = (end - start).days + 1
                    return {
                        "label": f"previous_{period.get('label', 'range')}",
                        "start": (start - timedelta(days=length)).isoformat(),
                        "end": (start - timedelta(days=1)).isoformat(),
                        "fallback": False,
                    }
                except (ValueError, TypeError):
                    pass
        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        lowered = question.lower()
        days = 30 if "month" in lowered else 7
        start = today - timedelta(days=days - 1)
        latest = self.db.scalar(
            select(func.max(Settlement.settlement_date)).where(
                Settlement.merchant_id == self._merchant_id(),
                Settlement.settlement_status == SettlementStatus.COMPLETED,
            )
        )
        fallback = False
        if latest is not None and not (
            start <= latest.date() <= today
        ):
            anchor = latest.date()
            start = anchor - timedelta(days=days - 1)
            end = anchor
            fallback = True
        else:
            end = today
        return {
            "label": "current_month" if days == 30 else "current_week",
            "start": start.isoformat(),
            "end": end.isoformat(),
            "fallback": fallback,
        }

    def prepare_message(self, conversation_id: str, payload: AssistantMessageIn) -> PreparedMessage:
        conversation = self._conversation(conversation_id)
        self.db.refresh(conversation, with_for_update=True)
        if self.context:
            _RATE_LIMITER.check(self.context.user_id)
        started = time.monotonic()
        memory = self._memory(conversation_id)
        memory_ms = int((time.monotonic() - started) * 1000)
        started = time.monotonic()
        now = utcnow()
        base_context = dict(conversation.context or {})
        previous_state = base_context.pop("conversation_state", None)
        previous = ConversationState.model_validate(previous_state) if previous_state else None
        normalized = normalize(payload.content)
        state, clarification = plan(
            normalized, previous, payload.response_depth or (conversation.preferences or {}).get("response_depth", "auto"), now
        )
        explicit = self._validate_context(payload.context)
        inherited = {**state.entities, "references": state.references}
        context = self._validate_context(AssistantContextIn.model_validate({**inherited, **base_context, **explicit}))
        requested_refs = extract_financial_refs(normalized)
        if requested_refs:
            resolved = self._validate_context(AssistantContextIn(references=requested_refs))["references"]
            if len(set(requested_refs)) != len(set(resolved)):
                clarification = "Which financial record should I use? I could not verify the supplied reference."
            context["references"] = resolved
        referential = re.search(r"\b(?:that (?:settlement|invoice|refund|transaction|document)|previous invoice|this amount|those transactions|previous one|same period)\b", normalized, re.I)
        entity_keys = ("settlement_id", "transaction_id", "payment_id", "invoice_id", "refund_id", "document_id", "report_id")
        state.entities = {key: context[key] for key in entity_keys if context.get(key)}
        state.references = list(context.get("references", []))
        if referential and previous and not state.references and not state.entities:
            recent = next((item for item in reversed(memory) if item.get("context_version") == previous.version and item["references"]), None)
            if recent:
                state.references = self._validate_context(AssistantContextIn(references=recent["references"]))["references"]
                context["references"] = state.references
        candidates = len(state.references) + len(state.entities)
        period_reference = bool(referential and (
            "period" in referential.group().lower()
            or ("previous one" in referential.group().lower() and state.comparison and not candidates)
            or ("this amount" in referential.group().lower() and state.last_calculation and not candidates)
        ))
        if referential and ((period_reference and not state.period) or (not period_reference and candidates != 1)):
            clarification = "Which record or period do you mean? Provide a reference or name the period."
        if context.get("period_start") and context.get("period_end") and not state.period:
            state.period = Period(label="selected_range", start=context["period_start"], end=context["period_end"])
        period = state.period.model_dump(mode="json") if state.period else self._resolve_period(normalized, {}, [])
        if not state.period:
            state.period = Period.model_validate(period)
        if state.comparison:
            period["comparison"] = state.comparison.model_dump(mode="json")
        context["period"] = period
        planning_ms = int((time.monotonic() - started) * 1000)
        request_ref = payload.client_request_id
        if request_ref:
            existing = self.db.scalar(
                select(AIMessage).where(
                    AIMessage.merchant_id == self._merchant_id(),
                    AIMessage.conversation_id == conversation_id,
                    AIMessage.client_request_id == request_ref,
                    AIMessage.role == ConversationRole.ASSISTANT,
                )
            )
            if existing is not None:
                return PreparedMessage(
                    conversation_id=conversation_id,
                    user_message=existing,
                    assistant_message=existing,
                    request_id=str(existing.retrieval_request_id or existing.id),
                    content=payload.content,
                    context=context,
                    period=period,
                    strategy=payload.strategy,
                    memory=memory,
                )
        if not clarification and state.intent not in {"general_conversation", "general_explanation", "unsupported"}:
            conversation.context = {**base_context, "conversation_state": state.model_dump(mode="json")}
        user_message = AIMessage(
            id=new_id(),
            merchant_id=self._merchant_id(),
            conversation_id=conversation.id,
            role=ConversationRole.USER,
            content=payload.content.strip(),
            verification_status=VerificationStatus.NOT_APPLICABLE,
            status="completed",
            created_at=now,
        )
        request_id = new_id()
        assistant_message = AIMessage(
            id=new_id(),
            merchant_id=self._merchant_id(),
            conversation_id=conversation.id,
            role=ConversationRole.ASSISTANT,
            content="",
            verification_status=VerificationStatus.UNVERIFIED,
            status="processing",
            retrieval_request_id=request_id,
            financial_period=period,
            data_cutoff=now,
            client_request_id=request_ref,
            created_at=now + timedelta(milliseconds=1),
        )
        self.db.add_all([user_message, assistant_message])
        conversation.last_message_at = now
        conversation.data_cutoff = now
        self._audit(
            "assistant.message.submitted",
            conversation.id,
            assistant_message.id,
            {"request_id": request_id, "input_chars": len(payload.content)},
        )
        self.db.commit()
        register_cancel(request_id)
        return PreparedMessage(
            conversation_id=conversation_id,
            user_message=user_message,
            assistant_message=assistant_message,
            request_id=request_id,
            content=payload.content.strip(),
            context=context,
            period=period,
            strategy=payload.strategy,
            memory=memory,
            state=state,
            clarification=clarification,
            planning_ms=planning_ms,
            memory_ms=memory_ms,
        )

    def _composed_question(self, prepared: PreparedMessage) -> str:
        context = prepared.context
        anchors: list[str] = []
        for key in ("settlement_id", "transaction_id", "payment_id", "invoice_id", "refund_id", "document_id", "report_id"):
            if context.get(key):
                anchors.append(f"{key}={context[key]}")
        for reference in context.get("references", [])[:6]:
            anchors.append(f"reference={reference}")
        period = prepared.period or {}
        if period.get("start") and period.get("end"):
            anchors.append(f"period={period['start']}..{period['end']}")
        if period.get("comparison"):
            other = period["comparison"]
            anchors.append(f"comparison_period={other['start']}..{other['end']}")
        if prepared.state:
            anchors.append(f"intent={prepared.state.intent}")
            if prepared.state.payment_method:
                anchors.append(f"payment_method={prepared.state.payment_method.value}")
            if prepared.state.transaction_status:
                anchors.append(f"transaction_status={prepared.state.transaction_status.value}")
        lines = [normalize(prepared.content)[:3000]]
        if anchors:
            lines.append("Authorized financial context: " + "; ".join(anchors))
        return "\n".join(lines)[:min(settings.assistant_context_chars, settings.gemini_max_input_chars)]

    def _deterministic_tools(self, prepared: PreparedMessage) -> tuple[list[dict[str, Any]], AssistantCalculationTraceOut | None, AssistantChartOut | None]:
        merchant_id = self._merchant_id()
        question = prepared.content.lower()
        context = prepared.context
        outputs: list[dict[str, Any]] = []
        warnings: list[str] = []
        settlement: Settlement | None = None
        if context.get("settlement_id"):
            settlement = self.db.scalar(
                select(Settlement).where(
                    Settlement.id == context["settlement_id"], Settlement.merchant_id == merchant_id
                )
            )
        if settlement is None and context.get("references"):
            for reference in context["references"]:
                candidate = self.db.scalar(
                    select(Settlement).where(
                        Settlement.merchant_id == merchant_id,
                        Settlement.settlement_reference == reference,
                    )
                )
                if candidate is not None:
                    settlement = candidate
                    break
        if settlement is None and prepared.state and not context.get("references") and (
            prepared.state.intent == "settlement" or (prepared.state.intent == "payout" and "lower" in question)
        ):
            settlement = self.db.scalar(
                select(Settlement)
                .where(
                    Settlement.merchant_id == merchant_id,
                    Settlement.settlement_date >= self._period_bound(prepared.period["start"]),
                    Settlement.settlement_date < self._period_bound(prepared.period["end"], next_day=True),
                )
                .order_by(Settlement.settlement_date.desc(), Settlement.id)
                .limit(1)
            )
        if settlement is not None:
            try:
                outputs.append(execute_tool(self.db, merchant_id, "get_settlement_breakdown", {"settlement_id": settlement.id}))
                if prepared.state and prepared.state.intent == "settlement" and not prepared.state.references:
                    prepared.state.entities["settlement_id"] = settlement.id
            except ToolValidationError:
                warnings.append("Settlement tool validation failed.")
        aggregate_refunds = bool(
            prepared.state and prepared.state.intent == "refund" and not context.get("refund_id")
            and not context.get("references") and "largest" not in question and re.search(r"\btotal\b", question)
        )
        if aggregate_refunds:
            count, amount = self.db.execute(
                select(func.count(Refund.id), func.sum(Refund.amount_paise)).where(
                    Refund.merchant_id == merchant_id, Refund.refund_status == "processed",
                    Refund.processed_at >= self._period_bound(prepared.period["start"]),
                    Refund.processed_at < self._period_bound(prepared.period["end"], next_day=True),
                )
            ).one()
            outputs.append({
                "tool": "assistant_refund_period_total", "status": "completed",
                "result": {"processed_count": count, "amount_paise": int(amount) if amount is not None else None},
            })
        elif context.get("refund_id") or "refund" in question:
            refund_id = context.get("refund_id")
            if not refund_id:
                order = Refund.amount_paise.desc() if "largest" in question else Refund.created_at.desc()
                refund = self.db.scalar(
                    select(Refund)
                    .where(
                        Refund.merchant_id == merchant_id, Refund.refund_status == "processed",
                        Refund.processed_at >= self._period_bound(prepared.period["start"]),
                        Refund.processed_at < self._period_bound(prepared.period["end"], next_day=True),
                    )
                    .order_by(order, Refund.id)
                    .limit(1)
                )
                refund_id = refund.id if refund else None
            if refund_id:
                try:
                    outputs.append(execute_tool(self.db, merchant_id, "get_refund_details", {"refund_id": refund_id}))
                    if prepared.state and "largest" in question and not prepared.state.references:
                        prepared.state.entities["refund_id"] = refund_id
                except ToolValidationError:
                    warnings.append("Refund tool validation failed.")
        if context.get("document_id"):
            try:
                outputs.append(execute_tool(self.db, merchant_id, "get_document_evidence", {"document_id": context["document_id"]}))
            except ToolValidationError:
                warnings.append("Document tool validation failed.")
        if prepared.state and prepared.state.intent in {"revenue", "transaction", "trend"}:
            if context.get("transaction_id") or context.get("payment_id") or "first transaction" in question:
                query = select(Transaction.id).where(Transaction.merchant_id == merchant_id)
                if context.get("transaction_id"):
                    query = query.where(Transaction.id == context["transaction_id"])
                elif context.get("payment_id"):
                    query = query.where(Transaction.payment_id == context["payment_id"])
                else:
                    query = query.where(
                        Transaction.created_at >= self._period_bound(prepared.period["start"]),
                        Transaction.created_at < self._period_bound(prepared.period["end"], next_day=True),
                    )
                    if prepared.state.payment_method:
                        query = query.where(Transaction.payment_method == prepared.state.payment_method)
                    if prepared.state.transaction_status:
                        query = query.where(Transaction.payment_status == prepared.state.transaction_status)
                transaction_id = self.db.scalar(query.order_by(Transaction.created_at, Transaction.id).limit(1))
                if transaction_id:
                    outputs.append(execute_tool(self.db, merchant_id, "get_transaction_details", {"transaction_id": transaction_id}))
                    if not prepared.state.references:
                        prepared.state.entities = {"transaction_id": transaction_id}
            else:
                outputs.append(self._payment_totals(prepared))
        if prepared.state and prepared.state.intent == "fee":
            outputs.append(self._payment_totals(prepared))
        if prepared.state and prepared.state.intent == "payout" and not prepared.state.comparison and (settlement is None or "lower" not in question):
            count, amount = self.db.execute(
                select(func.count(Settlement.id), func.sum(Settlement.actual_payout_paise)).where(
                    Settlement.merchant_id == merchant_id, Settlement.settlement_status == SettlementStatus.COMPLETED,
                    Settlement.settlement_date >= self._period_bound(prepared.period["start"]),
                    Settlement.settlement_date < self._period_bound(prepared.period["end"], next_day=True),
                )
            ).one()
            outputs.append({
                "tool": "assistant_payout_period_total", "status": "completed",
                "result": {"completed_count": count, "actual_payout_paise": int(amount) if amount is not None else None},
            })

        calculation: AssistantCalculationTraceOut | None = None
        chart: AssistantChartOut | None = None
        payment_output = next((item for item in outputs if item.get("tool") == "assistant_payment_period_totals"), None)
        if payment_output:
            entries = [
                AssistantCalculationEntryOut(
                    label=f"{label.capitalize()} " + {"revenue": "gross collections", "fee": "processing fees"}.get(prepared.state.intent if prepared.state else "", "payment amount"),
                    value_paise=window["amount_paise"],
                    calculation=f"Sum of matching payment amounts from {window['start']} through {window['end']} IST",
                    source_refs=["/transactions"],
                )
                for label, window in payment_output["result"].items()
                if isinstance(window, dict) and window["amount_paise"] is not None
            ]
            if entries:
                calculation = AssistantCalculationTraceOut(
                    calculation_version=CALCULATION_VERSION, authority="PostgreSQL", entries=entries,
                    limitations=["Amounts are recalculated from current PostgreSQL records for the resolved periods and filters."],
                )
        settlement_output = next((item for item in outputs if item.get("tool") == "get_settlement_breakdown"), None)
        if settlement_output and settlement_output.get("items"):
            item = settlement_output["items"][0]
            fields = [
                ("Gross allocated payment amount", int(item["gross_amount_paise"]), "recorded settlement gross", "settlement"),
                ("Eligible refund deductions", -int(item["refund_deduction_paise"]), "recorded processed refunds", "refund"),
                ("Processing fees", -int(item["processing_fee_paise"]), "recorded processing fees", "fee"),
                ("GST on fees", -int(item["gst_deduction_paise"]), "recorded GST on fees", "tax"),
                ("Signed financial adjustments", int(item["signed_adjustment_paise"]), "recorded signed adjustments", "adjustment"),
                ("Expected payout", int(item["expected_payout_paise"]), "gross minus deductions plus adjustments", "settlement"),
                ("Actual payout", int(item["actual_payout_paise"]), "recorded actual payout", "settlement"),
                ("Discrepancy", int(item["difference_paise"]), "actual payout minus expected payout", "settlement"),
            ]
            entries = [
                AssistantCalculationEntryOut(label=label, value_paise=value, calculation=formula, source_refs=[str(item.get("source_path", "settlement"))])
                for label, value, formula, _ in fields
            ]
            calculation = AssistantCalculationTraceOut(
                calculation_version=CALCULATION_VERSION,
                authority="PostgreSQL",
                entries=entries,
                residual_paise=int(item["difference_paise"]),
                limitations=warnings + ["Pending settlements are not treated as discrepancies."],
            )
            chart = AssistantChartOut(
                kind="deduction_waterfall",
                title=f"Settlement payout breakdown Â· {item.get('reference', 'latest settlement')}",
                labels=[entry.label for entry in entries],
                series=[{"name": "Paise", "values": [entry.value_paise for entry in entries]}],
                table_headers=["Component", "Amount (paise)"],
                table_rows=[[entry.label, str(entry.value_paise)] for entry in entries],
                limitations=["Authoritative values derive from the recorded settlement."],
            )

        if (prepared.state and prepared.state.intent == "payout" and prepared.state.comparison) or any(
            token in question for token in ("payout lower", "payout variance", "why was my payout", "compare payout")
        ):
            variance = self._payout_variance(prepared.period)
            if variance is not None:
                outputs.append({"tool": "compare_payout_periods", "evidence": variance["evidence"], "items": [variance]})
                variance_entries = [
                    AssistantCalculationEntryOut(
                        label=entry["label"],
                        value_paise=int(entry["value_paise"]),
                        calculation=entry["calculation"],
                        source_refs=["/settlements"],
                    )
                    for entry in variance["entries"]
                ]
                calculation = AssistantCalculationTraceOut(
                    calculation_version=CALCULATION_VERSION,
                    authority="PostgreSQL",
                    entries=variance_entries,
                    residual_paise=int(variance["residual_paise"]),
                    limitations=variance["limitations"],
                )
                chart = AssistantChartOut(
                    kind="deduction_waterfall",
                    title="Payout variance contribution by component",
                    labels=[entry.label for entry in variance_entries],
                    series=[{"name": "Paise", "values": [entry.value_paise for entry in variance_entries]}],
                    table_headers=["Component", "Change (paise)"],
                    table_rows=[[entry.label, str(entry.value_paise)] for entry in variance_entries],
                    limitations=variance["limitations"],
                )

        if "overdue" in question or (prepared.state and prepared.state.intent == "invoice" and ("aging" in question or "outstanding" in question)):
            invoices = self._overdue_invoices()
            if invoices:
                outputs.append(
                    {
                        "tool": "get_overdue_invoices",
                        "evidence": [
                            {
                                "ref": f"invoice:{item['invoice_id']}",
                                "kind": "invoice",
                                "label": "overdue invoice",
                                "source_path": item["source_path"],
                                "record_id": item["invoice_id"],
                                "verified": True,
                                "amount_paise": item["outstanding_paise"],
                                "description": "Authoritative overdue invoice from PostgreSQL.",
                            }
                            for item in invoices
                        ],
                        "items": invoices,
                    }
                )
                chart = AssistantChartOut(
                    kind="invoice_aging",
                    title="Overdue invoice aging",
                    labels=[item["invoice_number"] for item in invoices],
                    series=[{"name": "Outstanding paise", "values": [item["outstanding_paise"] for item in invoices]}],
                    table_headers=["Invoice", "Days overdue", "Outstanding paise"],
                    table_rows=[[item["invoice_number"], str(item["days_overdue"]), str(item["outstanding_paise"])] for item in invoices],
                    limitations=["Outstanding values derive from recorded invoices and allocations."],
                )
        return outputs[:6], calculation, chart

    @staticmethod
    def _period_bound(value: str, *, next_day: bool = False) -> datetime:
        day = date.fromisoformat(value) + timedelta(days=int(next_day))
        return datetime.combine(day, datetime.min.time(), tzinfo=IST).astimezone(timezone.utc)

    def _payment_totals(self, prepared: PreparedMessage) -> dict[str, Any]:
        state = prepared.state
        assert state is not None
        periods = {"current": prepared.period}
        if state.comparison:
            periods["comparison"] = state.comparison.model_dump(mode="json")
        result = {}
        for label, period in periods.items():
            captured = state.intent in {"revenue", "fee"}
            clock = Transaction.captured_at if captured else Transaction.created_at
            amount_column = Transaction.fee_paise if state.intent == "fee" else Transaction.amount_paise
            query = select(
                Transaction.payment_method,
                func.count(Transaction.id),
                func.sum(amount_column),
            ).where(
                Transaction.merchant_id == self._merchant_id(),
                clock >= self._period_bound(period["start"]),
                clock < self._period_bound(period["end"], next_day=True),
            )
            if captured:
                query = query.where(Transaction.payment_status.in_(
                    (PaymentStatus.CAPTURED, PaymentStatus.PARTIALLY_REFUNDED, PaymentStatus.REFUNDED)
                ))
            if state.payment_method:
                query = query.where(Transaction.payment_method == state.payment_method)
            if state.transaction_status:
                query = query.where(Transaction.payment_status == state.transaction_status)
            rows = self.db.execute(query.group_by(Transaction.payment_method).order_by(Transaction.payment_method)).all()
            result[label] = {
                "start": period["start"], "end": period["end"],
                "record_count": sum(row[1] for row in rows),
                "amount_paise": sum(int(row[2]) for row in rows) if rows else None,
                "payment_methods": {method.value: {"record_count": count, "amount_paise": int(amount)} for method, count, amount in rows},
            }
        current, previous = result["current"], result.get("comparison")
        if state.period and current["amount_paise"] is not None:
            fresh = CalculationSnapshot(
                period=state.period, payment_method=state.payment_method,
                transaction_status=state.transaction_status, amount_paise=current["amount_paise"],
            )
            old = state.last_calculation
            prepared.calculation_changed = bool(
                old and old.period == fresh.period and old.payment_method == fresh.payment_method
                and old.transaction_status == fresh.transaction_status and old.amount_paise != fresh.amount_paise
            )
            if prepared.calculation_changed and old:
                prepared.prior_amount_paise = old.amount_paise
            state.last_calculation = fresh
        if previous and current["amount_paise"] is not None and previous["amount_paise"] is not None:
            result["change_paise"] = current["amount_paise"] - previous["amount_paise"]
        return {"tool": "assistant_payment_period_totals", "status": "completed", "result": result}

    def _payout_variance(self, period: dict[str, Any]) -> dict[str, Any] | None:
        try:
            start = date.fromisoformat(str(period["start"]))
            end = date.fromisoformat(str(period["end"]))
        except (KeyError, ValueError, TypeError):
            return None
        length = (end - start).days + 1
        comparison = period.get("comparison") or {}
        previous_start = date.fromisoformat(comparison["start"]) if comparison else start - timedelta(days=length)
        previous_end = date.fromisoformat(comparison["end"]) if comparison else start - timedelta(days=1)
        merchant_id = self._merchant_id()
        fields = (
            "gross_amount_paise",
            "refund_amount_paise",
            "fee_amount_paise",
            "gst_amount_paise",
            "adjustment_amount_paise",
            "expected_payout_paise",
            "actual_payout_paise",
        )
        sums: dict[str, dict[str, int]] = {}
        counts: dict[str, int] = {}
        for label, window in (("current", (start, end)), ("previous", (previous_start, previous_end))):
            rows = list(
                self.db.scalars(
                    select(Settlement).where(
                        Settlement.merchant_id == merchant_id,
                        Settlement.settlement_status == SettlementStatus.COMPLETED,
                        Settlement.settlement_date >= self._period_bound(window[0].isoformat()),
                        Settlement.settlement_date < self._period_bound(window[1].isoformat(), next_day=True),
                    )
                )
            )
            counts[label] = len(rows)
            sums[label] = {field: sum(int(getattr(row, field) or 0) for row in rows) for field in fields}
        if not counts["current"] and not counts["previous"]:
            return None
        deltas = {field: sums["current"][field] - sums["previous"][field] for field in fields}
        expected_delta = deltas["gross_amount_paise"] - deltas["refund_amount_paise"] - deltas["fee_amount_paise"] - deltas["gst_amount_paise"] + deltas["adjustment_amount_paise"]
        actual_delta = deltas["actual_payout_paise"]
        residual = actual_delta - expected_delta
        entries = [
            {"label": "Gross allocated change", "value_paise": deltas["gross_amount_paise"], "calculation": "current gross minus previous gross"},
            {"label": "Refund deduction change", "value_paise": -deltas["refund_amount_paise"], "calculation": "negative change in recorded refund deductions"},
            {"label": "Processing fee change", "value_paise": -deltas["fee_amount_paise"], "calculation": "negative change in recorded fees"},
            {"label": "Fee GST change", "value_paise": -deltas["gst_amount_paise"], "calculation": "negative change in recorded fee GST"},
            {"label": "Signed adjustment change", "value_paise": deltas["adjustment_amount_paise"], "calculation": "change in signed recorded adjustments"},
            {"label": "Expected payout change", "value_paise": expected_delta, "calculation": "gross less deductions plus signed adjustments"},
            {"label": "Actual payout change", "value_paise": actual_delta, "calculation": "current actual payout minus previous actual payout"},
            {"label": "Unexplained remainder", "value_paise": residual, "calculation": "actual payout change minus expected payout change"},
        ]
        limitations = [
            f"Current period contained {counts['current']} completed payout(s); comparison period contained {counts['previous']}.",
            "Correlation is not presented as causation; the remainder is disclosed rather than attributed.",
        ]
        if period.get("fallback"):
            limitations.append("The requested relative period had no completed payouts, so the latest recorded payout period was used.")
        evidence = [
            {
                "ref": "settlement_summary:comparison",
                "kind": "settlement_summary",
                "label": "completed payout comparison",
                "source_path": "/settlements",
                "record_id": None,
                "verified": True,
                "amount_paise": actual_delta,
                "description": f"Completed payout totals for {start}..{end} versus {previous_start}..{previous_end}.",
            }
        ]
        return {
            "current_period": {"start": start.isoformat(), "end": end.isoformat()},
            "comparison_period": {"start": previous_start.isoformat(), "end": previous_end.isoformat()},
            "entries": entries,
            "residual_paise": residual,
            "limitations": limitations,
            "evidence": evidence,
        }

    def _overdue_invoices(self) -> list[dict[str, Any]]:
        now = utcnow()
        rows = list(
            self.db.scalars(
                select(Invoice).where(
                    Invoice.merchant_id == self._merchant_id(),
                    Invoice.invoice_status.in_([InvoiceStatus.SENT, InvoiceStatus.OVERDUE]),
                    Invoice.due_at < now,
                ).order_by(Invoice.due_at.asc()).limit(12)
            )
        )
        output: list[dict[str, Any]] = []
        for row in rows:
            allocated = int(
                self.db.scalar(
                    select(func.coalesce(func.sum(InvoiceAllocation.amount_paise), 0)).where(
                        InvoiceAllocation.merchant_id == row.merchant_id,
                        InvoiceAllocation.invoice_id == row.id,
                    )
                )
                or 0
            )
            outstanding = max(0, int(row.total_amount_paise) - allocated)
            output.append(
                {
                    "invoice_id": row.id,
                    "invoice_number": row.invoice_number,
                    "outstanding_paise": outstanding,
                    "days_overdue": max(0, (now.date() - row.due_at.date()).days),
                    "source_path": f"/invoices/{row.id}",
                }
            )
        return output

    def _tool_evidence_payload(
        self,
        outputs: list[dict[str, Any]],
        period: dict[str, Any],
    ) -> list[dict[str, Any]]:
        period_start = None
        period_end = None
        try:
            period_start = date.fromisoformat(str(period["start"]))
            period_end = date.fromisoformat(str(period["end"]))
        except (KeyError, TypeError, ValueError):
            pass
        items: list[dict[str, Any]] = []
        seen: set[str] = set()
        rank = 1
        for output in outputs:
            for raw in output.get("evidence") or []:
                if not isinstance(raw, dict) or raw.get("verified") is not True:
                    continue
                ref = str(raw.get("ref") or f"tool:{raw.get('kind', 'record')}:{raw.get('record_id', rank)}")
                if ref in seen:
                    continue
                seen.add(ref)
                source_ref = str(raw.get("source_path") or ref)
                record_id = str(raw.get("record_id") or ref)
                assertion = str(raw.get("description") or raw.get("label") or "Authoritative financial evidence.")
                citation = CitationOut(
                    evidence_id=ref,
                    source_id=record_id,
                    source_type=str(raw.get("kind") or "financial_record"),
                    source_ref=source_ref,
                    document_id=None,
                    source_url=None,
                    assertion=assertion[:240],
                )
                item = EvidenceOut(
                    evidence_id=ref,
                    chunk_id="",
                    source_id=record_id,
                    source_type=str(raw.get("kind") or "financial_record"),
                    source_ref=source_ref,
                    title=str(raw.get("label") or "Financial evidence"),
                    excerpt=assertion,
                    financial_refs=[record_id],
                    period_start=date.fromisoformat(raw["period_start"]) if raw.get("period_start") else period_start,
                    period_end=date.fromisoformat(raw["period_end"]) if raw.get("period_end") else period_end,
                    verification_status="verified",
                    source_authority="authoritative_database_record",
                    untrusted=False,
                    score=1.0,
                    rank=rank,
                    signals={
                        "tool": output.get("tool"),
                        "verified": True,
                        "record_id": record_id,
                        "amount_paise": raw.get("amount_paise"),
                    },
                    citation=citation,
                )
                rank += 1
                items.append(item.model_dump(mode="json"))
        return items

    def _persist_citations(
        self,
        message: AIMessage,
        evidence: list[dict[str, Any]],
        citations: list[dict[str, Any]],
    ) -> None:
        for item in citations[:12]:
            document_id = item.get("document_id")
            if document_id:
                exists = self.db.scalar(
                    select(func.count()).select_from(Document).where(
                        Document.id == document_id, Document.merchant_id == message.merchant_id
                    )
                )
                if not exists:
                    document_id = None
            self.db.add(
                AICitation(
                    id=new_id(),
                    merchant_id=message.merchant_id,
                    message_id=message.id,
                    document_id=document_id,
                    document_chunk_id=None,
                    page_number=int(item["page"]) if str(item.get("page", "")).isdigit() else None,
                    source_reference=str(item.get("source_ref") or item.get("evidence_id") or "assistant_evidence")[:300],
                    citation_metadata={
                        "evidence_id": item.get("evidence_id"),
                        "source_type": item.get("source_type"),
                        "source_url": item.get("source_url"),
                        "assertion": item.get("assertion"),
                    },
                )
            )
        message.evidence_refs = [str(item.get("evidence_id") or item.get("ref")) for item in evidence[:12]]

    def _composition_rows(self, prepared: PreparedMessage) -> list[tuple]:
        state = prepared.state
        question = prepared.content.lower()
        if state is None or state.period is None:
            return []
        period = prepared.period
        start = self._period_bound(period["start"])
        stop = self._period_bound(period["end"], next_day=True)
        merchant = self._merchant_id()
        if state.intent == "revenue" and "trend" in question:
            spacing = max(1, ((state.period.end - state.period.start).days + 12) // 12)
            day = func.date(func.timezone("Asia/Kolkata", Transaction.captured_at))
            daily = self.db.execute(select(day, func.sum(Transaction.amount_paise)).where(
                Transaction.merchant_id == merchant, Transaction.captured_at >= start, Transaction.captured_at < stop,
                Transaction.payment_status.in_((PaymentStatus.CAPTURED, PaymentStatus.PARTIALLY_REFUNDED, PaymentStatus.REFUNDED)),
                *([Transaction.payment_method == state.payment_method] if state.payment_method else []),
            ).group_by(day)).all()
            bins: dict[date, int] = {}
            for recorded, value in daily:
                bucket = state.period.start + timedelta(days=((recorded - state.period.start).days // spacing) * spacing)
                bins[bucket] = bins.get(bucket, 0) + value
            return [
                (f"trend-{index}", f"Revenue bucket {chr(65 + index)}", amount,
                 {"start": lower.isoformat(), "end": min(lower + timedelta(days=spacing - 1), state.period.end).isoformat()},
                 "/transactions")
                for index, (lower, amount) in enumerate(sorted(bins.items()))
            ]
        if state.intent == "transaction" and state.transaction_status == PaymentStatus.FAILED:
            records = self.db.scalars(select(Transaction).where(
                Transaction.merchant_id == merchant, Transaction.payment_status == PaymentStatus.FAILED,
                Transaction.created_at >= start, Transaction.created_at < stop,
                *([Transaction.payment_method == state.payment_method] if state.payment_method else []),
            ).order_by(Transaction.created_at.desc(), Transaction.id).limit(10)).all()
            return [
                (f"transaction-{index}", "Failed payment", record.amount_paise,
                 {"start": day, "end": day}, f"/transactions/{record.payment_id}")
                for index, record in enumerate(records)
                for day in [record.created_at.astimezone(IST).date().isoformat()]
            ]
        if state.intent == "refund" and "method" in question:
            records = self.db.execute(select(Transaction.payment_method, func.sum(Refund.amount_paise)).join(
                Transaction, (Transaction.id == Refund.transaction_id) & (Transaction.merchant_id == Refund.merchant_id),
            ).where(
                Refund.merchant_id == merchant, Refund.refund_status == "processed",
                Refund.processed_at >= start, Refund.processed_at < stop,
                *([Transaction.payment_method == state.payment_method] if state.payment_method else []),
            ).group_by(Transaction.payment_method).order_by(Transaction.payment_method)).all()
            return [
                (f"refund-method-{index}", f"Processed refunds via {method.value}", amount, period, "/refunds")
                for index, (method, amount) in enumerate(records)
            ]
        return []

    def _authoritative_facts(
        self, prepared: PreparedMessage, outputs: list[dict[str, Any]],
        calculation: AssistantCalculationTraceOut | None, request_id: str,
    ) -> tuple[list[FinancialFact], list[EvidenceOut]]:
        state = prepared.state
        if not state or not state.period:
            return [], []
        rows = []
        path = "/transactions"
        period = prepared.period
        for output in outputs:
            result = output.get("result", {})
            name = output.get("tool")
            if name == "assistant_payment_period_totals":
                explain_change = bool(re.search(r"\b(?:why did|contributed most)\b", prepared.content, re.I))
                rows = payment_fact_rows(result, state.intent, explain_change)
                break
            if name in {"assistant_payout_period_total", "assistant_refund_period_total"}:
                is_payout = name == "assistant_payout_period_total"
                amount = result.get("actual_payout_paise" if is_payout else "amount_paise")
                if amount is not None:
                    path = "/settlements" if is_payout else "/refunds"
                    rows = [("current", "Completed payout" if is_payout else "Processed refunds", amount, period)]
                break
            if name == "get_settlement_breakdown" and calculation and output.get("items"):
                path = str(output["items"][0].get("source_path") or "/settlements")
                rows = [(f"settlement-{index}", entry.label, entry.value_paise, period) for index, entry in enumerate(calculation.entries)]
                break
        facts, evidence = [], []
        cutoff = utcnow()
        scoped_rows = self._composition_rows(prepared) or [(*row, path) for row in rows]
        for rank, (key, label, amount, window, path) in enumerate(scoped_rows[:12], 1):
            fact_id = f"fact-{key}"
            evidence_id = f"{request_id}:{fact_id}"
            source_ref = f"calculation:{evidence_id}"
            start, end = date.fromisoformat(window["start"]), date.fromisoformat(window["end"])
            comparison = state.comparison if key in {"change", "method-contribution"} else None
            fact = FinancialFact(
                fact_id=fact_id, metric=label, amount_paise=amount, start=start, end=end,
                comparison_start=comparison.start if comparison else None, comparison_end=comparison.end if comparison else None,
                evidence_id=evidence_id, calculation_ref=f"{CALCULATION_VERSION}:{request_id}",
                source_record_refs=[path] if path.count("/") > 1 else [], data_cutoff=cutoff,
            )
            assertion = f"{label} was calculated from verified PostgreSQL records for the stated period."
            evidence.append(EvidenceOut(
                evidence_id=evidence_id, chunk_id="", source_id=evidence_id,
                source_type="deterministic_calculation", source_ref=source_ref, title=label,
                excerpt=assertion, financial_refs=fact.source_record_refs,
                period_start=start, period_end=end, verification_status="verified",
                source_authority="authoritative_database_record", untrusted=False, score=1, rank=rank,
                signals={"merchant_id": self._merchant_id(), "amount_paise": fact.amount_paise, "verified": True},
                citation=CitationOut(
                    evidence_id=evidence_id, source_id=evidence_id, source_type="deterministic_calculation",
                    source_ref=source_ref, document_id=None, source_url=path, assertion=assertion,
                ),
            ))
            facts.append(fact)
        return facts, evidence

    def complete_message(
        self,
        prepared: PreparedMessage,
        on_stage: Callable[[str], None] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> AssistantMessageOut:
        request_id = prepared.request_id
        started = time.monotonic()
        stage_times: dict[str, int] = {}
        if on_stage:
            on_stage("understanding_question")

        def cancelled() -> bool:
            return cancel_event is not None and cancel_event.is_set()

        def mark_stage(name: str) -> None:
            stage_times[name] = int((time.monotonic() - started) * 1000)
            if on_stage:
                on_stage(name)

        message = self.db.scalar(
            select(AIMessage).where(AIMessage.id == prepared.assistant_message.id, AIMessage.merchant_id == self._merchant_id())
        )
        if message is None:
            raise APIError(404, "message_not_found", "Assistant message was not found.")
        try:
            if cancelled():
                message.status = "cancelled"
                message.content = "The assistant response was cancelled before retrieval."
                self._audit("assistant.message.cancelled", prepared.conversation_id, message.id, {"request_id": request_id})
                self._outbox("assistant.message.cancelled", message.id, {"request_id": request_id}, prepared.conversation_id)
                self.db.commit()
                return self._message_out(message)

            intent = prepared.state.intent if prepared.state else None
            unsupported_content = bool(re.search(
                r"<\s*(?:script|iframe)\b|\b(?:arbitrary|execute)\s+(?:html|javascript)\b|"
                r"\b(?:amount|value) that does not exist\b", prepared.content, re.I,
            ))
            if unsupported_content:
                intent = "unsupported"
            if prepared.clarification or intent in {"general_conversation", "general_explanation", "unsupported"}:
                message.status = "clarification_required" if prepared.clarification else "completed"
                message.content = prepared.clarification or {
                    "general_conversation": "Hello. I can help you understand payments, payouts, invoices, and financial evidence.",
                    "general_explanation": self._financial_definition(prepared.content),
                    "unsupported": "I can explain verified financial records and evidence. I cannot invent an amount or execute code or financial actions.",
                }[intent]
                message.structured_response = AssistantStructuredResponse(
                    answer_status="clarification_required" if prepared.clarification else "supported",
                    answer_summary=message.content, detailed_explanation="",
                    composition=compose_response(
                        message_id=message.id, conversation_id=prepared.conversation_id, status=message.status,
                        content=message.content, intent=intent or "clarification",
                        mode=prepared.state.depth if prepared.state else "auto", created_at=utcnow(),
                    ),
                ).model_dump(mode="json")
                message.verification_status = VerificationStatus.NOT_APPLICABLE
                message.latency = {"context_ms": prepared.memory_ms, "planning_ms": prepared.planning_ms, "model_requests": 0}
                mark_stage("preparing_response")
                self._audit("assistant.message.completed", prepared.conversation_id, message.id, {"status": message.status})
                self._outbox("assistant.message.completed", message.id, {"status": message.status}, prepared.conversation_id)
                self.db.commit()
                return self._message_out(message)

            mark_stage("retrieving_financial_records")
            document_id = prepared.context.get("document_id")
            reviewed_document = bool(document_id and self.db.scalar(select(Document.id).where(
                Document.id == document_id, Document.merchant_id == self._merchant_id(),
                Document.review_status.in_(("accepted", "approved", "verified")),
            )))
            retrieval_payload = RetrievalRequestIn(
                question=self._composed_question(prepared),
                strategy=prepared.strategy,
                top_k={"concise": 5, "detailed": 8, "deep_analysis": 12}.get(prepared.state.depth if prepared.state else "", 8),
                filters=RetrievalFiltersIn(
                    source_type="document" if prepared.context.get("document_id") else None,
                    document_ref=document_id,
                    verification_status="any" if reviewed_document else "verified",
                    financial_ref=str((prepared.context.get("references") or [""])[0]) or None,
                    period_start=date.fromisoformat(prepared.period["start"]) if not prepared.context.get("document_id") else None,
                    period_end=date.fromisoformat(prepared.period["end"]) if not prepared.context.get("document_id") else None,
                ),
            )
            retrieval = RAGRetrievalService(self.db).retrieve(self._merchant_id(), self._user_id(), retrieval_payload)
            message.retrieval_request_id = retrieval.request_id

            mark_stage("searching_supporting_documents")
            if document_id:
                retrieval.evidence = [
                    item.model_copy(update={"verification_status": "verified", "untrusted": False})
                    for item in retrieval.evidence if reviewed_document and item.citation.document_id == document_id
                ]

            mark_stage("calculating_financial_results")
            tools_started = time.monotonic()
            tool_outputs, calculation, chart = ([], None, None) if document_id else self._deterministic_tools(prepared)
            tool_ms = int((time.monotonic() - tools_started) * 1000)
            if prepared.state:
                retrieval.assistant_depth = prepared.state.depth
            if tool_outputs:
                names = {item.get("tool") for item in tool_outputs}
                other = [item for item in retrieval.deterministic_tool_outputs if item.get("tool") not in names]
                if prepared.state and (prepared.state.comparison or prepared.state.intent == "payout"):
                    other = [item for item in other if item.get("tool") != "compare_payout_periods"]
                for item in tool_outputs:
                    item.setdefault("result", {"items": item.get("items", [])})
                retrieval.deterministic_tool_outputs = (tool_outputs + other)[:8]
            if document_id:
                retrieval.deterministic_tool_outputs = []
            fresh_evidence = []
            if isinstance(retrieval, RetrievalOut):
                retrieval._assistant_cancelled = cancelled
                if not document_id:
                    retrieval.assistant_facts, fresh_evidence = self._authoritative_facts(
                        prepared, tool_outputs, calculation, retrieval.request_id,
                    )
            if fresh_evidence:
                for rank, item in enumerate(fresh_evidence, len(retrieval.evidence) + 1):
                    item.rank = rank
                    self.db.add(RAGRetrievalResult(
                        merchant_id=self._merchant_id(), request_id=retrieval.request_id,
                        rank=rank, score=1, included=True, reason="fresh_payment_calculation",
                        signals={**item.signals, **item.model_dump(mode="json", exclude={"signals"})},
                    ))
                retrieval.evidence = fresh_evidence
                retrieval.deterministic_tool_outputs = tool_outputs
                if prepared.state and prepared.state.comparison:
                    retrieval.assistant_comparison_start = prepared.state.comparison.start

            if cancelled():
                message.status = "cancelled"
                message.content = "The assistant response was cancelled during calculation."
                self._audit("assistant.message.cancelled", prepared.conversation_id, message.id, {"request_id": request_id})
                self._outbox("assistant.message.cancelled", message.id, {"request_id": request_id}, prepared.conversation_id)
                self.db.commit()
                return self._message_out(message)

            mark_stage("validating_evidence")
            answer = RAGGenerationService(self.db).answer(self._merchant_id(), self._user_id(), retrieval)
            if cancelled():
                message.status = "cancelled"
                message.content = "The assistant response was cancelled before publication."
                self._audit("assistant.message.cancelled", prepared.conversation_id, message.id, {"request_id": request_id})
                self._outbox("assistant.message.cancelled", message.id, {"request_id": request_id}, prepared.conversation_id)
                self.db.commit()
                return self._message_out(message)
            evidence_rows = RAGGenerationService(self.db).request_evidence(self._merchant_id(), retrieval.request_id)
            response_evidence = retrieval.evidence if document_id else fresh_evidence or evidence_rows
            evidence_by_id = {item.evidence_id: item.model_dump(mode="json") for item in response_evidence}
            for item in self._tool_evidence_payload(tool_outputs, prepared.period):
                evidence_by_id.setdefault(item["evidence_id"], item)
            evidence_payload = list(evidence_by_id.values())
            citations_payload = [item.model_dump(mode="json") for item in answer.citations]

            response_period = dict(answer.financial_period or {})
            if not prepared.context.get("document_id"):
                response_period.update(prepared.period)
            guard_input = {
                "question": prepared.content,
                "answer_summary": answer.answer_summary,
                "detailed_explanation": answer.detailed_explanation,
                "findings": [item.model_dump(mode="json") for item in answer.findings],
                "monetary_values": list(answer.monetary_values or []),
                "evidence": evidence_payload,
                "citations": citations_payload,
                "calculation_trace": calculation.model_dump(mode="json") if calculation is not None else None,
                "charts": [chart.model_dump(mode="json")] if chart is not None else [],
                "context": prepared.context,
                "period": response_period,
                "conversation_id": prepared.conversation_id,
                "request_id": request_id,
                "message_id": message.id,
                "provider_model": answer.provider_model,
            }
            guard_service = GuardService(self.db)
            prior_guard = dict(getattr(answer, "validation", {}) or {}).get("guard")
            guard_result = dict(prior_guard) if isinstance(prior_guard, dict) and prior_guard.get("validation_id") else None
            if guard_result is None:
                guard_output = guard_service.validate(
                    self._merchant_id(),
                    guard_input,
                    user_id=self._user_id(),
                    source_channel="assistant",
                    source_request_id=request_id,
                )
                guard_result = self._guard_trust(guard_output)
            guard_metrics = dict(guard_result.get("metrics") or {})
            guard_meta = {
                "validation_id": guard_result.get("validation_id"),
                "final_decision": guard_result.get("final_decision"),
                "evidence_coverage_bps": int(guard_result.get("evidence_coverage_bps") or guard_metrics.get("evidence_coverage_bps") or 0),
                "amounts_checked": int(guard_metrics.get("amounts_checked") or 0),
                "citations_checked": int(guard_metrics.get("citations_checked") or 0),
                "unsupported_claims_removed": int(guard_metrics.get("unsupported_claims_removed") or 0),
                "limitations": list(guard_result.get("limitations") or []),
                "has_critical_failure": bool(guard_metrics.get("critical_failure")),
                "evaluated_by_current_policy": bool(
                    guard_result.get("evaluated_by_current_policy", guard_result.get("policy_version") == guard_service.current_policy_version(self._merchant_id()))
                ),
            }
            repair = dict(guard_result.get("repaired_response") or {})
            if repair:
                answer.answer_summary = str(repair.get("answer_summary") or answer.answer_summary)
                answer.detailed_explanation = str(repair.get("detailed_explanation") or answer.detailed_explanation)
            status = answer.answer_status
            decision = str(guard_result.get("final_decision") or "ALLOW_SUPPORTED")
            if decision in {"ABSTAIN", "BLOCK_INVALID_RESPONSE", "BLOCK_UNAUTHORIZED"}:
                status = "validation_failed"
            elif decision == "REQUIRE_CLARIFICATION":
                status = "clarification_required"
            elif decision == "REQUIRE_CONFLICT_DISCLOSURE":
                status = "conflicting_evidence"
            guard_limitations = list(answer.limitations or [])
            if GUARD_NOTICE not in guard_limitations:
                guard_limitations.append(GUARD_NOTICE)
            if prepared.prior_amount_paise is not None and prepared.state and prepared.state.last_calculation:
                guard_limitations.append(
                    f"Previous answer snapshot: {format_paise(prepared.prior_amount_paise)}. "
                    f"Current PostgreSQL calculation for the same period and filters: "
                    f"{format_paise(prepared.state.last_calculation.amount_paise)}."
                )
            if prepared.period.get("fallback"):
                guard_limitations.append("No period was specified. The latest available settlement window was used.")

            mark_stage("preparing_response")
            followups = list(answer.suggested_followups)
            references = list(prepared.context.get("references") or [])
            if references:
                followups.append(f"Explain the recorded breakdown for {references[0]}.")
            if prepared.period.get("start"):
                followups.append("Compare this result with the previous period.")
            followups = list(dict.fromkeys(item for item in followups if item.strip()))[:6]
            structured = AssistantStructuredResponse(
                answer_status=status,
                answer_summary=answer.answer_summary,
                detailed_explanation=answer.detailed_explanation,
                findings=answer.findings,
                monetary_values=answer.monetary_values,
                financial_period=response_period,
                evidence=[EvidenceOut.model_validate(item) for item in evidence_payload],
                citations=answer.citations,
                calculation_trace=calculation,
                charts=[chart] if chart else [],
                missing_evidence=answer.missing_evidence or ([] if status != "insufficient_evidence" else ["Supporting financial evidence was not found for this question."]),
                conflicts=answer.conflicts,
                suggested_followups=followups,
                limitations=guard_limitations + [ASSISTANT_SYNTHETIC_NOTICE],
                validation={
                    **answer.validation,
                    "deterministic_tool_count": len(tool_outputs),
                    "conversation_intelligence": {
                        "prompt_version": PROMPT_VERSION,
                        "depth": prepared.state.depth if prepared.state else "auto",
                        "intent": prepared.state.intent if prepared.state else None,
                        "complexity": prepared.state.complexity if prepared.state else None,
                        "context_version": prepared.state.version if prepared.state else None,
                    },
                    "guard": guard_meta,
                },
                retrieval_request_id=retrieval.request_id,
                rag_request_id=answer.request_id,
                provider_model=answer.provider_model,
                data_cutoff=answer.data_cutoff,
            )
            self._persist_citations(message, evidence_payload, citations_payload)
            if prepared.state:
                conversation = self._conversation(prepared.conversation_id)
                self.db.refresh(conversation, with_for_update=True)
                current = dict(conversation.context or {})
                saved = current.get("conversation_state") or {}
                if (saved.get("version"), saved.get("updated_at")) == (
                    prepared.state.version, prepared.state.model_dump(mode="json")["updated_at"]
                ):
                    prepared.state.evidence_ids = list(dict.fromkeys(item["evidence_id"] for item in citations_payload))[:12]
                    if not prepared.state.entities and not prepared.state.references:
                        for match in getattr(retrieval, "exact_matches", []):
                            reference = getattr(match, "reference", None)
                            if reference:
                                candidates = self._validate_context(AssistantContextIn(references=[reference]))["references"]
                                if candidates:
                                    prepared.state.references.extend(candidates)
                        prepared.state.references = list(dict.fromkeys(prepared.state.references))[:12]
                    conversation.context = {**current, "conversation_state": prepared.state.model_dump(mode="json")}
            message.content = answer.answer_summary if answer.validation.get("answer_contract") else (
                answer.detailed_explanation or answer.answer_summary
            )
            message.status = status
            composition_started = time.perf_counter()
            try:
                structured.composition = compose_response(
                    message_id=message.id, conversation_id=prepared.conversation_id, status=status,
                    content=message.content, intent=intent or "financial_question",
                    mode=prepared.state.depth if prepared.state else "auto", created_at=utcnow(),
                    response=structured, scoped_facts=tuple(getattr(retrieval, "assistant_facts", ())),
                )
            except ValidationError:
                status = message.status = "validation_failed"
                message.content = "The structured financial answer could not be verified."
                structured = AssistantStructuredResponse(
                    answer_status=status, answer_summary=message.content, detailed_explanation="",
                    limitations=[ASSISTANT_SYNTHETIC_NOTICE],
                    validation={"guard": guard_meta, "composition_error": "invalid_block_payload"},
                )
                structured.composition = compose_response(
                    message_id=message.id, conversation_id=prepared.conversation_id, status=status,
                    content=message.content, intent=intent or "financial_question",
                    mode=prepared.state.depth if prepared.state else "auto", created_at=utcnow(),
                    response=structured,
                )
            stage_times["response_composed"] = int((time.monotonic() - started) * 1000)
            message.structured_response = structured.model_dump(mode="json")
            message.verification_status = (
                VerificationStatus.VERIFIED
                if status == "supported"
                else VerificationStatus.UNVERIFIED
            )
            message.model_id = answer.provider_model
            message.data_cutoff = answer.data_cutoff
            message.financial_period = structured.financial_period
            message.usage = dict(answer.validation.get("usage") or {})
            message.latency = {
                **stage_times,
                "context_ms": prepared.memory_ms,
                "planning_ms": prepared.planning_ms,
                "tool_ms": tool_ms,
                "retrieval_ms": answer.retrieval_ms,
                "generation_ms": answer.generation_ms,
                "composition_ms": round((time.perf_counter() - composition_started) * 1000, 3),
                "total_ms": int((time.monotonic() - started) * 1000),
            }
            self.db.add(
                AssistantResponseVersion(
                    id=new_id(),
                    merchant_id=message.merchant_id,
                    message_id=message.id,
                    version=message.response_version,
                    response=structured.model_dump(mode="json"),
                )
            )
            self._audit(
                "assistant.message.completed",
                prepared.conversation_id,
                message.id,
                {"request_id": request_id, "status": status, "evidence_count": len(evidence_payload)},
            )
            self._outbox(
                "assistant.message.completed",
                message.id,
                {"request_id": request_id, "status": status, "evidence_count": len(evidence_payload)},
                prepared.conversation_id,
            )
            self.db.commit()
            return self._message_out(message)
        except APIError as exc:
            message.status = "validation_failed" if exc.status_code < 500 else "provider_unavailable"
            message.content = "The assistant could not complete this response. Authoritative financial records were not modified."
            message.latency = {"total_ms": int((time.monotonic() - started) * 1000)}
            self._audit(
                "assistant.message.failed",
                prepared.conversation_id,
                message.id,
                {"request_id": request_id, "error": exc.code},
            )
            self._outbox(
                "assistant.message.failed",
                message.id,
                {"request_id": request_id, "error": exc.code},
                prepared.conversation_id,
            )
            self.db.commit()
            raise
        except Exception:
            message.status = "provider_unavailable"
            message.content = "The assistant could not complete this response. Authoritative financial records were not modified."
            message.latency = {"total_ms": int((time.monotonic() - started) * 1000)}
            self._audit(
                "assistant.message.failed",
                prepared.conversation_id,
                message.id,
                {"request_id": request_id, "error": "unexpected_error"},
            )
            self._outbox(
                "assistant.message.failed",
                message.id,
                {"request_id": request_id, "error": "unexpected_error"},
                prepared.conversation_id,
            )
            self.db.commit()
            raise APIError(500, "assistant_processing_failed", "The assistant could not complete this response.")
        finally:
            clear_cancel(request_id)

    @staticmethod
    def _financial_definition(content: str) -> str:
        definitions = {
            "gst": "GST is Goods and Services Tax. Recorded GST can appear separately from processing fees and invoice principal.",
            "upi": "UPI is a payment method used for instant transfers between participating accounts.",
            "settlement": "A settlement records the amount paid out after applicable deductions and adjustments.",
            "refund": "A refund returns part or all of an eligible payment.",
            "invoice": "An invoice records the amount billed and any outstanding amount after payments and credits.",
            "reconciliation": "Reconciliation compares expected and recorded amounts and identifies differences.",
        }
        return next((definition for term, definition in definitions.items() if re.search(rf"\b{term}\b", content, re.I)), "Which financial term would you like me to explain?")

    def send_message(self, conversation_id: str, payload: AssistantMessageIn) -> AssistantMessageOut:
        prepared = self.prepare_message(conversation_id, payload)
        if prepared.user_message.id == prepared.assistant_message.id:
            return self._message_out(prepared.assistant_message)
        event = CANCEL_EVENTS.get(prepared.request_id)
        return self.complete_message(prepared, cancel_event=event)

    def regenerate_message(self, message_id: str) -> AssistantMessageOut:
        previous = self._message(message_id)
        if previous.role != ConversationRole.ASSISTANT:
            raise APIError(422, "invalid_regeneration_target", "Only assistant responses can be regenerated.")
        prior_user = self.db.scalar(
            select(AIMessage)
            .where(
                AIMessage.merchant_id == previous.merchant_id,
                AIMessage.conversation_id == previous.conversation_id,
                AIMessage.role == ConversationRole.USER,
                AIMessage.created_at < previous.created_at,
            )
            .order_by(AIMessage.created_at.desc())
            .limit(1)
        )
        if prior_user is None:
            raise APIError(422, "missing_question", "The original question was not found.")
        payload = AssistantMessageIn(
            content=prior_user.content[:12000],
            context=AssistantContextIn.model_validate(dict(previous.conversation.context or {})),
            client_request_id=None,
        )
        prepared = self.prepare_message(previous.conversation_id, payload)
        prepared.assistant_message.parent_message_id = previous.id
        prepared.assistant_message.response_version = previous.response_version + 1
        self.db.commit()
        return self.complete_message(prepared, cancel_event=CANCEL_EVENTS.get(prepared.request_id))

    def feedback(self, message_id: str, helpful: bool, note: str | None) -> AssistantFeedbackOut:
        message = self._message(message_id)
        if message.role != ConversationRole.ASSISTANT:
            raise APIError(422, "invalid_feedback_target", "Feedback can be submitted only for assistant responses.")
        row = self.db.scalar(
            select(AssistantMessageFeedback).where(
                AssistantMessageFeedback.merchant_id == message.merchant_id,
                AssistantMessageFeedback.message_id == message.id,
                AssistantMessageFeedback.user_id == self._user_id(),
            )
        )
        if row is None:
            row = AssistantMessageFeedback(
                id=new_id(),
                merchant_id=message.merchant_id,
                message_id=message.id,
                user_id=self._user_id(),
                helpful=helpful,
                note=note,
            )
            self.db.add(row)
        else:
            row.helpful = helpful
            row.note = note
        self._audit("assistant.message.feedback", message.conversation_id, message.id, {"helpful": helpful})
        self.db.commit()
        return AssistantFeedbackOut(message_id=message.id, helpful=bool(row.helpful), created_at=row.created_at)

    def save_response(self, message_id: str, saved: bool) -> AssistantSaveOut:
        message = self._message(message_id)
        message.saved = bool(saved)
        if saved:
            row = self.db.scalar(
                select(AssistantSavedResponse).where(
                    AssistantSavedResponse.merchant_id == message.merchant_id,
                    AssistantSavedResponse.message_id == message.id,
                    AssistantSavedResponse.user_id == self._user_id(),
                )
            )
            if row is None:
                self.db.add(
                    AssistantSavedResponse(
                        id=new_id(),
                        merchant_id=message.merchant_id,
                        message_id=message.id,
                        user_id=self._user_id(),
                        title=message.content[:200] or "Saved assistant response",
                    )
                )
        else:
            self.db.query(AssistantSavedResponse).filter(
                AssistantSavedResponse.merchant_id == message.merchant_id,
                AssistantSavedResponse.message_id == message.id,
                AssistantSavedResponse.user_id == self._user_id(),
            ).delete(synchronize_session=False)
        self._audit("assistant.response.saved", message.conversation_id, message.id, {"saved": saved})
        self.db.commit()
        return AssistantSaveOut(message_id=message.id, saved=bool(saved))

    def message_evidence(self, message_id: str) -> AssistantEvidenceOut:
        message = self._message(message_id)
        try:
            response = AssistantStructuredResponse.model_validate(dict(message.structured_response or {}))
        except Exception:
            response = AssistantStructuredResponse(answer_status="insufficient_evidence", answer_summary="", detailed_explanation="")
        return AssistantEvidenceOut(message_id=message.id, items=list(response.evidence), total=len(response.evidence))

    def export_conversation(self, conversation_id: str, export_format: str) -> AssistantExportOut:
        conversation = self._conversation(conversation_id)
        rows = list(
            self.db.scalars(
                select(AIMessage)
                .where(
                    AIMessage.merchant_id == conversation.merchant_id,
                    AIMessage.conversation_id == conversation.id,
                )
                .order_by(AIMessage.created_at.asc())
            )
        )
        if export_format == "json":
            content = json.dumps(
                {
                    "notice": ASSISTANT_SYNTHETIC_NOTICE,
                    "conversation_id": conversation.id,
                    "title": conversation.title,
                    "data_cutoff": conversation.data_cutoff.isoformat() if conversation.data_cutoff else None,
                    "messages": [self._message_out(row).model_dump(mode="json") for row in rows],
                },
                indent=2,
                default=str,
            )
        else:
            lines = [
                f"# {conversation.title}",
                "",
                ASSISTANT_SYNTHETIC_NOTICE,
                "",
                f"Conversation ID: {conversation.id}",
                f"Data cutoff: {conversation.data_cutoff.isoformat() if conversation.data_cutoff else 'unavailable'}",
                "",
            ]
            for row in rows:
                role = "You" if row.role == ConversationRole.USER else "FinSight AI"
                lines.append(f"## {role}")
                lines.append(str(row.content or ""))
                if row.financial_period:
                    lines.append(f"Financial period: {json.dumps(row.financial_period, default=str)}")
                if row.evidence_refs:
                    lines.append(f"Evidence: {', '.join(str(item) for item in row.evidence_refs)}")
                lines.append(f"Status: {row.status}")
                lines.append("")
            content = "\n".join(lines)
        self._audit("assistant.conversation.exported", conversation.id, payload={"format": export_format})
        self.db.commit()
        suffix = "json" if export_format == "json" else "md"
        return AssistantExportOut(
            conversation_id=conversation.id,
            format=export_format,
            filename=f"finsight-conversation-{conversation.id}.{suffix}",
            content=content,
        )

    def summary(self) -> AssistantSummaryOut:
        merchant_id = self._merchant_id()
        conversation_count = int(
            self.db.scalar(
                select(func.count(AIConversation.id)).where(
                    AIConversation.merchant_id == merchant_id, AIConversation.archived.is_(False)
                )
            )
            or 0
        )
        message_count = int(
            self.db.scalar(select(func.count(AIMessage.id)).where(AIMessage.merchant_id == merchant_id)) or 0
        )
        statuses = dict(
            self.db.execute(
                select(AIMessage.status, func.count(AIMessage.id))
                .where(AIMessage.merchant_id == merchant_id, AIMessage.role == ConversationRole.ASSISTANT)
                .group_by(AIMessage.status)
            ).all()
        )
        saved = int(
            self.db.scalar(
                select(func.count(AssistantSavedResponse.id)).where(AssistantSavedResponse.merchant_id == merchant_id)
            )
            or 0
        )
        latest = self.db.scalar(
            select(func.max(AIConversation.last_message_at)).where(AIConversation.merchant_id == merchant_id)
        )
        cutoff = self.db.scalar(
            select(func.max(AIConversation.data_cutoff)).where(AIConversation.merchant_id == merchant_id)
        )
        return AssistantSummaryOut(
            conversation_count=conversation_count,
            message_count=message_count,
            assistant_message_count=int(statuses.get("supported", 0) + statuses.get("partially_supported", 0) + statuses.get("insufficient_evidence", 0) + statuses.get("provider_unavailable", 0) + statuses.get("validation_failed", 0) + statuses.get("conflicting_evidence", 0) + statuses.get("cancelled", 0)),
            supported_responses=int(statuses.get("supported", 0) + statuses.get("partially_supported", 0)),
            insufficient_evidence_responses=int(statuses.get("insufficient_evidence", 0)),
            failed_responses=int(statuses.get("validation_failed", 0) + statuses.get("provider_unavailable", 0)),
            cancelled_responses=int(statuses.get("cancelled", 0)),
            saved_responses=saved,
            latest_conversation_at=latest,
            data_cutoff=cutoff,
            version=APP_VERSION,
        )

    def cancel_request(self, request_id: str) -> AssistantCancelOut:
        row = self.db.scalar(
            select(AIMessage).where(
                AIMessage.merchant_id == self._merchant_id(),
                AIMessage.retrieval_request_id == request_id,
            )
        )
        if row is None:
            return AssistantCancelOut(request_id=request_id, status="not_running", checked_at=utcnow())
        self._conversation(row.conversation_id)
        if not cancel_request(request_id):
            return AssistantCancelOut(request_id=request_id, status="not_running", checked_at=utcnow())
        return AssistantCancelOut(request_id=request_id, status="cancelled", checked_at=utcnow())

    def activity(
        self,
        page: int,
        page_size: int,
        action: str | None = None,
    ) -> dict[str, Any]:
        conditions = [AssistantAuditEvent.merchant_id == self._merchant_id(), AssistantAuditEvent.user_id == self._user_id()]
        if action and action.strip():
            conditions.append(AssistantAuditEvent.action == action.strip()[:80])
        total = int(
            self.db.scalar(select(func.count(AssistantAuditEvent.id)).where(*conditions)) or 0
        )
        rows = list(
            self.db.scalars(
                select(AssistantAuditEvent)
                .where(*conditions)
                .order_by(AssistantAuditEvent.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return {
            "notice": ASSISTANT_SYNTHETIC_NOTICE,
            "items": [
                {
                    "id": row.id,
                    "action": row.action,
                    "conversation_id": row.conversation_id,
                    "message_id": row.message_id,
                    "user_id": row.user_id,
                    "payload": dict(row.payload or {}),
                    "created_at": row.created_at,
                }
                for row in rows
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    def saved_responses(self, page: int, page_size: int) -> dict[str, Any]:
        conditions = [AssistantSavedResponse.merchant_id == self._merchant_id(), AssistantSavedResponse.user_id == self._user_id()]
        total = int(
            self.db.scalar(select(func.count(AssistantSavedResponse.id)).where(*conditions)) or 0
        )
        rows = list(
            self.db.scalars(
                select(AssistantSavedResponse)
                .where(*conditions)
                .order_by(AssistantSavedResponse.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return {
            "notice": ASSISTANT_SYNTHETIC_NOTICE,
            "items": [
                {
                    "id": row.id,
                    "message_id": row.message_id,
                    "title": row.title,
                    "created_at": row.created_at,
                }
                for row in rows
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    def diagnostics(self) -> AssistantDiagnosticsOut:
        merchant_id = self._merchant_id()
        conversation_count = int(
            self.db.scalar(select(func.count(AIConversation.id)).where(AIConversation.merchant_id == merchant_id)) or 0
        )
        message_count = int(
            self.db.scalar(select(func.count(AIMessage.id)).where(AIMessage.merchant_id == merchant_id)) or 0
        )
        retrieval_count = int(
            self.db.scalar(select(func.count()).select_from(AIRequest).where(AIRequest.merchant_id == merchant_id)) or 0
        )
        tool_count = int(
            self.db.scalar(
                select(func.count(AssistantAuditEvent.id)).where(
                    AssistantAuditEvent.merchant_id == merchant_id,
                    AssistantAuditEvent.action == "assistant.message.submitted",
                )
            )
            or 0
        )
        latency_rows = list(
            self.db.execute(
                select(AIMessage.latency).where(
                    AIMessage.merchant_id == merchant_id,
                    AIMessage.role == ConversationRole.ASSISTANT,
                    AIMessage.status.notin_(["processing"]),
                ).limit(200)
            )
        )
        retrieval_ms = [int((row[0] or {}).get("retrieval_ms", 0)) for row in latency_rows if isinstance(row[0], dict)]
        generation_ms = [int((row[0] or {}).get("generation_ms", 0)) for row in latency_rows if isinstance(row[0], dict)]
        total_ms = [int((row[0] or {}).get("total_ms", 0)) for row in latency_rows if isinstance(row[0], dict)]
        cancelled = int(
            self.db.scalar(
                select(func.count(AssistantAuditEvent.id)).where(
                    AssistantAuditEvent.merchant_id == merchant_id,
                    AssistantAuditEvent.action == "assistant.message.cancelled",
                )
            )
            or 0
        )
        failed = int(
            self.db.scalar(
                select(func.count(AssistantAuditEvent.id)).where(
                    AssistantAuditEvent.merchant_id == merchant_id,
                    AssistantAuditEvent.action == "assistant.message.failed",
                )
            )
            or 0
        )
        return AssistantDiagnosticsOut(
            provider_model=settings.gemini_model,
            prompt_version="phase21-assistant-v1",
            calculation_version=CALCULATION_VERSION,
            context_limit=CONTEXT_LIMIT,
            request_limit_per_minute=REQUEST_LIMIT,
            max_input_chars=settings.gemini_max_input_chars,
            conversation_count=conversation_count,
            message_count=message_count,
            retrieval_request_count=retrieval_count,
            tool_execution_count=tool_count,
            average_retrieval_ms=round(sum(retrieval_ms) / len(retrieval_ms), 2) if retrieval_ms else 0.0,
            average_generation_ms=round(sum(generation_ms) / len(generation_ms), 2) if generation_ms else 0.0,
            average_validation_ms=0.0,
            average_total_ms=round(sum(total_ms) / len(total_ms), 2) if total_ms else 0.0,
            timeout_events=failed,
            rate_limit_events=0,
            cancellation_events=cancelled,
            limitations=[
                "External Gemini latency is measured separately from local retrieval and validation.",
                "No hidden model reasoning is stored or displayed.",
                "No provider cost is estimated without authoritative billing data.",
            ],
        )
