from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True)
class MerchantSpec:
    id: str
    name: str
    slug: str
    merchant_code: str
    business_name: str
    business_category: str
    email: str
    transaction_count: int
    settlement_count: int
    refund_count: int
    invoice_count: int
    adjustment_count: int
    anomaly_count: int
    alert_count: int
    document_count: int


DEMO_MERCHANT_ID = "merchant_finsight_demo"
SEED = 20261124
DEFAULT_SEED = SEED
RUN_KEY = "finsight-phase03-v1"
GENERATED_ID_PREFIX = "gen-"

MERCHANT_SPECS: tuple[MerchantSpec, ...] = (
    MerchantSpec(
        id=DEMO_MERCHANT_ID,
        name="Northstar Retail",
        slug="northstar-retail",
        merchant_code="NSR-48219",
        business_name="Northstar Retail Private Limited",
        business_category="Retail Commerce",
        email="demo@finsight.local",
        transaction_count=12_000,
        settlement_count=200,
        refund_count=720,
        invoice_count=800,
        adjustment_count=50,
        anomaly_count=40,
        alert_count=60,
        document_count=10,
    ),
    MerchantSpec(
        id="merchant_gen_aurora",
        name="Aurora Lifestyle",
        slug="aurora-lifestyle",
        merchant_code="AUR-71532",
        business_name="Aurora Lifestyle LLP",
        business_category="Fashion & Lifestyle",
        email="ops@aurora.example",
        transaction_count=3_250,
        settlement_count=75,
        refund_count=195,
        invoice_count=300,
        adjustment_count=25,
        anomaly_count=15,
        alert_count=22,
        document_count=10,
    ),
    MerchantSpec(
        id="merchant_gen_harbor",
        name="Harbor Foods",
        slug="harbor-foods",
        merchant_code="HBR-30841",
        business_name="Harbor Foods Private Limited",
        business_category="Food & Beverage",
        email="finance@harbor.example",
        transaction_count=3_250,
        settlement_count=75,
        refund_count=195,
        invoice_count=300,
        adjustment_count=25,
        anomaly_count=15,
        alert_count=22,
        document_count=10,
    ),
    MerchantSpec(
        id="merchant_gen_summit",
        name="Summit Electronics",
        slug="summit-electronics",
        merchant_code="SMT-90217",
        business_name="Summit Electronics Private Limited",
        business_category="Electronics",
        email="accounts@summit.example",
        transaction_count=3_250,
        settlement_count=75,
        refund_count=195,
        invoice_count=300,
        adjustment_count=25,
        anomaly_count=15,
        alert_count=23,
        document_count=10,
    ),
    MerchantSpec(
        id="merchant_gen_verdant",
        name="Verdant Home",
        slug="verdant-home",
        merchant_code="VRD-46108",
        business_name="Verdant Home Interiors",
        business_category="Home & Interiors",
        email="billing@verdant.example",
        transaction_count=3_250,
        settlement_count=75,
        refund_count=195,
        invoice_count=300,
        adjustment_count=25,
        anomaly_count=15,
        alert_count=23,
        document_count=10,
    ),
)

CUSTOMERS = (
    "Ananya Sharma", "Rohan Mehta", "Priya Nair", "Arjun Reddy", "Neha Gupta",
    "Vikram Iyer", "Meera Joshi", "Kabir Shah", "Ishita Rao", "Devansh Sethi",
    "Kavya Menon", "Aarav Kapoor", "Riya Banerjee", "Nikhil Desai", "Sana Qureshi",
)

REFUND_REASONS = (
    "Customer requested cancellation",
    "Order item out of stock",
    "Duplicate payment reversed",
    "Quality issue reported",
    "Delivery address correction",
)

INVOICE_ITEMS = (
    "Monthly commerce subscription",
    "Settlement intelligence add-on",
    "Tax reconciliation pack",
    "Priority support retainer",
    "Document vault storage",
)

ANOMALY_TYPES = (
    "settlement_shortfall",
    "fee_variance",
    "refund_spike",
    "duplicate_payment",
    "stale_pending_payment",
    "gst_variance",
)


def default_anchor() -> datetime:
    now = datetime.now(timezone.utc)
    return now.replace(hour=12, minute=0, second=0, microsecond=0)


def day_start(moment: datetime, days_back: int = 0) -> datetime:
    return (moment - timedelta(days=days_back)).replace(hour=0, minute=0, second=0, microsecond=0)

CLOUD_RUN_KEY = "finsight-cloud-reduced-v1"
CLOUD_SPECS = (
    MerchantSpec(
        id=DEMO_MERCHANT_ID, name="Northstar Retail", slug="northstar-retail",
        merchant_code="NSR-48219", business_name="Northstar Retail Private Limited",
        business_category="Retail Commerce", email="demo@finsight.local",
        transaction_count=8_000, settlement_count=160, refund_count=480,
        invoice_count=600, adjustment_count=40, anomaly_count=30,
        alert_count=45, document_count=10,
    ),
)
