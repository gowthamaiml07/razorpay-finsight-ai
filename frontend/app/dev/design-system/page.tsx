import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ArrowUpRight, CircleCheck, Search } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { DemoNotice } from "@/components/shared/demo-notice";
import { EmptyState } from "@/components/shared/empty-state";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { KpiCard } from "@/components/shared/kpi-card";
import { PageHeader } from "@/components/shared/page-header";
import { PercentageChange } from "@/components/shared/percentage-change";
import { StatusBadge } from "@/components/shared/status-badge";

export const metadata: Metadata = {
  title: "Design system",
};

const STATUS_SAMPLES = ["captured", "pending", "failed", "settled", "refunded", "simulated"];

export default function DesignSystemPage() {
  if (process.env.NODE_ENV !== "development") notFound();

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Design system"
        title="Component library"
        description="Development-only catalog of tokens, primitives, financial formatting and application states."
        badge={<DemoNotice />}
        actions={<Button><ArrowUpRight className="h-4 w-4" />Reference</Button>}
      />

      <Card className="p-5">
        <h2 className="text-sm font-semibold">Color tokens</h2>
        <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-7">
          {[
            ["background", "bg-background"],
            ["surface", "bg-card"],
            ["primary", "bg-primary"],
            ["accent", "bg-accent"],
            ["success", "bg-success"],
            ["warning", "bg-warning"],
            ["destructive", "bg-destructive"],
          ].map(([label, className]) => (
            <div key={label} className="space-y-2">
              <div className={`h-10 rounded-control border border-border ${className}`} />
              <p className="text-[11px] font-medium text-muted-foreground">{label}</p>
            </div>
          ))}
        </div>
      </Card>

      <Card className="p-5">
        <h2 className="text-sm font-semibold">Actions and inputs</h2>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Button>Primary</Button>
          <Button variant="outline">Outline</Button>
          <Button variant="ghost">Ghost</Button>
          <Button variant="destructive">Destructive</Button>
          <Input className="max-w-xs" placeholder="Search records" aria-label="Sample input" />
          <Badge variant="ai">AI accent</Badge>
          <Badge variant="success"><CircleCheck className="h-3 w-3" />Verified state</Badge>
          <Search className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
        </div>
      </Card>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <KpiCard label="Net sales" value="₹12,48,930" changeValue={8.4} caption="vs previous period" icon={CircleCheck} />
        <KpiCard label="Settled" value="₹9,82,400" changeValue={2.1} caption="vs previous period" icon={CircleCheck} accent="emerald" />
        <KpiCard label="Refunds" value="₹24,180" changeValue={-1.8} caption="vs previous period" icon={ArrowUpRight} accent="amber" />
        <KpiCard label="Loading" value="—" caption="skeleton preview" icon={CircleCheck} loading />
      </div>

      <Card className="p-5">
        <h2 className="text-sm font-semibold">Financial formatting</h2>
        <div className="mt-4 flex flex-wrap gap-x-8 gap-y-3 text-sm">
          <span className="space-y-1"><span className="block text-[11px] text-muted-foreground">Exact paise</span><FinancialAmount value={123456789} showPaise /></span>
          <span className="space-y-1"><span className="block text-[11px] text-muted-foreground">Compact</span><FinancialAmount value={12345678900} compact /></span>
          <span className="space-y-1"><span className="block text-[11px] text-muted-foreground">Signed</span><FinancialAmount value={-245099} signed /></span>
          <span className="space-y-1"><span className="block text-[11px] text-muted-foreground">Percentage</span><PercentageChange value={8.4} /></span>
        </div>
      </Card>

      <Card className="p-5">
        <h2 className="text-sm font-semibold">Statuses</h2>
        <div className="mt-4 flex flex-wrap gap-2">
          {STATUS_SAMPLES.map((status) => <StatusBadge key={status} status={status} />)}
        </div>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="text-sm font-semibold">Skeleton state</h2>
          <div className="mt-4 space-y-3"><Skeleton className="h-4 w-2/3" /><Skeleton className="h-4 w-1/2" /><Skeleton className="h-20 w-full" /></div>
        </Card>
        <Card className="p-5">
          <h2 className="text-sm font-semibold">Empty state</h2>
          <div className="mt-4"><EmptyState title="No records yet" description="Run the synthetic simulator or change the selected date range." /></div>
        </Card>
      </div>
    </div>
  );
}
