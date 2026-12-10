import { chmodSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import type { APIRequest, APIRequestContext, APIResponse } from "@playwright/test";

export const ROOT_DIR = process.cwd();
export const LOGIN_BASE_URL = "http://127.0.0.1:8010";
export const LOGIN_ORIGIN = "http://127.0.0.1:8010";
export const API_ORIGIN = "http://localhost:8010";
export const API_BASE = `${API_ORIGIN}/api/v1`;

export const AUTH_STATE_DIR = path.join(ROOT_DIR, "storage", "auth", "phase16");
export const OWNER_STATE_FILE = path.join(AUTH_STATE_DIR, "owner.json");
export const VIEWER_STATE_FILE = path.join(AUTH_STATE_DIR, "viewer.json");
export const ANALYST_STATE_FILE = path.join(AUTH_STATE_DIR, "analyst.json");
export const SCREENSHOT_DIR = path.join(ROOT_DIR, "storage", "screenshots", "phase16");
export const BROWSER_REQUEST_HEADERS = { "Accept-Encoding": "identity" } as const;

const CREDENTIALS_FILE = path.join(ROOT_DIR, "storage", "local", "phase16_demo_credentials.json");
const SESSION_COOKIE = "finsight_session";
const CSRF_COOKIE = "finsight_csrf";
const DEFAULT_MERCHANT_SLUG = "finsight-demo-merchant";

export type Phase16Role = "owner" | "admin" | "analyst" | "viewer";

export type Phase16Cookie = {
  name: string;
  value: string;
  domain: string;
  path: string;
  expires: number;
  httpOnly: boolean;
  secure: boolean;
  sameSite: "Lax";
};

export type Phase16StorageState = {
  cookies: Phase16Cookie[];
  origins: [];
};

export type Phase16Session = {
  session_id: string;
  merchant_id: string;
  role: Phase16Role;
  permissions: string[];
  user: { email: string; full_name: string; merchant_name: string };
};

export type Phase16LoginResult = {
  session: Phase16Session;
  storageState: Phase16StorageState;
};

export type DemoCredential = { email: string; password: string };

type CookiePair = { name: string; value: string; expires: number };

function credentialsMap(): Record<string, string> {
  return JSON.parse(readFileSync(CREDENTIALS_FILE, "utf8")) as Record<string, string>;
}

export function demoCredential(role: Phase16Role, merchantSlug = DEFAULT_MERCHANT_SLUG): DemoCredential {
  const password = credentialsMap()[`${merchantSlug}|${role}`];
  if (!password) throw new Error(`No local demo credential is provisioned for ${merchantSlug}/${role}.`);
  return {
    email: `${role}.demo@${merchantSlug}.finsight.local`,
    password,
  };
}

function parseSetCookie(header: string): CookiePair | null {
  const pair = header.split(";", 1)[0] ?? "";
  const separator = pair.indexOf("=");
  if (separator <= 0) return null;
  const name = pair.slice(0, separator).trim();
  const value = pair.slice(separator + 1).trim();
  if (!name || !value) return null;
  const expiresMatch = /expires=([^;]+)/i.exec(header);
  const parsed = expiresMatch ? Date.parse(expiresMatch[1] ?? "") : Number.NaN;
  const expires = Number.isFinite(parsed) ? Math.floor(parsed / 1000) : -1;
  return { name, value, expires };
}

async function readSetCookies(response: APIResponse): Promise<Map<string, CookiePair>> {
  const cookies = new Map<string, CookiePair>();
  for (const header of response.headersArray()) {
    if (header.name.toLowerCase() !== "set-cookie") continue;
    const parsed = parseSetCookie(header.value);
    if (parsed) cookies.set(parsed.name, parsed);
  }
  return cookies;
}

function storageStateFromCookies(cookies: Map<string, CookiePair>): Phase16StorageState {
  const session = cookies.get(SESSION_COOKIE);
  const csrf = cookies.get(CSRF_COOKIE);
  if (!session || !csrf) throw new Error("Login response did not include both first-party session cookies.");
  const domains = ["localhost", "127.0.0.1"];
  const result: Phase16StorageState = { cookies: [], origins: [] };
  for (const domain of domains) {
    result.cookies.push({
      name: SESSION_COOKIE,
      value: session.value,
      domain,
      path: "/",
      expires: session.expires,
      httpOnly: true,
      secure: false,
      sameSite: "Lax",
    });
    result.cookies.push({
      name: CSRF_COOKIE,
      value: csrf.value,
      domain,
      path: "/",
      expires: csrf.expires,
      httpOnly: false,
      secure: false,
      sameSite: "Lax",
    });
  }
  return result;
}

export async function loginWithApi(
  api: APIRequest,
  role: Phase16Role,
  merchantSlug = DEFAULT_MERCHANT_SLUG,
): Promise<Phase16LoginResult> {
  const credential = demoCredential(role, merchantSlug);
  const context = await api.newContext({
    baseURL: LOGIN_BASE_URL,
    extraHTTPHeaders: { Origin: LOGIN_ORIGIN, "X-Requested-With": "XMLHttpRequest" },
  });
  try {
    const csrfResponse = await context.get("/api/v1/auth/csrf", { timeout: 15_000 });
    if (!csrfResponse.ok()) throw new Error(`CSRF bootstrap failed with status ${csrfResponse.status()}.`);
    const csrfBody = (await csrfResponse.json()) as { csrf_token?: unknown };
    if (typeof csrfBody.csrf_token !== "string" || csrfBody.csrf_token.length === 0) {
      throw new Error("CSRF bootstrap returned an invalid token.");
    }
    const loginResponse = await context.post("/api/v1/auth/login", {
      headers: { "X-CSRF-Token": csrfBody.csrf_token },
      data: { email: credential.email, password: credential.password },
      timeout: 15_000,
    });
    if (!loginResponse.ok()) throw new Error(`API login failed with status ${loginResponse.status()}.`);
    const session = (await loginResponse.json()) as Phase16Session;
    if (!session?.merchant_id || !session?.role) throw new Error("API login returned an invalid session.");
    return { session, storageState: storageStateFromCookies(await readSetCookies(loginResponse)) };
  } finally {
    await context.dispose();
  }
}

function writeStateFile(file: string, state: Phase16StorageState): void {
  mkdirSync(path.dirname(file), { recursive: true });
  writeFileSync(file, JSON.stringify(state, null, 2), { encoding: "utf8", mode: 0o600 });
  try {
    chmodSync(file, 0o600);
  } catch {
    return;
  }
}

export async function refreshCsrfHeader(context: APIRequestContext): Promise<string> {
  const response = await context.get(`${API_ORIGIN}/api/v1/auth/csrf`, { timeout: 15_000 });
  if (!response.ok()) throw new Error(`CSRF refresh failed with status ${response.status()}.`);
  const cookies = await context.cookies(API_ORIGIN);
  const csrf = cookies.find((cookie) => cookie.name === CSRF_COOKIE);
  if (!csrf) throw new Error("Authenticated context has no CSRF cookie.");
  return csrf.value;
}

const UNSAFE_METHODS = new Set(["post", "put", "patch", "delete"]);

export function withFreshCsrf(context: APIRequestContext): APIRequestContext {
  return new Proxy(context, {
    get(target, property, receiver) {
      const value = Reflect.get(target, property, receiver) as unknown;
      if (typeof property !== "string" || typeof value !== "function") return value;
      const bound = (value as (...args: unknown[]) => unknown).bind(target);
      if (!UNSAFE_METHODS.has(property.toLowerCase())) return bound;
      return async (url: string, options: Record<string, unknown> = {}) => {
        const token = await refreshCsrfHeader(target);
        const headers = { ...(options.headers as Record<string, string> | undefined), "X-CSRF-Token": token };
        return (bound as (url: string, options: Record<string, unknown>) => Promise<APIResponse>)(url, {
          ...options,
          headers,
        });
      };
    },
  }) as APIRequestContext;
}

function readStateFile(file: string): Phase16StorageState {
  return JSON.parse(readFileSync(file, "utf8")) as Phase16StorageState;
}

export async function authenticatedApiContext(
  api: APIRequest,
  state: Phase16StorageState | string = OWNER_STATE_FILE,
): Promise<APIRequestContext> {
  const storageState = typeof state === "string" ? readStateFile(state) : state;
  const context = await api.newContext({
    baseURL: API_ORIGIN,
    storageState,
    extraHTTPHeaders: { Origin: API_ORIGIN, "X-Requested-With": "XMLHttpRequest" },
  });
  return withFreshCsrf(context);
}

export async function ensureAuthFixtures(api: APIRequest): Promise<void> {
  mkdirSync(AUTH_STATE_DIR, { recursive: true });
  mkdirSync(SCREENSHOT_DIR, { recursive: true });
  for (const role of ["owner", "viewer", "analyst"] as const) {
    const result = await loginWithApi(api, role);
    const file = role === "owner" ? OWNER_STATE_FILE : role === "viewer" ? VIEWER_STATE_FILE : ANALYST_STATE_FILE;
    writeStateFile(file, result.storageState);
  }
}

export async function waitForBackend(api: APIRequest): Promise<void> {
  const context = await api.newContext({ baseURL: LOGIN_BASE_URL });
  try {
    for (let attempt = 0; attempt < 30; attempt += 1) {
      try {
        const response = await context.get("/health", { timeout: 3_000 });
        if (response.ok()) return;
      } catch {
        await new Promise((resolve) => setTimeout(resolve, 500));
      }
    }
  } finally {
    await context.dispose();
  }
  throw new Error("Phase 16 backend did not become reachable on port 8010.");
}

export function prepareScreenshotDirectory(): void {
  rmSync(SCREENSHOT_DIR, { recursive: true, force: true });
  mkdirSync(SCREENSHOT_DIR, { recursive: true });
}
