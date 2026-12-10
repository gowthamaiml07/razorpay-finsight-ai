from __future__ import annotations

import json
import os
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from sqlalchemy import select

from app.auth.password import hash_password
from app.core.enums import UserRole
from app.db.session import SessionLocal
from app.models.merchant import Merchant, User

CREDENTIALS_PATH = ROOT / "storage" / "local" / "phase16_demo_credentials.json"
ROLE_ENV_VARS = {
    UserRole.OWNER: "PHASE16_OWNER_PASSWORD",
    UserRole.ADMIN: "PHASE16_ADMIN_PASSWORD",
    UserRole.ANALYST: "PHASE16_ANALYST_PASSWORD",
    UserRole.VIEWER: "PHASE16_VIEWER_PASSWORD",
}


def _email(merchant: Merchant, role: UserRole) -> str:
    return f"{role.value}.demo@{merchant.slug}.finsight.local"


def _password_for(role: UserRole, generated: dict[str, str], key: str) -> str:
    configured = os.environ.get(ROLE_ENV_VARS[role], "").strip()
    if configured:
        return configured
    password = secrets.token_urlsafe(18)
    generated[key] = password
    return password


def _read_existing_credentials() -> dict[str, str]:
    if not CREDENTIALS_PATH.exists():
        return {}
    try:
        payload = json.loads(CREDENTIALS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(payload, dict):
        return {}
    return {str(key): str(value) for key, value in payload.items() if isinstance(value, str)}


def _write_credentials(credentials: dict[str, str]) -> None:
    CREDENTIALS_PATH.parent.mkdir(parents=True, exist_ok=True)
    CREDENTIALS_PATH.write_text(
        json.dumps(credentials, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    try:
        CREDENTIALS_PATH.chmod(0o600)
    except OSError:
        pass


def main() -> None:
    created = 0
    merchant_count = 0
    generated: dict[str, str] = {}
    credentials = _read_existing_credentials()
    timestamp = datetime.now(timezone.utc)

    with SessionLocal() as db:
        merchants = list(db.scalars(select(Merchant).order_by(Merchant.id)).all())
        for merchant in merchants:
            merchant_count += 1
            for role, _ in ROLE_ENV_VARS.items():
                email = _email(merchant, role)
                existing = db.scalar(
                    select(User).where(User.merchant_id == merchant.id, User.email == email)
                )
                if existing is not None:
                    continue
                key = f"{merchant.slug}|{role.value}"
                password = _password_for(role, generated, key)
                db.add(
                    User(
                        merchant_id=merchant.id,
                        email=email,
                        full_name=f"Demo {role.value.title()}",
                        password_hash=hash_password(password),
                        role=role.value,
                        is_active=True,
                        created_at=timestamp,
                        updated_at=timestamp,
                    )
                )
                created += 1
        db.commit()

    if generated:
        credentials.update(generated)
        _write_credentials(credentials)

    print(f"Phase 16 auth setup complete: {created} users provisioned across {merchant_count} merchants.")


if __name__ == "__main__":
    main()
