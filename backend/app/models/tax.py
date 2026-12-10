from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import TaxReferenceType
from app.db.base import Base
from app.models.common import sa_enum


class TaxRecord(Base):
    __tablename__ = "tax_records"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    reference_type: Mapped[TaxReferenceType] = mapped_column(
        sa_enum(TaxReferenceType, "tax_reference_type"),
        nullable=False,
    )
    reference_id: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    taxable_amount_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    cgst_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    sgst_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    igst_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    total_tax_paise: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    tax_period: Mapped[str] = mapped_column(sa.String(7), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )

    __table_args__ = (
        sa.UniqueConstraint(
            "merchant_id",
            "reference_type",
            "reference_id",
            name="uq_tax_records_reference",
        ),
        sa.CheckConstraint("taxable_amount_paise >= 0", name="tax_record_taxable_nonnegative"),
        sa.CheckConstraint("cgst_paise >= 0", name="tax_record_cgst_nonnegative"),
        sa.CheckConstraint("sgst_paise >= 0", name="tax_record_sgst_nonnegative"),
        sa.CheckConstraint("igst_paise >= 0", name="tax_record_igst_nonnegative"),
        sa.CheckConstraint(
            "total_tax_paise = cgst_paise + sgst_paise + igst_paise",
            name="tax_record_components_match_total",
        ),
        sa.Index("ix_tax_records_merchant_period", "merchant_id", "tax_period"),
        sa.Index("ix_tax_records_merchant_type_period", "merchant_id", "reference_type", "tax_period"),
    )
