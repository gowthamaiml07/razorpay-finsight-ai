"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import {
  ApiError,
  getCsrfToken,
  setAuthForbiddenHandler,
  setAuthUnauthorizedHandler,
  setCsrfToken,
} from "@/lib/api/client";
import {
  getMe,
  getSession,
  login as loginRequest,
  logout as logoutRequest,
  switchMerchant as switchMerchantRequest,
  type AuthMe,
  type AuthSession,
} from "@/lib/api/auth";
import { eventStreamManager } from "@/lib/events/event-manager";
import { MERCHANT_FALLBACK, type MerchantProfile } from "@/lib/data/merchant";

type AuthContextValue = {
  session: AuthSession | null;
  me: AuthMe | null;
  memberships: AuthMe["memberships"];
  activeMerchant: MerchantProfile;
  csrfToken: string | null;
  loading: boolean;
  error: string | null;
  login: (email: string, password: string) => Promise<AuthSession>;
  logout: () => Promise<void>;
  switchMerchant: (merchantId: string) => Promise<void>;
  refreshSession: () => Promise<boolean>;
  clearLocalSession: () => void;
  can: (permission: string) => boolean;
};

const AuthContext = createContext<AuthContextValue | null>(null);

function messageFromError(error: unknown): string {
  return error instanceof Error ? error.message : "The request could not be completed.";
}

function merchantProfile(session: AuthSession | null, me: AuthMe | null): MerchantProfile {
  if (!session) return MERCHANT_FALLBACK;
  const membership = me?.memberships.find((item) => item.merchant_id === session.merchant_id);
  const name = membership?.merchant_name ?? session.user.merchant_name ?? session.merchant_id;
  return {
    id: session.merchant_id,
    name,
    legalName: name,
    accountLabel: `Merchant ID · ${session.merchant_id}`,
    environment: "Sandbox simulation",
  };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [session, setSession] = useState<AuthSession | null>(null);
  const [me, setMe] = useState<AuthMe | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [csrfToken, setCsrfTokenState] = useState<string | null>(null);
  const unauthorizedRef = useRef(false);
  const refreshingRef = useRef<Promise<boolean> | null>(null);

  const clearLocalSession = useCallback(() => {
    setSession(null);
    setMe(null);
    setError(null);
    setCsrfTokenState(null);
    setCsrfToken(null);
    queryClient.clear();
    eventStreamManager.stop();
    eventStreamManager.resetIdentity();
  }, [queryClient]);

  const applySession = useCallback((next: AuthSession) => {
    setSession(next);
    setCsrfTokenState(next.csrf_token || getCsrfToken());
    setError(null);
    unauthorizedRef.current = false;
  }, []);

  const loadMe = useCallback(async () => {
    try {
      setMe(await getMe());
    } catch {
      setMe(null);
    }
  }, []);

  const refreshSession = useCallback(async (): Promise<boolean> => {
    if (refreshingRef.current) return refreshingRef.current;
    const request = (async () => {
      try {
        const next = await getSession();
        applySession(next);
        await loadMe();
        return true;
      } catch (cause) {
        if (cause instanceof ApiError && cause.status === 401) {
          clearLocalSession();
          return false;
        }
        setError(messageFromError(cause));
        return false;
      }
    })().finally(() => {
      refreshingRef.current = null;
    });
    refreshingRef.current = request;
    return request;
  }, [applySession, clearLocalSession, loadMe]);

  useEffect(() => {
    void refreshSession().finally(() => setLoading(false));
  }, [refreshSession]);

  useEffect(() => {
    setAuthUnauthorizedHandler(() => {
      if (unauthorizedRef.current) return;
      unauthorizedRef.current = true;
      clearLocalSession();
      if (window.location.pathname !== "/login") {
        router.replace(`/login?next=${encodeURIComponent(`${window.location.pathname}${window.location.search}`)}`);
      }
    });
    setAuthForbiddenHandler(() => setError("Your role does not allow this operation."));
    return () => {
      setAuthUnauthorizedHandler(null);
      setAuthForbiddenHandler(null);
    };
  }, [clearLocalSession, router]);

  const login = useCallback(
    async (email: string, password: string): Promise<AuthSession> => {
      setError(null);
      queryClient.clear();
      const next = await loginRequest({ email, password });
      applySession(next);
      await loadMe();
      setCsrfTokenState(getCsrfToken());
      eventStreamManager.resetIdentity();
      return next;
    },
    [applySession, loadMe, queryClient],
  );

  const logout = useCallback(async (): Promise<void> => {
    setError(null);
    try {
      await logoutRequest();
    } catch (cause) {
      setError(messageFromError(cause));
      throw cause;
    }
    clearLocalSession();
    router.replace("/login");
  }, [clearLocalSession, router]);

  const switchMerchant = useCallback(
    async (merchantId: string): Promise<void> => {
      setError(null);
      const next = await switchMerchantRequest(merchantId);
      queryClient.clear();
      applySession(next);
      await loadMe();
      setCsrfTokenState(getCsrfToken());
      eventStreamManager.resetIdentity();
      eventStreamManager.forceReconnect();
    },
    [applySession, loadMe, queryClient],
  );

  const can = useCallback(
    (permission: string): boolean => session?.permissions.includes(permission) ?? false,
    [session],
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      session,
      me,
      memberships: me?.memberships ?? [],
      activeMerchant: merchantProfile(session, me),
      csrfToken,
      loading,
      error,
      login,
      logout,
      switchMerchant,
      refreshSession,
      clearLocalSession,
      can,
    }),
    [
      session,
      me,
      csrfToken,
      loading,
      error,
      login,
      logout,
      switchMerchant,
      refreshSession,
      clearLocalSession,
      can,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider.");
  return context;
}

export function useActiveMerchant(): MerchantProfile {
  return useAuth().activeMerchant;
}

export function usePermission(permission: string): boolean {
  return useAuth().can(permission);
}
