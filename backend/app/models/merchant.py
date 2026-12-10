from datetime import datetime
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import MerchantStatus
from app.db.base import Base
from app.models.common import TimestampMixin, sa_enum


class Merchant(TimestampMixin, Base):
    __tablename__ = "merchants"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(sa.String(160), nullable=False)
    slug: Mapped[str] = mapped_column(sa.String(80), nullable=False, unique=True, index=True)
    merchant_code: Mapped[str] = mapped_column(sa.String(64), nullable=False, unique=True, index=True)
    business_name: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    business_category: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    email: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, default="INR")
    timezone: Mapped[str] = mapped_column(sa.String(64), nullable=False, default="Asia/Kolkata")
    status: Mapped[MerchantStatus] = mapped_column(
        sa_enum(MerchantStatus, "merchant_status"),
        nullable=False,
        default=MerchantStatus.ACTIVE,
        index=True,
    )

    users: Mapped[list["User"]] = relationship(back_populates="merchant", cascade="all, delete-orphan")
    settings: Mapped[list["MerchantSetting"]] = relationship(back_populates="merchant", cascade="all, delete-orphan")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    full_name: Mapped[str] = mapped_column(sa.String(160), nullable=False)
    email: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    role: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="analyst")
    is_active: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        onupdate=sa.func.now(),
        nullable=False,
    )

    merchant: Mapped[Merchant] = relationship(back_populates="users")

    __table_args__ = (
        sa.UniqueConstraint("merchant_id", "email", name="uq_users_merchant_email"),
        sa.UniqueConstraint("id", "merchant_id", name="uq_users_id_merchant"),
    )


class MerchantSetting(Base):
    __tablename__ = "merchant_settings"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(
        sa.String(36),
        sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )
    timezone: Mapped[str] = mapped_column(sa.String(64), nullable=False, default="Asia/Kolkata")
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, default="INR")
    notification_preferences: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
    simulation_preferences: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
    general_preferences: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=sa.text("'{}'::jsonb"),
    )
    appearance_preferences: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=sa.text("'{}'::jsonb"),
    )
    financial_preferences: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=sa.text("'{}'::jsonb"),
    )
    report_preferences: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=sa.text("'{}'::jsonb"),
    )
    anomaly_preferences: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=sa.text("'{}'::jsonb"),
    )
    configuration_version: Mapped[int] = mapped_column(
        sa.Integer,
        nullable=False,
        default=1,
        server_default=sa.text("1"),
    )
    last_configured_by: Mapped[str] = mapped_column(
        sa.String(80),
        nullable=False,
        default="local_demo",
        server_default=sa.text("'local_demo'"),
    )
    last_configured_at: Mapped[datetime | None] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=True,
    )

    merchant: Mapped[Merchant] = relationship(back_populates="settings")

    __table_args__ = (sa.UniqueConstraint("id", "merchant_id", name="uq_merchant_settings_id_merchant"),)
