import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import DataSource
from app.db.base import Base
from app.models.common import CreatedAtMixin, sa_enum


class TaxAdjustment(CreatedAtMixin, Base):
    __tablename__ = "tax_adjustments"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    transaction_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    refund_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    tax_record_id: Mapped[str] = mapped_column(sa.String(36), nullable=False)
    allocation_sequence: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    adjustment_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    taxable_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    cgst_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    sgst_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    igst_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    total_tax_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    tax_period: Mapped[str] = mapped_column(sa.String(7), nullable=False)
    reason: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    data_source: Mapped[DataSource] = mapped_column(
        sa_enum(DataSource, "data_source"),
        nullable=False,
        default=DataSource.SYNTHETIC,
    )

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name="fk_tax_adjustments_transaction",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["refund_id"],
            ["refunds.id"],
            name="fk_tax_adjustments_refund",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tax_record_id"],
            ["tax_records.id"],
            name="fk_tax_adjustments_tax_record",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("id", "merchant_id", name="uq_tax_adjustments_id_merchant"),
        sa.UniqueConstraint(
            "merchant_id",
            "refund_id",
            "tax_record_id",
            "allocation_sequence",
            name="uq_tax_adjustments_allocation",
        ),
        sa.CheckConstraint("allocation_sequence > 0", name="ck_tax_adjustments_sequence_positive"),
        sa.CheckConstraint("taxable_amount_paise <= 0", name="ck_tax_adjustments_taxable_nonpositive"),
        sa.CheckConstraint("cgst_paise <= 0", name="ck_tax_adjustments_cgst_nonpositive"),
        sa.CheckConstraint("sgst_paise <= 0", name="ck_tax_adjustments_sgst_nonpositive"),
        sa.CheckConstraint("igst_paise <= 0", name="ck_tax_adjustments_igst_nonpositive"),
        sa.CheckConstraint(
            "total_tax_paise = cgst_paise + sgst_paise + igst_paise",
            name="ck_tax_adjustments_components_match_total",
        ),
        sa.Index("ix_tax_adjustments_merchant_period", "merchant_id", "tax_period"),
        sa.Index("ix_tax_adjustments_merchant_refund", "merchant_id", "refund_id"),
        sa.Index("ix_tax_adjustments_merchant_transaction", "merchant_id", "transaction_id"),
        sa.Index("ix_tax_adjustments_merchant_type", "merchant_id", "adjustment_type"),
        sa.Index("ix_tax_adjustments_merchant_created", "merchant_id", "created_at"),
    )
