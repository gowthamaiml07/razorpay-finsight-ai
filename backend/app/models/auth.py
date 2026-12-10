from datetime import datetime
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.common import CreatedAtMixin


def _new_id() -> str:
    return str(uuid4())


class AuthSession(CreatedAtMixin, Base):
    __tablename__ = "auth_sessions"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=_new_id)
    merchant_id: Mapped[str] = mapped_column(sa.String(36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    session_token_hash: Mapped[str] = mapped_column(sa.String(64), nullable=False, index=True)
    csrf_token_hash: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_auth_sessions_id_merchant"),
        sa.UniqueConstraint(
            "session_token_hash", name="uq_auth_sessions_session_token_hash"
        ),
        sa.Index("ix_auth_sessions_merchant_user", "merchant_id", "user_id"),
    )


class PasswordResetToken(CreatedAtMixin, Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=_new_id)
    merchant_id: Mapped[str] = mapped_column(sa.String(36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(sa.String(64), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_password_reset_tokens_id_merchant"),
        sa.UniqueConstraint("token_hash", name="uq_password_reset_tokens_token_hash"),
    )


class Invitation(CreatedAtMixin, Base):
    __tablename__ = "invitations"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=_new_id)
    merchant_id: Mapped[str] = mapped_column(sa.String(36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False, index=True)
    email: Mapped[str] = mapped_column(sa.String(255), nullable=False, index=True)
    role: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    token_hash: Mapped[str] = mapped_column(sa.String(64), nullable=False, index=True)
    invited_by: Mapped[str] = mapped_column(sa.String(160), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_invitations_id_merchant"),
        sa.UniqueConstraint("token_hash", name="uq_invitations_token_hash"),
    )


class SecurityEvent(CreatedAtMixin, Base):
    __tablename__ = "security_events"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=_new_id)
    merchant_id: Mapped[str] = mapped_column(sa.String(36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False, index=True)
    user_id: Mapped[str | None] = mapped_column(sa.String(36), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(sa.String(64), nullable=False, index=True)
    outcome: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default=sa.text("'{}'::jsonb"))

    __table_args__ = (
        sa.UniqueConstraint("id", "merchant_id", name="uq_security_events_id_merchant"),
        sa.Index("ix_security_events_merchant_created", "merchant_id", "created_at"),
    )
