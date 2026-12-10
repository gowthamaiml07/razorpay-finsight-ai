"use client";

import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type {
  AlertCategoryCount,
  AlertModelMetrics,
  AlertSeverityCount,
  AlertSummary,
  AlertTrend,
} from "@/lib/api/alerts";
import { CHART_COLORS } from "@/lib/chart-theme";
import type { AlertGranularity, AlertUrlState } from "@/lib/data/alerts";
import { humanize } from "@/components/alerts/alerts-primitives";

const SEVERITY_COLORS: Record<string, string> = {
  critical: CHART_COLORS.destructive,
  danger: CHART_COLORS.destructive,
  high: CHART_COLORS.warning,
  warning: CHART_COLORS.warning,
  medium: CHART_COLORS.primary,
  low: CHART_COLORS.neutral,
  info: CHART_COLORS.accent,
};

const CATEGORY_COLORS = [
  CHART_COLORS.primary,
  CHART_COLORS.accent,
  CHART_COLORS.warning,
  CHART_COLORS.success,
  CHART_COLORS.ink,
  CHART_COLORS.neutral,
  CHART_COLORS.primary,
  CHART_COLORS.accent,
];

type AlertsAnalyticsProps = {
  trend?: AlertTrend;
  categories: AlertCategoryCount[];
  severities: AlertSeverityCount[];
  summary?: AlertSummary;
  modelMetrics?: AlertModelMetrics;
  granularity: AlertGranularity;
  onGranularityChange: (value: AlertGranularity) => void;
  onFilter: (patch: Partial<AlertUrlState>) => void;
  loading?: boolean;
};

const tooltipStyle = {
  borderRadius: 10,
  border: `1px solid ${CHART_COLORS.grid}`,
  fontSize: 11,
};

export function AlertsAnalytics({
  trend,
  categories,
  severities,
  summary,
  modelMetrics,
  granularity,
  onGranularityChange,
  onFilter,
  loading = false,
}: AlertsAnalyticsProps) {
  const trendData = trend?.points ?? [];
  const severityData = severities.length
    ? severities
    : Object.entries(summary?.by_severity ?? {}).map(([severity, count]) => ({ severity, count }));
  const methodData = Object.entries(summary?.by_detection_method ?? {}).map(([method, count]) => ({
    method,
    count,
  }));
  const scoreData = Object.entries(modelMetrics?.score_distribution ?? {}).map(([bucket, count]) => ({
    bucket,
    count,
  }));

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
      <Card className="min-w-0 xl:col-span-2">
        <CardHeader className="flex-row flex-wrap items-start justify-between gap-3">
          <div>
            <CardTitle>Alerts over time</CardTitle>
            <CardDescription className="mt-1">Detected records by severity bucket · Asia/Kolkata</CardDescription>
          </div>
          <div className="flex items-center gap-1" role="group" aria-label="Alert trend granularity">
            {(["day", "week", "month"] as const).map((value) => (
              <Button
                key={value}
                type="button"
                size="sm"
                variant={granularity === value ? "secondary" : "ghost"}
                onClick={() => onGranularityChange(value)}
              >
                {humanize(value)}
              </Button>
            ))}
          </div>
        </CardHeader>
        <CardContent className="min-w-0">
          {loading && trendData.length === 0 ? (
            <div className="h-[240px] animate-pulse rounded-lg bg-muted/40" />
          ) : trendData.length === 0 ? (
            <p className="py-16 text-center text-xs text-muted-foreground">No alert trend points in this range.</p>
          ) : (
            <div className="h-[240px] w-full min-w-0" aria-label="Alerts over time chart">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={trendData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                  <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="bucket" tickLine={false} axisLine={false} tick={{ fill: CHART_COLORS.axis, fontSize: 10 }} minTickGap={24} />
                  <YAxis tickLine={false} axisLine={false} tick={{ fill: CHART_COLORS.axis, fontSize: 10 }} width={36} allowDecimals={false} />
                  <Tooltip contentStyle={tooltipStyle} />
                  {(["critical", "high", "medium", "low", "info"] as const).map((key) => (
                    <Area
                      key={key}
                      type="monotone"
                      dataKey={key}
                      stackId="severity"
                      stroke={SEVERITY_COLORS[key]}
                      fill={SEVERITY_COLORS[key]}
                      fillOpacity={key === "critical" || key === "high" ? 0.22 : 0.1}
                      strokeWidth={1.5}
                    />
                  ))}
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>

      <Card className="min-w-0">
        <CardHeader>
          <CardTitle>Severity distribution</CardTitle>
          <CardDescription className="mt-1">Select a severity to filter the alert explorer.</CardDescription>
        </CardHeader>
        <CardContent>
          {severityData.length === 0 ? (
            <p className="py-10 text-center text-xs text-muted-foreground">No severity data.</p>
          ) : (
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
              <div className="h-[180px] w-[180px] shrink-0" aria-label="Alert severity distribution">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={severityData} dataKey="count" nameKey="severity" innerRadius={52} outerRadius={76} paddingAngle={2} stroke="none">
                      {severityData.map((item) => (
                        <Cell key={item.severity} fill={SEVERITY_COLORS[item.severity] ?? CHART_COLORS.neutral} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={tooltipStyle} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="flex w-full flex-wrap gap-2">
                {severityData.map((item) => (
                  <Button
                    key={item.severity}
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => onFilter({ severity: item.severity, page: 1, view: "active" })}
                  >
                    <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: SEVERITY_COLORS[item.severity] ?? CHART_COLORS.neutral }} />
                    {humanize(item.severity)} · {item.count}
                  </Button>
                ))}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      <Card className="min-w-0">
        <CardHeader>
          <CardTitle>Category breakdown</CardTitle>
          <CardDescription className="mt-1">Select a category to filter the alert explorer.</CardDescription>
        </CardHeader>
        <CardContent className="min-w-0">
          {categories.length === 0 ? (
            <p className="py-10 text-center text-xs text-muted-foreground">No category data.</p>
          ) : (
            <>
              <div className="h-[190px] w-full min-w-0" aria-label="Alert category chart">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={categories}
                    layout="vertical"
                    margin={{ top: 4, right: 12, left: 4, bottom: 4 }}
                    onClick={(state) => {
                      const payload = state?.activePayload?.[0]?.payload as { category?: string } | undefined;
                      if (payload?.category) onFilter({ category: payload.category, page: 1, view: "active" });
                    }}
                  >
                    <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" horizontal={false} />
                    <XAxis type="number" tickLine={false} axisLine={false} tick={{ fill: CHART_COLORS.axis, fontSize: 10 }} allowDecimals={false} />
                    <YAxis type="category" dataKey="category" tickLine={false} axisLine={false} tick={{ fill: CHART_COLORS.axis, fontSize: 10 }} width={84} tickFormatter={humanize} />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Bar dataKey="count" radius={[0, 6, 6, 0]} cursor="pointer">
                      {categories.map((item, index) => (
                        <Cell key={item.category} fill={CATEGORY_COLORS[index % CATEGORY_COLORS.length]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="flex flex-wrap gap-2">
                {categories.slice(0, 8).map((item) => (
                  <Button
                    key={item.category}
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => onFilter({ category: item.category, page: 1, view: "active" })}
                  >
                    {humanize(item.category)} · {item.count}
                  </Button>
                ))}
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <Card className="min-w-0">
        <CardHeader>
          <CardTitle>Detection method</CardTitle>
          <CardDescription className="mt-1">Rule, statistical, ML and hybrid sources.</CardDescription>
        </CardHeader>
        <CardContent>
          {methodData.length === 0 ? (
            <p className="py-10 text-center text-xs text-muted-foreground">No detection method data.</p>
          ) : (
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
              <div className="h-[180px] w-[180px] shrink-0" aria-label="Detection method distribution">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={methodData} dataKey="count" nameKey="method" innerRadius={52} outerRadius={76} paddingAngle={2} stroke="none">
                      {methodData.map((item, index) => (
                        <Cell key={item.method} fill={CATEGORY_COLORS[index % CATEGORY_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={tooltipStyle} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="flex w-full flex-wrap gap-2">
                {methodData.map((item) => (
                  <Button
                    key={item.method}
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => onFilter({ detectionMethod: item.method, page: 1, view: "active" })}
                  >
                    {humanize(item.method)} · {item.count}
                  </Button>
                ))}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      <Card className="min-w-0 xl:col-span-2">
        <CardHeader className="flex-row flex-wrap items-start justify-between gap-3">
          <div>
            <CardTitle>ML anomaly score distribution</CardTitle>
            <CardDescription className="mt-1">
              {modelMetrics?.model_version ?? "Model metadata unavailable"} · threshold {modelMetrics?.threshold ?? "—"}
            </CardDescription>
          </div>
          <Badge variant="ai">{modelMetrics?.algorithm ?? "No model"}</Badge>
        </CardHeader>
        <CardContent className="min-w-0">
          {scoreData.length === 0 ? (
            <p className="py-10 text-center text-xs text-muted-foreground">No score distribution available.</p>
          ) : (
            <div className="h-[200px] w-full min-w-0" aria-label="ML anomaly score distribution chart">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={scoreData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                  <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="bucket" tickLine={false} axisLine={false} tick={{ fill: CHART_COLORS.axis, fontSize: 10 }} minTickGap={12} />
                  <YAxis tickLine={false} axisLine={false} tick={{ fill: CHART_COLORS.axis, fontSize: 10 }} width={36} allowDecimals={false} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Bar dataKey="count" fill={CHART_COLORS.primary} radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
