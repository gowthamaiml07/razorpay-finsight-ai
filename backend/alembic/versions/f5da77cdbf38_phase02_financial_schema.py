"""phase02_financial_schema

Revision ID: f5da77cdbf38
Revises: 20251124_0001
Create Date: 2026-11-24 10:01:56.274302
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = 'f5da77cdbf38'
down_revision: str | Sequence[str] | None = '20251124_0001'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    sa.Enum('active', 'suspended', 'inactive', name='merchant_status').create(op.get_bind(), checkfirst=True)
    op.create_table('alerts',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('alert_type', sa.Enum('settlement_discrepancy', 'refund_spike', 'fee_variance', 'gst_due', 'pending_payment_aging', 'settlement_completed', name='alert_type'), nullable=False),
    sa.Column('severity', sa.Enum('info', 'warning', 'danger', name='alert_severity'), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('entity_type', sa.String(length=60), nullable=False),
    sa.Column('entity_id', sa.String(length=80), nullable=False),
    sa.Column('alert_status', sa.Enum('open', 'monitoring', 'resolved', name='alert_status'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_alerts_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_alerts')),
    sa.UniqueConstraint('merchant_id', 'alert_type', 'entity_id', name='uq_alerts_merchant_entity')
    )
    op.create_index('ix_alerts_merchant_created', 'alerts', ['merchant_id', 'created_at'], unique=False)
    op.create_index(op.f('ix_alerts_merchant_id'), 'alerts', ['merchant_id'], unique=False)
    op.create_index('ix_alerts_merchant_status', 'alerts', ['merchant_id', 'alert_status'], unique=False)
    op.create_index('ix_alerts_merchant_status_created', 'alerts', ['merchant_id', 'alert_status', 'created_at'], unique=False)
    op.create_table('documents',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('document_type', sa.Enum('settlement_report', 'invoice', 'gst_statement', 'bank_statement', 'notice', name='document_type'), nullable=False),
    sa.Column('original_filename', sa.String(length=300), nullable=False),
    sa.Column('storage_path', sa.String(length=500), nullable=False),
    sa.Column('mime_type', sa.String(length=120), nullable=False),
    sa.Column('file_size', sa.BigInteger(), nullable=False),
    sa.Column('checksum', sa.String(length=64), nullable=False),
    sa.Column('processing_status', sa.Enum('uploaded', 'processing', 'processed', 'failed', name='document_processing_status'), nullable=False),
    sa.Column('uploaded_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('processed_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint('file_size >= 0', name=op.f('ck_documents_document_file_size_nonnegative')),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_documents_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_documents')),
    sa.UniqueConstraint('id', 'merchant_id', name='uq_documents_id_merchant'),
    sa.UniqueConstraint('merchant_id', 'checksum', name='uq_documents_merchant_checksum')
    )
    op.create_index(op.f('ix_documents_merchant_id'), 'documents', ['merchant_id'], unique=False)
    op.create_index('ix_documents_merchant_type', 'documents', ['merchant_id', 'document_type'], unique=False)
    op.create_index('ix_documents_merchant_uploaded', 'documents', ['merchant_id', 'uploaded_at'], unique=False)
    op.create_table('invoices',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('invoice_number', sa.String(length=80), nullable=False),
    sa.Column('customer_reference', sa.String(length=160), nullable=False),
    sa.Column('subtotal_paise', sa.BigInteger(), nullable=False),
    sa.Column('tax_amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('total_amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('invoice_status', sa.Enum('draft', 'sent', 'paid', 'overdue', name='invoice_status'), nullable=False),
    sa.Column('issued_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('due_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('paid_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('data_source', sa.Enum('synthetic', 'seeded', 'import', 'simulation', name='data_source'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('subtotal_paise >= 0', name=op.f('ck_invoices_invoice_subtotal_nonnegative')),
    sa.CheckConstraint('tax_amount_paise >= 0', name=op.f('ck_invoices_invoice_tax_nonnegative')),
    sa.CheckConstraint('total_amount_paise = subtotal_paise + tax_amount_paise', name=op.f('ck_invoices_invoice_total_matches_components')),
    sa.CheckConstraint('total_amount_paise >= 0', name=op.f('ck_invoices_invoice_total_nonnegative')),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_invoices_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_invoices')),
    sa.UniqueConstraint('id', 'merchant_id', name='uq_invoices_id_merchant'),
    sa.UniqueConstraint('merchant_id', 'invoice_number', name='uq_invoices_merchant_number')
    )
    op.create_index(op.f('ix_invoices_merchant_id'), 'invoices', ['merchant_id'], unique=False)
    op.create_index('ix_invoices_merchant_issued', 'invoices', ['merchant_id', 'issued_at'], unique=False)
    op.create_index('ix_invoices_merchant_status', 'invoices', ['merchant_id', 'invoice_status'], unique=False)
    op.create_index('ix_invoices_merchant_status_issued', 'invoices', ['merchant_id', 'invoice_status', 'issued_at'], unique=False)
    op.create_table('merchant_settings',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('timezone', sa.String(length=64), nullable=False),
    sa.Column('currency', sa.String(length=3), nullable=False),
    sa.Column('notification_preferences', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('simulation_preferences', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_merchant_settings_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_merchant_settings')),
    sa.UniqueConstraint('id', 'merchant_id', name='uq_merchant_settings_id_merchant')
    )
    op.create_index(op.f('ix_merchant_settings_merchant_id'), 'merchant_settings', ['merchant_id'], unique=True)
    op.create_table('reconciliation_runs',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('period_start', sa.DateTime(timezone=True), nullable=False),
    sa.Column('period_end', sa.DateTime(timezone=True), nullable=False),
    sa.Column('run_status', sa.Enum('pending', 'running', 'completed', 'failed', name='reconciliation_run_status'), nullable=False),
    sa.Column('expected_amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('actual_amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('difference_paise', sa.BigInteger(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint('difference_paise = actual_amount_paise - expected_amount_paise', name=op.f('ck_reconciliation_runs_reconciliation_run_difference_matches')),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_reconciliation_runs_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_reconciliation_runs')),
    sa.UniqueConstraint('id', 'merchant_id', name='uq_reconciliation_runs_id_merchant')
    )
    op.create_index(op.f('ix_reconciliation_runs_merchant_id'), 'reconciliation_runs', ['merchant_id'], unique=False)
    op.create_index('ix_reconciliation_runs_merchant_period', 'reconciliation_runs', ['merchant_id', 'period_start', 'period_end'], unique=False)
    op.create_index('ix_reconciliation_runs_merchant_status', 'reconciliation_runs', ['merchant_id', 'run_status'], unique=False)
    op.create_table('reports',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('report_type', sa.Enum('settlement_summary', 'sales_summary', 'tax_summary', 'refund_summary', name='report_type'), nullable=False),
    sa.Column('period_start', sa.DateTime(timezone=True), nullable=False),
    sa.Column('period_end', sa.DateTime(timezone=True), nullable=False),
    sa.Column('report_status', sa.Enum('pending', 'generating', 'ready', 'failed', name='report_status'), nullable=False),
    sa.Column('storage_path', sa.String(length=500), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_reports_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_reports')),
    sa.UniqueConstraint('merchant_id', 'report_type', 'period_start', 'period_end', name='uq_reports_merchant_period')
    )
    op.create_index('ix_reports_merchant_created', 'reports', ['merchant_id', 'created_at'], unique=False)
    op.create_index(op.f('ix_reports_merchant_id'), 'reports', ['merchant_id'], unique=False)
    op.create_index('ix_reports_merchant_status', 'reports', ['merchant_id', 'report_status'], unique=False)
    op.create_table('settlements',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('settlement_reference', sa.String(length=80), nullable=False),
    sa.Column('gross_amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('refund_amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('fee_amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('gst_amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('adjustment_amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('expected_payout_paise', sa.BigInteger(), nullable=False),
    sa.Column('actual_payout_paise', sa.BigInteger(), nullable=False),
    sa.Column('settlement_status', sa.Enum('pending', 'processing', 'completed', 'failed', name='settlement_status'), nullable=False),
    sa.Column('utr_reference', sa.String(length=80), nullable=True),
    sa.Column('settlement_date', sa.DateTime(timezone=True), nullable=False),
    sa.Column('data_source', sa.Enum('synthetic', 'seeded', 'import', 'simulation', name='data_source'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('actual_payout_paise >= 0', name=op.f('ck_settlements_settlement_actual_nonnegative')),
    sa.CheckConstraint('expected_payout_paise >= 0', name=op.f('ck_settlements_settlement_expected_nonnegative')),
    sa.CheckConstraint('fee_amount_paise >= 0', name=op.f('ck_settlements_settlement_fee_nonnegative')),
    sa.CheckConstraint('gross_amount_paise >= 0', name=op.f('ck_settlements_settlement_gross_nonnegative')),
    sa.CheckConstraint('gst_amount_paise >= 0', name=op.f('ck_settlements_settlement_gst_nonnegative')),
    sa.CheckConstraint('refund_amount_paise >= 0', name=op.f('ck_settlements_settlement_refund_nonnegative')),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_settlements_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_settlements')),
    sa.UniqueConstraint('id', 'merchant_id', name='uq_settlements_id_merchant'),
    sa.UniqueConstraint('merchant_id', 'settlement_reference', name='uq_settlements_merchant_reference')
    )
    op.create_index('ix_settlements_merchant_date', 'settlements', ['merchant_id', 'settlement_date'], unique=False)
    op.create_index(op.f('ix_settlements_merchant_id'), 'settlements', ['merchant_id'], unique=False)
    op.create_index('ix_settlements_merchant_status', 'settlements', ['merchant_id', 'settlement_status'], unique=False)
    op.create_index('ix_settlements_merchant_status_date', 'settlements', ['merchant_id', 'settlement_status', 'settlement_date'], unique=False)
    op.create_table('simulation_state',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('simulation_status', sa.Enum('stopped', 'running', 'paused', name='simulation_state_status'), nullable=False),
    sa.Column('speed_multiplier', sa.Integer(), nullable=False),
    sa.Column('event_interval_ms', sa.Integer(), nullable=False),
    sa.Column('total_events_generated', sa.BigInteger(), nullable=False),
    sa.Column('last_event_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('event_interval_ms >= 100', name=op.f('ck_simulation_state_simulation_interval_minimum')),
    sa.CheckConstraint('speed_multiplier IN (1, 2, 5)', name=op.f('ck_simulation_state_simulation_speed_allowed')),
    sa.CheckConstraint('total_events_generated >= 0', name=op.f('ck_simulation_state_simulation_event_count_nonnegative')),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_simulation_state_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_simulation_state'))
    )
    op.create_index(op.f('ix_simulation_state_merchant_id'), 'simulation_state', ['merchant_id'], unique=True)
    op.create_table('tax_records',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('reference_type', sa.Enum('payment_processing_fee', 'merchant_sale', 'invoice', name='tax_reference_type'), nullable=False),
    sa.Column('reference_id', sa.String(length=80), nullable=False),
    sa.Column('taxable_amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('cgst_paise', sa.BigInteger(), nullable=False),
    sa.Column('sgst_paise', sa.BigInteger(), nullable=False),
    sa.Column('igst_paise', sa.BigInteger(), nullable=False),
    sa.Column('total_tax_paise', sa.BigInteger(), nullable=False),
    sa.Column('tax_period', sa.String(length=7), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('cgst_paise >= 0', name=op.f('ck_tax_records_tax_record_cgst_nonnegative')),
    sa.CheckConstraint('igst_paise >= 0', name=op.f('ck_tax_records_tax_record_igst_nonnegative')),
    sa.CheckConstraint('sgst_paise >= 0', name=op.f('ck_tax_records_tax_record_sgst_nonnegative')),
    sa.CheckConstraint('taxable_amount_paise >= 0', name=op.f('ck_tax_records_tax_record_taxable_nonnegative')),
    sa.CheckConstraint('total_tax_paise = cgst_paise + sgst_paise + igst_paise', name=op.f('ck_tax_records_tax_record_components_match_total')),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_tax_records_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_tax_records')),
    sa.UniqueConstraint('merchant_id', 'reference_type', 'reference_id', name='uq_tax_records_reference')
    )
    op.create_index(op.f('ix_tax_records_merchant_id'), 'tax_records', ['merchant_id'], unique=False)
    op.create_index('ix_tax_records_merchant_period', 'tax_records', ['merchant_id', 'tax_period'], unique=False)
    op.create_index('ix_tax_records_merchant_type_period', 'tax_records', ['merchant_id', 'reference_type', 'tax_period'], unique=False)
    op.create_table('transactions',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('payment_id', sa.String(length=80), nullable=False),
    sa.Column('order_id', sa.String(length=80), nullable=False),
    sa.Column('customer_reference', sa.String(length=120), nullable=False),
    sa.Column('amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('currency', sa.String(length=3), nullable=False),
    sa.Column('payment_method', sa.Enum('UPI', 'Credit Card', 'Debit Card', 'Net Banking', 'Wallet', name='payment_method'), nullable=False),
    sa.Column('payment_status', sa.Enum('Created', 'Authorized', 'Captured', 'Failed', 'Partially Refunded', 'Refunded', name='payment_status'), nullable=False),
    sa.Column('fee_paise', sa.BigInteger(), nullable=False),
    sa.Column('gst_paise', sa.BigInteger(), nullable=False),
    sa.Column('captured_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('data_source', sa.Enum('synthetic', 'seeded', 'import', 'simulation', name='data_source'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('amount_paise >= 0', name=op.f('ck_transactions_transaction_amount_nonnegative')),
    sa.CheckConstraint('fee_paise >= 0', name=op.f('ck_transactions_transaction_fee_nonnegative')),
    sa.CheckConstraint('gst_paise >= 0', name=op.f('ck_transactions_transaction_gst_nonnegative')),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_transactions_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_transactions')),
    sa.UniqueConstraint('id', 'merchant_id', name='uq_transactions_id_merchant'),
    sa.UniqueConstraint('merchant_id', 'payment_id', name='uq_transactions_merchant_payment')
    )
    op.create_index('ix_transactions_merchant_created', 'transactions', ['merchant_id', 'created_at'], unique=False)
    op.create_index(op.f('ix_transactions_merchant_id'), 'transactions', ['merchant_id'], unique=False)
    op.create_index('ix_transactions_merchant_method', 'transactions', ['merchant_id', 'payment_method'], unique=False)
    op.create_index('ix_transactions_merchant_status', 'transactions', ['merchant_id', 'payment_status'], unique=False)
    op.create_index('ix_transactions_merchant_status_created', 'transactions', ['merchant_id', 'payment_status', 'created_at'], unique=False)
    op.create_index(op.f('ix_transactions_order_id'), 'transactions', ['order_id'], unique=False)
    op.create_table('users',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('full_name', sa.String(length=160), nullable=False),
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('role', sa.String(length=32), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_users_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    sa.UniqueConstraint('id', 'merchant_id', name='uq_users_id_merchant'),
    sa.UniqueConstraint('merchant_id', 'email', name='uq_users_merchant_email')
    )
    op.create_index(op.f('ix_users_merchant_id'), 'users', ['merchant_id'], unique=False)
    op.create_table('ai_conversations',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=True),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_ai_conversations_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['user_id', 'merchant_id'], ['users.id', 'users.merchant_id'], name='fk_ai_conversations_user_merchant'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ai_conversations')),
    sa.UniqueConstraint('id', 'merchant_id', name='uq_ai_conversations_id_merchant')
    )
    op.create_index(op.f('ix_ai_conversations_merchant_id'), 'ai_conversations', ['merchant_id'], unique=False)
    op.create_index('ix_ai_conversations_merchant_updated', 'ai_conversations', ['merchant_id', 'updated_at'], unique=False)
    op.create_table('document_chunks',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('document_id', sa.String(length=36), nullable=False),
    sa.Column('page_number', sa.Integer(), nullable=False),
    sa.Column('chunk_index', sa.Integer(), nullable=False),
    sa.Column('content', sa.Text(), nullable=False),
    sa.Column('source_metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('embedding_model', sa.String(length=80), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('chunk_index >= 0', name=op.f('ck_document_chunks_document_chunk_index_nonnegative')),
    sa.CheckConstraint('page_number > 0', name=op.f('ck_document_chunks_document_chunk_page_positive')),
    sa.ForeignKeyConstraint(['document_id', 'merchant_id'], ['documents.id', 'documents.merchant_id'], name='fk_document_chunks_document_merchant'),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_document_chunks_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_document_chunks')),
    sa.UniqueConstraint('id', 'merchant_id', name='uq_document_chunks_id_merchant'),
    sa.UniqueConstraint('merchant_id', 'document_id', 'page_number', 'chunk_index', name='uq_document_chunks_location')
    )
    op.create_index('ix_document_chunks_document', 'document_chunks', ['document_id', 'chunk_index'], unique=False)
    op.create_index(op.f('ix_document_chunks_merchant_id'), 'document_chunks', ['merchant_id'], unique=False)
    op.create_table('invoice_items',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('invoice_id', sa.String(length=36), nullable=False),
    sa.Column('description', sa.String(length=300), nullable=False),
    sa.Column('quantity', sa.Integer(), nullable=False),
    sa.Column('unit_price_paise', sa.BigInteger(), nullable=False),
    sa.Column('tax_amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('total_amount_paise', sa.BigInteger(), nullable=False),
    sa.CheckConstraint('quantity > 0', name=op.f('ck_invoice_items_invoice_item_quantity_positive')),
    sa.CheckConstraint('tax_amount_paise >= 0', name=op.f('ck_invoice_items_invoice_item_tax_nonnegative')),
    sa.CheckConstraint('total_amount_paise = quantity * unit_price_paise + tax_amount_paise', name=op.f('ck_invoice_items_invoice_item_total_matches_components')),
    sa.CheckConstraint('unit_price_paise >= 0', name=op.f('ck_invoice_items_invoice_item_price_nonnegative')),
    sa.ForeignKeyConstraint(['invoice_id', 'merchant_id'], ['invoices.id', 'invoices.merchant_id'], name='fk_invoice_items_invoice_merchant'),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_invoice_items_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_invoice_items'))
    )
    op.create_index('ix_invoice_items_invoice', 'invoice_items', ['invoice_id', 'id'], unique=False)
    op.create_index(op.f('ix_invoice_items_merchant_id'), 'invoice_items', ['merchant_id'], unique=False)
    op.create_table('reconciliation_items',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('reconciliation_run_id', sa.String(length=36), nullable=False),
    sa.Column('settlement_id', sa.String(length=36), nullable=False),
    sa.Column('expected_amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('actual_amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('difference_paise', sa.BigInteger(), nullable=False),
    sa.Column('reconciliation_status', sa.Enum('matched', 'discrepancy', 'missing', 'ignored', name='reconciliation_status'), nullable=False),
    sa.Column('explanation', sa.Text(), nullable=True),
    sa.CheckConstraint('difference_paise = actual_amount_paise - expected_amount_paise', name=op.f('ck_reconciliation_items_reconciliation_item_difference_matches')),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_reconciliation_items_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['reconciliation_run_id', 'merchant_id'], ['reconciliation_runs.id', 'reconciliation_runs.merchant_id'], name='fk_reconciliation_items_run_merchant'),
    sa.ForeignKeyConstraint(['settlement_id', 'merchant_id'], ['settlements.id', 'settlements.merchant_id'], name='fk_reconciliation_items_settlement_merchant'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_reconciliation_items')),
    sa.UniqueConstraint('merchant_id', 'reconciliation_run_id', 'settlement_id', name='uq_reconciliation_items_settlement')
    )
    op.create_index(op.f('ix_reconciliation_items_merchant_id'), 'reconciliation_items', ['merchant_id'], unique=False)
    op.create_index('ix_reconciliation_items_run', 'reconciliation_items', ['reconciliation_run_id', 'id'], unique=False)
    op.create_table('refunds',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('transaction_id', sa.String(length=36), nullable=False),
    sa.Column('refund_reference', sa.String(length=80), nullable=False),
    sa.Column('amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('refund_status', sa.Enum('pending', 'processed', 'failed', name='refund_status'), nullable=False),
    sa.Column('refund_reason', sa.String(length=300), nullable=False),
    sa.Column('initiated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('processed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('data_source', sa.Enum('synthetic', 'seeded', 'import', 'simulation', name='data_source'), nullable=False),
    sa.CheckConstraint('amount_paise > 0', name=op.f('ck_refunds_refund_amount_positive')),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_refunds_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['transaction_id', 'merchant_id'], ['transactions.id', 'transactions.merchant_id'], name='fk_refunds_transaction_merchant'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_refunds')),
    sa.UniqueConstraint('id', 'merchant_id', name='uq_refunds_id_merchant'),
    sa.UniqueConstraint('merchant_id', 'refund_reference', name='uq_refunds_merchant_reference')
    )
    op.create_index('ix_refunds_merchant_created', 'refunds', ['merchant_id', 'created_at'], unique=False)
    op.create_index(op.f('ix_refunds_merchant_id'), 'refunds', ['merchant_id'], unique=False)
    op.create_index('ix_refunds_merchant_status', 'refunds', ['merchant_id', 'refund_status'], unique=False)
    op.create_index('ix_refunds_transaction', 'refunds', ['transaction_id', 'created_at'], unique=False)
    op.create_table('settlement_adjustments',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('settlement_id', sa.String(length=36), nullable=False),
    sa.Column('adjustment_type', sa.Enum('chargeback', 'fee_correction', 'rounding', 'hold', 'release', 'other', name='adjustment_type'), nullable=False),
    sa.Column('signed_amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('reason', sa.String(length=300), nullable=False),
    sa.Column('reference', sa.String(length=120), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_settlement_adjustments_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['settlement_id', 'merchant_id'], ['settlements.id', 'settlements.merchant_id'], name='fk_settlement_adjustments_settlement_merchant'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_settlement_adjustments'))
    )
    op.create_index(op.f('ix_settlement_adjustments_merchant_id'), 'settlement_adjustments', ['merchant_id'], unique=False)
    op.create_index('ix_settlement_adjustments_settlement', 'settlement_adjustments', ['settlement_id', 'created_at'], unique=False)
    op.create_table('settlement_items',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('settlement_id', sa.String(length=36), nullable=False),
    sa.Column('transaction_id', sa.String(length=36), nullable=False),
    sa.Column('amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('fee_paise', sa.BigInteger(), nullable=False),
    sa.Column('gst_paise', sa.BigInteger(), nullable=False),
    sa.Column('refund_paise', sa.BigInteger(), nullable=False),
    sa.Column('net_amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('amount_paise >= 0', name=op.f('ck_settlement_items_settlement_item_amount_nonnegative')),
    sa.CheckConstraint('fee_paise >= 0', name=op.f('ck_settlement_items_settlement_item_fee_nonnegative')),
    sa.CheckConstraint('gst_paise >= 0', name=op.f('ck_settlement_items_settlement_item_gst_nonnegative')),
    sa.CheckConstraint('refund_paise >= 0', name=op.f('ck_settlement_items_settlement_item_refund_nonnegative')),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_settlement_items_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['settlement_id', 'merchant_id'], ['settlements.id', 'settlements.merchant_id'], name='fk_settlement_items_settlement_merchant'),
    sa.ForeignKeyConstraint(['transaction_id', 'merchant_id'], ['transactions.id', 'transactions.merchant_id'], name='fk_settlement_items_transaction_merchant'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_settlement_items')),
    sa.UniqueConstraint('merchant_id', 'settlement_id', 'transaction_id', name='uq_settlement_items_allocation')
    )
    op.create_index(op.f('ix_settlement_items_merchant_id'), 'settlement_items', ['merchant_id'], unique=False)
    op.create_index('ix_settlement_items_settlement', 'settlement_items', ['settlement_id', 'created_at'], unique=False)
    op.create_table('ai_messages',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('conversation_id', sa.String(length=36), nullable=False),
    sa.Column('role', sa.Enum('user', 'assistant', 'system', name='conversation_role'), nullable=False),
    sa.Column('content', sa.Text(), nullable=False),
    sa.Column('verification_status', sa.Enum('unverified', 'verified', 'not_applicable', name='verification_status'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['conversation_id', 'merchant_id'], ['ai_conversations.id', 'ai_conversations.merchant_id'], name='fk_ai_messages_conversation_merchant'),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_ai_messages_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ai_messages')),
    sa.UniqueConstraint('id', 'merchant_id', name='uq_ai_messages_id_merchant')
    )
    op.create_index('ix_ai_messages_conversation', 'ai_messages', ['conversation_id', 'created_at'], unique=False)
    op.create_index(op.f('ix_ai_messages_merchant_id'), 'ai_messages', ['merchant_id'], unique=False)
    op.create_table('ai_citations',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('merchant_id', sa.String(length=36), nullable=False),
    sa.Column('message_id', sa.String(length=36), nullable=False),
    sa.Column('document_id', sa.String(length=36), nullable=True),
    sa.Column('document_chunk_id', sa.String(length=36), nullable=True),
    sa.Column('page_number', sa.Integer(), nullable=True),
    sa.Column('source_reference', sa.String(length=300), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['document_chunk_id', 'merchant_id'], ['document_chunks.id', 'document_chunks.merchant_id'], name='fk_ai_citations_chunk_merchant'),
    sa.ForeignKeyConstraint(['document_id', 'merchant_id'], ['documents.id', 'documents.merchant_id'], name='fk_ai_citations_document_merchant'),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_ai_citations_merchant_id_merchants'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['message_id', 'merchant_id'], ['ai_messages.id', 'ai_messages.merchant_id'], name='fk_ai_citations_message_merchant'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ai_citations'))
    )
    op.create_index(op.f('ix_ai_citations_merchant_id'), 'ai_citations', ['merchant_id'], unique=False)
    op.create_index('ix_ai_citations_message', 'ai_citations', ['message_id', 'created_at'], unique=False)
    op.add_column('event_outbox', sa.Column('entity_id', sa.String(length=64), nullable=False))
    op.add_column('event_outbox', sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False))
    op.drop_constraint(op.f('uq_event_outbox_event_id'), 'event_outbox', type_='unique')
    op.create_index('ix_event_outbox_merchant_created', 'event_outbox', ['merchant_id', 'created_at'], unique=False)
    op.create_index('ix_event_outbox_unpublished', 'event_outbox', ['merchant_id', 'published_at', 'created_at'], unique=False)
    op.create_foreign_key(op.f('fk_event_outbox_merchant_id_merchants'), 'event_outbox', 'merchants', ['merchant_id'], ['id'], ondelete='RESTRICT')
    op.create_index('ix_financial_events_merchant_type_occurred', 'financial_events', ['merchant_id', 'event_type', 'occurred_at'], unique=False)
    op.drop_constraint(op.f('fk_financial_events_merchant_id_merchants'), 'financial_events', type_='foreignkey')
    op.create_foreign_key(op.f('fk_financial_events_merchant_id_merchants'), 'financial_events', 'merchants', ['merchant_id'], ['id'], ondelete='RESTRICT')
    op.add_column('merchants', sa.Column('merchant_code', sa.String(length=64), nullable=False))
    op.add_column('merchants', sa.Column('business_name', sa.String(length=200), nullable=False))
    op.add_column('merchants', sa.Column('business_category', sa.String(length=80), nullable=False))
    op.add_column('merchants', sa.Column('email', sa.String(length=255), nullable=False))
    op.add_column('merchants', sa.Column('currency', sa.String(length=3), nullable=False))
    op.add_column('merchants', sa.Column('timezone', sa.String(length=64), nullable=False))
    op.add_column('merchants', sa.Column('status', sa.Enum('active', 'suspended', 'inactive', name='merchant_status'), nullable=False))
    op.add_column('merchants', sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))
    op.drop_constraint(op.f('uq_merchants_slug'), 'merchants', type_='unique')
    op.create_index(op.f('ix_merchants_merchant_code'), 'merchants', ['merchant_code'], unique=True)
    op.create_index(op.f('ix_merchants_status'), 'merchants', ['status'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_merchants_status'), table_name='merchants')
    op.drop_index(op.f('ix_merchants_merchant_code'), table_name='merchants')
    op.create_unique_constraint(op.f('uq_merchants_slug'), 'merchants', ['slug'], postgresql_nulls_not_distinct=False)
    op.drop_column('merchants', 'updated_at')
    op.drop_column('merchants', 'status')
    op.drop_column('merchants', 'timezone')
    op.drop_column('merchants', 'currency')
    op.drop_column('merchants', 'email')
    op.drop_column('merchants', 'business_category')
    op.drop_column('merchants', 'business_name')
    op.drop_column('merchants', 'merchant_code')
    op.drop_constraint(op.f('fk_financial_events_merchant_id_merchants'), 'financial_events', type_='foreignkey')
    op.create_foreign_key(op.f('fk_financial_events_merchant_id_merchants'), 'financial_events', 'merchants', ['merchant_id'], ['id'])
    op.drop_index('ix_financial_events_merchant_type_occurred', table_name='financial_events')
    op.drop_constraint(op.f('fk_event_outbox_merchant_id_merchants'), 'event_outbox', type_='foreignkey')
    op.drop_index('ix_event_outbox_unpublished', table_name='event_outbox')
    op.drop_index('ix_event_outbox_merchant_created', table_name='event_outbox')
    op.create_unique_constraint(op.f('uq_event_outbox_event_id'), 'event_outbox', ['event_id'], postgresql_nulls_not_distinct=False)
    op.drop_column('event_outbox', 'occurred_at')
    op.drop_column('event_outbox', 'entity_id')
    op.drop_index('ix_ai_citations_message', table_name='ai_citations')
    op.drop_index(op.f('ix_ai_citations_merchant_id'), table_name='ai_citations')
    op.drop_table('ai_citations')
    op.drop_index(op.f('ix_ai_messages_merchant_id'), table_name='ai_messages')
    op.drop_index('ix_ai_messages_conversation', table_name='ai_messages')
    op.drop_table('ai_messages')
    op.drop_index('ix_settlement_items_settlement', table_name='settlement_items')
    op.drop_index(op.f('ix_settlement_items_merchant_id'), table_name='settlement_items')
    op.drop_table('settlement_items')
    op.drop_index('ix_settlement_adjustments_settlement', table_name='settlement_adjustments')
    op.drop_index(op.f('ix_settlement_adjustments_merchant_id'), table_name='settlement_adjustments')
    op.drop_table('settlement_adjustments')
    op.drop_index('ix_refunds_transaction', table_name='refunds')
    op.drop_index('ix_refunds_merchant_status', table_name='refunds')
    op.drop_index(op.f('ix_refunds_merchant_id'), table_name='refunds')
    op.drop_index('ix_refunds_merchant_created', table_name='refunds')
    op.drop_table('refunds')
    op.drop_index('ix_reconciliation_items_run', table_name='reconciliation_items')
    op.drop_index(op.f('ix_reconciliation_items_merchant_id'), table_name='reconciliation_items')
    op.drop_table('reconciliation_items')
    op.drop_index(op.f('ix_invoice_items_merchant_id'), table_name='invoice_items')
    op.drop_index('ix_invoice_items_invoice', table_name='invoice_items')
    op.drop_table('invoice_items')
    op.drop_index(op.f('ix_document_chunks_merchant_id'), table_name='document_chunks')
    op.drop_index('ix_document_chunks_document', table_name='document_chunks')
    op.drop_table('document_chunks')
    op.drop_index('ix_ai_conversations_merchant_updated', table_name='ai_conversations')
    op.drop_index(op.f('ix_ai_conversations_merchant_id'), table_name='ai_conversations')
    op.drop_table('ai_conversations')
    op.drop_index(op.f('ix_users_merchant_id'), table_name='users')
    op.drop_table('users')
    op.drop_index(op.f('ix_transactions_order_id'), table_name='transactions')
    op.drop_index('ix_transactions_merchant_status_created', table_name='transactions')
    op.drop_index('ix_transactions_merchant_status', table_name='transactions')
    op.drop_index('ix_transactions_merchant_method', table_name='transactions')
    op.drop_index(op.f('ix_transactions_merchant_id'), table_name='transactions')
    op.drop_index('ix_transactions_merchant_created', table_name='transactions')
    op.drop_table('transactions')
    op.drop_index('ix_tax_records_merchant_type_period', table_name='tax_records')
    op.drop_index('ix_tax_records_merchant_period', table_name='tax_records')
    op.drop_index(op.f('ix_tax_records_merchant_id'), table_name='tax_records')
    op.drop_table('tax_records')
    op.drop_index(op.f('ix_simulation_state_merchant_id'), table_name='simulation_state')
    op.drop_table('simulation_state')
    op.drop_index('ix_settlements_merchant_status_date', table_name='settlements')
    op.drop_index('ix_settlements_merchant_status', table_name='settlements')
    op.drop_index(op.f('ix_settlements_merchant_id'), table_name='settlements')
    op.drop_index('ix_settlements_merchant_date', table_name='settlements')
    op.drop_table('settlements')
    op.drop_index('ix_reports_merchant_status', table_name='reports')
    op.drop_index(op.f('ix_reports_merchant_id'), table_name='reports')
    op.drop_index('ix_reports_merchant_created', table_name='reports')
    op.drop_table('reports')
    op.drop_index('ix_reconciliation_runs_merchant_status', table_name='reconciliation_runs')
    op.drop_index('ix_reconciliation_runs_merchant_period', table_name='reconciliation_runs')
    op.drop_index(op.f('ix_reconciliation_runs_merchant_id'), table_name='reconciliation_runs')
    op.drop_table('reconciliation_runs')
    op.drop_index(op.f('ix_merchant_settings_merchant_id'), table_name='merchant_settings')
    op.drop_table('merchant_settings')
    op.drop_index('ix_invoices_merchant_status_issued', table_name='invoices')
    op.drop_index('ix_invoices_merchant_status', table_name='invoices')
    op.drop_index('ix_invoices_merchant_issued', table_name='invoices')
    op.drop_index(op.f('ix_invoices_merchant_id'), table_name='invoices')
    op.drop_table('invoices')
    op.drop_index('ix_documents_merchant_uploaded', table_name='documents')
    op.drop_index('ix_documents_merchant_type', table_name='documents')
    op.drop_index(op.f('ix_documents_merchant_id'), table_name='documents')
    op.drop_table('documents')
    op.drop_index('ix_alerts_merchant_status_created', table_name='alerts')
    op.drop_index('ix_alerts_merchant_status', table_name='alerts')
    op.drop_index(op.f('ix_alerts_merchant_id'), table_name='alerts')
    op.drop_index('ix_alerts_merchant_created', table_name='alerts')
    op.drop_table('alerts')
    sa.Enum('active', 'suspended', 'inactive', name='merchant_status').drop(op.get_bind(), checkfirst=True)
