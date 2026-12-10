import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";
import { formatPercent } from "@/lib/format";
import { cn } from "@/lib/utils";

export function PercentageChange({
  value,
  label,
  className,
}: {
  value: number | null | undefined;
  label?: string;
  className?: string;
}) {
  if (value === null || value === undefined) return label ? <span className={cn("text-muted-foreground", className)}>{label}</span> : null;
  const tone = value > 0 ? "text-success" : value < 0 ? "text-destructive" : "text-muted-foreground";
  const Icon = value > 0 ? ArrowUpRight : value < 0 ? ArrowDownRight : Minus;
  return (
    <span className={cn("inline-flex items-center gap-0.5 font-medium", tone, className)}>
      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
      <span>{formatPercent(value, { signed: true, digits: 1 })}</span>
      {label ? <span className="font-normal text-muted-foreground">{label}</span> : null}
    </span>
  );
}
