"use client";

import {
  Bot,
  Check,
  ChevronDown,
  LogOut,
  Menu,
  Settings,
  UserRound,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { toast } from "sonner";
import { useAuth } from "@/components/auth/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { NotificationCenter } from "@/components/alerts/notification-center";
import { BackendStatus } from "@/components/shell/backend-status";
import { GlobalSearch } from "@/components/shell/global-search";
import { StreamStatus } from "@/components/shell/stream-status";
import { useBackendStatus } from "@/lib/hooks/use-backend-status";
import { getNavItem } from "@/lib/nav";

export function Header({ onOpenMobileNav }: { onOpenMobileNav: () => void }) {
  const pathname = usePathname();
  const current = getNavItem(pathname);
  const { simulation } = useBackendStatus();
  const { session, memberships, activeMerchant, switchMerchant, logout } = useAuth();
  const initials =
    session?.user.full_name
      .split(/\s+/)
      .map((part) => part[0])
      .filter(Boolean)
      .slice(0, 2)
      .join("")
      .toUpperCase() || "SA";

  const signOut = () => {
    void logout().catch(() => toast.error("Sign out failed", { description: "Please try again." }));
  };

  const changeMerchant = (merchantId: string) => {
    void switchMerchant(merchantId).catch(() => toast.error("Workspace switch failed", { description: "You may not have access to that merchant." }));
  };

  return (
    <header className="flex h-header shrink-0 items-center gap-3 border-b border-border bg-card/95 px-4 backdrop-blur sm:px-6">
      <Button variant="ghost" size="icon" className="md:hidden" onClick={onOpenMobileNav} aria-label="Open navigation">
        <Menu className="h-5 w-5" />
      </Button>

      <div className="hidden min-w-0 shrink-0 border-r border-border pr-5 lg:block">
        <p className="truncate text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-strong">Workspace</p>
        <p className="truncate text-sm font-semibold tracking-tight text-foreground">{current?.label ?? "FinSight AI"}</p>
      </div>

      <div className="mx-auto w-full max-w-xl">
        <GlobalSearch />
      </div>

      <div className="ml-auto flex shrink-0 items-center gap-1.5 sm:gap-2">
        <Tooltip>
          <TooltipTrigger asChild>
            <Badge variant="ai" className="hidden cursor-help lg:inline-flex" role="button" tabIndex={0} aria-label="Sandbox status details">
              {`Sandbox · ${simulation?.status ?? "checking"}`}
            </Badge>
          </TooltipTrigger>
          <TooltipContent>Deterministic simulated data. Never live merchant data.</TooltipContent>
        </Tooltip>
        <BackendStatus />
        <StreamStatus />

        <NotificationCenter />

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" className="gap-2 px-2" aria-label="Merchant account menu">
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-primary-soft text-[10px] font-semibold text-primary">{initials}</span>
              <span className="hidden text-left xl:block">
                <span className="block text-xs font-medium leading-tight text-foreground">{activeMerchant.name}</span>
                <span className="block text-[10px] leading-tight text-muted-foreground">{session?.user.role ?? "viewer"} · {activeMerchant.environment}</span>
              </span>
              <ChevronDown className="h-3.5 w-3.5 text-muted-foreground" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-64">
            <DropdownMenuLabel className="px-2.5 py-2">
              <span className="block text-xs font-semibold text-foreground">{session?.user.full_name ?? "Workspace user"}</span>
              <span className="block truncate text-[11px] font-normal text-muted-foreground">{session?.user.email ?? ""}</span>
              <span className="mt-1.5 block truncate text-[11px] font-normal text-muted-foreground">{activeMerchant.legalName}</span>
              <span className="block truncate text-[10px] font-normal text-muted-foreground">{activeMerchant.accountLabel}</span>
            </DropdownMenuLabel>
            {memberships.length > 1 ? (
              <>
                <DropdownMenuSeparator />
                <DropdownMenuLabel className="px-2.5 py-1 text-[10px] uppercase tracking-wide text-muted-foreground">Switch workspace</DropdownMenuLabel>
                {memberships.map((membership) => (
                  <DropdownMenuItem
                    key={membership.merchant_id}
                    disabled={!membership.is_active || membership.merchant_id === session?.merchant_id}
                    onSelect={() => changeMerchant(membership.merchant_id)}
                  >
                    <span className="min-w-0 flex-1 truncate">{membership.merchant_name}</span>
                    {membership.merchant_id === session?.merchant_id ? <Check className="h-3.5 w-3.5" /> : null}
                  </DropdownMenuItem>
                ))}
              </>
            ) : null}
            <DropdownMenuSeparator />
            <DropdownMenuItem asChild><Link href="/settings?view=merchant"><UserRound className="h-4 w-4" /> Merchant profile</Link></DropdownMenuItem>
            <DropdownMenuItem asChild><Link href="/settings?view=activity"><Settings className="h-4 w-4" /> Settings &amp; activity</Link></DropdownMenuItem>
            <DropdownMenuItem asChild><Link href="/assistant"><Bot className="h-4 w-4" /> AI assistant</Link></DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem onSelect={signOut}><LogOut className="h-4 w-4" /> Sign out</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
