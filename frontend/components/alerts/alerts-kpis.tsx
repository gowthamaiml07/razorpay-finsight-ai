import { Activity, BellRing, CheckCircle2, ShieldAlert, Sparkles } from "lucide-react";
import { KpiCard } from "@/components/shared/kpi-card";
import type { AlertSummary, AnomalySummary } from "@/lib/api/alerts";
import { formatDateTimeIST } from "@/lib/format";

type AlertsKpisProps = {
  summary?: AlertSummary;
  anomalySummary?: AnomalySummary;
  loading?: boolean;
};

export function AlertsKpis({ summary, anomalySummary, loading = false }: AlertsKpisProps) {
  const active =
    (summary?.open_alerts ?? 0) +
    (summary?.acknowledged_alerts ?? 0) +
    (summary?.under_review_alerts ?? 0);
  const high = (summary?.by_severity?.high ?? 0) + (summary?.critical_alerts ?? 0);

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <KpiCard
        label="Active alerts"
        value={String(active)}
        caption={`${summary?.unread_notifications ?? 0} unread notifications`}
        icon={BellRing}
        accent="blue"
        loading={loading}
      />
      <KpiCard
        label="Critical alerts"
        value={String(summary?.critical_alerts ?? 0)}
        caption={`${high} high or critical severity`}
        icon={ShieldAlert}
        accent="danger"
        loading={loading}
      />
      <KpiCard
        label="Detected anomalies"
        value={String(anomalySummary?.total_detections ?? 0)}
        caption={`Mean score ${anomalySummary?.mean_anomaly_score?.toFixed(3) ?? "—"} · not confirmed loss`}
        icon={Sparkles}
        accent="indigo"
        loading={loading}
      />
      <KpiCard
        label="Resolved alerts"
        value={String(summary?.resolved_alerts ?? 0)}
        caption={`${summary?.dismissed_alerts ?? 0} dismissed · ${summary?.snoozed_alerts ?? 0} snoozed`}
        icon={CheckCircle2}
        accent="emerald"
        loading={loading}
      />
    </div>
  );
}

export function AlertStatusStrip({ summary, lastDetection }: { summary?: AlertSummary; lastDetection?: Record<string, unknown> | null }) {
  const rows = [
    { label: "Requires review", value: summary?.under_review_alerts ?? 0, icon: Activity },
    { label: "High severity", value: summary?.by_severity?.high ?? 0, icon: ShieldAlert },
    { label: "Unread notifications", value: summary?.unread_notifications ?? 0, icon: BellRing },
    { label: "Rule version", value: summary?.rule_version ?? "—", icon: Activity },
    { label: "Model version", value: summary?.model_version ?? "—", icon: Sparkles },
    {
      label: "Last detection",
      value: lastDetection?.completed_at ? formatDateTimeIST(String(lastDetection.completed_at)) : "No completed run",
      icon: Activity,
    },
  ];
  return (
    <div className="grid grid-cols-2 gap-2 md:grid-cols-3 xl:grid-cols-6">
      {rows.map((row) => (
        <div key={row.label} className="rounded-lg border border-border bg-card px-3 py-2.5">
          <div className="flex items-center gap-1.5 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
            <row.icon className="h-3 w-3" aria-hidden="true" />
            {row.label}
          </div>
          <p className="mt-1 truncate text-xs font-semibold text-foreground" title={String(row.value)}>
            {row.value}
          </p>
        </div>
      ))}
    </div>
  );
}
