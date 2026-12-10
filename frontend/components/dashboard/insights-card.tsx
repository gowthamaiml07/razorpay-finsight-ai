"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { AlertTriangle, ArrowUpRight, CircleAlert, Info } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { NativeSelect } from "@/components/ui/native-select";
import { EmptyState } from "@/components/shared/empty-state";
import { StatusBadge } from "@/components/shared/status-badge";
import type { DashboardInsight } from "@/lib/api/client";
import { formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

const SEVERITIES = ["all", "info", "warning", "danger"] as const;
type SeverityFilter = (typeof SEVERITIES)[number];

function insightHref(insight: DashboardInsight): string {
  if (insight.id === "refund-status-watch") return "/refunds?status=pending";
  if (insight.id === "refund-rate") return "/refunds?rate_basis=amount";
  if (insight.category.toLowerCase() === "refunds" && insight.href === "/refunds") return "/refunds?status=failed";
  return insight.href;
}

const ICONS = {
  info: Info,
  warning: AlertTriangle,
  danger: CircleAlert,
};

type InsightsCardProps = {
  insights: DashboardInsight[];
  category: string;
  onCategoryChange: (value: string) => void;
};

export function InsightsCard({ insights, category, onCategoryChange }: InsightsCardProps) {
  const [severity, setSeverity] = useState<SeverityFilter>("all");
  const categories = useMemo(
    () => Array.from(new Set(insights.map((item) => item.category))).sort(),
    [insights],
  );
  const rows = useMemo(
    () =>
      insights.filter(
        (item) =>
          (category === "all" || item.category === category) && (severity === "all" || item.severity === severity),
      ),
    [insights, category, severity],
  );

  return (
    <Card className="min-w-0 overflow-hidden">
      <CardHeader className="gap-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <CardTitle>Insights</CardTitle>
            <CardDescription className="mt-1">Deterministic rules · not AI-generated</CardDescription>
          </div>
          <Badge variant="neutral">Rules</Badge>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <NativeSelect
            aria-label="Filter insights by category"
            value={category}
            onChange={(event) => onCategoryChange(event.target.value)}
            className="h-8 text-xs"
          >
            <option value="all">All categories</option>
            {categories.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </NativeSelect>
          <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Filter insights by severity">
            {SEVERITIES.map((value) => (
              <button
                key={value}
                type="button"
                aria-pressed={severity === value}
                onClick={() => setSeverity(value)}
                className={cn(
                  "rounded-control border px-2 py-1 text-[11px] font-medium capitalize transition-colors",
                  severity === value
                    ? "border-primary/25 bg-primary-soft text-primary"
                    : "border-border bg-card text-muted-foreground hover:bg-muted/50",
                )}
              >
                {value}
              </button>
            ))}
          </div>
        </div>
      </CardHeader>
      <CardContent className="min-w-0">
        {rows.length === 0 ? (
          <EmptyState
            title="No matching insights"
            description="No deterministic rules fired for these filters in the selected range."
          />
        ) : (
          <ul className="space-y-3">
            {rows.map((insight) => {
              const Icon = ICONS[insight.severity];
              return (
                <li key={insight.id} className="min-w-0 rounded-lg border border-border bg-muted/20 p-3">
                  <div className="flex min-w-0 items-start gap-3">
                    <span
                      className={cn(
                        "flex h-7 w-7 shrink-0 items-center justify-center rounded-lg",
                        insight.severity === "danger"
                          ? "bg-destructive/10 text-destructive"
                          : insight.severity === "warning"
                            ? "bg-warning/10 text-warning"
                            : "bg-primary-soft text-primary",
                      )}
                    >
                      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="min-w-0 truncate text-xs font-semibold text-foreground">{insight.title}</p>
                        <StatusBadge status={insight.severity} />
                      </div>
                      <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">{insight.detail}</p>
                      <div className="mt-2 flex flex-wrap items-center gap-2 text-[10px] text-muted-foreground">
                        <span className="font-medium">Rule · {insight.rule_id}</span>
                        <span aria-hidden="true">·</span>
                        <span>{insight.category}</span>
                        <span aria-hidden="true">·</span>
                        <span className="financial-number">Impact {formatPaise(insight.impact_paise, { compact: true })}</span>
                      </div>
                      {insight.evidence.length > 0 ? (
                        <ul className="mt-2 space-y-1 rounded-md border border-border bg-card/70 p-2">
                          {insight.evidence.map((line, index) => (
                            <li
                              key={`${insight.id}-evidence-${index}`}
                              className="flex gap-1.5 break-words text-[10px] leading-relaxed text-muted-foreground"
                            >
                              <span aria-hidden="true" className="text-primary">
                                ·
                              </span>
                              <span className="min-w-0">{line}</span>
                            </li>
                          ))}
                        </ul>
                      ) : null}
                      <Link
                        href={insightHref(insight)}
                        className="mt-2 inline-flex items-center gap-1 text-[11px] font-medium text-primary hover:underline"
                      >
                        Review evidence
                        <ArrowUpRight className="h-3 w-3" />
                      </Link>
                    </div>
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
