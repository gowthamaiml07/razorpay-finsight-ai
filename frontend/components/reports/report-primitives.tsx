import type { ReactNode } from "react";
import { ShieldCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ReportLifecycle } from "@/lib/api/reports";
import { formatBps, formatDateIST, formatDateTimeIST, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

export const DEFAULT_REPORT_NOTICE =
  "Synthetic financial data. Reports are informational demonstrations and are not official financial statements, tax returns or accounting advice.";

export function ReportNotice({ notice = DEFAULT_REPORT_NOTICE, className }: { notice?: string; className?: string }) {
  return (
    <div
      className={cn("flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-relaxed text-warning", className)}
      data-testid="report-synthetic-notice"
    >
      <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{notice}</span>
    </div>
  );
}

export function ReportPanel({
  title,
  description,
  actions,
  children,
  testId,
  className,
  bodyClassName,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
  children: ReactNode;
  testId?: string;
  className?: string;
  bodyClassName?: string;
}) {
  return (
    <Card className={cn("min-w-0", className)} data-testid={testId}>
      <CardHeader className="gap-2 border-b border-border sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <CardTitle>{title}</CardTitle>
          {description ? <CardDescription className="mt-1">{description}</CardDescription> : null}
        </div>
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </CardHeader>
      <div className={cn("p-5", bodyClassName)}>{children}</div>
    </Card>
  );
}

export function reportStatusVariant(status: string): "neutral" | "primary" | "success" | "warning" | "danger" {
  if (status === "completed") return "success";
  if (status === "queued" || status === "processing") return "warning";
  if (status === "failed") return "danger";
  if (status === "cancelled") return "neutral";
  return "primary";
}

export function ReportStatusBadge({ status }: { status: ReportLifecycle | string }) {
  return <Badge variant={reportStatusVariant(status)}>{status.replace(/_/g, " ")}</Badge>;
}

export function formatReportValue(key: string, value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (key.endsWith("_paise") || key.includes("amount_paise") || key.endsWith("_paise_total")) {
    if (typeof value === "number" || typeof value === "bigint") return formatPaise(value);
  }
  if (key.endsWith("_bps") && typeof value === "number") return formatBps(value);
  if (key.endsWith("_at") || key === "settlement_date" || key === "date") return formatDateTimeIST(String(value));
  if (key.endsWith("_date") || key === "due_at") return formatDateIST(String(value));
  if (typeof value === "number") return value.toLocaleString("en-IN");
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export function ReportKeyValue({ label, value, mono = false }: { label: string; value: ReactNode; mono?: boolean }) {
  return (
    <div className="min-w-0">
      <p className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">{label}</p>
      <p className={cn("mt-1 truncate text-sm text-foreground", mono && "font-mono text-xs")} title={typeof value === "string" ? value : undefined}>
        {value ?? "—"}
      </p>
    </div>
  );
}
