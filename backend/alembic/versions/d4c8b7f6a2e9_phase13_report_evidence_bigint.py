"""phase13_report_evidence_bigint

Revision ID: d4c8b7f6a2e9
Revises: a3f7c1e9d2b4
Create Date: 2026-11-27 17:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4c8b7f6a2e9"
down_revision: str | Sequence[str] | None = "a3f7c1e9d2b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "report_evidence",
        "recorded_value_paise",
        existing_type=sa.Integer(),
        type_=sa.BigInteger(),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "report_evidence",
        "recorded_value_paise",
        existing_type=sa.BigInteger(),
        type_=sa.Integer(),
        existing_nullable=True,
    )
