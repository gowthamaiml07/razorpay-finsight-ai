import Link from "next/link";
import { ArrowUpRight, CalendarClock } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/shared/empty-state";
import { StatusBadge } from "@/components/shared/status-badge";
import type { SettlementRecord } from "@/lib/api/client";
import { formatDateIST, formatPaise, formatReference } from "@/lib/format";

export function UpcomingSettlementsCard({ settlements }: { settlements: SettlementRecord[] }) {
  return (
    <Card className="min-w-0 overflow-hidden">
      <CardHeader>
        <CardTitle>Upcoming settlements</CardTitle>
        <CardDescription className="mt-1">Scheduled payouts reconciled from PostgreSQL</CardDescription>
      </CardHeader>
      <CardContent className="p-0">
        {settlements.length === 0 ? (
          <EmptyState
            title="No upcoming settlements"
            description="Nothing is scheduled for settlement in the selected range."
          />
        ) : (
          <ul className="divide-y divide-border">
            {settlements.map((settlement) => (
              <li key={settlement.id} className="min-w-0 px-4 py-3">
                <div className="flex min-w-0 items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="truncate text-xs font-medium text-foreground">
                      {formatReference(settlement.settlement_reference)}
                    </p>
                    <p className="mt-0.5 flex items-center gap-1 text-[10px] text-muted-foreground">
                      <CalendarClock className="h-3 w-3 shrink-0" aria-hidden="true" />
                      {formatDateIST(settlement.settlement_date)} IST
                    </p>
                  </div>
                  <span className="financial-number shrink-0 text-xs font-semibold text-foreground">
                    {formatPaise(settlement.expected_payout_paise)}
                  </span>
                </div>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex min-w-0 flex-wrap items-center gap-2">
                    <StatusBadge status={settlement.settlement_status} />
                    {settlement.utr_reference ? (
                      <Badge variant="neutral" className="max-w-[160px] truncate" title={settlement.utr_reference}>
                        UTR {settlement.utr_reference}
                      </Badge>
                    ) : null}
                  </div>
                  <Link
                    href={`/settlements/${encodeURIComponent(settlement.id)}`}
                    className="inline-flex shrink-0 items-center gap-1 text-[11px] font-medium text-primary hover:underline"
                  >
                    View settlement
                    <ArrowUpRight className="h-3 w-3" />
                  </Link>
                </div>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
