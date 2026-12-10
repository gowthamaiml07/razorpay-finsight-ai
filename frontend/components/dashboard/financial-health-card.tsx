import Link from "next/link";
import { ArrowUpRight, ShieldCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/shared/empty-state";
import type { FinancialHealthCheck } from "@/lib/api/client";
import { formatDateTimeIST } from "@/lib/format";

const STATUS_META = {
  ok: { label: "Healthy", variant: "success" as const, dot: "bg-success" },
  warning: { label: "Watch", variant: "warning" as const, dot: "bg-warning" },
  danger: { label: "Critical", variant: "danger" as const, dot: "bg-destructive" },
};

export function FinancialHealthCard({ checks }: { checks: FinancialHealthCheck[] }) {
  return (
    <Card className="min-w-0 overflow-hidden">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          Financial health
          <ShieldCheck className="h-3.5 w-3.5 text-primary" />
        </CardTitle>
        <CardDescription className="mt-1">Deterministic checks from the selected range</CardDescription>
      </CardHeader>
      <CardContent className="min-w-0">
        {checks.length === 0 ? (
          <EmptyState title="No health checks" description="No checks were produced for the selected range." />
        ) : (
          <ul className="space-y-3">
            {checks.map((check) => {
              const meta = STATUS_META[check.status];
              return (
                <li key={check.id} className="min-w-0 rounded-lg border border-border bg-muted/20 p-3">
                  <div className="flex min-w-0 flex-wrap items-center justify-between gap-2">
                    <p className="min-w-0 truncate text-xs font-medium text-foreground">{check.label}</p>
                    <Badge variant={meta.variant}>
                      <span className={`h-1.5 w-1.5 rounded-full ${meta.dot}`} aria-hidden="true" />
                      {meta.label}
                    </Badge>
                  </div>
                  <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">{check.detail}</p>
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                    <span className="text-[10px] text-muted-foreground">
                      Observed {formatDateTimeIST(check.observed_at)} IST
                    </span>
                    <Link
                      href={check.href}
                      className="inline-flex items-center gap-1 text-[11px] font-medium text-primary hover:underline"
                    >
                      Inspect
                      <ArrowUpRight className="h-3 w-3" />
                    </Link>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
