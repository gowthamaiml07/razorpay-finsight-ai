from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.enums import UserRole


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EmailRequest(_StrictModel):
    email: str = Field(min_length=5, max_length=255)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class LoginRequest(EmailRequest):
    password: str = Field(min_length=8, max_length=128)


class UserIdentity(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    merchant_id: str
    merchant_name: str
    email: str
    full_name: str
    role: UserRole
    is_active: bool


class MembershipOut(BaseModel):
    merchant_id: str
    merchant_name: str
    role: UserRole
    is_active: bool


class SessionResponse(BaseModel):
    session_id: str
    user: UserIdentity
    merchant_id: str
    role: UserRole
    permissions: list[str]
    csrf_token: str
    expires_at: datetime
    idle_timeout_minutes: int
    mfa_available: bool = False


class MeResponse(BaseModel):
    user: UserIdentity
    merchant_id: str
    role: UserRole
    permissions: list[str]
    memberships: list[MembershipOut]
    mfa_available: bool = False


class CsrfResponse(BaseModel):
    csrf_token: str


class MessageResponse(BaseModel):
    message: str
    dev_delivery_token: str | None = None


class ResetPasswordRequest(_StrictModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)


class AcceptInvitationRequest(_StrictModel):
    token: str = Field(min_length=16, max_length=256)
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)


class SwitchMerchantRequest(_StrictModel):
    merchant_id: str = Field(min_length=1, max_length=36)


class TeamMemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    merchant_id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class TeamListResponse(BaseModel):
    items: list[TeamMemberOut]
    total: int


class InviteRequest(EmailRequest):
    full_name: str = Field(min_length=2, max_length=160)
    role: UserRole = UserRole.VIEWER


class InvitationOut(BaseModel):
    id: str
    merchant_id: str
    email: str
    role: UserRole
    expires_at: datetime
    dev_delivery_token: str | None = None


class UpdateRoleRequest(_StrictModel):
    role: UserRole


class SecurityEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    merchant_id: str
    user_id: str | None
    event_type: str
    outcome: str
    details: dict[str, object]
    created_at: datetime


class SecurityEventListResponse(BaseModel):
    items: list[SecurityEventOut]
    total: int


class SecuritySessionOut(BaseModel):
    id: str
    merchant_id: str
    user_id: str
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    revoked_at: datetime | None
    current: bool


class SecuritySessionListResponse(BaseModel):
    items: list[SecuritySessionOut]
    total: int
