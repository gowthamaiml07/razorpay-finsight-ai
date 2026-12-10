import type { DashboardBreakdownItem } from "@/lib/api/client";
import { formatBps, formatPaise } from "@/lib/format";

export function PaymentMethodBreakdown({ data }: { data: DashboardBreakdownItem[] }) {
  if (data.length === 0) {
    return <p className="py-6 text-center text-xs text-muted-foreground">No payment methods recorded in this range.</p>;
  }

  return (
    <ul className="space-y-4">
      {data.map((item) => (
        <li key={item.label} className="min-w-0 space-y-1.5">
          <div className="flex items-center justify-between gap-3 text-xs">
            <span className="flex min-w-0 items-center gap-2">
              <span className="h-2 w-2 shrink-0 rounded-full" style={{ backgroundColor: item.color }} />
              <span className="truncate font-medium text-foreground">{item.label}</span>
            </span>
            <span className="financial-number shrink-0 font-medium text-foreground">
              {formatPaise(item.amount_paise, { compact: true })}
            </span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-muted">
            <div
              className="h-full rounded-full"
              style={{ width: `${Math.min(100, Math.max(0, Number(item.percentage_bps) / 100))}%`, backgroundColor: item.color }}
            />
          </div>
          <div className="flex items-center justify-between gap-3 text-[10px] text-muted-foreground">
            <span>{item.transaction_count} transactions</span>
            <span className="financial-number">{formatBps(item.percentage_bps)}</span>
          </div>
        </li>
      ))}
    </ul>
  );
}
