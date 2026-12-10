import { CHART_COLORS } from "@/lib/chart-theme";

export type TransactionStatus = "captured" | "pending" | "failed" | "refunded";
export type PaymentMethod = "UPI" | "Cards" | "Netbanking" | "Wallets" | "EMI";

export type TransactionRecord = {
  id: string;
  orderId: string;
  merchantId: string;
  customer: string;
  amountPaise: number;
  feePaise: number;
  netPaise: number;
  method: PaymentMethod;
  status: TransactionStatus;
  occurredAt: string;
};

export type MonthlyPoint = {
  label: string;
  salesPaise: number;
  refundsPaise: number;
  expectedPayoutPaise: number;
  actualPayoutPaise: number;
};

export type BreakdownItem = {
  label: string;
  amountPaise: number;
  color: string;
};

export type SettlementRecord = {
  id: string;
  merchantId: string;
  utr: string;
  amountPaise: number;
  feePaise: number;
  refundPaise: number;
  adjustmentPaise: number;
  netPaise: number;
  status: "settled" | "processing" | "scheduled";
  date: string;
};

export type InsightRecord = {
  id: string;
  category: "Sales trend" | "Refund trend" | "Unusual deductions" | "Settlement discrepancy";
  severity: "info" | "warning" | "danger";
  title: string;
  detail: string;
  impactPaise: number;
};

export function allocatePaise(totalPaise: number, weights: number[]): number[] {
  const weightSum = weights.reduce((sum, weight) => sum + weight, 0);
  if (weights.length === 0 || weightSum <= 0 || weights.some((weight) => weight <= 0)) {
    throw new Error("Allocation weights must be positive integers.");
  }

  const total = BigInt(totalPaise);
  const divisor = BigInt(weightSum);
  const base = total / divisor;
  const remainder = total % divisor;
  const scaled = weights.map((weight) => remainder * BigInt(weight));
  const allocations = weights.map((weight, index) => base * BigInt(weight) + scaled[index] / divisor);
  const extra = scaled.map((value, index) => ({
    index,
    modulo: value % divisor,
  }));
  extra.sort((a, b) => (a.modulo === b.modulo ? a.index - b.index : Number(b.modulo - a.modulo)));

  const distributed = Number(total - allocations.reduce((sum, value) => sum + value, 0n));
  for (let index = 0; index < distributed; index += 1) {
    allocations[extra[index].index] += 1n;
  }

  return allocations.map((value) => Number(value));
}

export const DEMO_MERCHANT_ID = "merchant_finsight_demo";

export const GROSS_SALES_PAISE = 4_875_000_000;
export const REFUNDS_PAISE = 184_200_000;
export const FEES_PAISE = 76_480_000;
export const ADJUSTMENTS_PAISE = 2_450_000;
export const NET_PAYOUT_PAISE = GROSS_SALES_PAISE - REFUNDS_PAISE - FEES_PAISE + ADJUSTMENTS_PAISE;

const MONTH_LABELS = ["Dec '25", "Jan '26", "Feb '26", "Mar '26", "Apr '26", "May '26", "Jun '26", "Jul '26", "Aug '26", "Sep '26", "Oct '26", "Nov '26"];
const SALES_WEIGHTS = [68, 72, 79, 75, 84, 88, 92, 87, 96, 101, 108, 115];
const REFUND_WEIGHTS = [12, 10, 14, 11, 13, 15, 17, 12, 16, 19, 21, 24];

const monthlySales = allocatePaise(GROSS_SALES_PAISE, SALES_WEIGHTS);
const monthlyRefunds = allocatePaise(REFUNDS_PAISE, REFUND_WEIGHTS);
const monthlyAdjustments = allocatePaise(ADJUSTMENTS_PAISE, SALES_WEIGHTS);
const monthlyActualPayout = allocatePaise(NET_PAYOUT_PAISE, SALES_WEIGHTS);

export const MONTHLY_DATA: MonthlyPoint[] = MONTH_LABELS.map((label, index) => ({
  label,
  salesPaise: monthlySales[index],
  refundsPaise: monthlyRefunds[index],
  actualPayoutPaise: monthlyActualPayout[index],
  expectedPayoutPaise: monthlyActualPayout[index] - monthlyAdjustments[index],
}));

export const PAYMENT_METHOD_BREAKDOWN: BreakdownItem[] = [
  { label: "UPI", amountPaise: 2_248_500_000, color: CHART_COLORS.primary },
  { label: "Cards", amountPaise: 1_402_800_000, color: CHART_COLORS.accent },
  { label: "Netbanking", amountPaise: 584_900_000, color: CHART_COLORS.cyan },
  { label: "Wallets", amountPaise: 391_200_000, color: CHART_COLORS.warning },
  { label: "EMI", amountPaise: 247_600_000, color: CHART_COLORS.neutral },
];

export const FEE_BREAKDOWN: BreakdownItem[] = [
  { label: "Gateway fees", amountPaise: 42_180_000, color: CHART_COLORS.primary },
  { label: "Payment method fees", amountPaise: 21_740_000, color: CHART_COLORS.accent },
  { label: "GST on fees", amountPaise: 9_180_000, color: CHART_COLORS.warning },
  { label: "Other charges", amountPaise: 3_380_000, color: CHART_COLORS.neutral },
];

export const SETTLEMENT_BREAKDOWN: BreakdownItem[] = [
  { label: "Settled", amountPaise: 3_842_610_000, color: CHART_COLORS.success },
  { label: "Processing", amountPaise: 512_940_000, color: CHART_COLORS.primary },
  { label: "Scheduled", amountPaise: 261_220_000, color: CHART_COLORS.neutral },
];

export const RECENT_TRANSACTIONS: TransactionRecord[] = [
  {
    id: "pay_20261124_0008",
    orderId: "ORD-10482",
    merchantId: DEMO_MERCHANT_ID,
    customer: "Ananya Sharma",
    amountPaise: 248_900,
    feePaise: 4_821,
    netPaise: 244_079,
    method: "UPI",
    status: "captured",
    occurredAt: "2026-11-24T09:42:18Z",
  },
  {
    id: "pay_20261124_0007",
    orderId: "ORD-10481",
    merchantId: DEMO_MERCHANT_ID,
    customer: "Rahul Mehta",
    amountPaise: 189_500,
    feePaise: 5_685,
    netPaise: 183_815,
    method: "Cards",
    status: "captured",
    occurredAt: "2026-11-24T09:38:04Z",
  },
  {
    id: "pay_20261124_0006",
    orderId: "ORD-10480",
    merchantId: DEMO_MERCHANT_ID,
    customer: "Meera Iyer",
    amountPaise: 92_000,
    feePaise: 1_840,
    netPaise: 90_160,
    method: "Netbanking",
    status: "pending",
    occurredAt: "2026-11-24T09:31:47Z",
  },
  {
    id: "pay_20261124_0005",
    orderId: "ORD-10479",
    merchantId: DEMO_MERCHANT_ID,
    customer: "Vikram Rao",
    amountPaise: 415_000,
    feePaise: 12_450,
    netPaise: 402_550,
    method: "EMI",
    status: "captured",
    occurredAt: "2026-11-24T09:24:12Z",
  },
  {
    id: "pay_20261124_0004",
    orderId: "ORD-10478",
    merchantId: DEMO_MERCHANT_ID,
    customer: "Sana Qureshi",
    amountPaise: 64_900,
    feePaise: 0,
    netPaise: 0,
    method: "UPI",
    status: "failed",
    occurredAt: "2026-11-24T09:18:55Z",
  },
  {
    id: "pay_20261124_0003",
    orderId: "ORD-10477",
    merchantId: DEMO_MERCHANT_ID,
    customer: "Karan Bedi",
    amountPaise: 127_500,
    feePaise: 3_825,
    netPaise: 123_675,
    method: "Wallets",
    status: "refunded",
    occurredAt: "2026-11-24T09:12:30Z",
  },
  {
    id: "pay_20261124_0002",
    orderId: "ORD-10476",
    merchantId: DEMO_MERCHANT_ID,
    customer: "Priya Nair",
    amountPaise: 318_000,
    feePaise: 6_360,
    netPaise: 311_640,
    method: "UPI",
    status: "captured",
    occurredAt: "2026-11-24T09:06:11Z",
  },
  {
    id: "pay_20261124_0001",
    orderId: "ORD-10475",
    merchantId: DEMO_MERCHANT_ID,
    customer: "Arjun Kapoor",
    amountPaise: 76_400,
    feePaise: 2_292,
    netPaise: 74_108,
    method: "Cards",
    status: "captured",
    occurredAt: "2026-11-24T08:58:42Z",
  },
];

export const SETTLEMENTS: SettlementRecord[] = [
  {
    id: "settle_20261122",
    merchantId: DEMO_MERCHANT_ID,
    utr: "UTR-48219001122",
    amountPaise: 96_420_000,
    feePaise: 1_812_000,
    refundPaise: 3_240_000,
    adjustmentPaise: 48_000,
    netPaise: 91_416_000,
    status: "settled",
    date: "2026-11-22T18:30:00Z",
  },
  {
    id: "settle_20261121",
    merchantId: DEMO_MERCHANT_ID,
    utr: "UTR-48219001121",
    amountPaise: 88_750_000,
    feePaise: 1_684_000,
    refundPaise: 2_180_000,
    adjustmentPaise: 0,
    netPaise: 84_886_000,
    status: "settled",
    date: "2026-11-21T18:30:00Z",
  },
  {
    id: "settle_20261123",
    merchantId: DEMO_MERCHANT_ID,
    utr: "UTR-48219001123",
    amountPaise: 102_180_000,
    feePaise: 1_942_000,
    refundPaise: 1_860_000,
    adjustmentPaise: 96_000,
    netPaise: 98_474_000,
    status: "processing",
    date: "2026-11-23T18:30:00Z",
  },
  {
    id: "settle_20261124",
    merchantId: DEMO_MERCHANT_ID,
    utr: "UTR-48219001124",
    amountPaise: 74_360_000,
    feePaise: 1_408_000,
    refundPaise: 1_120_000,
    adjustmentPaise: 0,
    netPaise: 71_832_000,
    status: "scheduled",
    date: "2026-11-24T18:30:00Z",
  },
];

export const INSIGHTS: InsightRecord[] = [
  {
    id: "ins_sales",
    category: "Sales trend",
    severity: "info",
    title: "Sales grew 6.5% month over month",
    detail: "November gross sales lead the 12-month fixture. UPI contributes the largest share at 46.1%.",
    impactPaise: 301_000_000,
  },
  {
    id: "ins_refunds",
    category: "Refund trend",
    severity: "warning",
    title: "Refund rate increased in the last quarter",
    detail: "Refunds rose from 16.3% to 21.9% of gross sales across the final three fixture months.",
    impactPaise: 46_500_000,
  },
  {
    id: "ins_deductions",
    category: "Unusual deductions",
    severity: "warning",
    title: "Two settlement adjustments above baseline",
    detail: "Adjustments on 22 and 23 November are higher than the median fixture adjustment.",
    impactPaise: 144_000,
  },
  {
    id: "ins_discrepancy",
    category: "Settlement discrepancy",
    severity: "danger",
    title: "One processing settlement needs reconciliation",
    detail: "Settlement UTR-48219001123 has an adjustment that has not appeared in the expected payout record.",
    impactPaise: 96_000,
  },
];

export type InvoiceRecord = {
  id: string;
  merchantId: string;
  number: string;
  customer: string;
  amountPaise: number;
  taxPaise: number;
  status: "paid" | "sent" | "overdue";
  issuedAt: string;
  dueAt: string;
};

export type RefundRecord = {
  id: string;
  merchantId: string;
  transactionId: string;
  customer: string;
  amountPaise: number;
  reason: string;
  status: "processed" | "pending" | "failed";
  initiatedAt: string;
};

export type TaxRecord = {
  id: string;
  merchantId: string;
  period: string;
  taxablePaise: number;
  gstPaise: number;
  cgstPaise: number;
  sgstPaise: number;
  status: "filed" | "draft" | "due";
  dueAt: string;
};

export type AlertRecord = {
  id: string;
  merchantId: string;
  severity: "warning" | "danger" | "info";
  title: string;
  detail: string;
  status: "open" | "monitoring" | "resolved";
  detectedAt: string;
};

export const INVOICES: InvoiceRecord[] = [
  { id: "inv_0001", merchantId: DEMO_MERCHANT_ID, number: "INV-2026-1182", customer: "Northstar Retail · Online", amountPaise: 12_480_000, taxPaise: 2_246_400, status: "paid", issuedAt: "2026-11-18T04:30:00Z", dueAt: "2026-11-25T18:30:00Z" },
  { id: "inv_0002", merchantId: DEMO_MERCHANT_ID, number: "INV-2026-1181", customer: "Meera Iyer", amountPaise: 3_250_000, taxPaise: 585_000, status: "sent", issuedAt: "2026-11-16T04:30:00Z", dueAt: "2026-11-23T18:30:00Z" },
  { id: "inv_0003", merchantId: DEMO_MERCHANT_ID, number: "INV-2026-1180", customer: "Rahul Mehta", amountPaise: 1_840_000, taxPaise: 331_200, status: "overdue", issuedAt: "2026-11-09T04:30:00Z", dueAt: "2026-11-16T18:30:00Z" },
  { id: "inv_0004", merchantId: DEMO_MERCHANT_ID, number: "INV-2026-1179", customer: "Northstar Retail · POS", amountPaise: 8_960_000, taxPaise: 1_612_800, status: "paid", issuedAt: "2026-11-01T04:30:00Z", dueAt: "2026-11-08T18:30:00Z" },
  { id: "inv_0005", merchantId: DEMO_MERCHANT_ID, number: "INV-2026-1178", customer: "Vikram Rao", amountPaise: 4_150_000, taxPaise: 747_000, status: "paid", issuedAt: "2026-10-24T04:30:00Z", dueAt: "2026-10-31T18:30:00Z" },
  { id: "inv_0006", merchantId: DEMO_MERCHANT_ID, number: "INV-2026-1177", customer: "Sana Qureshi", amountPaise: 649_000, taxPaise: 116_820, status: "sent", issuedAt: "2026-10-18T04:30:00Z", dueAt: "2026-10-25T18:30:00Z" },
];

export const REFUNDS: RefundRecord[] = [
  { id: "ref_0001", merchantId: DEMO_MERCHANT_ID, transactionId: "pay_20261124_0003", customer: "Karan Bedi", amountPaise: 127_500, reason: "Customer request", status: "processed", initiatedAt: "2026-11-24T08:20:00Z" },
  { id: "ref_0002", merchantId: DEMO_MERCHANT_ID, transactionId: "pay_20261123_0018", customer: "Ishita Sen", amountPaise: 84_900, reason: "Duplicate charge", status: "pending", initiatedAt: "2026-11-23T11:45:00Z" },
  { id: "ref_0003", merchantId: DEMO_MERCHANT_ID, transactionId: "pay_20261122_0042", customer: "Nikhil Verma", amountPaise: 312_000, reason: "Product return", status: "processed", initiatedAt: "2026-11-22T07:10:00Z" },
  { id: "ref_0004", merchantId: DEMO_MERCHANT_ID, transactionId: "pay_20261121_0009", customer: "Pooja Nair", amountPaise: 46_500, reason: "Failed delivery", status: "failed", initiatedAt: "2026-11-21T13:25:00Z" },
  { id: "ref_0005", merchantId: DEMO_MERCHANT_ID, transactionId: "pay_20261120_0011", customer: "Dev Patel", amountPaise: 198_000, reason: "Order cancelled", status: "processed", initiatedAt: "2026-11-20T09:05:00Z" },
  { id: "ref_0006", merchantId: DEMO_MERCHANT_ID, transactionId: "pay_20261119_0027", customer: "Aditi Rao", amountPaise: 72_000, reason: "Customer request", status: "processed", initiatedAt: "2026-11-19T15:40:00Z" },
];

export const TAX_RECORDS: TaxRecord[] = [
  { id: "tax_202611", merchantId: DEMO_MERCHANT_ID, period: "Nov 2026", taxablePaise: 402_500_000, gstPaise: 72_450_000, cgstPaise: 36_225_000, sgstPaise: 36_225_000, status: "due", dueAt: "2026-12-20T18:30:00Z" },
  { id: "tax_202610", merchantId: DEMO_MERCHANT_ID, period: "Oct 2026", taxablePaise: 374_200_000, gstPaise: 67_356_000, cgstPaise: 33_678_000, sgstPaise: 33_678_000, status: "draft", dueAt: "2026-11-20T18:30:00Z" },
  { id: "tax_202609", merchantId: DEMO_MERCHANT_ID, period: "Sep 2026", taxablePaise: 348_900_000, gstPaise: 62_802_000, cgstPaise: 31_401_000, sgstPaise: 31_401_000, status: "filed", dueAt: "2026-10-20T18:30:00Z" },
  { id: "tax_202608", merchantId: DEMO_MERCHANT_ID, period: "Aug 2026", taxablePaise: 331_600_000, gstPaise: 59_688_000, cgstPaise: 29_844_000, sgstPaise: 29_844_000, status: "filed", dueAt: "2026-09-20T18:30:00Z" },
  { id: "tax_202607", merchantId: DEMO_MERCHANT_ID, period: "Jul 2026", taxablePaise: 298_400_000, gstPaise: 53_712_000, cgstPaise: 26_856_000, sgstPaise: 26_856_000, status: "filed", dueAt: "2026-08-20T18:30:00Z" },
  { id: "tax_202606", merchantId: DEMO_MERCHANT_ID, period: "Jun 2026", taxablePaise: 284_100_000, gstPaise: 51_138_000, cgstPaise: 25_569_000, sgstPaise: 25_569_000, status: "filed", dueAt: "2026-07-20T18:30:00Z" },
];

export const ALERTS: AlertRecord[] = [
  { id: "alr_0001", merchantId: DEMO_MERCHANT_ID, severity: "danger", title: "Settlement discrepancy", detail: "UTR-48219001123 includes an unmatched adjustment of ₹960.", status: "open", detectedAt: "2026-11-24T08:32:00Z" },
  { id: "alr_0002", merchantId: DEMO_MERCHANT_ID, severity: "warning", title: "Refund rate elevated", detail: "Refund share reached 21.9% of gross sales in November.", status: "monitoring", detectedAt: "2026-11-24T06:15:00Z" },
  { id: "alr_0003", merchantId: DEMO_MERCHANT_ID, severity: "warning", title: "Fee variance", detail: "Payment method fees are 4.2% above the trailing average.", status: "open", detectedAt: "2026-11-23T12:40:00Z" },
  { id: "alr_0004", merchantId: DEMO_MERCHANT_ID, severity: "info", title: "GST filing due", detail: "November GST summary is due on 20 December 2026.", status: "monitoring", detectedAt: "2026-11-22T04:00:00Z" },
  { id: "alr_0005", merchantId: DEMO_MERCHANT_ID, severity: "info", title: "Settlement completed", detail: "UTR-48219001121 reconciled without exceptions.", status: "resolved", detectedAt: "2026-11-21T19:10:00Z" },
  { id: "alr_0006", merchantId: DEMO_MERCHANT_ID, severity: "warning", title: "Pending payment aging", detail: "Three pending payments have aged beyond 30 minutes.", status: "open", detectedAt: "2026-11-20T10:25:00Z" },
];

export const DEMO_UPDATED_AT = "2026-11-24T09:45:00Z";
