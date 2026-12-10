"use client";

import { Suspense, useEffect, useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { AlertCircle, Hexagon, LockKeyhole } from "lucide-react";
import { useAuth } from "@/components/auth/auth-provider";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";

function destinationFrom(value: string | null): string {
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.startsWith("/login")) return "/dashboard";
  return value;
}

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const destination = destinationFrom(searchParams.get("next"));
  const { login, session, loading } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && session) router.replace(destination);
  }, [loading, session, destination, router]);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setPending(true);
    try {
      await login(email, password);
      router.replace(destination);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Sign-in failed. Please try again.");
    } finally {
      setPending(false);
    }
  };

  return (
    <div className="flex min-h-dvh items-center justify-center overflow-y-auto bg-background p-4">
      <div className="grid w-full max-w-4xl overflow-hidden rounded-card border border-border bg-card shadow-card md:grid-cols-2">
        <div className="hidden flex-col justify-between bg-sidebar p-8 text-white md:flex">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary"><Hexagon className="h-4 w-4" /></span>
            <span className="text-sm font-semibold">FinSight AI</span>
          </div>
          <div>
            <p className="text-2xl font-semibold leading-snug">Merchant financial intelligence, with evidence built in.</p>
            <p className="mt-3 text-xs leading-relaxed text-sidebar-muted">
              Settlement reconciliation, anomaly detection and citation-first AI assistance for modern payment operations.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Badge variant="dark">Sandbox simulation</Badge>
            <Badge variant="dark">Local accounts</Badge>
          </div>
        </div>

        <div className="p-8">
          <Card className="border-0 shadow-none">
            <CardHeader className="px-0 pt-0">
              <CardTitle className="text-lg">Sign in</CardTitle>
              <CardDescription>Use a provisioned local demo account to open your merchant workspace.</CardDescription>
            </CardHeader>
            <CardContent className="px-0">
              <div className="mb-4 flex items-start gap-2 rounded-lg border border-blue-200 bg-primary-soft/60 px-3 py-2 text-xs leading-relaxed text-primary">
                <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>
                  Synthetic financial data. This prototype uses local demo accounts; no real payments, bank links or
                  merchant credentials are involved. MFA is not enabled.
                </span>
              </div>
              {error ? (
                <p role="alert" className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-destructive">
                  {error}
                </p>
              ) : null}
              <form className="space-y-4" onSubmit={submit}>
                <div className="space-y-1.5">
                  <label htmlFor="email" className="text-xs font-medium text-foreground">Work email</label>
                  <Input
                    id="email"
                    type="email"
                    placeholder="finance@example.test"
                    autoComplete="email"
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    required
                    disabled={pending}
                  />
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="password" className="text-xs font-medium text-foreground">Password</label>
                  <Input
                    id="password"
                    type="password"
                    placeholder="••••••••"
                    autoComplete="current-password"
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    required
                    disabled={pending}
                  />
                </div>
                <Button type="submit" className="w-full" disabled={pending}>
                  <LockKeyhole className="h-4 w-4" />
                  {pending ? "Signing in…" : "Sign in"}
                </Button>
              </form>
              <p className="mt-5 border-t border-border pt-4 text-[11px] leading-relaxed text-muted-foreground">
                Sessions are first-party cookies scoped to this local prototype. Ask your workspace owner for a local
                invitation if you need access.
              </p>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="flex min-h-dvh items-center justify-center bg-background text-sm text-muted-foreground">Loading sign in…</div>}>
      <LoginForm />
    </Suspense>
  );
}
