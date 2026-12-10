import json
import queue
import threading
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.ai.tools import CALCULATION_VERSION, TOOL_NAMES
from app.api.v1.deps import DbSession
from app.auth.dependencies import get_merchant_context
from app.core.auth_context import RequestContext
from app.core.errors import APIError
from app.core.version import APP_VERSION
from app.schemas.assistant import (
    ASSISTANT_SYNTHETIC_NOTICE,
    AssistantCancelOut,
    AssistantConversationIn,
    AssistantConversationListOut,
    AssistantConversationOut,
    AssistantConversationPatch,
    AssistantEvidenceOut,
    AssistantExportOut,
    AssistantFeedbackIn,
    AssistantFeedbackOut,
    AssistantMessageIn,
    AssistantMessageListOut,
    AssistantMessageOut,
    AssistantSaveOut,
    AssistantStreamEventOut,
    AssistantSummaryOut,
)
from app.services.assistant import AssistantService, cancel_request as cancel_runtime_request

router = APIRouter(prefix="/assistant", tags=["assistant"])


def service(db: Any, context: RequestContext) -> AssistantService:
    return AssistantService(db, context)


@router.get("/summary", response_model=AssistantSummaryOut)
def summary(
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> AssistantSummaryOut:
    return service(db, context).summary()


@router.get("/capabilities")
def capabilities() -> dict[str, Any]:
    return {
        "notice": ASSISTANT_SYNTHETIC_NOTICE,
        "version": APP_VERSION,
        "provider_model": None,
        "calculation_version": CALCULATION_VERSION,
        "tools": list(TOOL_NAMES),
        "tool_count": len(TOOL_NAMES),
        "conversation_persistence": True,
        "bounded_memory": True,
        "streaming": True,
        "cancellable": True,
        "regeneration": True,
        "saved_responses": True,
        "feedback": True,
        "export_formats": ["markdown", "json"],
        "mutation_tools": False,
        "hidden_reasoning_stored": False,
        "limitations": [
            "All financial figures come from authoritative PostgreSQL records and deterministic tools.",
            "Gemini output is review-only and never replaces financial calculations.",
            "Document evidence remains untrusted until a human reviews it.",
        ],
    }


@router.get("/diagnostics")
def diagnostics(
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    return service(db, context).diagnostics().model_dump()


@router.get("/activity")
def activity(
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 25,
    action: Annotated[str | None, Query(max_length=80)] = None,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    return service(db, context).activity(page, page_size, action)


@router.get("/saved")
def saved_responses(
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 25,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    return service(db, context).saved_responses(page, page_size)


@router.get("/conversations", response_model=AssistantConversationListOut)
def conversations(
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 25,
    search: Annotated[str | None, Query(max_length=120)] = None,
    archived: Annotated[bool, Query()] = False,
    context: RequestContext = Depends(get_merchant_context),
) -> AssistantConversationListOut:
    return service(db, context).list_conversations(page, page_size, search, archived)


@router.post("/conversations", response_model=AssistantConversationOut, status_code=201)
def create_conversation(
    payload: AssistantConversationIn,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> AssistantConversationOut:
    result = service(db, context).create_conversation(
        AssistantConversationPatch(title=payload.title, context=payload.context)
    )
    db.commit()
    return result


@router.get("/conversations/{conversation_id}", response_model=AssistantConversationOut)
def conversation(
    conversation_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> AssistantConversationOut:
    return service(db, context).get_conversation(conversation_id)


@router.patch("/conversations/{conversation_id}", response_model=AssistantConversationOut)
def patch_conversation(
    conversation_id: str,
    payload: AssistantConversationPatch,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> AssistantConversationOut:
    result = service(db, context).patch_conversation(conversation_id, payload)
    db.commit()
    return result


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> dict[str, Any]:
    return service(db, context).delete_conversation(conversation_id)


@router.get("/conversations/{conversation_id}/messages", response_model=AssistantMessageListOut)
def messages(
    conversation_id: str,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    cursor: Annotated[str | None, Query(max_length=120)] = None,
    context: RequestContext = Depends(get_merchant_context),
) -> AssistantMessageListOut:
    return service(db, context).list_messages(conversation_id, limit, cursor)


@router.post("/conversations/{conversation_id}/messages", response_model=AssistantMessageOut, status_code=201)
def send_message(
    conversation_id: str,
    payload: AssistantMessageIn,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> AssistantMessageOut:
    return service(db, context).send_message(conversation_id, payload)


@router.post("/conversations/{conversation_id}/stream", response_model=None)
def stream_message(
    conversation_id: str,
    payload: AssistantMessageIn,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> StreamingResponse:
    assistant = service(db, context)
    prepared = assistant.prepare_message(conversation_id, payload)
    request_id = prepared.request_id
    message_id = prepared.assistant_message.id
    events: queue.Queue[AssistantStreamEventOut] = queue.Queue()

    def on_stage(stage: str) -> None:
        events.put(
            AssistantStreamEventOut(
                event="stage",
                request_id=request_id,
                message_id=message_id,
                stage=stage,
            )
        )

    def worker() -> None:
        try:
            if prepared.user_message.id == prepared.assistant_message.id:
                events.put(
                    AssistantStreamEventOut(
                        event="completed",
                        request_id=request_id,
                        message_id=message_id,
                        response=assistant._message_out(prepared.assistant_message),
                    )
                )
                return
            response = assistant.complete_message(
                prepared,
                on_stage=on_stage,
                cancel_event=cancel_runtime_event(request_id),
            )
            event_name = "cancelled" if response.status == "cancelled" else "completed"
            events.put(
                AssistantStreamEventOut(
                    event=event_name,
                    request_id=request_id,
                    message_id=message_id,
                    response=response,
                )
            )
        except APIError as exc:
            events.put(
                AssistantStreamEventOut(
                    event="error",
                    request_id=request_id,
                    message_id=message_id,
                    error_category=exc.code,
                )
            )
        except Exception:
            events.put(
                AssistantStreamEventOut(
                    event="error",
                    request_id=request_id,
                    message_id=message_id,
                    error_category="internal_error",
                )
            )

    def cancel_runtime_event(request_ref: str) -> threading.Event | None:
        from app.services.assistant import CANCEL_EVENTS, CANCEL_LOCK

        with CANCEL_LOCK:
            return CANCEL_EVENTS.get(request_ref)

    def frames() -> Any:
        thread = threading.Thread(target=worker, name=f"assistant-{request_id}", daemon=True)
        thread.start()
        try:
            yield f"event: started\n"
            yield "data: " + json.dumps(
                AssistantStreamEventOut(
                    event="started",
                    request_id=request_id,
                    message_id=message_id,
                ).model_dump(mode="json")
            ) + "\n\n"
            while thread.is_alive() or not events.empty():
                try:
                    item = events.get(timeout=10)
                except queue.Empty:
                    yield ": keep-alive\n\n"
                    continue
                yield f"event: {item.event}\n"
                yield "data: " + json.dumps(item.model_dump(mode="json")) + "\n\n"
                if item.event in {"completed", "cancelled", "error"}:
                    break
            thread.join(timeout=1)
        finally:
            cancel_runtime_request(request_id)

    return StreamingResponse(
        frames(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/requests/{request_id}/cancel", response_model=AssistantCancelOut)
def cancel(
    request_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> AssistantCancelOut:
    return service(db, context).cancel_request(request_id)


@router.post("/messages/{message_id}/feedback", response_model=AssistantFeedbackOut)
def feedback(
    message_id: str,
    payload: AssistantFeedbackIn,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> AssistantFeedbackOut:
    result = service(db, context).feedback(message_id, payload.helpful, payload.note)
    db.commit()
    return result


@router.post("/messages/{message_id}/save", response_model=AssistantSaveOut)
def save_response(
    message_id: str,
    db: DbSession,
    saved: Annotated[bool, Query()] = True,
    context: RequestContext = Depends(get_merchant_context),
) -> AssistantSaveOut:
    result = service(db, context).save_response(message_id, saved)
    db.commit()
    return result


@router.post("/messages/{message_id}/regenerate", response_model=AssistantMessageOut, status_code=201)
def regenerate(
    message_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> AssistantMessageOut:
    return service(db, context).regenerate_message(message_id)


@router.get("/messages/{message_id}/evidence", response_model=AssistantEvidenceOut)
def evidence(
    message_id: str,
    db: DbSession,
    context: RequestContext = Depends(get_merchant_context),
) -> AssistantEvidenceOut:
    return service(db, context).message_evidence(message_id)


@router.get("/conversations/{conversation_id}/export", response_model=AssistantExportOut)
def export(
    conversation_id: str,
    db: DbSession,
    export_format: Annotated[str, Query(pattern="^(markdown|json)$")] = "markdown",
    context: RequestContext = Depends(get_merchant_context),
) -> AssistantExportOut:
    return service(db, context).export_conversation(conversation_id, export_format)
