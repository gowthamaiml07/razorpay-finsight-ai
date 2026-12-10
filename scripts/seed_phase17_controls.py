from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
for path in (str(BACKEND), str(ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from app.core.config import settings  # noqa: E402
from app.core.enums import DataSource, PaymentMethod, PaymentStatus, SettlementStatus  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import Settlement, SettlementItem, Transaction  # noqa: E402
from app.services.financial import utcnow  # noqa: E402

EXCESS_SETTLEMENT_ID = "phase17-demo-excess-settlement"
MISSING_SETTLEMENT_ID = "p17-demo-missing-evidence-set"


def add_excess(db) -> bool:
    if db.get(Settlement, EXCESS_SETTLEMENT_ID) is not None:
        return False
    now = utcnow()
    settled_at = now - timedelta(days=2)
    transaction_id = "phase17-demo-excess-transaction"
    db.add(
        Transaction(
            id=transaction_id,
            merchant_id=settings.demo_merchant_id,
            payment_id="PHASE17-EXCESS-PAYMENT",
            order_id="PHASE17-EXCESS-ORDER",
            customer_reference="phase17-demo-excess-customer",
            amount_paise=100000,
            currency="INR",
            payment_method=PaymentMethod.UPI,
            payment_status=PaymentStatus.CAPTURED,
            fee_paise=2000,
            gst_paise=180,
            captured_at=settled_at,
            data_source=DataSource.SYNTHETIC,
            created_at=now,
            updated_at=now,
        )
    )
    db.add(
        Settlement(
            id=EXCESS_SETTLEMENT_ID,
            merchant_id=settings.demo_merchant_id,
            settlement_reference="PHASE17-DEMO-EXCESS",
            gross_amount_paise=100000,
            refund_amount_paise=0,
            fee_amount_paise=2000,
            gst_amount_paise=180,
            adjustment_amount_paise=0,
            expected_payout_paise=97820,
            actual_payout_paise=98320,
            settlement_status=SettlementStatus.COMPLETED,
            utr_reference="PHASE17-DEMO-EXCESS-UTR",
            settlement_date=settled_at,
            data_source=DataSource.SYNTHETIC,
            created_at=now,
            updated_at=now,
        )
    )
    db.add(
        SettlementItem(
            id="phase17-demo-excess-settlement-item",
            merchant_id=settings.demo_merchant_id,
            settlement_id=EXCESS_SETTLEMENT_ID,
            transaction_id=transaction_id,
            amount_paise=100000,
            fee_paise=2000,
            gst_paise=180,
            refund_paise=0,
            net_amount_paise=97820,
            created_at=now,
        )
    )
    return True


def add_missing_evidence(db) -> bool:
    if db.get(Settlement, MISSING_SETTLEMENT_ID) is not None:
        return False
    now = utcnow()
    settled_at = now - timedelta(days=3)
    db.add(
        Settlement(
            id=MISSING_SETTLEMENT_ID,
            merchant_id=settings.demo_merchant_id,
            settlement_reference="PHASE17-DEMO-MISSING-EVIDENCE",
            gross_amount_paise=50000,
            refund_amount_paise=0,
            fee_amount_paise=0,
            gst_amount_paise=0,
            adjustment_amount_paise=0,
            expected_payout_paise=50000,
            actual_payout_paise=50000,
            settlement_status=SettlementStatus.COMPLETED,
            utr_reference=None,
            settlement_date=settled_at,
            data_source=DataSource.SYNTHETIC,
            created_at=now,
            updated_at=now,
        )
    )
    return True


def main() -> None:
    with SessionLocal() as db:
        created = [name for name, changed in (
            ("excess_payout", add_excess(db)),
            ("missing_evidence", add_missing_evidence(db)),
        ) if changed]
        db.commit()
    print(f"PHASE 17 CONTROL FIXTURES: {'CREATED' if created else 'PRESENT'} {','.join(created) or 'none'}")


if __name__ == "__main__":
    main()
