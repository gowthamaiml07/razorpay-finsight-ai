"use client";

import { useEffect, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Hexagon } from "lucide-react";
import { useAuth } from "@/components/auth/auth-provider";
import { EventStreamProvider } from "@/components/events/event-stream-provider";
import { AppShell } from "@/components/shell/app-shell";

function AuthLoading({ label }: { label: string }) {
  return (
    <div className="flex min-h-dvh flex-col items-center justify-center gap-3 bg-background text-muted-foreground" role="status">
      <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary text-white">
        <Hexagon className="h-5 w-5" />
      </span>
      <p className="text-sm font-medium">{label}</p>
    </div>
  );
}

export function AppShellGate({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { session, loading } = useAuth();

  useEffect(() => {
    if (pathname === "/login" || loading || session) return;
    const next = `${window.location.pathname}${window.location.search}`;
    router.replace(`/login?next=${encodeURIComponent(next)}`);
  }, [pathname, loading, session, router]);

  if (pathname === "/login") {
    return <>{children}</>;
  }

  if (loading || !session) {
    return <AuthLoading label={loading ? "Checking your session" : "Redirecting to sign in"} />;
  }

  return (
    <EventStreamProvider>
      <AppShell>{children}</AppShell>
    </EventStreamProvider>
  );
}
