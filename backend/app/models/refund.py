from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import DataSource, RefundStatus
from app.db.base import Base
from app.models.common import sa_enum
from app.models.transaction import Transaction


class Refund(Base):
    __tablename__ = "refunds"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    transaction_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    refund_reference: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    refund_status: Mapped[RefundStatus] = mapped_column(
        sa_enum(RefundStatus, "refund_status"),
        nullable=False,
        default=RefundStatus.PENDING,
    )
    refund_reason: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(sa.String(300), nullable=True)
    refund_type: Mapped[str | None] = mapped_column(sa.String(16), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    request_hash: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    initiated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    status_updated_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )
    data_source: Mapped[DataSource] = mapped_column(
        sa_enum(DataSource, "data_source"),
        nullable=False,
        default=DataSource.SYNTHETIC,
    )

    transaction: Mapped[Transaction] = relationship(back_populates="refunds")

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["transaction_id", "merchant_id"],
            ["transactions.id", "transactions.merchant_id"],
            name="fk_refunds_transaction_merchant",
        ),
        sa.UniqueConstraint("merchant_id", "refund_reference", name="uq_refunds_merchant_reference"),
        sa.UniqueConstraint("id", "merchant_id", name="uq_refunds_id_merchant"),
        sa.UniqueConstraint(
            "merchant_id",
            "idempotency_key",
            name="uq_refunds_merchant_idempotency",
        ),
        sa.CheckConstraint("amount_paise > 0", name="refund_amount_positive"),
        sa.CheckConstraint(
            "refund_type IN ('full', 'partial')",
            name="ck_refunds_refund_type_valid",
        ),
        sa.Index("ix_refunds_merchant_status", "merchant_id", "refund_status"),
        sa.Index("ix_refunds_merchant_status_processed", "merchant_id", "refund_status", "processed_at"),
        sa.Index("ix_refunds_merchant_created", "merchant_id", "created_at"),
        sa.Index("ix_refunds_transaction", "transaction_id", "created_at"),
        sa.Index("ix_refunds_merchant_type", "merchant_id", "refund_type"),
        sa.Index("ix_refunds_merchant_failure", "merchant_id", "failure_reason"),
        sa.Index("ix_refunds_merchant_status_updated", "merchant_id", "status_updated_at"),
        sa.Index("ix_refunds_merchant_idempotency", "merchant_id", "idempotency_key"),
    )
