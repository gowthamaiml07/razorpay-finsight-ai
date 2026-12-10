"""phase10_invoice_intelligence

Revision ID: 7b3d9e1c5f42
Revises: 2f6a9b1c4d80
Create Date: 2026-11-26 10:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "7b3d9e1c5f42"
down_revision: str | Sequence[str] | None = "2f6a9b1c4d80"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TYPE invoice_status ADD VALUE IF NOT EXISTS 'cancelled'")

    op.add_column(
        "invoices",
        sa.Column("discount_paise", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
    )
    op.add_column(
        "invoices",
        sa.Column("currency", sa.String(length=3), server_default="INR", nullable=False),
    )
    op.add_column("invoices", sa.Column("customer_email", sa.String(length=255), nullable=True))
    op.add_column("invoices", sa.Column("billing_address", sa.Text(), nullable=True))
    op.add_column("invoices", sa.Column("gstin", sa.String(length=32), nullable=True))
    op.add_column("invoices", sa.Column("notes", sa.Text(), nullable=True))
    op.add_column("invoices", sa.Column("terms", sa.Text(), nullable=True))
    op.add_column("invoices", sa.Column("idempotency_key", sa.String(length=120), nullable=True))

    op.add_column(
        "invoice_items",
        sa.Column("discount_paise", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
    )
    op.add_column(
        "invoice_items",
        sa.Column("tax_rate_bps", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )

    op.execute("UPDATE invoices SET discount_paise = 0 WHERE discount_paise IS NULL")
    op.execute("UPDATE invoices SET currency = 'INR' WHERE currency IS NULL OR currency = ''")
    op.execute("UPDATE invoice_items SET discount_paise = 0 WHERE discount_paise IS NULL")
    op.execute("UPDATE invoice_items SET tax_rate_bps = 0 WHERE tax_rate_bps IS NULL")

    op.create_unique_constraint(
        op.f("uq_invoices_merchant_idempotency"),
        "invoices",
        ["merchant_id", "idempotency_key"],
    )
    op.create_check_constraint(
        op.f("ck_invoices_invoice_discount_nonnegative"),
        "invoices",
        "discount_paise >= 0",
    )
    op.create_check_constraint(
        op.f("ck_invoices_invoice_total_matches_discounted_components"),
        "invoices",
        "total_amount_paise = subtotal_paise + tax_amount_paise AND discount_paise >= 0",
    )
    op.drop_constraint(
        op.f("ck_invoices_invoice_total_matches_components"),
        "invoices",
        type_="check",
    )
    op.create_index("ix_invoices_merchant_due", "invoices", ["merchant_id", "due_at"], unique=False)
    op.create_index(
        "ix_invoices_merchant_customer",
        "invoices",
        ["merchant_id", "customer_reference"],
        unique=False,
    )

    op.create_check_constraint(
        op.f("ck_invoice_items_invoice_item_discount_nonnegative"),
        "invoice_items",
        "discount_paise >= 0",
    )
    op.create_check_constraint(
        op.f("ck_invoice_items_invoice_item_tax_rate_bps_valid"),
        "invoice_items",
        "tax_rate_bps >= 0 AND tax_rate_bps <= 10000",
    )
    op.create_check_constraint(
        op.f("ck_invoice_items_invoice_item_total_matches_discounted_components"),
        "invoice_items",
        "total_amount_paise = quantity * unit_price_paise - discount_paise + tax_amount_paise",
    )
    op.drop_constraint(
        op.f("ck_invoice_items_invoice_item_total_matches_components"),
        "invoice_items",
        type_="check",
    )

    data_source_enum = postgresql.ENUM(
        "synthetic",
        "seeded",
        "import",
        "simulation",
        name="data_source",
        create_type=False,
    )
    op.create_table(
        "invoice_allocations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("invoice_id", sa.String(length=36), nullable=False),
        sa.Column("transaction_id", sa.String(length=36), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("payment_reference", sa.String(length=80), nullable=True),
        sa.Column("payment_method", sa.String(length=40), nullable=True),
        sa.Column("idempotency_key", sa.String(length=120), nullable=True),
        sa.Column("data_source", data_source_enum, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_invoice_allocations_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["invoice_id", "merchant_id"],
            ["invoices.id", "invoices.merchant_id"],
            name="fk_invoice_allocations_invoice_merchant",
        ),
        sa.ForeignKeyConstraint(
            ["transaction_id", "merchant_id"],
            ["transactions.id", "transactions.merchant_id"],
            name="fk_invoice_allocations_transaction_merchant",
        ),
        sa.CheckConstraint("amount_paise > 0", name=op.f("ck_invoice_allocations_amount_positive")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invoice_allocations")),
        sa.UniqueConstraint(
            "merchant_id",
            "invoice_id",
            "transaction_id",
            "idempotency_key",
            name="uq_invoice_allocations_idempotency",
        ),
    )
    op.create_index(
        "ix_invoice_allocations_merchant_id",
        "invoice_allocations",
        ["merchant_id"],
        unique=False,
    )
    op.create_index(
        "ix_invoice_allocations_merchant_invoice",
        "invoice_allocations",
        ["merchant_id", "invoice_id"],
        unique=False,
    )
    op.create_index(
        "ix_invoice_allocations_merchant_created",
        "invoice_allocations",
        ["merchant_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_invoice_allocations_transaction",
        "invoice_allocations",
        ["transaction_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "invoice_credit_adjustments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("invoice_id", sa.String(length=36), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.String(length=300), nullable=False),
        sa.Column("data_source", data_source_enum, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_invoice_credit_adjustments_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["invoice_id", "merchant_id"],
            ["invoices.id", "invoices.merchant_id"],
            name="fk_invoice_credit_adjustments_invoice_merchant",
        ),
        sa.CheckConstraint(
            "amount_paise > 0",
            name=op.f("ck_invoice_credit_adjustments_amount_positive"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invoice_credit_adjustments")),
    )
    op.create_index(
        "ix_invoice_credit_adjustments_merchant_id",
        "invoice_credit_adjustments",
        ["merchant_id"],
        unique=False,
    )
    op.create_index(
        "ix_invoice_credit_adjustments_merchant_invoice",
        "invoice_credit_adjustments",
        ["merchant_id", "invoice_id"],
        unique=False,
    )
    op.create_index(
        "ix_invoice_credit_adjustments_merchant_created",
        "invoice_credit_adjustments",
        ["merchant_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "invoice_reminders",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merchant_id", sa.String(length=36), nullable=False),
        sa.Column("invoice_id", sa.String(length=36), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            name=op.f("fk_invoice_reminders_merchant_id_merchants"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["invoice_id", "merchant_id"],
            ["invoices.id", "invoices.merchant_id"],
            name="fk_invoice_reminders_invoice_merchant",
        ),
        sa.CheckConstraint(
            "channel IN ('email', 'sms', 'manual')",
            name=op.f("ck_invoice_reminders_channel_valid"),
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'manual')",
            name=op.f("ck_invoice_reminders_status_valid"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invoice_reminders")),
        sa.UniqueConstraint(
            "merchant_id",
            "invoice_id",
            "idempotency_key",
            name="uq_invoice_reminders_idempotency",
        ),
    )
    op.create_index(
        "ix_invoice_reminders_merchant_id",
        "invoice_reminders",
        ["merchant_id"],
        unique=False,
    )
    op.create_index(
        "ix_invoice_reminders_merchant_created",
        "invoice_reminders",
        ["merchant_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_invoice_reminders_merchant_invoice",
        "invoice_reminders",
        ["merchant_id", "invoice_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_invoice_reminders_merchant_id", table_name="invoice_reminders")
    op.drop_index("ix_invoice_reminders_merchant_invoice", table_name="invoice_reminders")
    op.drop_index("ix_invoice_reminders_merchant_created", table_name="invoice_reminders")
    op.drop_table("invoice_reminders")
    op.drop_index("ix_invoice_credit_adjustments_merchant_id", table_name="invoice_credit_adjustments")
    op.drop_index("ix_invoice_credit_adjustments_merchant_created", table_name="invoice_credit_adjustments")
    op.drop_index("ix_invoice_credit_adjustments_merchant_invoice", table_name="invoice_credit_adjustments")
    op.drop_table("invoice_credit_adjustments")
    op.drop_index("ix_invoice_allocations_merchant_id", table_name="invoice_allocations")
    op.drop_index("ix_invoice_allocations_transaction", table_name="invoice_allocations")
    op.drop_index("ix_invoice_allocations_merchant_created", table_name="invoice_allocations")
    op.drop_index("ix_invoice_allocations_merchant_invoice", table_name="invoice_allocations")
    op.drop_table("invoice_allocations")

    op.drop_constraint(
        op.f("ck_invoice_items_invoice_item_total_matches_discounted_components"),
        "invoice_items",
        type_="check",
    )
    op.drop_constraint(op.f("ck_invoice_items_invoice_item_tax_rate_bps_valid"), "invoice_items", type_="check")
    op.drop_constraint(op.f("ck_invoice_items_invoice_item_discount_nonnegative"), "invoice_items", type_="check")
    op.create_check_constraint(
        op.f("ck_invoice_items_invoice_item_total_matches_components"),
        "invoice_items",
        "total_amount_paise = quantity * unit_price_paise + tax_amount_paise",
    )
    op.drop_column("invoice_items", "tax_rate_bps")
    op.drop_column("invoice_items", "discount_paise")

    op.drop_constraint(
        op.f("ck_invoices_invoice_total_matches_discounted_components"),
        "invoices",
        type_="check",
    )
    op.drop_constraint(op.f("ck_invoices_invoice_discount_nonnegative"), "invoices", type_="check")
    op.create_check_constraint(
        op.f("ck_invoices_invoice_total_matches_components"),
        "invoices",
        "total_amount_paise = subtotal_paise + tax_amount_paise",
    )
    op.drop_constraint(op.f("uq_invoices_merchant_idempotency"), "invoices", type_="unique")
    op.drop_index("ix_invoices_merchant_customer", table_name="invoices")
    op.drop_index("ix_invoices_merchant_due", table_name="invoices")
    op.drop_column("invoices", "idempotency_key")
    op.drop_column("invoices", "terms")
    op.drop_column("invoices", "notes")
    op.drop_column("invoices", "gstin")
    op.drop_column("invoices", "billing_address")
    op.drop_column("invoices", "customer_email")
    op.drop_column("invoices", "currency")
    op.drop_column("invoices", "discount_paise")

    op.execute("UPDATE invoices SET invoice_status = 'overdue' WHERE invoice_status = 'cancelled'")
    op.execute("ALTER TYPE invoice_status RENAME TO invoice_status_old")
    op.execute("CREATE TYPE invoice_status AS ENUM ('draft', 'sent', 'paid', 'overdue')")
    op.execute(
        "ALTER TABLE invoices ALTER COLUMN invoice_status TYPE invoice_status "
        "USING invoice_status::text::invoice_status"
    )
    op.execute("DROP TYPE invoice_status_old")
