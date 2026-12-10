from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f21a1b2c3d4e"
down_revision: str | Sequence[str] | None = "e20a1b2c3d4e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONB = postgresql.JSONB
EMPTY_DICT = sa.text("'{}'::jsonb")
EMPTY_LIST = sa.text("'[]'::jsonb")


def upgrade() -> None:
    op.add_column("ai_conversations", sa.Column("pinned", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("ai_conversations", sa.Column("archived", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("ai_conversations", sa.Column("context", JSONB(), server_default=EMPTY_DICT, nullable=False))
    op.add_column("ai_conversations", sa.Column("preferences", JSONB(), server_default=EMPTY_DICT, nullable=False))
    op.add_column("ai_conversations", sa.Column("data_cutoff", sa.DateTime(timezone=True), nullable=True))
    op.add_column("ai_conversations", sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("ai_conversations", sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False))
    op.create_index("ix_ai_conversations_merchant_active", "ai_conversations", ["merchant_id", "archived", "last_message_at"])
    op.create_index("ix_ai_conversations_merchant_pin", "ai_conversations", ["merchant_id", "pinned", "last_message_at"])

    op.add_column("ai_messages", sa.Column("status", sa.String(length=30), server_default=sa.text("'completed'"), nullable=False))
    op.add_column("ai_messages", sa.Column("structured_response", JSONB(), server_default=EMPTY_DICT, nullable=False))
    op.add_column("ai_messages", sa.Column("evidence_refs", JSONB(), server_default=EMPTY_LIST, nullable=False))
    op.add_column("ai_messages", sa.Column("retrieval_request_id", sa.String(length=36), nullable=True))
    op.add_column("ai_messages", sa.Column("financial_period", JSONB(), server_default=EMPTY_DICT, nullable=False))
    op.add_column("ai_messages", sa.Column("data_cutoff", sa.DateTime(timezone=True), nullable=True))
    op.add_column("ai_messages", sa.Column("model_id", sa.String(length=80), nullable=True))
    op.add_column("ai_messages", sa.Column("usage", JSONB(), server_default=EMPTY_DICT, nullable=False))
    op.add_column("ai_messages", sa.Column("latency", JSONB(), server_default=EMPTY_DICT, nullable=False))
    op.add_column("ai_messages", sa.Column("response_version", sa.Integer(), server_default=sa.text("1"), nullable=False))
    op.add_column("ai_messages", sa.Column("parent_message_id", sa.String(length=36), nullable=True))
    op.add_column("ai_messages", sa.Column("client_request_id", sa.String(length=80), nullable=True))
    op.add_column("ai_messages", sa.Column("saved", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.create_index("ix_ai_messages_client_request", "ai_messages", ["merchant_id", "client_request_id"])
    op.create_index("ix_ai_messages_retrieval_request", "ai_messages", ["merchant_id", "retrieval_request_id"])

    op.add_column("ai_citations", sa.Column("citation_metadata", JSONB(), server_default=EMPTY_DICT, nullable=False))

    op.create_table(
        "assistant_message_feedback",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("message_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("helpful", sa.Boolean(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_assistant_feedback_id_merchant"),
        sa.UniqueConstraint("message_id", "merchant_id", "user_id", name="uq_assistant_feedback_message_user"),
        sa.ForeignKeyConstraint(["message_id", "merchant_id"], ["ai_messages.id", "ai_messages.merchant_id"], name="fk_assistant_feedback_message_merchant"),
    )
    op.create_index("ix_assistant_feedback_merchant_message", "assistant_message_feedback", ["merchant_id", "message_id"])

    op.create_table(
        "assistant_saved_responses",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("message_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_assistant_saved_id_merchant"),
        sa.UniqueConstraint("message_id", "merchant_id", "user_id", name="uq_assistant_saved_message_user"),
        sa.ForeignKeyConstraint(["message_id", "merchant_id"], ["ai_messages.id", "ai_messages.merchant_id"], name="fk_assistant_saved_message_merchant"),
    )
    op.create_index("ix_assistant_saved_merchant_user", "assistant_saved_responses", ["merchant_id", "user_id"])

    op.create_table(
        "assistant_response_versions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("message_id", sa.String(length=36), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("response", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_assistant_versions_id_merchant"),
        sa.UniqueConstraint("message_id", "version", name="uq_assistant_versions_message_version"),
        sa.ForeignKeyConstraint(["message_id", "merchant_id"], ["ai_messages.id", "ai_messages.merchant_id"], name="fk_assistant_versions_message_merchant"),
    )
    op.create_index("ix_assistant_versions_message", "assistant_response_versions", ["message_id", "version"])

    op.create_table(
        "assistant_audit_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("conversation_id", sa.String(length=36), nullable=True),
        sa.Column("message_id", sa.String(length=36), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("payload", JSONB(), server_default=EMPTY_DICT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "merchant_id", name="uq_assistant_audit_id_merchant"),
        sa.ForeignKeyConstraint(["conversation_id", "merchant_id"], ["ai_conversations.id", "ai_conversations.merchant_id"], name="fk_assistant_audit_conversation_merchant"),
    )
    op.create_index("ix_assistant_audit_merchant_created", "assistant_audit_events", ["merchant_id", "created_at"])


def downgrade() -> None:
    op.drop_table("assistant_audit_events")
    op.drop_table("assistant_response_versions")
    op.drop_table("assistant_saved_responses")
    op.drop_table("assistant_message_feedback")

    op.drop_column("ai_citations", "citation_metadata")

    op.drop_index("ix_ai_messages_retrieval_request", table_name="ai_messages")
    op.drop_index("ix_ai_messages_client_request", table_name="ai_messages")
    op.drop_column("ai_messages", "saved")
    op.drop_column("ai_messages", "client_request_id")
    op.drop_column("ai_messages", "parent_message_id")
    op.drop_column("ai_messages", "response_version")
    op.drop_column("ai_messages", "latency")
    op.drop_column("ai_messages", "usage")
    op.drop_column("ai_messages", "model_id")
    op.drop_column("ai_messages", "data_cutoff")
    op.drop_column("ai_messages", "financial_period")
    op.drop_column("ai_messages", "retrieval_request_id")
    op.drop_column("ai_messages", "evidence_refs")
    op.drop_column("ai_messages", "structured_response")
    op.drop_column("ai_messages", "status")

    op.drop_index("ix_ai_conversations_merchant_pin", table_name="ai_conversations")
    op.drop_index("ix_ai_conversations_merchant_active", table_name="ai_conversations")
    op.drop_column("ai_conversations", "version")
    op.drop_column("ai_conversations", "last_message_at")
    op.drop_column("ai_conversations", "data_cutoff")
    op.drop_column("ai_conversations", "preferences")
    op.drop_column("ai_conversations", "context")
    op.drop_column("ai_conversations", "archived")
    op.drop_column("ai_conversations", "pinned")
