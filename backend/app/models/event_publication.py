from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EventPublication(Base):
    __tablename__ = "event_publications"

    publication_sequence: Mapped[int] = mapped_column(
        sa.BigInteger,
        primary_key=True,
        autoincrement=True,
        server_default=sa.text("nextval('event_publications_publication_sequence_seq1')"),
    )
    event_id: Mapped[str] = mapped_column(sa.String(36), nullable=False, unique=True)
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)

    __table_args__ = (
        sa.Index(
            "ix_event_publications_merchant_sequence",
            "merchant_id",
            "publication_sequence",
        ),
        sa.Index(
            "ix_event_publications_merchant_type_sequence",
            "merchant_id",
            "event_type",
            "publication_sequence",
        ),
    )
