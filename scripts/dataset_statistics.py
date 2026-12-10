from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

import sqlalchemy as sa
from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models import (
    Alert,
    DatasetAnomalyScenario,
    Document,
    Invoice,
    Refund,
    Settlement,
    SettlementAdjustment,
    Transaction,
)
from app.services.data_generation.config import MERCHANT_SPECS


def main() -> int:
    db = SessionLocal()
    result: dict[str, object] = {}
    try:
        result["global"] = {
            "transactions": int(db.scalar(select(func.count()).select_from(Transaction)) or 0),
            "settlements": int(db.scalar(select(func.count()).select_from(Settlement)) or 0),
            "refunds": int(db.scalar(select(func.count()).select_from(Refund)) or 0),
            "invoices": int(db.scalar(select(func.count()).select_from(Invoice)) or 0),
            "adjustments": int(db.scalar(select(func.count()).select_from(SettlementAdjustment)) or 0),
            "alerts": int(db.scalar(select(func.count()).select_from(Alert)) or 0),
            "documents": int(db.scalar(select(func.count()).select_from(Document)) or 0),
            "anomalies": int(db.scalar(select(func.count()).select_from(DatasetAnomalyScenario)) or 0),
        }
        result["merchants"] = {}
        for spec in MERCHANT_SPECS:
            txn = db.execute(
                select(
                    func.count(Transaction.id),
                    func.coalesce(func.sum(Transaction.amount_paise), 0),
                    func.min(Transaction.created_at),
                    func.max(Transaction.created_at),
                ).where(Transaction.merchant_id == spec.id)
            ).one()
            result["merchants"][spec.id] = {
                "name": spec.name,
                "transactions": int(txn[0] or 0),
                "gross_paise": int(txn[1] or 0),
                "first_transaction": txn[2].isoformat() if txn[2] else None,
                "last_transaction": txn[3].isoformat() if txn[3] else None,
            }
    finally:
        db.close()
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
