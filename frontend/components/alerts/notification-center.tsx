"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { Bell, Check } from "lucide-react";
import { toast } from "sonner";
import { SeverityDot } from "@/components/alerts/alerts-primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ApiError } from "@/lib/api/client";
import {
  markAlertNotificationReadWithInvalidation,
  markAllAlertNotificationsReadWithInvalidation,
  alertQueries,
} from "@/lib/api/queries";
import { ALERT_SYNTHETIC_NOTICE } from "@/lib/data/alerts";
import { formatDateTimeIST } from "@/lib/format";

export function NotificationCenter() {
  const queryClient = useQueryClient();
  const notificationsQuery = useQuery(alertQueries.notifications());
  const notifications = notificationsQuery.data ?? [];
  const unread = notifications.filter((item) => !item.is_read);

  const markOne = useMutation({
    mutationFn: (alertId: string) => markAlertNotificationReadWithInvalidation(queryClient, alertId),
    onSuccess: () => toast.success("Notification marked as read"),
    onError: (error) =>
      toast.error("Could not update notification", { description: error instanceof ApiError ? error.message : "The notification API could not be reached." }),
  });
  const markAll = useMutation({
    mutationFn: () => markAllAlertNotificationsReadWithInvalidation(queryClient),
    onSuccess: (result) => toast.success(`${result.updated} notifications marked as read`),
    onError: (error) =>
      toast.error("Could not update notifications", { description: error instanceof ApiError ? error.message : "The notification API could not be reached." }),
  });

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="relative"
          aria-label={`Notifications${unread.length ? `, ${unread.length} unread` : ""}`}
        >
          <Bell className="h-4 w-4" />
          {unread.length ? <span className="absolute right-2 top-2 h-1.5 w-1.5 rounded-full bg-destructive" aria-hidden="true" /> : null}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-[340px] max-w-[calc(100vw-2rem)] p-0">
        <DropdownMenuLabel className="flex items-center justify-between gap-2 px-3 py-2.5">
          <span className="flex items-center gap-2 text-xs font-semibold text-foreground">
            <Bell className="h-3.5 w-3.5" />
            Alert notifications
          </span>
          <Badge variant={unread.length ? "warning" : "neutral"}>{unread.length} unread</Badge>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <div className="flex items-center justify-between gap-2 px-3 py-2">
          <span className="text-[10px] leading-relaxed text-muted-foreground">Read state is separate from alert resolution.</span>
          <Button
            variant="ghost"
            size="sm"
            disabled={unread.length === 0 || markAll.isPending}
            onClick={() => markAll.mutate()}
          >
            <Check className="h-3.5 w-3.5" />
            Mark all
          </Button>
        </div>
        <DropdownMenuSeparator />
        <div className="thin-scrollbar max-h-[320px] overflow-y-auto" data-testid="notification-list">
          {notificationsQuery.isError ? (
            <p className="px-3 py-4 text-[11px] text-destructive">Notifications could not be loaded.</p>
          ) : notificationsQuery.isLoading ? (
            <p className="px-3 py-4 text-[11px] text-muted-foreground">Loading notifications…</p>
          ) : notifications.length === 0 ? (
            <p className="px-3 py-4 text-[11px] text-muted-foreground">No notifications.</p>
          ) : (
            notifications.map((item) => (
              <div key={item.id} className={`flex gap-2 border-b border-border/70 px-3 py-2.5 last:border-0 ${item.is_read ? "opacity-70" : ""}`}>
                <SeverityDot severity={item.severity} />
                <div className="min-w-0 flex-1">
                  <Link
                    href={`/alerts/${encodeURIComponent(item.alert_id)}`}
                    className="block truncate text-xs font-medium text-foreground hover:text-primary hover:underline"
                  >
                    {item.title}
                  </Link>
                  <p className="mt-0.5 text-[10px] text-muted-foreground">{formatDateTimeIST(item.created_at)}</p>
                </div>
                {!item.is_read ? (
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    aria-label={`Mark ${item.title} as read`}
                    disabled={markOne.isPending}
                    onClick={() => markOne.mutate(item.alert_id)}
                  >
                    <Check className="h-3.5 w-3.5" />
                  </Button>
                ) : null}
              </div>
            ))
          )}
        </div>
        <DropdownMenuSeparator />
        <div className="px-3 py-2">
          <p className="text-[10px] leading-relaxed text-muted-foreground">{ALERT_SYNTHETIC_NOTICE}</p>
          <Link href="/alerts?view=active" className="mt-2 inline-flex text-xs font-medium text-primary hover:underline">
            Open alert workspace
          </Link>
        </div>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
