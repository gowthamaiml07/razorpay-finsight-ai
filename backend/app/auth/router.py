from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Query, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.api.v1.deps import DbSession
from app.auth import password as password_service
from app.auth import security_events as security_service
from app.auth import sessions as session_service
from app.auth.dependencies import get_merchant_context
from app.core.auth_context import RequestContext
from app.core.config import settings
from app.core.enums import MerchantStatus, UserRole
from app.core.errors import APIError
from app.core.permissions import permissions_for_role
from app.models.auth import AuthSession, Invitation, PasswordResetToken
from app.models.merchant import Merchant, User
from app.schemas.auth import (
    AcceptInvitationRequest,
    EmailRequest,
    InvitationOut,
    InviteRequest,
    LoginRequest,
    MeResponse,
    CsrfResponse,
    MessageResponse,
    MembershipOut,
    ResetPasswordRequest,
    SecurityEventListResponse,
    SecurityEventOut,
    SecuritySessionListResponse,
    SecuritySessionOut,
    SessionResponse,
    SwitchMerchantRequest,
    TeamListResponse,
    TeamMemberOut,
    UpdateRoleRequest,
    UserIdentity,
)

router = APIRouter(prefix="/auth", tags=["auth"])
team_router = APIRouter(prefix="/team", tags=["team"])
security_router = APIRouter(prefix="/security", tags=["security"])

LOGIN_LOCKOUT_THRESHOLD = 5
LOGIN_LOCKOUT_WINDOW_SECONDS = 900
RESET_TOKEN_TTL_MINUTES = 30
INVITATION_TTL_MINUTES = 10080


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _dev_delivery_enabled() -> bool:
    return settings.environment.lower() != "production" and settings.auth_dev_delivery_enabled


def _set_auth_cookies(response: Response, session_token: str, csrf_token: str) -> None:
    max_age = settings.auth_session_ttl_minutes * 60
    response.set_cookie(
        session_service.SESSION_COOKIE,
        session_token,
        max_age=max_age,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        session_service.CSRF_COOKIE,
        csrf_token,
        max_age=max_age,
        httponly=False,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(session_service.SESSION_COOKIE, path="/", samesite="lax")
    response.delete_cookie(session_service.CSRF_COOKIE, path="/", samesite="lax")


def _identity(db: Session, user: User) -> UserIdentity:
    merchant = db.get(Merchant, user.merchant_id)
    return UserIdentity(
        id=user.id,
        merchant_id=user.merchant_id,
        merchant_name=(merchant.business_name or merchant.name or user.merchant_id) if merchant else user.merchant_id,
        email=user.email,
        full_name=user.full_name,
        role=UserRole(user.role),
        is_active=user.is_active,
    )


def _session_response(db: Session, user: User, session: AuthSession, csrf_token: str) -> SessionResponse:
    identity = _identity(db, user)
    return SessionResponse(
        session_id=session.id,
        user=identity,
        merchant_id=user.merchant_id,
        role=identity.role,
        permissions=[permission.value for permission in permissions_for_role(user.role)],
        csrf_token=csrf_token,
        expires_at=session.expires_at,
        idle_timeout_minutes=settings.auth_idle_timeout_minutes,
        mfa_available=False,
    )


def _active_user_for_context(db: Session, context: RequestContext) -> User:
    user = db.get(User, context.user_id)
    if user is None or user.merchant_id != context.merchant_id or not user.is_active:
        raise APIError(401, "authentication_required", "Sign in to continue.")
    return user


@router.post("/login", response_model=SessionResponse)
def login(payload: LoginRequest, response: Response, db: DbSession) -> SessionResponse:
    email = payload.email.strip().lower()
    users = list(
        db.scalars(select(User).where(User.email == email, User.is_active.is_(True))).all()
    )
    if not users:
        security_service.record_event(
            db,
            merchant_id=tenant_context.get_merchant_id(),
            event_type="login_failed",
            outcome="failure",
            details={"email": email, "reason": "unknown_user"},
            commit=True,
        )
        raise APIError(401, "invalid_credentials", "Email or password is incorrect.")

    failures = security_service.failure_count(
        db,
        merchant_id=users[0].merchant_id,
        event_type="login_failed",
        email=email,
        within_seconds=LOGIN_LOCKOUT_WINDOW_SECONDS,
    )
    if failures >= LOGIN_LOCKOUT_THRESHOLD:
        security_service.record_event(
            db,
            merchant_id=users[0].merchant_id,
            event_type="login_locked",
            outcome="blocked",
            user_id=users[0].id,
            details={"email": email},
            commit=True,
        )
        raise APIError(429, "account_temporarily_locked", "Too many failed sign-in attempts. Try again later.")

    authenticated: User | None = None
    for user in users:
        if password_service.verify_password(user.password_hash, payload.password):
            authenticated = user
            break
    if authenticated is None:
        security_service.record_event(
            db,
            merchant_id=users[0].merchant_id,
            event_type="login_failed",
            outcome="failure",
            user_id=users[0].id,
            details={"email": email, "reason": "invalid_password"},
            commit=True,
        )
        raise APIError(401, "invalid_credentials", "Email or password is incorrect.")

    merchant = db.get(Merchant, authenticated.merchant_id)
    if merchant is None or merchant.status != MerchantStatus.ACTIVE:
        raise APIError(403, "merchant_unavailable", "This merchant account is not active.")

    session, session_token, csrf_token = session_service.new_session(db, authenticated)
    security_service.record_event(
        db,
        merchant_id=authenticated.merchant_id,
        event_type="login_succeeded",
        outcome="success",
        user_id=authenticated.id,
        details={"email": email},
        commit=True,
    )
    _set_auth_cookies(response, session_token, csrf_token)
    return _session_response(db, authenticated, session, csrf_token)


@router.get("/csrf", response_model=CsrfResponse)
def csrf(response: Response, request: Request, db: DbSession) -> CsrfResponse:
    csrf_token = session_service.new_opaque_token()
    session = session_service.resolve_session(db, request.cookies.get(session_service.SESSION_COOKIE))
    if session is not None:
        session.csrf_token_hash = session_service.hash_token(csrf_token)
        db.commit()
    response.set_cookie(
        session_service.CSRF_COOKIE,
        csrf_token,
        httponly=False,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/",
    )
    return CsrfResponse(csrf_token=csrf_token)


@router.get("/session", response_model=SessionResponse)
def session(request: Request, response: Response, db: DbSession) -> SessionResponse:
    context = get_merchant_context(request)
    user = _active_user_for_context(db, context)
    session_row = db.get(AuthSession, context.session_id)
    if session_row is None or session_row.revoked_at is not None:
        raise APIError(401, "authentication_required", "Sign in to continue.")
    csrf_token = session_service.rotate_csrf(db, session_row)
    response.set_cookie(
        session_service.CSRF_COOKIE,
        csrf_token,
        httponly=False,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/",
    )
    return _session_response(db, user, session_row, csrf_token)


@router.get("/me", response_model=MeResponse)
def me(request: Request, db: DbSession) -> MeResponse:
    context = get_merchant_context(request)
    user = _active_user_for_context(db, context)
    memberships = list(
        db.scalars(select(User).where(User.email == context.email, User.is_active.is_(True))).all()
    )
    membership_items: list[MembershipOut] = []
    for membership in memberships:
        merchant = db.get(Merchant, membership.merchant_id)
        membership_items.append(
            MembershipOut(
                merchant_id=membership.merchant_id,
                merchant_name=(merchant.business_name or merchant.name or membership.merchant_id) if merchant else membership.merchant_id,
                role=UserRole(membership.role),
                is_active=bool(merchant and merchant.status == MerchantStatus.ACTIVE),
            )
        )
    return MeResponse(
        user=_identity(db, user),
        merchant_id=context.merchant_id,
        role=context.role,
        permissions=[permission.value for permission in context.permissions],
        memberships=membership_items,
        mfa_available=False,
    )


@router.post("/logout", response_model=MessageResponse)
def logout(request: Request, response: Response, db: DbSession) -> MessageResponse:
    context = get_merchant_context(request)
    session_row = db.get(AuthSession, context.session_id)
    if session_row is not None:
        session_service.revoke_session(db, session_row)
    security_service.record_event(
        db,
        merchant_id=context.merchant_id,
        event_type="logout",
        outcome="success",
        user_id=context.user_id,
        details={"email": context.email},
        commit=True,
    )
    _clear_auth_cookies(response)
    return MessageResponse(message="Signed out.")


@router.post("/switch-merchant", response_model=SessionResponse)
def switch_merchant(
    payload: SwitchMerchantRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> SessionResponse:
    context = get_merchant_context(request)
    session_row = db.get(AuthSession, context.session_id)
    if session_row is None or session_row.revoked_at is not None:
        raise APIError(401, "authentication_required", "Sign in to continue.")
    target = db.scalar(
        select(User).where(
            User.email == context.email,
            User.merchant_id == payload.merchant_id,
            User.is_active.is_(True),
        )
    )
    merchant = db.get(Merchant, payload.merchant_id)
    if target is None or merchant is None or merchant.status != MerchantStatus.ACTIVE:
        raise APIError(403, "merchant_membership_required", "You do not belong to that merchant workspace.")
    csrf_token = session_service.move_session(db, session_row, target)
    security_service.record_event(
        db,
        merchant_id=target.merchant_id,
        event_type="merchant_switched",
        outcome="success",
        user_id=target.id,
        details={"from_merchant_id": context.merchant_id},
        commit=True,
    )
    response.set_cookie(
        session_service.CSRF_COOKIE,
        csrf_token,
        httponly=False,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/",
    )
    return _session_response(db, target, session_row, csrf_token)


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(payload: EmailRequest, db: DbSession) -> MessageResponse:
    email = payload.email.strip().lower()
    users = list(db.scalars(select(User).where(User.email == email, User.is_active.is_(True))).all())
    token: str | None = None
    for user in users:
        reset_token = session_service.new_opaque_token()
        db.add(
            PasswordResetToken(
                merchant_id=user.merchant_id,
                user_id=user.id,
                token_hash=session_service.hash_token(reset_token),
                expires_at=utcnow() + timedelta(minutes=RESET_TOKEN_TTL_MINUTES),
            )
        )
        security_service.record_event(
            db,
            merchant_id=user.merchant_id,
            event_type="password_reset_requested",
            outcome="success",
            user_id=user.id,
            details={"email": email},
        )
        if token is None:
            token = reset_token
    db.commit()
    return MessageResponse(
        message="If the account exists, a reset link can be completed in the development console.",
        dev_delivery_token=token if _dev_delivery_enabled() else None,
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest, db: DbSession) -> MessageResponse:
    token_hash = session_service.hash_token(payload.token)
    row = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.consumed_at.is_(None),
            PasswordResetToken.expires_at > utcnow(),
        )
    )
    if row is None:
        raise APIError(400, "invalid_reset_token", "The reset link is invalid or has expired.")
    user = db.get(User, row.user_id)
    if user is None or user.merchant_id != row.merchant_id or not user.is_active:
        raise APIError(400, "invalid_reset_token", "The reset link is invalid or has expired.")
    user.password_hash = password_service.hash_password(payload.new_password)
    row.consumed_at = utcnow()
    session_service.revoke_user_sessions(db, row.merchant_id, user.id)
    security_service.record_event(
        db,
        merchant_id=row.merchant_id,
        event_type="password_reset_completed",
        outcome="success",
        user_id=user.id,
        details={"email": user.email},
    )
    db.commit()
    return MessageResponse(message="Password updated. Sign in again to continue.")


@router.post("/accept-invitation", response_model=MessageResponse)
def accept_invitation(payload: AcceptInvitationRequest, db: DbSession) -> MessageResponse:
    token_hash = session_service.hash_token(payload.token)
    invitation = db.scalar(
        select(Invitation).where(
            Invitation.token_hash == token_hash,
            Invitation.accepted_at.is_(None),
            Invitation.revoked_at.is_(None),
            Invitation.expires_at > utcnow(),
        )
    )
    if invitation is None:
        raise APIError(400, "invalid_invitation", "The invitation is invalid or has expired.")
    existing = db.scalar(
        select(User).where(User.merchant_id == invitation.merchant_id, User.email == invitation.email)
    )
    if existing is not None:
        raise APIError(409, "invitation_conflict", "An account already exists for this email and merchant.")
    user = User(
        merchant_id=invitation.merchant_id,
        email=invitation.email,
        full_name=payload.full_name.strip(),
        password_hash=password_service.hash_password(payload.password),
        role=invitation.role,
        is_active=True,
    )
    db.add(user)
    invitation.accepted_at = utcnow()
    security_service.record_event(
        db,
        merchant_id=invitation.merchant_id,
        event_type="invitation_accepted",
        outcome="success",
        details={"email": invitation.email, "role": invitation.role},
    )
    db.commit()
    return MessageResponse(message="Invitation accepted. You can sign in now.")


@team_router.get("", response_model=TeamListResponse)
def list_members(request: Request, db: DbSession) -> TeamListResponse:
    context = get_merchant_context(request)
    users = list(
        db.scalars(
            select(User).where(User.merchant_id == context.merchant_id).order_by(User.created_at.desc())
        ).all()
    )
    return TeamListResponse(
        items=[TeamMemberOut.model_validate(user) for user in users],
        total=len(users),
    )


@team_router.post("/invite", response_model=InvitationOut)
def invite_member(payload: InviteRequest, request: Request, db: DbSession) -> InvitationOut:
    context = get_merchant_context(request)
    email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.merchant_id == context.merchant_id, User.email == email))
    if existing is not None:
        raise APIError(409, "member_exists", "This email already belongs to the workspace.")
    pending = db.scalar(
        select(Invitation).where(
            Invitation.merchant_id == context.merchant_id,
            Invitation.email == email,
            Invitation.accepted_at.is_(None),
            Invitation.revoked_at.is_(None),
        )
    )
    if pending is not None:
        raise APIError(409, "invitation_exists", "A pending invitation already exists for this email.")
    token = session_service.new_opaque_token()
    invitation = Invitation(
        merchant_id=context.merchant_id,
        email=email,
        role=payload.role.value,
        token_hash=session_service.hash_token(token),
        invited_by=context.email,
        expires_at=utcnow() + timedelta(minutes=INVITATION_TTL_MINUTES),
    )
    db.add(invitation)
    security_service.record_event(
        db,
        merchant_id=context.merchant_id,
        event_type="team_invitation_created",
        outcome="success",
        user_id=context.user_id,
        details={"email": email, "role": payload.role.value},
    )
    db.commit()
    db.refresh(invitation)
    return InvitationOut(
        id=invitation.id,
        merchant_id=invitation.merchant_id,
        email=invitation.email,
        role=UserRole(invitation.role),
        expires_at=invitation.expires_at,
        dev_delivery_token=token if _dev_delivery_enabled() else None,
    )


def _team_member(db: Session, merchant_id: str, user_id: str) -> User:
    user = db.scalar(select(User).where(User.id == user_id, User.merchant_id == merchant_id))
    if user is None:
        raise APIError(404, "team_member_not_found", "Workspace member not found.")
    return user


def _owner_count(db: Session, merchant_id: str) -> int:
    return int(
        db.scalar(
            select(func.count(User.id)).where(
                User.merchant_id == merchant_id,
                User.role == UserRole.OWNER.value,
                User.is_active.is_(True),
            )
        )
        or 0
    )


@team_router.patch("/{user_id}/role", response_model=TeamMemberOut)
def update_member_role(user_id: str, payload: UpdateRoleRequest, request: Request, db: DbSession) -> TeamMemberOut:
    context = get_merchant_context(request)
    member = _team_member(db, context.merchant_id, user_id)
    if member.role == UserRole.OWNER.value and payload.role != UserRole.OWNER and _owner_count(db, context.merchant_id) <= 1:
        raise APIError(409, "last_owner_protected", "A workspace must retain at least one active owner.")
    member.role = payload.role.value
    security_service.record_event(
        db,
        merchant_id=context.merchant_id,
        event_type="team_role_updated",
        outcome="success",
        user_id=member.id,
        details={"role": payload.role.value},
    )
    db.commit()
    db.refresh(member)
    return TeamMemberOut.model_validate(member)


@team_router.post("/{user_id}/deactivate", response_model=TeamMemberOut)
def deactivate_member(user_id: str, request: Request, db: DbSession) -> TeamMemberOut:
    context = get_merchant_context(request)
    member = _team_member(db, context.merchant_id, user_id)
    if member.is_active and member.role == UserRole.OWNER.value and _owner_count(db, context.merchant_id) <= 1:
        raise APIError(409, "last_owner_protected", "A workspace must retain at least one active owner.")
    member.is_active = False
    session_service.revoke_user_sessions(db, context.merchant_id, member.id)
    security_service.record_event(
        db,
        merchant_id=context.merchant_id,
        event_type="team_member_deactivated",
        outcome="success",
        user_id=member.id,
        details={"email": member.email},
    )
    db.commit()
    db.refresh(member)
    return TeamMemberOut.model_validate(member)


@team_router.post("/{user_id}/activate", response_model=TeamMemberOut)
def activate_member(user_id: str, request: Request, db: DbSession) -> TeamMemberOut:
    context = get_merchant_context(request)
    member = _team_member(db, context.merchant_id, user_id)
    member.is_active = True
    security_service.record_event(
        db,
        merchant_id=context.merchant_id,
        event_type="team_member_activated",
        outcome="success",
        user_id=member.id,
        details={"email": member.email},
    )
    db.commit()
    db.refresh(member)
    return TeamMemberOut.model_validate(member)


@team_router.delete("/{user_id}", response_model=MessageResponse)
def remove_member(user_id: str, request: Request, db: DbSession) -> MessageResponse:
    context = get_merchant_context(request)
    member = _team_member(db, context.merchant_id, user_id)
    if member.role == UserRole.OWNER.value and _owner_count(db, context.merchant_id) <= 1:
        raise APIError(409, "last_owner_protected", "A workspace must retain at least one active owner.")
    session_service.revoke_user_sessions(db, context.merchant_id, member.id)
    security_service.record_event(
        db,
        merchant_id=context.merchant_id,
        event_type="team_member_removed",
        outcome="success",
        user_id=member.id,
        details={"email": member.email},
    )
    db.delete(member)
    db.commit()
    return MessageResponse(message="Workspace member removed.")


def _security_events(
    request: Request,
    db: Session,
    limit: int,
    offset: int,
    event_type: str | None,
) -> SecurityEventListResponse:
    context = get_merchant_context(request)
    items, total = security_service.list_events(
        db,
        context.merchant_id,
        limit=limit,
        offset=offset,
        event_type=event_type,
    )
    return SecurityEventListResponse(
        items=[SecurityEventOut.model_validate(item) for item in items],
        total=total,
    )


@security_router.get("/events", response_model=SecurityEventListResponse)
def security_events_list(
    request: Request,
    db: DbSession,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    event_type: str | None = Query(default=None, max_length=64),
) -> SecurityEventListResponse:
    return _security_events(request, db, limit, offset, event_type)


@security_router.get("/activity", response_model=SecurityEventListResponse)
def security_activity(
    request: Request,
    db: DbSession,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    event_type: str | None = Query(default=None, max_length=64),
) -> SecurityEventListResponse:
    return _security_events(request, db, limit, offset, event_type)


@security_router.get("/sessions", response_model=SecuritySessionListResponse)
def security_sessions(request: Request, db: DbSession) -> SecuritySessionListResponse:
    context = get_merchant_context(request)
    items = session_service.list_sessions(db, context.merchant_id)
    return SecuritySessionListResponse(
        items=[
            SecuritySessionOut(
                id=item.id,
                merchant_id=item.merchant_id,
                user_id=item.user_id,
                created_at=item.created_at,
                last_seen_at=item.last_seen_at,
                expires_at=item.expires_at,
                revoked_at=item.revoked_at,
                current=item.id == context.session_id,
            )
            for item in items
        ],
        total=len(items),
    )


@security_router.post("/sessions/current/revoke", response_model=MessageResponse)
def revoke_current_session(request: Request, response: Response, db: DbSession) -> MessageResponse:
    context = get_merchant_context(request)
    session_row = db.get(AuthSession, context.session_id)
    if session_row is not None:
        session_service.revoke_session(db, session_row)
    security_service.record_event(
        db,
        merchant_id=context.merchant_id,
        event_type="session_revoked",
        outcome="success",
        user_id=context.user_id,
        details={"scope": "current"},
        commit=True,
    )
    _clear_auth_cookies(response)
    return MessageResponse(message="Current session revoked.")


@security_router.post("/sessions/revoke-all", response_model=MessageResponse)
def revoke_all_sessions(request: Request, response: Response, db: DbSession) -> MessageResponse:
    context = get_merchant_context(request)
    count = session_service.revoke_user_sessions(db, context.merchant_id, context.user_id)
    security_service.record_event(
        db,
        merchant_id=context.merchant_id,
        event_type="session_revoked",
        outcome="success",
        user_id=context.user_id,
        details={"scope": "all", "count": count},
        commit=True,
    )
    _clear_auth_cookies(response)
    return MessageResponse(message="All active sessions revoked.")
