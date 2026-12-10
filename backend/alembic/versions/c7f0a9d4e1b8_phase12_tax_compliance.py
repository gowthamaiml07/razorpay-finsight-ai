"""phase12_tax_compliance

Revision ID: c7f0a9d4e1b8
Revises: b4e7c1d9f2a6
Create Date: 2026-11-27 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c7f0a9d4e1b8"
down_revision: str | Sequence[str] | None = "b4e7c1d9f2a6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tax_review_notes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("financial_year", sa.String(length=9), nullable=False),
        sa.Column("tax_period", sa.String(length=7), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default=sa.text("'not_reviewed'")),
        sa.Column("note", sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status in ('not_reviewed','under_review','reviewed_internally','additional_evidence_required')",
            name=op.f("ck_tax_review_notes_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_tax_review_notes_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tax_review_notes")),
    )
    op.create_index(op.f("ix_tax_review_notes_merchant_id"), "tax_review_notes", ["merchant_id"], unique=False)
    op.create_index(
        "ix_tax_review_notes_merchant_financial_year",
        "tax_review_notes",
        ["merchant_id", "financial_year"],
        unique=False,
    )
    op.create_index(
        "uq_tax_review_notes_merchant_fy_period",
        "tax_review_notes",
        ["merchant_id", "financial_year", "tax_period"],
        unique=True,
        postgresql_where=sa.text("tax_period IS NOT NULL"),
    )
    op.create_index(
        "uq_tax_review_notes_merchant_fy_null_period",
        "tax_review_notes",
        ["merchant_id", "financial_year"],
        unique=True,
        postgresql_where=sa.text("tax_period IS NULL"),
    )

    op.create_table(
        "tax_review_reminders",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("financial_year", sa.String(length=9), nullable=False),
        sa.Column("tax_period", sa.String(length=7), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("completed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_tax_review_reminders_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tax_review_reminders")),
    )
    op.create_index(op.f("ix_tax_review_reminders_merchant_id"), "tax_review_reminders", ["merchant_id"], unique=False)
    op.create_index(
        "ix_tax_review_reminders_merchant_financial_year",
        "tax_review_reminders",
        ["merchant_id", "financial_year"],
        unique=False,
    )
    op.create_index(
        "ix_tax_review_reminders_merchant_due_date",
        "tax_review_reminders",
        ["merchant_id", "due_date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_tax_review_reminders_merchant_due_date", table_name="tax_review_reminders")
    op.drop_index("ix_tax_review_reminders_merchant_financial_year", table_name="tax_review_reminders")
    op.drop_index(op.f("ix_tax_review_reminders_merchant_id"), table_name="tax_review_reminders")
    op.drop_table("tax_review_reminders")

    op.drop_index("uq_tax_review_notes_merchant_fy_null_period", table_name="tax_review_notes")
    op.drop_index("uq_tax_review_notes_merchant_fy_period", table_name="tax_review_notes")
    op.drop_index("ix_tax_review_notes_merchant_financial_year", table_name="tax_review_notes")
    op.drop_index(op.f("ix_tax_review_notes_merchant_id"), table_name="tax_review_notes")
    op.drop_table("tax_review_notes")
