from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import DataSource, PaymentMethod, PaymentStatus
from app.db.base import Base
from app.models.common import TimestampMixin, sa_enum


class Transaction(TimestampMixin, Base):
    __tablename__ = "transactions"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    payment_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    order_id: Mapped[str] = mapped_column(sa.String(80), nullable=False, index=True)
    customer_reference: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, default="INR")
    payment_method: Mapped[PaymentMethod] = mapped_column(
        sa_enum(PaymentMethod, "payment_method"),
        nullable=False,
    )
    payment_status: Mapped[PaymentStatus] = mapped_column(
        sa_enum(PaymentStatus, "payment_status"),
        nullable=False,
        default=PaymentStatus.CREATED,
    )
    fee_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    gst_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    captured_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    data_source: Mapped[DataSource] = mapped_column(
        sa_enum(DataSource, "data_source"),
        nullable=False,
        default=DataSource.SYNTHETIC,
    )

    refunds: Mapped[list["Refund"]] = relationship(back_populates="transaction")
    settlement_items: Mapped[list["SettlementItem"]] = relationship(back_populates="transaction")
    invoice_allocations: Mapped[list["InvoiceAllocation"]] = relationship(
        back_populates="transaction",
        overlaps="allocations,invoice",
    )

    __table_args__ = (
        sa.UniqueConstraint("merchant_id", "payment_id", name="uq_transactions_merchant_payment"),
        sa.UniqueConstraint("id", "merchant_id", name="uq_transactions_id_merchant"),
        sa.CheckConstraint("amount_paise >= 0", name="transaction_amount_nonnegative"),
        sa.CheckConstraint("fee_paise >= 0", name="transaction_fee_nonnegative"),
        sa.CheckConstraint("gst_paise >= 0", name="transaction_gst_nonnegative"),
        sa.Index("ix_transactions_merchant_created", "merchant_id", "created_at"),
        sa.Index("ix_transactions_merchant_captured", "merchant_id", "captured_at"),
        sa.Index("ix_transactions_merchant_status", "merchant_id", "payment_status"),
        sa.Index("ix_transactions_merchant_method", "merchant_id", "payment_method"),
        sa.Index("ix_transactions_merchant_status_created", "merchant_id", "payment_status", "created_at"),
    )
