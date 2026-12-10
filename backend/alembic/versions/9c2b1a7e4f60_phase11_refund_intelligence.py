"""phase11_refund_intelligence

Revision ID: 9c2b1a7e4f60
Revises: 7b3d9e1c5f42
Create Date: 2026-11-26 12:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "9c2b1a7e4f60"
down_revision: str | Sequence[str] | None = "7b3d9e1c5f42"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE refunds ADD COLUMN IF NOT EXISTS idempotency_key VARCHAR(120)")
    op.execute("ALTER TABLE refunds ADD COLUMN IF NOT EXISTS request_hash VARCHAR(64)")
    op.execute("ALTER TABLE refunds ADD COLUMN IF NOT EXISTS refund_type VARCHAR(16)")
    op.execute("ALTER TABLE refunds ADD COLUMN IF NOT EXISTS failure_reason VARCHAR(300)")
    op.execute("ALTER TABLE refunds ADD COLUMN IF NOT EXISTS status_updated_at TIMESTAMPTZ")

    op.execute(
        "DO $$ BEGIN "
        "IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_refunds_refund_type_valid') THEN "
        "ALTER TABLE refunds ADD CONSTRAINT ck_refunds_refund_type_valid "
        "CHECK (refund_type IN ('full', 'partial')); "
        "END IF; "
        "END $$;"
    )
    op.execute(
        "DO $$ BEGIN "
        "IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'uq_refunds_merchant_idempotency') THEN "
        "ALTER TABLE refunds ADD CONSTRAINT uq_refunds_merchant_idempotency "
        "UNIQUE (merchant_id, idempotency_key); "
        "END IF; "
        "END $$;"
    )

    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_refunds_merchant_type ON refunds (merchant_id, refund_type)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_refunds_merchant_failure ON refunds (merchant_id, failure_reason)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_refunds_merchant_status_updated "
        "ON refunds (merchant_id, status_updated_at)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_refunds_merchant_idempotency "
        "ON refunds (merchant_id, idempotency_key)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_refunds_merchant_idempotency")
    op.execute("DROP INDEX IF EXISTS ix_refunds_merchant_status_updated")
    op.execute("DROP INDEX IF EXISTS ix_refunds_merchant_failure")
    op.execute("DROP INDEX IF EXISTS ix_refunds_merchant_type")

    op.execute("ALTER TABLE refunds DROP CONSTRAINT IF EXISTS uq_refunds_merchant_idempotency")
    op.execute("ALTER TABLE refunds DROP CONSTRAINT IF EXISTS ck_refunds_refund_type_valid")

    op.execute("ALTER TABLE refunds DROP COLUMN IF EXISTS status_updated_at")
    op.execute("ALTER TABLE refunds DROP COLUMN IF EXISTS failure_reason")
    op.execute("ALTER TABLE refunds DROP COLUMN IF EXISTS refund_type")
    op.execute("ALTER TABLE refunds DROP COLUMN IF EXISTS request_hash")
    op.execute("ALTER TABLE refunds DROP COLUMN IF EXISTS idempotency_key")
