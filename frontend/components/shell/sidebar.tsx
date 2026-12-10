"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Hexagon, PanelLeftClose, PanelLeftOpen, Radio, Sparkles } from "lucide-react";
import { useAuth } from "@/components/auth/auth-provider";
import { useConnectionStatus } from "@/components/events/event-stream-provider";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { simulationQueries } from "@/lib/api/queries";
import { ASSISTANT_NAV_ITEM, GUARD_NAV_ITEM, KNOWLEDGE_NAV_ITEM, NAV_ITEMS, SECONDARY_NAV_ITEMS } from "@/lib/nav";
import { cn } from "@/lib/utils";

type SidebarProps = {
  className?: string;
  onNavigate?: () => void;
  collapsed?: boolean;
  onToggleCollapse?: () => void;
};

type NavGroup = { label: string; items: typeof NAV_ITEMS };

const GROUPS: NavGroup[] = [
  { label: "Overview", items: [NAV_ITEMS[0]] },
  { label: "Financial operations", items: NAV_ITEMS.slice(1, 5) },
  { label: "Intelligence & compliance", items: [...NAV_ITEMS.slice(5), KNOWLEDGE_NAV_ITEM, ASSISTANT_NAV_ITEM, GUARD_NAV_ITEM] },
  { label: "Administration", items: SECONDARY_NAV_ITEMS },
];

export function Sidebar({ className, onNavigate, collapsed = false, onToggleCollapse }: SidebarProps) {
  const pathname = usePathname();
  const simulationQuery = useQuery(simulationQueries.status());
  const connection = useConnectionStatus();
  const { session, activeMerchant } = useAuth();
  const initials =
    session?.user.full_name
      .split(/\s+/)
      .map((part) => part[0])
      .filter(Boolean)
      .slice(0, 2)
      .join("")
      .toUpperCase() || "SA";
  const simulationStatus = simulationQuery.data?.status ?? "checking";
  const speed = connection.simulationSpeed ?? simulationQuery.data?.speed;
  const streamDot =
    connection.state === "CONNECTED" ? "bg-emerald-400" : connection.state === "RECONNECTING" || connection.state === "ERROR" ? "bg-amber-400" : "bg-muted/400";

  const renderItem = (item: (typeof NAV_ITEMS)[number]) => {
    const path = pathname.replace(/\/+$/, "") || "/";
    const active = path === item.href || path.startsWith(`${item.href}/`);
    const Icon = item.icon;
    const link = (
      <Link
        href={item.href}
        onClick={onNavigate}
        aria-current={active ? "page" : undefined}
        className={cn(
          "group flex items-center gap-3 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50",
          active ? "bg-primary text-white shadow-sm" : "text-slate-300 hover:bg-white/5 hover:text-white",
          collapsed && "justify-center px-2",
        )}
      >
        <Icon className={cn("h-4 w-4 shrink-0", active ? "text-white" : "text-slate-400 group-hover:text-slate-200")} aria-hidden="true" />
        {!collapsed ? <span className="min-w-0 flex-1 truncate">{item.label}</span> : null}
        {!collapsed && active ? <span className="h-1.5 w-1.5 rounded-full bg-white" aria-hidden="true" /> : null}
      </Link>
    );
    if (!collapsed) return <div key={item.href}>{link}</div>;
    return (
      <Tooltip key={item.href}>
        <TooltipTrigger asChild>{link}</TooltipTrigger>
        <TooltipContent side="right">{item.label}</TooltipContent>
      </Tooltip>
    );
  };

  return (
    <aside className={cn("flex h-full shrink-0 flex-col bg-sidebar text-slate-200 transition-[width] duration-200", collapsed ? "w-sidebar-collapsed" : "w-sidebar", className)}>
      <div className={cn("flex h-header shrink-0 items-center border-b border-white/10 px-4", collapsed ? "justify-center" : "gap-2.5 px-5")}>
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-white">
          <Hexagon className="h-4 w-4" aria-hidden="true" />
        </span>
        {!collapsed ? (
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold tracking-tight text-white">FinSight AI</p>
            <p className="truncate text-[9px] font-semibold uppercase tracking-[0.14em] text-slate-400">Financial intelligence</p>
          </div>
        ) : null}
      </div>

      <nav className="thin-scrollbar flex-1 overflow-y-auto px-3 py-4" aria-label="Main navigation">
        {GROUPS.map((group) => (
          <div key={group.label} className="mb-5 last:mb-0">
            {!collapsed ? <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">{group.label}</p> : null}
            <div className="space-y-1">{group.items.map(renderItem)}</div>
          </div>
        ))}

        {!collapsed ? (
          <div className="mt-6 rounded-card border border-white/10 bg-white/5 p-3">
            <div className="flex items-center justify-between gap-2">
              <p className="text-[11px] font-semibold text-white">Simulation status</p>
              <span className="flex h-6 w-6 items-center justify-center rounded-md bg-accent/20 text-indigo-300"><Sparkles className="h-3.5 w-3.5" aria-hidden="true" /></span>
            </div>
            <div className="mt-2.5 flex items-center gap-2 text-[11px] text-slate-300">
              <span className={cn("h-1.5 w-1.5 rounded-full", streamDot)} aria-hidden="true" />
              Development · {simulationStatus}
            </div>
            <p className="mt-1.5 text-[10px] leading-relaxed text-slate-400">Synthetic workspace · {speed ? `${speed}x speed` : "speed unavailable"}</p>
            <div className="mt-3 flex items-center gap-1.5 border-t border-white/10 pt-2.5 text-[10px] text-slate-400">
              <Radio className="h-3 w-3" aria-hidden="true" />
              {connection.state === "CONNECTED" ? "Live SSE after DB commit" : "SSE after DB commit"}
            </div>
          </div>
        ) : null}
      </nav>

      <div className="shrink-0 border-t border-white/10 p-3">
        <Link
          href="/settings"
          onClick={onNavigate}
          className={cn("flex items-center gap-3 rounded-lg px-2 py-2 transition-colors hover:bg-white/5", collapsed && "justify-center px-0")}
        >
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white/10 text-[11px] font-semibold text-white">{initials}</span>
          {!collapsed ? (
            <>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-xs font-medium text-white">{activeMerchant.name}</span>
                <span className="block truncate text-[10px] text-slate-400">{session?.user.role ?? "viewer"} · {activeMerchant.environment}</span>
              </span>
              <ChevronRight className="h-4 w-4 text-slate-500" aria-hidden="true" />
            </>
          ) : null}
        </Link>
        {onToggleCollapse ? (
          <Button
            type="button"
            variant="sidebar"
            size="sm"
            className={cn("mt-2 w-full justify-center text-xs", !collapsed && "justify-start px-3")}
            onClick={onToggleCollapse}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            aria-pressed={collapsed}
          >
            {collapsed ? <PanelLeftOpen className="h-4 w-4" aria-hidden="true" /> : <PanelLeftClose className="h-4 w-4" aria-hidden="true" />}
            {!collapsed ? <span>Collapse sidebar</span> : null}
            {!collapsed ? <ChevronLeft className="ml-auto h-3.5 w-3.5 opacity-60" aria-hidden="true" /> : null}
          </Button>
        ) : null}
      </div>
    </aside>
  );
}
