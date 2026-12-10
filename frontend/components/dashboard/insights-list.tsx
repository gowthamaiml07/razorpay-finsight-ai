import { AlertTriangle, ArrowUpRight, CircleAlert, Info, TrendingUp } from "lucide-react";
import { Card } from "@/components/ui/card";
import { StatusBadge } from "@/components/shared/status-badge";
import type { InsightRecord } from "@/lib/api/client";
import { formatPaise } from "@/lib/format";

const ICONS = {
  info: Info,
  warning: AlertTriangle,
  danger: CircleAlert,
};

export function InsightsList({ insights }: { insights: InsightRecord[] }) {
  return (
    <div className="space-y-2.5">
      {insights.map((insight) => {
        const Icon = ICONS[insight.severity];
        const TrendIcon = insight.category.toLowerCase().includes("payment") ? TrendingUp : Icon;
        return (
          <Card key={insight.id} className="p-4">
            <div className="flex items-start gap-3">
              <span
                className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
                  insight.severity === "danger"
                    ? "bg-destructive/10 text-destructive"
                    : insight.severity === "warning"
                      ? "bg-warning/10 text-warning"
                      : "bg-primary-soft text-primary"
                }`}
              >
                <TrendIcon className="h-4 w-4" />
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-xs font-semibold text-foreground">{insight.title}</p>
                  <StatusBadge status={insight.severity} />
                </div>
                <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">{insight.detail}</p>
                <div className="mt-2 flex items-center gap-1 text-[11px] font-medium text-primary">
                  Recorded impact {formatPaise(insight.impact_paise, { compact: true })}
                  <ArrowUpRight className="h-3 w-3" />
                </div>
              </div>
            </div>
          </Card>
        );
      })}
    </div>
  );
}
