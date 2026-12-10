"""Independent read-only aggregation for the isolated conversation demonstration."""

import json
import os
import re
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text

from app.core.config import settings
from app.db.session import engine


def main():
    token = os.environ.get("PHASE24_E2E_ID", "")
    if not re.fullmatch(r"[0-9a-f]{12}", token):
        raise SystemExit("Missing isolation identity")
    metric, lower, upper, *filters = sys.argv[1:]
    zone = ZoneInfo("Asia/Kolkata")
    params = {
        "merchant": settings.demo_merchant_id,
        "start": datetime.combine(date.fromisoformat(lower), datetime.min.time(), zone),
        "stop": datetime.combine(date.fromisoformat(upper) + timedelta(days=1), datetime.min.time(), zone),
    }
    statements = {
        "revenue": (
            "SELECT sum(amount_paise) FROM transactions WHERE merchant_id=:merchant "
            "AND captured_at >= :start AND captured_at < :stop "
            "AND payment_status IN ('Captured', 'Partially Refunded', 'Refunded')"
        ),
        "payout": (
            "SELECT sum(actual_payout_paise) FROM settlements WHERE merchant_id=:merchant "
            "AND settlement_status='completed' AND settlement_date >= :start AND settlement_date < :stop"
        ),
        "refund": (
            "SELECT sum(amount_paise) FROM refunds WHERE merchant_id=:merchant "
            "AND refund_status='processed' AND processed_at >= :start AND processed_at < :stop"
        ),
    }
    if metric == "settlement":
        params["settlement"] = filters[0]
        statements[metric] = (
            "SELECT gross_amount_paise, -refund_amount_paise, -fee_amount_paise, "
            "-gst_amount_paise, adjustment_amount_paise, expected_payout_paise, "
            "actual_payout_paise, actual_payout_paise - expected_payout_paise "
            "FROM settlements WHERE merchant_id=:merchant AND id=:settlement "
            "AND settlement_date >= :start AND settlement_date < :stop"
        )
    if metric == "revenue_by_method":
        statements[metric] = statements["revenue"].replace(
            "SELECT sum(amount_paise)", "SELECT payment_method, sum(amount_paise)"
        ) + " GROUP BY payment_method"
    statement = statements[metric]
    if filters and metric == "revenue":
        params["method"] = filters[0]
        statement += " AND payment_method = :method"
    with engine.connect() as db:
        db.execute(text("SET TRANSACTION READ ONLY"))
        if db.scalar(text("select current_database()")) != f"finsight_ai_phase24_e2e_{token}":
            raise SystemExit("Unexpected database")
        if metric == "settlement":
            row = db.execute(text(statement), params).one_or_none()
            print(json.dumps(list(row) if row else None))
            return
        if metric == "revenue_by_method":
            totals = {method: int(amount) for method, amount in db.execute(text(statement), params)}
            print(json.dumps(totals))
            return
        amount = db.scalar(text(statement), params)
    print(json.dumps(int(amount) if amount is not None else None))


if __name__ == "__main__":
    main()
