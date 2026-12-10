"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";
import { AlertTriangle, CheckCircle2, Clock3, FileText, Link2 } from "lucide-react";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type {
  TaxAdjustments,
  TaxDetail,
  TaxEvidence,
  TaxLinkedSource,
  TaxTimeline,
} from "@/lib/api/tax";
import { formatDateIST, formatDateTimeIST, formatReference } from "@/lib/format";

const TABS = [
  { value: "overview", label: "Overview" },
  { value: "breakup", label: "Tax breakup" },
  { value: "source", label: "Linked source" },
  { value: "timeline", label: "Timeline" },
  { value: "evidence", label: "Evidence" },
  { value: "adjustments", label: "Adjustments" },
] as const;

type TabValue = (typeof TABS)[number]["value"];

function Section({ title, description, children, testId }: { title: string; description?: string; children: ReactNode; testId: string }) {
  return (
    <Card className="min-w-0" data-testid={testId}>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        {description ? <CardDescription className="mt-1">{description}</CardDescription> : null}
      </CardHeader>
      <CardContent className="space-y-3">{children}</CardContent>
    </Card>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1 border-b border-border/60 py-2 last:border-0 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
      <span className="text-xs text-muted-foreground">{label}</span>
      <div className="min-w-0 text-sm font-medium text-foreground">{children}</div>
    </div>
  );
}

export function navigationHref(action: string | null): { href: string | null; label: string } {
  if (!action) return { href: null, label: "No linked view" };
  const transaction = action.match(/^\/api\/v1\/transactions\/([^/]+)\/detail/);
  if (transaction) return { href: `/transactions/${encodeURIComponent(transaction[1])}`, label: "Open transaction" };
  const invoice = action.match(/^\/api\/v1\/invoices\/([^/]+)\/detail/);
  if (invoice) return { href: `/invoices/${encodeURIComponent(invoice[1])}`, label: "Open invoice" };
  if (action === "/api/v1/events/recent") return { href: "/settings", label: "Event stream settings" };
  return { href: null, label: "Tax intelligence record" };
}

function EvidenceValue({ value }: { value: string | number | null }) {
  if (value === null || value === "") return <span className="text-muted-foreground">Not recorded</span>;
  if (typeof value === "number" && Number.isInteger(value) && Math.abs(value) >= 100_000) {
    return <FinancialAmount value={value} />;
  }
  if (typeof value === "number") return <span className="financial-number">{value.toLocaleString("en-IN")}</span>;
  return <span className="break-words">{value}</span>;
}

function LinkedSourceFields({ source }: { source: TaxLinkedSource }) {
  const entries = Object.entries(source.fields);
  if (entries.length === 0) return <p className="text-xs text-muted-foreground">No linked source fields recorded.</p>;
  return (
    <div className="space-y-1">
      {entries.map(([field, value]) => (
        <Row key={field} label={field.replaceAll("_", " ")}>
          <EvidenceValue value={value} />
        </Row>
      ))}
    </div>
  );
}

export function TaxDetailSections({
  detail,
  linkedSource,
  timeline,
  evidence,
  adjustments,
}: {
  detail: TaxDetail;
  linkedSource?: TaxLinkedSource;
  timeline?: TaxTimeline;
  evidence?: TaxEvidence[];
  adjustments?: TaxAdjustments;
}) {
  const [tab, setTab] = useState<TabValue>("overview");
  const source = linkedSource ?? detail.linked_source;

  return (
    <div className="space-y-4" data-testid="tax-detail-tabs">
      <Tabs value={tab} onValueChange={(value) => setTab(value as TabValue)}>
        <div className="thin-scrollbar overflow-x-auto pb-1">
          <TabsList>
            {TABS.map((item) => (
              <TabsTrigger key={item.value} value={item.value} data-testid={`tax-tab-${item.value}`}>
                {item.label}
              </TabsTrigger>
            ))}
          </TabsList>
        </div>

        <TabsContent value="overview" className="min-w-0">
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <Section title="Tax record" description="Persisted tax fields from PostgreSQL." testId="tax-overview-record">
              <Row label="Reference">{formatReference(detail.reference_id)}</Row>
              <Row label="Source">{detail.reference_type.replaceAll("_", " ")}</Row>
              <Row label="Tax period">{detail.tax_period}</Row>
              <Row label="Taxable value"><FinancialAmount value={detail.taxable_amount_paise} /></Row>
              <Row label="Total tax"><FinancialAmount value={detail.total_tax_paise} /></Row>
              <Row label="Reconciliation"><StatusBadge status={detail.reconciliation_status} /></Row>
              <Row label="Linked source">{formatReference(detail.linked_reference)}</Row>
              <Row label="Record ID"><span className="font-mono text-xs">{detail.id}</span></Row>
              <Row label="Merchant ID"><span className="font-mono text-xs">{detail.merchant_id}</span></Row>
            </Section>
            <Section title="Financial context" description="Signed adjustments are applied once per tax record." testId="tax-overview-financial">
              <Row label="CGST"><FinancialAmount value={detail.cgst_paise} /></Row>
              <Row label="SGST"><FinancialAmount value={detail.sgst_paise} /></Row>
              <Row label="IGST"><FinancialAmount value={detail.igst_paise} /></Row>
              <Row label="Signed adjustment"><FinancialAmount value={detail.signed_adjustment_paise} signed /></Row>
              <Row label="Adjusted tax"><FinancialAmount value={detail.adjusted_tax_paise} /></Row>
              <Row label="Anomalies">{detail.anomaly_count}</Row>
              <Row label="Adjustments">{detail.adjustment_count}</Row>
            </Section>
            <Section title="Record dates" description="Stored in UTC and displayed in Asia/Kolkata." testId="tax-overview-dates">
              <Row label="Recorded">{formatDateTimeIST(detail.created_at)}</Row>
              <Row label="Source freshness">{formatDateTimeIST(detail.data_freshness_at)}</Row>
              <Row label="Tax period">{detail.tax_period}</Row>
              <Row label="Data mode"><Badge variant="neutral">{source.source_kind}</Badge></Row>
              <div className="rounded-lg bg-muted/40 p-3 text-xs text-muted-foreground">{detail.note}</div>
            </Section>
          </div>
        </TabsContent>

        <TabsContent value="breakup" className="min-w-0">
          <Section title="Tax breakup" description="Component split and signed adjustment reconciliation." testId="tax-breakup">
            <Row label="Taxable value"><FinancialAmount value={detail.taxable_amount_paise} /></Row>
            <Row label="CGST"><FinancialAmount value={detail.cgst_paise} /></Row>
            <Row label="SGST"><FinancialAmount value={detail.sgst_paise} /></Row>
            <Row label="IGST"><FinancialAmount value={detail.igst_paise} /></Row>
            <Row label="Declared tax"><FinancialAmount value={detail.total_tax_paise} /></Row>
            <Row label="Signed adjustment"><FinancialAmount value={detail.signed_adjustment_paise} signed /></Row>
            <Row label="Adjusted tax"><FinancialAmount value={detail.adjusted_tax_paise} /></Row>
          </Section>
        </TabsContent>

        <TabsContent value="source" className="min-w-0">
          <Section title="Linked source" description={source.note} testId="tax-linked-source">
            <Row label="Source kind"><Badge variant="neutral">{source.source_kind}</Badge></Row>
            <Row label="Source ID">{formatReference(source.source_id)}</Row>
            <Row label="Display reference">{formatReference(source.display_reference)}</Row>
            <Row label="Reference ID">{formatReference(source.reference_id)}</Row>
            <LinkedSourceFields source={source} />
            {navigationHref(source.navigation_action).href ? (
              <Link
                className="inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline"
                href={navigationHref(source.navigation_action).href ?? "#"}
              >
                <Link2 className="h-3.5 w-3.5" />
                {navigationHref(source.navigation_action).label}
              </Link>
            ) : (
              <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
                <AlertTriangle className="h-3.5 w-3.5" />
                {navigationHref(source.navigation_action).label}
              </span>
            )}
          </Section>
        </TabsContent>

        <TabsContent value="timeline" className="min-w-0">
          <Section title="Tax timeline" description={timeline?.note ?? "Loading recorded tax activity."} testId="tax-timeline">
            {(timeline?.items ?? []).length === 0 ? (
              <p className="py-8 text-center text-sm text-muted-foreground">No timeline entries recorded.</p>
            ) : (
              <ol className="space-y-3">
                {timeline?.items.map((item) => (
                  <li key={item.id} className="flex gap-3 border-l border-border pl-4" data-testid="tax-timeline-item">
                    <span className="mt-1 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary-soft text-primary">
                      {item.recorded ? <CheckCircle2 className="h-3.5 w-3.5" /> : <Clock3 className="h-3.5 w-3.5" />}
                    </span>
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-sm font-semibold text-foreground">{item.title}</p>
                        <Badge variant="neutral">{item.source}</Badge>
                      </div>
                      <p className="text-xs text-muted-foreground">{item.description}</p>
                      <p className="text-[11px] text-muted-foreground">
                        {formatDateTimeIST(item.occurred_at, true)} · {item.event_type} · {formatReference(item.entity_id)}
                      </p>
                    </div>
                  </li>
                ))}
              </ol>
            )}
          </Section>
        </TabsContent>

        <TabsContent value="evidence" className="min-w-0">
          <Section title="Tax evidence" description="Recorded tax fields, source fields, adjustments and events." testId="tax-evidence">
            {!evidence || evidence.length === 0 ? (
              <p className="py-8 text-center text-sm text-muted-foreground">No evidence recorded.</p>
            ) : (
              <div className="thin-scrollbar max-h-[560px] overflow-auto">
                <table className="w-full min-w-[640px] border-collapse text-left text-xs">
                  <thead className="sticky top-0 bg-secondary/95">
                    <tr>
                      <th className="border-b border-border px-3 py-2 font-semibold uppercase tracking-wide text-muted-foreground">Type</th>
                      <th className="border-b border-border px-3 py-2 font-semibold uppercase tracking-wide text-muted-foreground">Field</th>
                      <th className="border-b border-border px-3 py-2 font-semibold uppercase tracking-wide text-muted-foreground">Value</th>
                      <th className="border-b border-border px-3 py-2 font-semibold uppercase tracking-wide text-muted-foreground">Recorded</th>
                      <th className="border-b border-border px-3 py-2 font-semibold uppercase tracking-wide text-muted-foreground">Source</th>
                    </tr>
                  </thead>
                  <tbody>
                    {evidence.map((item, index) => {
                      const navigation = navigationHref(item.navigation_action);
                      return (
                        <tr key={`${item.type}-${item.reference}-${item.field}-${index}`} className="border-b border-border/70" data-testid="tax-evidence-row">
                          <td className="px-3 py-2">
                            <div className="flex items-center gap-1.5"><FileText className="h-3 w-3 text-muted-foreground" />{item.type}</div>
                            <p className="mt-0.5 font-mono text-[10px] text-muted-foreground">{formatReference(item.reference)}</p>
                          </td>
                          <td className="px-3 py-2 font-medium text-foreground">{item.field}</td>
                          <td className="px-3 py-2"><EvidenceValue value={item.value} /></td>
                          <td className="px-3 py-2 text-muted-foreground">{formatDateTimeIST(item.timestamp, true)}</td>
                          <td className="px-3 py-2">
                            {navigation.href ? (
                              <Link className="inline-flex items-center gap-1 text-primary hover:underline" href={navigation.href}>
                                <Link2 className="h-3 w-3" /> {navigation.label}
                              </Link>
                            ) : (
                              <span className="text-muted-foreground">{item.source}</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </Section>
        </TabsContent>

        <TabsContent value="adjustments" className="min-w-0">
          <Section title="Signed adjustments" description={adjustments?.note ?? "Loading signed tax adjustments."} testId="tax-adjustments">
            {!adjustments || adjustments.items.length === 0 ? (
              <p className="py-8 text-center text-sm text-muted-foreground">No signed tax adjustment is recorded for this tax record.</p>
            ) : (
              <>
                <Row label="Adjustment total"><FinancialAmount value={adjustments.signed_total_paise} signed /></Row>
                <Row label="Adjustment count">{adjustments.total}</Row>
                {adjustments.items.map((item) => (
                  <div key={item.id} className="rounded-lg border border-border p-3 text-xs" data-testid="tax-adjustment-item">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-foreground">{item.adjustment_type.replaceAll("_", " ")}</span>
                      <Badge variant="neutral">sequence {item.allocation_sequence}</Badge>
                    </div>
                    <div className="mt-2 grid grid-cols-1 gap-1.5 text-muted-foreground sm:grid-cols-2">
                      <span>Total tax: <FinancialAmount value={item.total_tax_paise} /></span>
                      <span>Tax period: {item.tax_period}</span>
                      <span>Refund: {formatReference(item.refund_id)}</span>
                      <span>Transaction: {formatReference(item.transaction_id)}</span>
                      <span>Reason: {item.reason}</span>
                      <span>Recorded: {formatDateIST(item.created_at)}</span>
                    </div>
                  </div>
                ))}
              </>
            )}
          </Section>
        </TabsContent>
      </Tabs>
    </div>
  );
}
