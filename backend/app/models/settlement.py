from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import AdjustmentType, DataSource, SettlementStatus
from app.db.base import Base
from app.models.common import TimestampMixin, sa_enum
from app.models.transaction import Transaction


class Settlement(TimestampMixin, Base):
    __tablename__ = "settlements"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    settlement_reference: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    gross_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    refund_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    fee_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    gst_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    adjustment_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    expected_payout_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    actual_payout_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    settlement_status: Mapped[SettlementStatus] = mapped_column(
        sa_enum(SettlementStatus, "settlement_status"),
        nullable=False,
        default=SettlementStatus.PENDING,
    )
    utr_reference: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    settlement_date: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    data_source: Mapped[DataSource] = mapped_column(
        sa_enum(DataSource, "data_source"),
        nullable=False,
        default=DataSource.SYNTHETIC,
    )

    items: Mapped[list["SettlementItem"]] = relationship(
        back_populates="settlement",
        cascade="all, delete-orphan",
        overlaps="settlement_items",
    )
    adjustments: Mapped[list["SettlementAdjustment"]] = relationship(
        back_populates="settlement",
        cascade="all, delete-orphan",
    )
    reconciliation_items: Mapped[list["ReconciliationItem"]] = relationship(back_populates="settlement")

    __table_args__ = (
        sa.UniqueConstraint(
            "merchant_id",
            "settlement_reference",
            name="uq_settlements_merchant_reference",
        ),
        sa.UniqueConstraint("id", "merchant_id", name="uq_settlements_id_merchant"),
        sa.CheckConstraint("gross_amount_paise >= 0", name="settlement_gross_nonnegative"),
        sa.CheckConstraint("refund_amount_paise >= 0", name="settlement_refund_nonnegative"),
        sa.CheckConstraint("fee_amount_paise >= 0", name="settlement_fee_nonnegative"),
        sa.CheckConstraint("gst_amount_paise >= 0", name="settlement_gst_nonnegative"),
        sa.CheckConstraint("expected_payout_paise >= 0", name="settlement_expected_nonnegative"),
        sa.CheckConstraint("actual_payout_paise >= 0", name="settlement_actual_nonnegative"),
        sa.Index("ix_settlements_merchant_date", "merchant_id", "settlement_date"),
        sa.Index("ix_settlements_merchant_status", "merchant_id", "settlement_status"),
        sa.Index("ix_settlements_merchant_status_date", "merchant_id", "settlement_status", "settlement_date"),
    )


class SettlementItem(Base):
    __tablename__ = "settlement_items"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    settlement_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    transaction_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    fee_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    gst_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    refund_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    net_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )

    settlement: Mapped[Settlement] = relationship(back_populates="items", overlaps="settlement_items")
    transaction: Mapped[Transaction] = relationship(
        back_populates="settlement_items",
        overlaps="items,settlement",
    )

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["settlement_id", "merchant_id"],
            ["settlements.id", "settlements.merchant_id"],
            name="fk_settlement_items_settlement_merchant",
        ),
        sa.ForeignKeyConstraint(
            ["transaction_id", "merchant_id"],
            ["transactions.id", "transactions.merchant_id"],
            name="fk_settlement_items_transaction_merchant",
        ),
        sa.UniqueConstraint(
            "merchant_id",
            "settlement_id",
            "transaction_id",
            name="uq_settlement_items_allocation",
        ),
        sa.CheckConstraint("amount_paise >= 0", name="settlement_item_amount_nonnegative"),
        sa.CheckConstraint("fee_paise >= 0", name="settlement_item_fee_nonnegative"),
        sa.CheckConstraint("gst_paise >= 0", name="settlement_item_gst_nonnegative"),
        sa.CheckConstraint("refund_paise >= 0", name="settlement_item_refund_nonnegative"),
        sa.Index("ix_settlement_items_settlement", "settlement_id", "created_at"),
    )


class SettlementAdjustment(Base):
    __tablename__ = "settlement_adjustments"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    settlement_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    adjustment_type: Mapped[AdjustmentType] = mapped_column(
        sa_enum(AdjustmentType, "adjustment_type"),
        nullable=False,
    )
    signed_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    reason: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    reference: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )

    settlement: Mapped[Settlement] = relationship(back_populates="adjustments")

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["settlement_id", "merchant_id"],
            ["settlements.id", "settlements.merchant_id"],
            name="fk_settlement_adjustments_settlement_merchant",
        ),
        sa.Index("ix_settlement_adjustments_settlement", "settlement_id", "created_at"),
        sa.Index("ix_settlement_adjustments_merchant_created", "merchant_id", "created_at"),
    )
