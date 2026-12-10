"""phase05_event_publications

Revision ID: 2f6a9b1c4d80
Revises: 1e0d27128472
Create Date: 2026-11-24 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
revision: str = '2f6a9b1c4d80'
down_revision: str | Sequence[str] | None = '1e0d27128472'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'event_publications',
        sa.Column(
            'publication_sequence',
            sa.BigInteger(),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column('event_id', sa.String(length=36), nullable=False),
        sa.Column('merchant_id', sa.String(length=36), nullable=False),
        sa.Column('event_type', sa.String(length=64), nullable=False),
        sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('published_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_event_publications_merchant_id_merchants'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('publication_sequence', name=op.f('pk_event_publications')),
        sa.UniqueConstraint('event_id', name=op.f('uq_event_publications_event_id')),
    )
    op.create_index('ix_event_publications_merchant_sequence', 'event_publications', ['merchant_id', 'publication_sequence'], unique=False)
    op.create_index('ix_event_publications_merchant_type_sequence', 'event_publications', ['merchant_id', 'event_type', 'publication_sequence'], unique=False)
    op.execute("""
        INSERT INTO event_publications (event_id, merchant_id, event_type, occurred_at, published_at)
        SELECT eo.event_id, eo.merchant_id, eo.event_type, eo.occurred_at, eo.created_at
        FROM event_outbox AS eo
        WHERE eo.published_at IS NULL
        ORDER BY eo.sequence_number ASC, eo.id ASC
    """)
    op.execute("""
        UPDATE event_outbox AS eo
        SET published_at = eo.created_at
        WHERE eo.published_at IS NULL
          AND EXISTS (
              SELECT 1 FROM event_publications AS ep WHERE ep.event_id = eo.event_id
          )
    """)


def downgrade() -> None:
    op.execute("""
        UPDATE event_outbox AS eo
        SET published_at = NULL
        WHERE EXISTS (
            SELECT 1 FROM event_publications AS ep WHERE ep.event_id = eo.event_id
        )
    """)
    op.drop_index('ix_event_publications_merchant_type_sequence', table_name='event_publications')
    op.drop_index('ix_event_publications_merchant_sequence', table_name='event_publications')
    op.drop_table('event_publications')
