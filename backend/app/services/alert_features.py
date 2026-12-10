from __future__ import annotations

"""Leakage-free transaction features for Phase 14 anomaly inference.

Every feature is computed from records whose availability timestamp is at or before the
supplied detection timestamp. Refunds must be processed with ``processed_at <= cutoff``.
Settlements must be completed with ``updated_at <= cutoff`` and ``settlement_date <= cutoff``,
and payout variance is only used when actual payout evidence exists. Missing optional values
are encoded as 0 together with an explicit presence indicator, never imputed from future data.
Customer references, scenario labels and dataset ground-truth columns are never feature inputs.
"""

from dataclasses import dataclass
from datetime import datetime
from math import log1p
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import PaymentMethod, RefundStatus, SettlementStatus
from app.models import Refund, Settlement, SettlementItem, Transaction
from app.services.financial import utcnow

IST = ZoneInfo("Asia/Kolkata")
MAX_FEATURE_RECORDS = 5000
PAYMENT_METHODS = tuple(item.value for item in PaymentMethod)
FEATURE_NAMES = (
    "amount_paise",
    "amount_log",
    "fee_bps",
    "gst_bps",
    "refund_amount_paise",
    "refund_ratio_bps",
    "hour_ist",
    "day_of_week",
    "days_since_previous_transaction",
    "method_upi",
    "method_credit_card",
    "method_debit_card",
    "method_net_banking",
    "method_wallet",
    "method_unknown",
    "has_refund",
    "has_settlement",
    "settlement_shortfall_bps",
    "settlement_net_bps",
)


@dataclass(frozen=True)
class FeatureSet:
    ids: list[str]
    timestamps: list[datetime]
    vectors: list[list[float]]
    feature_names: tuple[str, ...] = FEATURE_NAMES


def _ratio_bps(numerator: int, denominator: int) -> int:
    if denominator <= 0:
        return 0
    return (int(numerator) * 10_000) // int(denominator)


def _refund_totals(db: Session, merchant_id: str, cutoff: datetime) -> dict[str, tuple[int, int]]:
    rows = db.execute(
        select(Refund.transaction_id, func.sum(Refund.amount_paise), func.count(Refund.id))
        .where(
            Refund.merchant_id == merchant_id,
            Refund.refund_status == RefundStatus.PROCESSED,
            Refund.processed_at.is_not(None),
            Refund.processed_at <= cutoff,
        )
        .group_by(Refund.transaction_id)
    ).all()
    return {str(row[0]): (int(row[1] or 0), int(row[2] or 0)) for row in rows}


def _settlement_totals(db: Session, merchant_id: str, cutoff: datetime) -> dict[str, tuple[int, int]]:
    evidence = sa.and_(
        Settlement.settlement_status == SettlementStatus.COMPLETED,
        Settlement.updated_at.is_not(None),
        Settlement.updated_at <= cutoff,
        Settlement.settlement_date <= cutoff,
        Settlement.actual_payout_paise > 0,
        Settlement.utr_reference.is_not(None),
    )
    rows = db.execute(
        select(
            SettlementItem.transaction_id,
            func.sum(SettlementItem.net_amount_paise),
            func.sum(Settlement.expected_payout_paise - Settlement.actual_payout_paise),
        )
        .select_from(
            sa.join(
                SettlementItem,
                Settlement,
                sa.and_(
                    SettlementItem.settlement_id == Settlement.id,
                    SettlementItem.merchant_id == Settlement.merchant_id,
                ),
            )
        )
        .where(SettlementItem.merchant_id == merchant_id, evidence)
        .group_by(SettlementItem.transaction_id)
    ).all()
    return {str(row[0]): (int(row[1] or 0), max(0, int(row[2] or 0))) for row in rows}


def extract_transaction_features(
    db: Session,
    merchant_id: str,
    cutoff: datetime | None = None,
    limit: int = MAX_FEATURE_RECORDS,
) -> FeatureSet:
    moment = cutoff or utcnow()
    transactions = list(
        db.scalars(
            select(Transaction)
            .where(Transaction.merchant_id == merchant_id, Transaction.created_at <= moment)
            .order_by(sa.asc(Transaction.created_at), sa.asc(Transaction.id))
            .limit(min(max(1, int(limit)), MAX_FEATURE_RECORDS))
        ).all()
    )
    refunds = _refund_totals(db, merchant_id, moment)
    settlements = _settlement_totals(db, merchant_id, moment)
    ids: list[str] = []
    timestamps: list[datetime] = []
    vectors: list[list[float]] = []
    previous_day: datetime | None = None

    for transaction in transactions:
        occurred = transaction.captured_at or transaction.created_at
        local = occurred.astimezone(IST)
        amount = int(transaction.amount_paise)
        refund_amount, refund_count = refunds.get(transaction.id, (0, 0))
        settlement_net, settlement_shortfall = settlements.get(transaction.id, (0, 0))
        days_since_previous = 0
        if previous_day is not None:
            days_since_previous = max(0, (local.date() - previous_day.date()).days)
        previous_day = local
        method_flags = {
            PaymentMethod.UPI: 0.0,
            PaymentMethod.CREDIT_CARD: 0.0,
            PaymentMethod.DEBIT_CARD: 0.0,
            PaymentMethod.NET_BANKING: 0.0,
            PaymentMethod.WALLET: 0.0,
        }
        method = transaction.payment_method
        method_flag = 0.0
        if isinstance(method, PaymentMethod) and method in method_flags:
            method_flags[method] = 1.0
            method_flag = 1.0
        vector = [
            float(amount),
            float(log1p(amount)),
            float(_ratio_bps(int(transaction.fee_paise), amount)),
            float(_ratio_bps(int(transaction.gst_paise), amount)),
            float(refund_amount),
            float(_ratio_bps(refund_amount, amount)),
            float(local.hour),
            float(local.weekday()),
            float(days_since_previous),
            method_flags[PaymentMethod.UPI],
            method_flags[PaymentMethod.CREDIT_CARD],
            method_flags[PaymentMethod.DEBIT_CARD],
            method_flags[PaymentMethod.NET_BANKING],
            method_flags[PaymentMethod.WALLET],
            0.0 if method_flag else 1.0,
            1.0 if refund_count else 0.0,
            1.0 if settlement_net or settlement_shortfall else 0.0,
            float(_ratio_bps(settlement_shortfall, amount)),
            float(_ratio_bps(settlement_net, amount)),
        ]
        ids.append(transaction.id)
        timestamps.append(occurred)
        vectors.append(vector)

    return FeatureSet(ids=ids, timestamps=timestamps, vectors=vectors)
