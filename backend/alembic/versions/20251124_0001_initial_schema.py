from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20251124_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "merchants",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index(op.f("ix_merchants_slug"), "merchants", ["slug"], unique=True)
    op.create_table(
        "financial_events",
        sa.Column("event_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["merchant_id"], ["merchants.id"]),
        sa.PrimaryKeyConstraint("event_id"),
    )
    op.create_index(op.f("ix_financial_events_entity_id"), "financial_events", ["entity_id"], unique=False)
    op.create_index(op.f("ix_financial_events_event_type"), "financial_events", ["event_type"], unique=False)
    op.create_index(op.f("ix_financial_events_merchant_id"), "financial_events", ["merchant_id"], unique=False)
    op.create_index(op.f("ix_financial_events_occurred_at"), "financial_events", ["occurred_at"], unique=False)
    op.create_index("ix_financial_events_merchant_occurred", "financial_events", ["merchant_id", "occurred_at"], unique=False)
    op.create_table(
        "event_outbox",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("event_id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id"),
    )
    op.create_index(op.f("ix_event_outbox_event_id"), "event_outbox", ["event_id"], unique=True)
    op.create_index(op.f("ix_event_outbox_merchant_id"), "event_outbox", ["merchant_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_event_outbox_merchant_id"), table_name="event_outbox")
    op.drop_index(op.f("ix_event_outbox_event_id"), table_name="event_outbox")
    op.drop_table("event_outbox")
    op.drop_index("ix_financial_events_merchant_occurred", table_name="financial_events")
    op.drop_index(op.f("ix_financial_events_occurred_at"), table_name="financial_events")
    op.drop_index(op.f("ix_financial_events_merchant_id"), table_name="financial_events")
    op.drop_index(op.f("ix_financial_events_event_type"), table_name="financial_events")
    op.drop_index(op.f("ix_financial_events_entity_id"), "financial_events")
    op.drop_table("financial_events")
    op.drop_index(op.f("ix_merchants_slug"), table_name="merchants")
    op.drop_table("merchants")
