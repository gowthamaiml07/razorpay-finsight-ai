"use client";

import { Database } from "lucide-react";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { MetricStrip, TaxEmptyRow, TaxPanel, TaxSourceLink } from "@/components/tax/tax-panel-primitives";
import type { TaxEvidenceFeed } from "@/lib/api/tax";
import { formatDateTimeIST } from "@/lib/format";

function isMonetaryField(field: string): boolean {
  return /(paise|amount|tax|fee|gst|value)/i.test(field);
}

export function TaxEvidencePanel({ data }: { data?: TaxEvidenceFeed }) {
  const items = data?.items ?? [];
  return (
    <TaxPanel
      title="Evidence feed"
      description="Source field, recorded value, UTC timestamp with Asia/Kolkata display and navigation action."
      testId="tax-evidence-panel"
      icon={<Database className="h-4 w-4 text-primary" />}
    >
      <MetricStrip
        metrics={data?.metrics}
        rows={[
          { label: "Evidence entries", key: "evidence_count", kind: "count" },
          { label: "Recorded values", key: "recorded_value_count", kind: "count" },
          { label: "Evidence types", key: "evidence_type_count", kind: "count" },
        ]}
      />
      {items.length === 0 ? (
        <TaxEmptyRow label="No evidence entries in this cohort." />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-border">
          <table className="w-full min-w-[720px] text-left text-xs">
            <thead className="bg-muted/40 text-[10px] uppercase tracking-wide text-muted-foreground">
              <tr>
                <th className="px-3 py-2 font-semibold">Source</th>
                <th className="px-3 py-2 font-semibold">Reference</th>
                <th className="px-3 py-2 font-semibold">Field</th>
                <th className="px-3 py-2 font-semibold">Value</th>
                <th className="px-3 py-2 font-semibold">Recorded (IST)</th>
                <th className="px-3 py-2 font-semibold">Action</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => {
                const monetary = isMonetaryField(item.field) && typeof item.value === "number" && Number.isSafeInteger(item.value);
                return (
                  <tr key={item.id} className="border-t border-border" data-testid="tax-evidence-row">
                    <td className="px-3 py-2 text-muted-foreground">{item.source.replaceAll("_", " ")}</td>
                    <td className="px-3 py-2 font-medium text-foreground">{item.reference ?? "—"}</td>
                    <td className="px-3 py-2 text-muted-foreground">{item.field}</td>
                    <td className="px-3 py-2">
                      {monetary ? (
                        <FinancialAmount value={item.value as number} />
                      ) : (
                        <span className="font-medium text-foreground">
                          {item.value === null || item.value === undefined ? "—" : String(item.value)}
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2 text-muted-foreground">{formatDateTimeIST(item.timestamp)}</td>
                    <td className="px-3 py-2">
                      {item.navigation_action.startsWith("/") ? (
                        <TaxSourceLink href={item.navigation_action} label="Open source" />
                      ) : (
                        <span className="text-muted-foreground">{item.navigation_action}</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {data?.note ? <p className="text-[11px] text-muted-foreground">{data.note}</p> : null}
    </TaxPanel>
  );
}
