import { z } from "zod";
import { API_BASE_URL, pageSchema, requestJson } from "@/lib/api/client";
import { parsePercentToBps, parseRupeesInputToPaise } from "@/lib/invoice-math";

export const INVOICE_RANGE_KEYS = [
  "today",
  "yesterday",
  "7d",
  "30d",
  "90d",
  "365d",
  "12m",
  "this_month",
  "last_month",
  "custom",
] as const;
export const INVOICE_DATE_BASIS = ["issued_at", "due_at", "updated_at"] as const;
export const INVOICE_GRANULARITIES = ["hour", "day", "week", "month"] as const;
export const INVOICE_STATUSES = ["draft", "issued", "sent", "paid", "overdue", "cancelled"] as const;
export const INVOICE_SORT_FIELDS = [
  "issued_at",
  "due_at",
  "updated_at",
  "paid_at",
  "total_amount_paise",
  "outstanding_paise",
  "invoice_number",
  "customer_reference",
  "id",
] as const;
export const INVOICE_PAYMENT_METHODS = [
  "UPI",
  "Credit Card",
  "Debit Card",
  "Net Banking",
  "Wallet",
] as const;

export type InvoiceRangeKey = (typeof INVOICE_RANGE_KEYS)[number];
export type InvoiceDateBasis = (typeof INVOICE_DATE_BASIS)[number];
export type InvoiceGranularity = (typeof INVOICE_GRANULARITIES)[number];
export type InvoiceStatus = (typeof INVOICE_STATUSES)[number];
export type InvoiceSortBy = (typeof INVOICE_SORT_FIELDS)[number];
export type InvoiceSortOrder = "asc" | "desc";
export type InvoicePaymentMethod = (typeof INVOICE_PAYMENT_METHODS)[number];

export type InvoiceExplorerParams = {
  range?: InvoiceRangeKey;
  startDate?: string;
  endDate?: string;
  dateBasis?: InvoiceDateBasis;
  search?: string;
  customerReference?: string;
  invoiceNumber?: string;
  status?: InvoiceStatus;
  minAmountPaise?: number;
  maxAmountPaise?: number;
  page?: number;
  pageSize?: number;
  sortBy?: InvoiceSortBy;
  sortOrder?: InvoiceSortOrder;
  granularity?: InvoiceGranularity;
};

const moneySchema = z.number().int().nonnegative();
const bpsSchema = z.number().int().min(0).max(10_000);
const lifecycleSchema = z.enum(INVOICE_STATUSES);

export const invoiceSelectedRangeSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  start: z.string(),
  end: z.string(),
  date_basis: z.enum(INVOICE_DATE_BASIS),
  granularity: z.enum(INVOICE_GRANULARITIES),
  timezone: z.string().default("Asia/Kolkata"),
});

export const invoiceMetricSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  value: z.number().int(),
  previous_value: z.number().int(),
  change_bps: z.number().int(),
  unit: z.enum(["paise", "bps", "count"]),
  caption: z.string(),
});

export const invoiceBreakdownSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  count: z.number().int(),
  amount_paise: z.number().int(),
  percentage_bps: bpsSchema,
});

export const invoiceSummarySchema = z.looseObject({
  selected_range: invoiceSelectedRangeSchema,
  kpis: z.record(z.string(), invoiceMetricSchema),
  metrics: z.record(z.string(), invoiceMetricSchema),
  status_breakdown: z.array(invoiceBreakdownSchema),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const invoiceTrendPointSchema = z.looseObject({
  start: z.string(),
  label: z.string(),
  invoice_count: z.number().int(),
  paid_count: z.number().int(),
  overdue_count: z.number().int(),
  billed_paise: z.number().int(),
  collected_paise: z.number().int(),
  outstanding_paise: z.number().int(),
  collection_rate_bps: bpsSchema,
  average_invoice_paise: z.number().int(),
});

export const invoiceTrendSchema = z.looseObject({
  selected_range: invoiceSelectedRangeSchema,
  granularity: z.enum(INVOICE_GRANULARITIES),
  points: z.array(invoiceTrendPointSchema),
  data_mode: z.literal("synthetic").optional(),
});

export const invoiceAgingBucketSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  invoice_count: z.number().int(),
  amount_paise: z.number().int(),
  percentage_bps: bpsSchema,
});

export const invoiceAgingSchema = z.looseObject({
  selected_range: invoiceSelectedRangeSchema,
  buckets: z.array(invoiceAgingBucketSchema),
  total_outstanding_paise: z.number().int(),
  total_overdue_paise: z.number().int(),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const invoiceCustomerSchema = z.looseObject({
  customer_reference: z.string(),
  invoice_count: z.number().int(),
  paid_count: z.number().int(),
  overdue_count: z.number().int(),
  billed_paise: z.number().int(),
  collected_paise: z.number().int(),
  outstanding_paise: z.number().int(),
  last_issued_at: z.string(),
});

export const invoiceCustomersSchema = z.looseObject({
  items: z.array(invoiceCustomerSchema),
  total: z.number().int(),
  selected_range: invoiceSelectedRangeSchema.optional(),
  generated_at: z.string().optional(),
  data_mode: z.literal("synthetic").optional(),
});

export const invoiceExplorerRowSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  invoice_number: z.string(),
  customer_reference: z.string(),
  customer_email: z.string().nullable(),
  currency: z.string(),
  invoice_status: lifecycleSchema,
  stored_invoice_status: z.string(),
  subtotal_paise: z.number().int(),
  discount_paise: z.number().int(),
  tax_amount_paise: z.number().int(),
  total_amount_paise: z.number().int(),
  collected_paise: z.number().int(),
  credited_paise: z.number().int(),
  outstanding_paise: z.number().int(),
  overdue_paise: z.number().int(),
  days_overdue: z.number().int(),
  issued_at: z.string(),
  due_at: z.string(),
  paid_at: z.string().nullable(),
  created_at: z.string(),
  updated_at: z.string(),
  data_source: z.string(),
  failure_reason: z.null().optional(),
  note: z.string().nullable().optional(),
});

export const invoicePageSchema = pageSchema(invoiceExplorerRowSchema);

export const invoiceLineItemSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  invoice_id: z.string(),
  description: z.string(),
  quantity: z.number().int(),
  unit_price_paise: z.number().int(),
  discount_paise: z.number().int(),
  tax_rate_bps: z.number().int(),
  tax_amount_paise: z.number().int(),
  net_amount_paise: z.number().int(),
  total_amount_paise: z.number().int(),
});

export const invoiceDetailSchema = invoiceExplorerRowSchema.extend({
  billing_address: z.string().nullable().optional(),
  gstin: z.string().nullable().optional(),
  notes: z.string().nullable().optional(),
  terms: z.string().nullable().optional(),
  idempotency_key: z.string().nullable().optional(),
  line_items: z.array(invoiceLineItemSchema),
  collected_from_refunds_paise: z.number().int().optional(),
  data_freshness_at: z.string(),
});

export const invoicePaymentRowSchema = z.looseObject({
  id: z.string(),
  allocation_type: z.enum(["payment", "credit"]),
  reference: z.string(),
  transaction_id: z.string().nullable(),
  payment_id: z.string().nullable(),
  payment_method: z.string().nullable(),
  payment_status: z.string().nullable(),
  amount_paise: z.number().int(),
  reason: z.string().nullable(),
  data_source: z.string(),
  created_at: z.string(),
});

export const invoicePaymentsSchema = z.looseObject({
  items: z.array(invoicePaymentRowSchema),
  total: z.number().int(),
  collected_paise: z.number().int(),
  credited_paise: z.number().int(),
  outstanding_paise: z.number().int(),
  note: z.string(),
  data_mode: z.literal("synthetic").optional(),
});

export const invoiceTimelineSchema = z.looseObject({
  id: z.string(),
  event_type: z.string(),
  title: z.string(),
  description: z.string(),
  occurred_at: z.string().nullable(),
  entity_id: z.string(),
  source: z.enum(["persisted_event", "recorded_timestamp"]),
  data_source: z.string(),
});

export const invoiceEvidenceSchema = z.looseObject({
  type: z.string(),
  reference: z.string(),
  field: z.string(),
  value: z.unknown(),
  timestamp: z.string().nullable(),
  source: z.string(),
  navigation: z.string(),
});

export const invoiceReminderSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  invoice_id: z.string(),
  channel: z.string(),
  message: z.string(),
  status: z.string(),
  created_at: z.string(),
});

export const invoiceRemindersSchema = z.looseObject({
  items: z.array(invoiceReminderSchema),
  total: z.number().int(),
  data_mode: z.literal("synthetic").optional(),
});

export const invoiceMutationSchema = z.looseObject({
  invoice: invoiceDetailSchema,
  event_id: z.string().nullable().optional(),
});

export const invoiceCreateItemSchema = z.looseObject({
  description: z.string().min(1).max(300),
  quantity: z.number().int().min(1),
  unit_price_paise: moneySchema,
  discount_paise: moneySchema,
  tax_rate_bps: bpsSchema,
});

export const invoiceCreateRequestSchema = z.looseObject({
  id: z.string().max(36).optional(),
  invoice_number: z.string().min(1).max(80),
  customer_reference: z.string().min(1).max(160),
  customer_email: z.string().max(255).nullable().optional(),
  billing_address: z.string().nullable().optional(),
  gstin: z.string().max(32).nullable().optional(),
  notes: z.string().nullable().optional(),
  terms: z.string().nullable().optional(),
  currency: z.string().length(3).default("INR"),
  items: z.array(invoiceCreateItemSchema).min(1),
  invoice_status: z.enum(["draft", "sent"]).default("draft"),
  issued_at: z.string().min(1),
  due_at: z.string().min(1),
  idempotency_key: z.string().max(120).nullable().optional(),
  data_source: z.literal("synthetic").default("synthetic"),
});

export const invoiceUpdateItemSchema = z.looseObject({
  id: z.string().min(1),
  description: z.string().min(1).max(300).optional(),
  quantity: z.number().int().min(1).optional(),
  unit_price_paise: moneySchema.optional(),
  discount_paise: moneySchema.optional(),
  tax_rate_bps: bpsSchema.optional(),
});

export const invoiceUpdateRequestSchema = z.looseObject({
  customer_reference: z.string().min(1).max(160).optional(),
  customer_email: z.string().max(255).nullable().optional(),
  billing_address: z.string().nullable().optional(),
  gstin: z.string().max(32).nullable().optional(),
  notes: z.string().nullable().optional(),
  terms: z.string().nullable().optional(),
  due_at: z.string().min(1).optional(),
  items: z.array(invoiceUpdateItemSchema).min(1).optional(),
});

export const reminderCreateSchema = z.looseObject({
  channel: z.enum(["email", "sms", "manual"]),
  message: z.string().min(1).max(1000),
  idempotency_key: z.string().max(120).nullable().optional(),
});

export const simulatePaymentRequestSchema = z.looseObject({
  amount_paise: moneySchema.optional(),
  payment_method: z.enum(INVOICE_PAYMENT_METHODS).default("UPI"),
  payment_reference: z.string().max(80).nullable().optional(),
  idempotency_key: z.string().max(120).nullable().optional(),
  note: z.string().max(300).nullable().optional(),
});

export const simulatePaymentResponseSchema = z.looseObject({
  invoice: invoiceDetailSchema,
  transaction_id: z.string(),
  payment_id: z.string(),
  allocation_id: z.string(),
  amount_paise: z.number().int(),
  outstanding_paise: z.number().int(),
  data_mode: z.literal("simulated"),
});

export const invoiceLineFormSchema = z
  .looseObject({
    id: z.string().optional(),
    description: z.string().trim().min(1, "Enter a description.").max(300),
    quantity: z.string().regex(/^\d+$/, "Quantity must be a whole number."),
    unitPrice: z.string().min(1, "Enter a unit price."),
    discount: z.string().default("0"),
    taxRate: z.string().default("0"),
  })
  .superRefine((item, context) => {
    const quantity = Number(item.quantity);
    const unit = parseRupeesInputToPaise(item.unitPrice);
    const discount = parseRupeesInputToPaise(item.discount || "0");
    const taxRate = parsePercentToBps(item.taxRate || "0");
    if (!Number.isSafeInteger(quantity) || quantity < 1) {
      context.addIssue({ code: "custom", path: ["quantity"], message: "Quantity must be at least 1." });
    }
    if (unit === null || unit <= 0) {
      context.addIssue({ code: "custom", path: ["unitPrice"], message: "Enter a valid unit price in rupees." });
    }
    if (discount === null || discount < 0) {
      context.addIssue({ code: "custom", path: ["discount"], message: "Enter a valid discount in rupees." });
    }
    if (taxRate === null) {
      context.addIssue({ code: "custom", path: ["taxRate"], message: "Enter a valid tax rate percentage." });
    }
    if (unit !== null && discount !== null && Number.isSafeInteger(quantity) && discount > unit * quantity) {
      context.addIssue({ code: "custom", path: ["discount"], message: "Discount cannot exceed the line subtotal." });
    }
  });

export const invoiceFormSchema = z
  .looseObject({
    invoiceNumber: z.string().trim().min(1, "Enter an invoice number.").max(80),
    customerReference: z.string().trim().min(1, "Enter a customer reference.").max(160),
    customerEmail: z.string().trim().max(255),
    billingAddress: z.string().trim(),
    gstin: z.string().trim().max(32),
    notes: z.string().trim(),
    terms: z.string().trim(),
    issuedAt: z.string().min(1, "Select an issue date."),
    dueAt: z.string().min(1, "Select a due date."),
    items: z.array(invoiceLineFormSchema).min(1, "Add at least one line item."),
  })
  .superRefine((form, context) => {
    const issued = Date.parse(form.issuedAt);
    const due = Date.parse(form.dueAt);
    if (Number.isNaN(issued) || Number.isNaN(due)) {
      context.addIssue({ code: "custom", path: ["dueAt"], message: "Enter valid issue and due dates." });
    } else if (due < issued) {
      context.addIssue({ code: "custom", path: ["dueAt"], message: "Due date must be on or after the issue date." });
    }
  });

export const reminderFormSchema = z.looseObject({
  channel: z.enum(["email", "sms", "manual"]),
  message: z.string().trim().min(1, "Enter a reminder message.").max(1000),
});

export const simulatePaymentFormSchema = z
  .looseObject({
    amount: z.string().trim(),
    paymentMethod: z.enum(INVOICE_PAYMENT_METHODS),
    paymentReference: z.string().trim().max(80),
    note: z.string().trim().max(300),
  })
  .superRefine((form, context) => {
    if (form.amount) {
      const amount = parseRupeesInputToPaise(form.amount);
      if (amount === null || amount <= 0) {
        context.addIssue({ code: "custom", path: ["amount"], message: "Enter a valid amount in rupees." });
      }
    }
  });

export type InvoiceSummary = z.infer<typeof invoiceSummarySchema>;
export type InvoiceMetric = z.infer<typeof invoiceMetricSchema>;
export type InvoiceBreakdown = z.infer<typeof invoiceBreakdownSchema>;
export type InvoiceTrend = z.infer<typeof invoiceTrendSchema>;
export type InvoiceTrendPoint = z.infer<typeof invoiceTrendPointSchema>;
export type InvoiceAging = z.infer<typeof invoiceAgingSchema>;
export type InvoiceAgingBucket = z.infer<typeof invoiceAgingBucketSchema>;
export type InvoiceCustomers = z.infer<typeof invoiceCustomersSchema>;
export type InvoiceCustomer = z.infer<typeof invoiceCustomerSchema>;
export type InvoiceExplorerRow = z.infer<typeof invoiceExplorerRowSchema>;
export type InvoicePage = z.infer<typeof invoicePageSchema>;
export type InvoiceLineItem = z.infer<typeof invoiceLineItemSchema>;
export type InvoiceDetail = z.infer<typeof invoiceDetailSchema>;
export type InvoicePaymentRow = z.infer<typeof invoicePaymentRowSchema>;
export type InvoicePayments = z.infer<typeof invoicePaymentsSchema>;
export type InvoiceTimelineEntry = z.infer<typeof invoiceTimelineSchema>;
export type InvoiceEvidence = z.infer<typeof invoiceEvidenceSchema>;
export type InvoiceReminder = z.infer<typeof invoiceReminderSchema>;
export type InvoiceReminders = z.infer<typeof invoiceRemindersSchema>;
export type InvoiceMutation = z.infer<typeof invoiceMutationSchema>;
export type SimulatePaymentResponse = z.infer<typeof simulatePaymentResponseSchema>;
export type InvoiceFormInput = z.infer<typeof invoiceFormSchema>;
export type InvoiceLineFormInput = z.infer<typeof invoiceLineFormSchema>;

export function invoiceQuerySuffix(params: InvoiceExplorerParams = {}): string {
  const search = new URLSearchParams();
  const mapping: Record<keyof InvoiceExplorerParams, string> = {
    range: "range",
    startDate: "start_date",
    endDate: "end_date",
    dateBasis: "date_basis",
    search: "search",
    customerReference: "customer_reference",
    invoiceNumber: "invoice_number",
    status: "status",
    minAmountPaise: "min_amount_paise",
    maxAmountPaise: "max_amount_paise",
    page: "page",
    pageSize: "page_size",
    sortBy: "sort_by",
    sortOrder: "sort_order",
    granularity: "granularity",
  };
  for (const [key, apiKey] of Object.entries(mapping) as [keyof InvoiceExplorerParams, string][]) {
    const value = params[key];
    if (value === undefined || value === null || value === "" || value === "all") continue;
    search.set(apiKey, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

function invoicePath(view: string, params: InvoiceExplorerParams): string {
  return `/api/v1/invoices/${view}${invoiceQuerySuffix(params)}`;
}

function invoiceDetailPath(invoiceId: string, view: string): string {
  return `/api/v1/invoices/${encodeURIComponent(invoiceId)}/${view}`;
}

export function invoiceExportUrl(params: InvoiceExplorerParams = {}): string {
  return `${API_BASE_URL}${invoicePath("export", params)}`;
}

export function invoicePdfUrl(invoiceId: string): string {
  return `${API_BASE_URL}${invoiceDetailPath(invoiceId, "pdf")}`;
}

export function getInvoiceSummary(params: InvoiceExplorerParams): Promise<InvoiceSummary> {
  return requestJson(invoicePath("summary", params), invoiceSummarySchema);
}

export function getInvoiceTrends(params: InvoiceExplorerParams): Promise<InvoiceTrend> {
  return requestJson(invoicePath("trends", params), invoiceTrendSchema);
}

export function getInvoiceAging(params: InvoiceExplorerParams): Promise<InvoiceAging> {
  return requestJson(invoicePath("aging", params), invoiceAgingSchema);
}

export function getInvoiceCustomers(params: InvoiceExplorerParams): Promise<InvoiceCustomers> {
  return requestJson(invoicePath("customers", params), invoiceCustomersSchema);
}

export function getInvoiceExplorer(params: InvoiceExplorerParams): Promise<InvoicePage> {
  return requestJson(invoicePath("explorer", params), invoicePageSchema);
}

export function getInvoiceDetail(invoiceId: string): Promise<InvoiceDetail> {
  return requestJson(invoiceDetailPath(invoiceId, "detail"), invoiceDetailSchema);
}

export function getInvoiceLineItems(invoiceId: string): Promise<InvoiceLineItem[]> {
  return requestJson(invoiceDetailPath(invoiceId, "line-items"), z.array(invoiceLineItemSchema));
}

export function getInvoicePayments(invoiceId: string): Promise<InvoicePayments> {
  return requestJson(invoiceDetailPath(invoiceId, "payments"), invoicePaymentsSchema);
}

export function getInvoiceTimeline(invoiceId: string): Promise<InvoiceTimelineEntry[]> {
  return requestJson(invoiceDetailPath(invoiceId, "timeline"), z.array(invoiceTimelineSchema));
}

export function getInvoiceEvidence(invoiceId: string): Promise<InvoiceEvidence[]> {
  return requestJson(invoiceDetailPath(invoiceId, "evidence"), z.array(invoiceEvidenceSchema));
}

export function getInvoiceReminders(invoiceId: string): Promise<InvoiceReminders> {
  return requestJson(invoiceDetailPath(invoiceId, "reminders"), invoiceRemindersSchema);
}

export function createInvoice(body: z.infer<typeof invoiceCreateRequestSchema>): Promise<InvoiceMutation> {
  return requestJson("/api/v1/invoices", invoiceMutationSchema, { method: "POST", body });
}

export function updateInvoice(invoiceId: string, body: z.infer<typeof invoiceUpdateRequestSchema>): Promise<InvoiceMutation> {
  return requestJson(`/api/v1/invoices/${encodeURIComponent(invoiceId)}`, invoiceMutationSchema, {
    method: "PATCH",
    body,
  });
}

export function issueInvoice(invoiceId: string): Promise<InvoiceMutation> {
  return requestJson(invoiceDetailPath(invoiceId, "issue"), invoiceMutationSchema, { method: "POST" });
}

export function cancelInvoice(invoiceId: string): Promise<InvoiceMutation> {
  return requestJson(invoiceDetailPath(invoiceId, "cancel"), invoiceMutationSchema, { method: "POST" });
}

export function createInvoiceReminder(
  invoiceId: string,
  body: z.infer<typeof reminderCreateSchema>,
): Promise<InvoiceReminder> {
  return requestJson(invoiceDetailPath(invoiceId, "reminders"), invoiceReminderSchema, { method: "POST", body });
}

export function simulateInvoicePayment(
  invoiceId: string,
  body: z.infer<typeof simulatePaymentRequestSchema>,
): Promise<SimulatePaymentResponse> {
  return requestJson(invoiceDetailPath(invoiceId, "simulate-payment"), simulatePaymentResponseSchema, {
    method: "POST",
    body,
  });
}
