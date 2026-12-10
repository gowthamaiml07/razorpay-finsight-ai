from contextvars import Token
from dataclasses import dataclass, field

from app.core.enums import UserRole
from app.core import tenant_context
from app.core.permissions import Permission, permissions_for_role


@dataclass(frozen=True, slots=True)
class RequestContext:
    session_id: str
    user_id: str
    merchant_id: str
    role: UserRole
    email: str
    permissions: frozenset[Permission] = field(default_factory=frozenset)

    def has_permission(self, permission: Permission | None) -> bool:
        return permission is None or permission in self.permissions


def build_context(
    *,
    session_id: str,
    user_id: str,
    merchant_id: str,
    role: str | UserRole,
    email: str,
    permissions: frozenset[Permission] | None = None,
) -> RequestContext:
    resolved_role = role if isinstance(role, UserRole) else UserRole(role)
    return RequestContext(
        session_id=session_id,
        user_id=user_id,
        merchant_id=merchant_id,
        role=resolved_role,
        email=email,
        permissions=permissions if permissions is not None else permissions_for_role(resolved_role),
    )


def activate(context: RequestContext) -> Token[str | None]:
    return tenant_context.set_merchant_id(context.merchant_id)


def deactivate(token: Token[str | None]) -> None:
    tenant_context.reset_merchant_id(token)
