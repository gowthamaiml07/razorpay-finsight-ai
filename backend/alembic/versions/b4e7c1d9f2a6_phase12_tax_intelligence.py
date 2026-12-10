"""phase12_tax_intelligence

Revision ID: b4e7c1d9f2a6
Revises: 9c2b1a7e4f60
Create Date: 2026-11-26 14:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b4e7c1d9f2a6"
down_revision: str | Sequence[str] | None = "9c2b1a7e4f60"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    data_source_enum = postgresql.ENUM(
        "synthetic",
        "seeded",
        "import",
        "simulation",
        name="data_source",
        create_type=False,
    )
    op.create_table(
        "tax_adjustments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("transaction_id", sa.String(length=36), nullable=False),
        sa.Column("refund_id", sa.String(length=36), nullable=False),
        sa.Column("tax_record_id", sa.String(length=36), nullable=False),
        sa.Column("allocation_sequence", sa.Integer(), nullable=False),
        sa.Column("adjustment_type", sa.String(length=64), nullable=False),
        sa.Column("taxable_amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("cgst_paise", sa.BigInteger(), nullable=False),
        sa.Column("sgst_paise", sa.BigInteger(), nullable=False),
        sa.Column("igst_paise", sa.BigInteger(), nullable=False),
        sa.Column("total_tax_paise", sa.BigInteger(), nullable=False),
        sa.Column("tax_period", sa.String(length=7), nullable=False),
        sa.Column("reason", sa.String(length=300), nullable=False),
        sa.Column("data_source", data_source_enum, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_tax_adjustments_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name=op.f("fk_tax_adjustments_transaction"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["refund_id"],
            ["refunds.id"],
            name=op.f("fk_tax_adjustments_refund"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tax_record_id"],
            ["tax_records.id"],
            name=op.f("fk_tax_adjustments_tax_record"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "allocation_sequence > 0",
            name=op.f("ck_tax_adjustments_sequence_positive"),
        ),
        sa.CheckConstraint(
            "taxable_amount_paise <= 0",
            name=op.f("ck_tax_adjustments_taxable_nonpositive"),
        ),
        sa.CheckConstraint("cgst_paise <= 0", name=op.f("ck_tax_adjustments_cgst_nonpositive")),
        sa.CheckConstraint("sgst_paise <= 0", name=op.f("ck_tax_adjustments_sgst_nonpositive")),
        sa.CheckConstraint("igst_paise <= 0", name=op.f("ck_tax_adjustments_igst_nonpositive")),
        sa.CheckConstraint(
            "total_tax_paise = cgst_paise + sgst_paise + igst_paise",
            name=op.f("ck_tax_adjustments_components_match_total"),
        ),
        sa.UniqueConstraint(
            "id",
            "merchant_id",
            name=op.f("uq_tax_adjustments_id_merchant"),
        ),
        sa.UniqueConstraint(
            "merchant_id",
            "refund_id",
            "tax_record_id",
            "allocation_sequence",
            name=op.f("uq_tax_adjustments_allocation"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tax_adjustments")),
    )
    op.create_index(
        op.f("ix_tax_adjustments_merchant_id"),
        "tax_adjustments",
        ["merchant_id"],
        unique=False,
    )
    op.create_index(
        "ix_tax_adjustments_merchant_period",
        "tax_adjustments",
        ["merchant_id", "tax_period"],
        unique=False,
    )
    op.create_index(
        "ix_tax_adjustments_merchant_refund",
        "tax_adjustments",
        ["merchant_id", "refund_id"],
        unique=False,
    )
    op.create_index(
        "ix_tax_adjustments_merchant_transaction",
        "tax_adjustments",
        ["merchant_id", "transaction_id"],
        unique=False,
    )
    op.create_index(
        "ix_tax_adjustments_merchant_type",
        "tax_adjustments",
        ["merchant_id", "adjustment_type"],
        unique=False,
    )
    op.create_index(
        "ix_tax_adjustments_merchant_created",
        "tax_adjustments",
        ["merchant_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_tax_adjustments_merchant_created", table_name="tax_adjustments")
    op.drop_index("ix_tax_adjustments_merchant_type", table_name="tax_adjustments")
    op.drop_index("ix_tax_adjustments_merchant_transaction", table_name="tax_adjustments")
    op.drop_index("ix_tax_adjustments_merchant_refund", table_name="tax_adjustments")
    op.drop_index("ix_tax_adjustments_merchant_period", table_name="tax_adjustments")
    op.drop_index(op.f("ix_tax_adjustments_merchant_id"), table_name="tax_adjustments")
    op.drop_table("tax_adjustments")
