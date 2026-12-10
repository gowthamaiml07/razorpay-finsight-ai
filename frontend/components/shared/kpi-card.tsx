import type { LucideIcon } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { PercentageChange } from "@/components/shared/percentage-change";
import { cn } from "@/lib/utils";

type KpiCardProps = {
  label: string;
  value: string;
  valueTitle?: string;
  change?: string;
  changeValue?: number | null;
  trend?: "up" | "down" | "neutral";
  caption: string;
  icon: LucideIcon;
  accent?: "blue" | "indigo" | "emerald" | "amber" | "red" | "danger" | "neutral";
  loading?: boolean;
};

const accents = {
  blue: "bg-primary-soft text-primary",
  indigo: "bg-accent-soft text-accent",
  emerald: "bg-success/10 text-success",
  amber: "bg-warning/10 text-warning",
  red: "bg-destructive/10 text-destructive",
  danger: "bg-destructive/10 text-destructive",
  neutral: "bg-muted text-muted-foreground",
};

export function KpiCard({
  label,
  value,
  valueTitle,
  change,
  changeValue,
  trend = "neutral",
  caption,
  icon: Icon,
  accent = "blue",
  loading = false,
}: KpiCardProps) {
  const computedChange =
    typeof changeValue === "number"
      ? changeValue
      : change && /[+-]?\d/.test(change)
        ? Number(change.replace(/[^0-9.+-]/g, ""))
        : null;

  return (
    <Card className="p-5">
      <div className="flex items-start justify-between gap-3">
        <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">{label}</p>
        <span className={cn("flex h-8 w-8 shrink-0 items-center justify-center rounded-lg", accents[accent])}>
          <Icon className="h-4 w-4" aria-hidden="true" />
        </span>
      </div>
      {loading ? (
        <Skeleton className="mt-4 h-8 w-32" />
      ) : (
        <p className="financial-number mt-3 truncate text-2xl font-semibold tracking-tight text-foreground" title={valueTitle ?? value}>
          {value}
        </p>
      )}
      <div className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
        {computedChange !== null && Number.isFinite(computedChange) ? (
          <PercentageChange value={computedChange} />
        ) : change ? (
          <span className={cn("font-medium", trend === "down" ? "text-destructive" : trend === "up" ? "text-success" : "text-muted-foreground")}>
            {change}
          </span>
        ) : null}
        <span className="text-muted-foreground">{caption}</span>
      </div>
    </Card>
  );
}
