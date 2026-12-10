from enum import StrEnum

from app.core.enums import UserRole


class Permission(StrEnum):
    FINANCE_READ = "finance:read"
    FINANCE_WRITE = "finance:write"
    FINANCE_EXPORT = "finance:export"
    REFUND_INITIATE = "refund:initiate"
    REPORT_READ = "report:read"
    REPORT_GENERATE = "report:generate"
    REPORT_EXPORT = "report:export"
    ALERT_READ = "alert:read"
    ALERT_MANAGE = "alert:manage"
    SETTINGS_READ = "settings:read"
    SETTINGS_WRITE = "settings:write"
    SIMULATION_READ = "simulation:read"
    SIMULATION_CONTROL = "simulation:control"
    SECURITY_READ = "security:read"
    TEAM_READ = "team:read"
    TEAM_MANAGE = "team:manage"
    RECONCILIATION_READ = "reconciliation:read"
    RECONCILIATION_EXECUTE = "reconciliation:execute"
    RECONCILIATION_REVIEW = "reconciliation:review"
    RECONCILIATION_EXPORT = "reconciliation:export"
    RECONCILIATION_MANAGE = "reconciliation:manage"
    DOCUMENT_READ = "document:read"
    DOCUMENT_UPLOAD = "document:upload"
    DOCUMENT_DOWNLOAD = "document:download"
    DOCUMENT_PROCESS = "document:process"
    DOCUMENT_REVIEW = "document:review"
    DOCUMENT_MANAGE = "document:manage"
    DOCUMENT_GENERATE_SAMPLES = "document:generate_samples"
    AI_READ = "ai:read"
    AI_GENERATE = "ai:generate"
    AI_ANALYZE_DOCUMENTS = "ai:analyze_documents"
    AI_USAGE = "ai:usage"
    AI_CONFIGURE = "ai:configure"
    AI_MANAGE = "ai:manage"
    KNOWLEDGE_READ = "knowledge:read"
    KNOWLEDGE_INDEX = "knowledge:index"
    KNOWLEDGE_MANAGE = "knowledge:manage"
    KNOWLEDGE_RETRIEVE = "knowledge:retrieve"
    KNOWLEDGE_EVALUATE = "knowledge:evaluate"
    KNOWLEDGE_DIAGNOSTICS = "knowledge:diagnostics"
    ASSISTANT_READ = "assistant:read"
    ASSISTANT_CONVERSE = "assistant:converse"
    ASSISTANT_MANAGE = "assistant:manage"
    ASSISTANT_DIAGNOSTICS = "assistant:diagnostics"
    GUARD_READ = "guard:read"
    GUARD_VALIDATE = "guard:validate"
    GUARD_EVALUATE = "guard:evaluate"
    GUARD_DIAGNOSTICS = "guard:diagnostics"
    GUARD_MANAGE = "guard:manage"


ALL_PERMISSIONS = frozenset(Permission)

ROLE_PERMISSIONS: dict[UserRole, frozenset[Permission]] = {
    UserRole.OWNER: ALL_PERMISSIONS,
    UserRole.ADMIN: ALL_PERMISSIONS,
    UserRole.ANALYST: frozenset(
        {
            Permission.FINANCE_READ,
            Permission.FINANCE_EXPORT,
            Permission.REPORT_READ,
            Permission.REPORT_GENERATE,
            Permission.REPORT_EXPORT,
            Permission.ALERT_READ,
            Permission.ALERT_MANAGE,
            Permission.SETTINGS_READ,
            Permission.SIMULATION_READ,
            Permission.RECONCILIATION_READ,
            Permission.RECONCILIATION_EXECUTE,
            Permission.RECONCILIATION_REVIEW,
            Permission.RECONCILIATION_EXPORT,
            Permission.DOCUMENT_READ,
            Permission.DOCUMENT_UPLOAD,
            Permission.DOCUMENT_DOWNLOAD,
            Permission.DOCUMENT_PROCESS,
            Permission.DOCUMENT_REVIEW,
            Permission.DOCUMENT_GENERATE_SAMPLES,
            Permission.AI_READ,
            Permission.AI_GENERATE,
            Permission.AI_ANALYZE_DOCUMENTS,
            Permission.AI_USAGE,
            Permission.KNOWLEDGE_READ,
            Permission.KNOWLEDGE_INDEX,
            Permission.KNOWLEDGE_RETRIEVE,
            Permission.KNOWLEDGE_EVALUATE,
            Permission.ASSISTANT_READ,
            Permission.ASSISTANT_CONVERSE,
            Permission.ASSISTANT_DIAGNOSTICS,
            Permission.GUARD_READ,
            Permission.GUARD_VALIDATE,
            Permission.GUARD_EVALUATE,
            Permission.GUARD_DIAGNOSTICS,
        }
    ),
    UserRole.VIEWER: frozenset(
        {
            Permission.FINANCE_READ,
            Permission.REPORT_READ,
            Permission.ALERT_READ,
            Permission.SETTINGS_READ,
            Permission.SIMULATION_READ,
            Permission.RECONCILIATION_READ,
            Permission.DOCUMENT_READ,
            Permission.DOCUMENT_DOWNLOAD,
            Permission.AI_READ,
            Permission.KNOWLEDGE_READ,
            Permission.KNOWLEDGE_RETRIEVE,
            Permission.ASSISTANT_READ,
            Permission.GUARD_READ,
        }
    ),
}


def permissions_for_role(role: str | UserRole) -> frozenset[Permission]:
    try:
        resolved = role if isinstance(role, UserRole) else UserRole(role)
    except ValueError:
        return frozenset()
    return ROLE_PERMISSIONS.get(resolved, frozenset())


PUBLIC_PATHS = frozenset(
    {
        "/api/v1/auth/login",
        "/api/v1/auth/forgot-password",
        "/api/v1/auth/reset-password",
        "/api/v1/auth/accept-invitation",
        "/api/v1/auth/csrf",
        "/api/v1/health",
        "/api/v1/config",
        "/api/v1/settings-check",
        "/health",
        "/docs",
        "/redoc",
        "/openapi.json",
    }
)

AUTH_ONLY_PREFIX = "/api/v1/auth/"


def is_public_path(path: str) -> bool:
    return path in PUBLIC_PATHS or path.rstrip("/") in PUBLIC_PATHS


def is_auth_only_path(path: str) -> bool:
    return path.startswith(AUTH_ONLY_PREFIX) and not is_public_path(path)


def required_permission(method: str, path: str) -> Permission | None:
    if is_public_path(path) or is_auth_only_path(path):
        return None
    unsafe = method.upper() not in {"GET", "HEAD", "OPTIONS"}
    if path.startswith("/api/v1/guard"):
        if "/diagnostics" in path:
            return Permission.GUARD_DIAGNOSTICS
        if not unsafe:
            return Permission.GUARD_READ
        if "/policies" in path:
            return Permission.GUARD_MANAGE
        if path.rstrip("/").endswith("/validate"):
            return Permission.GUARD_VALIDATE
        if "/evaluation/run" in path:
            return Permission.GUARD_EVALUATE
        return Permission.GUARD_MANAGE
    if path.startswith("/api/v1/assistant"):
        if not unsafe:
            return Permission.ASSISTANT_DIAGNOSTICS if any(
                token in path for token in ("/diagnostics", "/summary")
            ) else Permission.ASSISTANT_READ
        if any(token in path for token in ("/feedback", "/save", "/regenerate", "/cancel", "/stream")):
            return Permission.ASSISTANT_CONVERSE
        if path.rstrip("/").endswith(("/conversations", "/messages")):
            return Permission.ASSISTANT_CONVERSE
        return Permission.ASSISTANT_MANAGE
    if path.startswith("/api/v1/documents"):
        if any(token in path for token in ("/export", "/download", "/assistant-context")):
            return Permission.DOCUMENT_DOWNLOAD
        if not unsafe:
            return Permission.DOCUMENT_READ
        if path.rstrip("/").endswith("/upload"):
            return Permission.DOCUMENT_UPLOAD
        if path.rstrip("/").endswith("/samples/generate"):
            return Permission.DOCUMENT_GENERATE_SAMPLES
        if any(token in path for token in ("/review", "/notes")):
            return Permission.DOCUMENT_REVIEW
        if path.rstrip("/").endswith(("/process", "/reprocess")):
            return Permission.DOCUMENT_PROCESS
        return Permission.DOCUMENT_MANAGE
    if path.startswith("/api/v1/reconciliation"):
        if any(token in path for token in ("/export", "/download")):
            return Permission.RECONCILIATION_EXPORT
        if not unsafe:
            return Permission.RECONCILIATION_READ
        if any(token in path for token in ("/review", "/notes")):
            return Permission.RECONCILIATION_REVIEW
        if path.rstrip("/").endswith("/run"):
            return Permission.RECONCILIATION_EXECUTE
        return Permission.RECONCILIATION_MANAGE
    if path.startswith("/api/v1/knowledge"):
        if not unsafe:
            return Permission.KNOWLEDGE_READ
        if any(token in path for token in ("/cancel", "/exclude")) or path.rstrip("/").endswith("/manage"):
            return Permission.KNOWLEDGE_MANAGE
        if any(token in path for token in ("/index", "/reindex", "/retry")):
            return Permission.KNOWLEDGE_INDEX
        return Permission.KNOWLEDGE_MANAGE
    if path.startswith("/api/v1/rag"):
        if "/evaluation/run" in path and unsafe:
            return Permission.KNOWLEDGE_EVALUATE
        if "/diagnostics" in path:
            return Permission.KNOWLEDGE_DIAGNOSTICS
        if unsafe:
            return Permission.KNOWLEDGE_RETRIEVE
        return Permission.KNOWLEDGE_READ
    if path.startswith("/api/v1/ai"):
        if path.startswith("/api/v1/ai/config") and unsafe:
            return Permission.AI_CONFIGURE
        if any(token in path for token in ("/analyze", "/documents/")) and unsafe:
            return Permission.AI_ANALYZE_DOCUMENTS
        if unsafe or "/stream" in path:
            return Permission.AI_GENERATE
        if any(token in path for token in ("/usage", "/diagnostics", "/requests")):
            return Permission.AI_USAGE
        return Permission.AI_READ
    if path.startswith("/api/v1/team"):
        return Permission.TEAM_MANAGE if unsafe else Permission.TEAM_READ
    if path.startswith("/api/v1/security"):
        return Permission.SECURITY_READ
    if path.startswith("/api/v1/settings-check"):
        return None
    if path.startswith("/api/v1/settings"):
        return Permission.SETTINGS_WRITE if unsafe else Permission.SETTINGS_READ
    if path.startswith("/api/v1/simulation"):
        return Permission.SIMULATION_CONTROL if unsafe else Permission.SIMULATION_READ
    if path.startswith("/api/v1/reports") or path.startswith("/api/v1/tax/reports"):
        if unsafe:
            return Permission.REPORT_GENERATE
        if any(token in path for token in ("/export", "/download", "/assistant-context")):
            return Permission.REPORT_EXPORT
        return Permission.REPORT_READ
    if path.startswith("/api/v1/alerts") or path.startswith("/api/v1/anomalies"):
        return Permission.ALERT_MANAGE if unsafe else Permission.ALERT_READ
    if path.startswith("/api/v1/refunds"):
        return Permission.REFUND_INITIATE if unsafe else Permission.FINANCE_READ
    return Permission.FINANCE_WRITE if unsafe else Permission.FINANCE_READ
