from enum import StrEnum


class MerchantStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    INACTIVE = "inactive"


class UserRole(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    ANALYST = "analyst"
    VIEWER = "viewer"


class PaymentMethod(StrEnum):
    UPI = "UPI"
    CREDIT_CARD = "Credit Card"
    DEBIT_CARD = "Debit Card"
    NET_BANKING = "Net Banking"
    WALLET = "Wallet"


class PaymentStatus(StrEnum):
    CREATED = "Created"
    AUTHORIZED = "Authorized"
    CAPTURED = "Captured"
    FAILED = "Failed"
    PARTIALLY_REFUNDED = "Partially Refunded"
    REFUNDED = "Refunded"


class DataSource(StrEnum):
    SYNTHETIC = "synthetic"
    SEEDED = "seeded"
    IMPORT = "import"
    SIMULATION = "simulation"


class SettlementStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class AdjustmentType(StrEnum):
    CHARGEBACK = "chargeback"
    FEE_CORRECTION = "fee_correction"
    ROUNDING = "rounding"
    HOLD = "hold"
    RELEASE = "release"
    OTHER = "other"


class RefundStatus(StrEnum):
    PENDING = "pending"
    PROCESSED = "processed"
    FAILED = "failed"


class InvoiceStatus(StrEnum):
    DRAFT = "draft"
    SENT = "sent"
    PAID = "paid"
    OVERDUE = "overdue"
    CANCELLED = "cancelled"


class TaxReferenceType(StrEnum):
    PAYMENT_PROCESSING_FEE = "payment_processing_fee"
    MERCHANT_SALE = "merchant_sale"
    INVOICE = "invoice"


class DocumentType(StrEnum):
    SETTLEMENT_REPORT = "settlement_report"
    INVOICE = "invoice"
    GST_STATEMENT = "gst_statement"
    BANK_STATEMENT = "bank_statement"
    NOTICE = "notice"


class DocumentProcessingStatus(StrEnum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    PROCESSED = "processed"
    FAILED = "failed"


class ReconciliationRunStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ReconciliationStatus(StrEnum):
    MATCHED = "matched"
    PARTIALLY_MATCHED = "partially_matched"
    UNMATCHED = "unmatched"
    SHORTFALL = "shortfall"
    EXCESS_PAYOUT = "excess_payout"
    MISSING_EVIDENCE = "missing_evidence"
    PENDING_SETTLEMENT = "pending_settlement"
    NOT_ELIGIBLE = "not_eligible"
    REQUIRES_REVIEW = "requires_review"
    RESOLVED_INTERNALLY = "resolved_internally"
    DISCREPANCY = "discrepancy"
    MISSING = "missing"
    IGNORED = "ignored"


class AlertType(StrEnum):
    SETTLEMENT_DISCREPANCY = "settlement_discrepancy"
    REFUND_SPIKE = "refund_spike"
    FEE_VARIANCE = "fee_variance"
    GST_DUE = "gst_due"
    PENDING_PAYMENT_AGING = "pending_payment_aging"
    SETTLEMENT_COMPLETED = "settlement_completed"


class AlertSeverity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    DANGER = "danger"


class AlertStatus(StrEnum):
    OPEN = "open"
    MONITORING = "monitoring"
    RESOLVED = "resolved"
    ACKNOWLEDGED = "acknowledged"
    UNDER_REVIEW = "under_review"
    DISMISSED = "dismissed"
    SNOOZED = "snoozed"


class AlertCategory(StrEnum):
    PAYMENTS = "payments"
    SETTLEMENTS = "settlements"
    REFUNDS = "refunds"
    INVOICES = "invoices"
    TAX = "tax"
    REPORTING = "reporting"
    INTEGRITY = "integrity"
    ANOMALY = "anomaly"


class AlertSeverityLevel(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class DetectionMethod(StrEnum):
    RULE = "rule"
    STATISTICAL = "statistical"
    ML = "ml"
    HYBRID = "hybrid"
    MANUAL = "manual"


class RuleOperator(StrEnum):
    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"
    EQ = "eq"


class ReportType(StrEnum):
    SETTLEMENT_SUMMARY = "settlement_summary"
    SALES_SUMMARY = "sales_summary"
    TAX_SUMMARY = "tax_summary"
    REFUND_SUMMARY = "refund_summary"


class ReportStatus(StrEnum):
    PENDING = "pending"
    GENERATING = "generating"
    READY = "ready"
    FAILED = "failed"


class ConversationRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class VerificationStatus(StrEnum):
    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    NOT_APPLICABLE = "not_applicable"


class SimulationStateStatus(StrEnum):
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    PAUSING = "pausing"
    PAUSED = "paused"
    STOPPING = "stopping"
    ERROR = "error"


class SimulationRunStatus(StrEnum):
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    PAUSING = "pausing"
    PAUSED = "paused"
    STOPPING = "stopping"
    ERROR = "error"


class SimulationOperationType(StrEnum):
    CREATE_PAYMENT = "create_payment"
    AUTHORIZE_PAYMENT = "authorize_payment"
    CAPTURE_PAYMENT = "capture_payment"
    FAIL_PAYMENT = "fail_payment"
    CREATE_REFUND = "create_refund"
    PROCESS_REFUND = "process_refund"
    CREATE_SETTLEMENT = "create_settlement"
    PROCESS_SETTLEMENT = "process_settlement"
    CREATE_INVOICE = "create_invoice"
    PAY_INVOICE = "pay_invoice"
    OVERDUE_INVOICE = "overdue_invoice"
    CREATE_ADJUSTMENT = "create_adjustment"
    GENERATE_ANOMALY = "generate_anomaly"


class SimulationOperationStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SimulationWorkerStatus(StrEnum):
    ACTIVE = "active"
    RELEASED = "released"
    STALE = "stale"


PAYMENT_TRANSITIONS: dict[PaymentStatus, frozenset[PaymentStatus]] = {
    PaymentStatus.CREATED: frozenset({PaymentStatus.AUTHORIZED, PaymentStatus.FAILED}),
    PaymentStatus.AUTHORIZED: frozenset({PaymentStatus.CAPTURED, PaymentStatus.FAILED}),
    PaymentStatus.CAPTURED: frozenset({
        PaymentStatus.PARTIALLY_REFUNDED,
        PaymentStatus.REFUNDED,
    }),
    PaymentStatus.PARTIALLY_REFUNDED: frozenset({
        PaymentStatus.PARTIALLY_REFUNDED,
        PaymentStatus.REFUNDED,
    }),
    PaymentStatus.REFUNDED: frozenset(),
    PaymentStatus.FAILED: frozenset(),
}

REFUND_TRANSITIONS: dict[RefundStatus, frozenset[RefundStatus]] = {
    RefundStatus.PENDING: frozenset({RefundStatus.PROCESSED, RefundStatus.FAILED}),
    RefundStatus.PROCESSED: frozenset(),
    RefundStatus.FAILED: frozenset(),
}

SETTLEMENT_TRANSITIONS: dict[SettlementStatus, frozenset[SettlementStatus]] = {
    SettlementStatus.PENDING: frozenset({SettlementStatus.PROCESSING, SettlementStatus.FAILED}),
    SettlementStatus.PROCESSING: frozenset({SettlementStatus.COMPLETED, SettlementStatus.FAILED}),
    SettlementStatus.COMPLETED: frozenset(),
    SettlementStatus.FAILED: frozenset(),
}
