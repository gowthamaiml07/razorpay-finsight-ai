from datetime import date

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.common import TimestampMixin


class TaxReviewNote(TimestampMixin, Base):
    __tablename__ = "tax_review_notes"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    financial_year: Mapped[str] = mapped_column(sa.String(9), nullable=False)
    tax_period: Mapped[str | None] = mapped_column(sa.String(7), nullable=True)
    status: Mapped[str] = mapped_column(
        sa.String(32),
        nullable=False,
        default="not_reviewed",
        server_default=sa.text("'not_reviewed'"),
    )
    note: Mapped[str] = mapped_column(sa.Text(), nullable=False, default="", server_default=sa.text("''"))

    __table_args__ = (
        sa.CheckConstraint(
            "status in ('not_reviewed','under_review','reviewed_internally','additional_evidence_required')",
            name="ck_tax_review_notes_status_valid",
        ),
        sa.Index("ix_tax_review_notes_merchant_financial_year", "merchant_id", "financial_year"),
        sa.Index(
            "uq_tax_review_notes_merchant_fy_period",
            "merchant_id",
            "financial_year",
            "tax_period",
            unique=True,
            postgresql_where=sa.text("tax_period IS NOT NULL"),
        ),
        sa.Index(
            "uq_tax_review_notes_merchant_fy_null_period",
            "merchant_id",
            "financial_year",
            unique=True,
            postgresql_where=sa.text("tax_period IS NULL"),
        ),
    )


class TaxReviewReminder(TimestampMixin, Base):
    __tablename__ = "tax_review_reminders"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    financial_year: Mapped[str] = mapped_column(sa.String(9), nullable=False)
    tax_period: Mapped[str | None] = mapped_column(sa.String(7), nullable=True)
    due_date: Mapped[date] = mapped_column(sa.Date(), nullable=False)
    completed: Mapped[bool] = mapped_column(
        sa.Boolean(),
        nullable=False,
        default=False,
        server_default=sa.text("false"),
    )

    __table_args__ = (
        sa.Index("ix_tax_review_reminders_merchant_financial_year", "merchant_id", "financial_year"),
        sa.Index("ix_tax_review_reminders_merchant_due_date", "merchant_id", "due_date"),
    )
