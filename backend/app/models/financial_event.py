from datetime import datetime
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FinancialEvent(Base):
    __tablename__ = "financial_events"

    event_id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=lambda: str(uuid4()))
    event_type: Mapped[str] = mapped_column(sa.String(64), nullable=False, index=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    occurred_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(sa.String(64), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(sa.JSON, nullable=False)
    sequence_number: Mapped[int] = mapped_column(
        sa.BigInteger,
        nullable=False,
        server_default=sa.text("nextval('simulation_event_sequence')"),
    )
    schema_version: Mapped[str] = mapped_column(
        sa.String(16),
        nullable=False,
        default="1.0",
        server_default=sa.text("'1.0'"),
    )
    simulation_run_id: Mapped[str | None] = mapped_column(
        sa.String(36),
        sa.ForeignKey("simulation_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    __table_args__ = (
        sa.Index("ix_financial_events_merchant_occurred", "merchant_id", "occurred_at"),
        sa.Index("ix_financial_events_merchant_type_occurred", "merchant_id", "event_type", "occurred_at"),
        sa.Index("ix_financial_events_sequence", "sequence_number", unique=True),
        sa.Index("ix_financial_events_merchant_sequence", "merchant_id", "sequence_number"),
    )


class EventOutbox(Base):
    __tablename__ = "event_outbox"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=lambda: str(uuid4()))
    event_id: Mapped[str] = mapped_column(sa.String(36), nullable=False, unique=True, index=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(sa.String(64), nullable=False, default="")
    occurred_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    payload: Mapped[dict] = mapped_column(sa.JSON, nullable=False)
    sequence_number: Mapped[int] = mapped_column(
        sa.BigInteger,
        nullable=False,
        server_default=sa.text("nextval('simulation_event_sequence')"),
    )
    schema_version: Mapped[str] = mapped_column(
        sa.String(16),
        nullable=False,
        default="1.0",
        server_default=sa.text("'1.0'"),
    )
    simulation_run_id: Mapped[str | None] = mapped_column(
        sa.String(36),
        sa.ForeignKey("simulation_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        sa.Index("ix_event_outbox_merchant_created", "merchant_id", "created_at"),
        sa.Index("ix_event_outbox_unpublished", "merchant_id", "published_at", "created_at"),
        sa.Index("ix_event_outbox_sequence", "sequence_number", unique=True),
    )
