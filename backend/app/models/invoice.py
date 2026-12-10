from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import DataSource, InvoiceStatus
from app.db.base import Base
from app.models.common import TimestampMixin, sa_enum


class Invoice(TimestampMixin, Base):
    __tablename__ = "invoices"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    invoice_number: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    customer_reference: Mapped[str] = mapped_column(sa.String(160), nullable=False)
    customer_email: Mapped[str | None] = mapped_column(sa.String(255), nullable=True)
    billing_address: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    gstin: Mapped[str | None] = mapped_column(sa.String(32), nullable=True)
    notes: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    terms: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, default="INR", server_default="INR")
    idempotency_key: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    subtotal_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    discount_paise: Mapped[int] = mapped_column(
        sa.BigInteger,
        nullable=False,
        default=0,
        server_default=sa.text("0"),
    )
    tax_amount_paise: Mapped[int] = mapped_column(
        sa.BigInteger,
        nullable=False,
        default=0,
        server_default=sa.text("0"),
    )
    total_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    invoice_status: Mapped[InvoiceStatus] = mapped_column(
        sa_enum(InvoiceStatus, "invoice_status"),
        nullable=False,
        default=InvoiceStatus.DRAFT,
    )
    issued_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    due_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    paid_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    data_source: Mapped[DataSource] = mapped_column(
        sa_enum(DataSource, "data_source"),
        nullable=False,
        default=DataSource.SYNTHETIC,
    )

    items: Mapped[list["InvoiceItem"]] = relationship(back_populates="invoice", cascade="all, delete-orphan")
    allocations: Mapped[list["InvoiceAllocation"]] = relationship(
        back_populates="invoice",
        cascade="all, delete-orphan",
    )
    credit_adjustments: Mapped[list["InvoiceCreditAdjustment"]] = relationship(
        back_populates="invoice",
        cascade="all, delete-orphan",
    )
    reminders: Mapped[list["InvoiceReminder"]] = relationship(
        back_populates="invoice",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        sa.UniqueConstraint("merchant_id", "invoice_number", name="uq_invoices_merchant_number"),
        sa.UniqueConstraint("id", "merchant_id", name="uq_invoices_id_merchant"),
        sa.UniqueConstraint("merchant_id", "idempotency_key", name="uq_invoices_merchant_idempotency"),
        sa.CheckConstraint("subtotal_paise >= 0", name="invoice_subtotal_nonnegative"),
        sa.CheckConstraint("discount_paise >= 0", name="invoice_discount_nonnegative"),
        sa.CheckConstraint("tax_amount_paise >= 0", name="invoice_tax_nonnegative"),
        sa.CheckConstraint("total_amount_paise >= 0", name="invoice_total_nonnegative"),
        sa.CheckConstraint(
            "total_amount_paise = subtotal_paise + tax_amount_paise AND discount_paise >= 0",
            name="invoice_total_matches_discounted_components",
        ),
        sa.Index("ix_invoices_merchant_status", "merchant_id", "invoice_status"),
        sa.Index("ix_invoices_merchant_issued", "merchant_id", "issued_at"),
        sa.Index("ix_invoices_merchant_due", "merchant_id", "due_at"),
        sa.Index("ix_invoices_merchant_customer", "merchant_id", "customer_reference"),
        sa.Index("ix_invoices_merchant_status_issued", "merchant_id", "invoice_status", "issued_at"),
    )


class InvoiceItem(Base):
    __tablename__ = "invoice_items"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    invoice_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    description: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    quantity: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=1)
    unit_price_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    discount_paise: Mapped[int] = mapped_column(
        sa.BigInteger,
        nullable=False,
        default=0,
        server_default=sa.text("0"),
    )
    tax_rate_bps: Mapped[int] = mapped_column(
        sa.Integer,
        nullable=False,
        default=0,
        server_default=sa.text("0"),
    )
    tax_amount_paise: Mapped[int] = mapped_column(
        sa.BigInteger,
        nullable=False,
        default=0,
        server_default=sa.text("0"),
    )
    total_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)

    invoice: Mapped[Invoice] = relationship(back_populates="items")

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["invoice_id", "merchant_id"],
            ["invoices.id", "invoices.merchant_id"],
            name="fk_invoice_items_invoice_merchant",
        ),
        sa.CheckConstraint("quantity > 0", name="invoice_item_quantity_positive"),
        sa.CheckConstraint("unit_price_paise >= 0", name="invoice_item_price_nonnegative"),
        sa.CheckConstraint("discount_paise >= 0", name="invoice_item_discount_nonnegative"),
        sa.CheckConstraint("tax_rate_bps >= 0 AND tax_rate_bps <= 10000", name="invoice_item_tax_rate_bps_valid"),
        sa.CheckConstraint("tax_amount_paise >= 0", name="invoice_item_tax_nonnegative"),
        sa.CheckConstraint(
            "total_amount_paise = quantity * unit_price_paise - discount_paise + tax_amount_paise",
            name="invoice_item_total_matches_discounted_components",
        ),
        sa.Index("ix_invoice_items_invoice", "invoice_id", "id"),
    )


class InvoiceAllocation(TimestampMixin, Base):
    __tablename__ = "invoice_allocations"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    invoice_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    transaction_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    payment_reference: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    payment_method: Mapped[str | None] = mapped_column(sa.String(40), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    data_source: Mapped[DataSource] = mapped_column(
        sa_enum(DataSource, "data_source"),
        nullable=False,
        default=DataSource.SIMULATION,
    )

    invoice: Mapped[Invoice] = relationship(back_populates="allocations", overlaps="allocations,invoice")
    transaction: Mapped["Transaction"] = relationship(
        back_populates="invoice_allocations",
        overlaps="allocations,invoice",
    )

    __table_args__ = (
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
        sa.CheckConstraint("amount_paise > 0", name="invoice_allocation_amount_positive"),
        sa.UniqueConstraint(
            "merchant_id",
            "invoice_id",
            "transaction_id",
            "idempotency_key",
            name="uq_invoice_allocations_idempotency",
        ),
        sa.Index("ix_invoice_allocations_merchant_invoice", "merchant_id", "invoice_id"),
        sa.Index("ix_invoice_allocations_merchant_created", "merchant_id", "created_at"),
        sa.Index("ix_invoice_allocations_transaction", "transaction_id", "created_at"),
    )


class InvoiceCreditAdjustment(Base):
    __tablename__ = "invoice_credit_adjustments"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    invoice_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    reason: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    data_source: Mapped[DataSource] = mapped_column(
        sa_enum(DataSource, "data_source"),
        nullable=False,
        default=DataSource.SIMULATION,
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )

    invoice: Mapped[Invoice] = relationship(back_populates="credit_adjustments")

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["invoice_id", "merchant_id"],
            ["invoices.id", "invoices.merchant_id"],
            name="fk_invoice_credit_adjustments_invoice_merchant",
        ),
        sa.CheckConstraint("amount_paise > 0", name="invoice_credit_adjustment_amount_positive"),
        sa.Index("ix_invoice_credit_adjustments_merchant_invoice", "merchant_id", "invoice_id"),
        sa.Index("ix_invoice_credit_adjustments_merchant_created", "merchant_id", "created_at"),
    )


class InvoiceReminder(Base):
    __tablename__ = "invoice_reminders"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    invoice_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    channel: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    message: Mapped[str] = mapped_column(sa.Text(), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(16), nullable=False, default="queued")
    idempotency_key: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )

    invoice: Mapped[Invoice] = relationship(back_populates="reminders")

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["invoice_id", "merchant_id"],
            ["invoices.id", "invoices.merchant_id"],
            name="fk_invoice_reminders_invoice_merchant",
        ),
        sa.CheckConstraint(
            "channel IN ('email', 'sms', 'manual')",
            name="invoice_reminder_channel_valid",
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'manual')",
            name="invoice_reminder_status_valid",
        ),
        sa.UniqueConstraint(
            "merchant_id",
            "invoice_id",
            "idempotency_key",
            name="uq_invoice_reminders_idempotency",
        ),
        sa.Index("ix_invoice_reminders_merchant_created", "merchant_id", "created_at"),
        sa.Index("ix_invoice_reminders_merchant_invoice", "merchant_id", "invoice_id"),
    )
