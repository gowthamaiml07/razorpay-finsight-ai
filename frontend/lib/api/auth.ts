import { z } from "zod";
import { requestJson } from "@/lib/api/client";

export const userRoleSchema = z.enum(["owner", "admin", "analyst", "viewer"]);
export type UserRole = z.infer<typeof userRoleSchema>;

export const userIdentitySchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  merchant_name: z.string(),
  email: z.string(),
  full_name: z.string(),
  role: userRoleSchema,
  is_active: z.boolean(),
});

export const membershipSchema = z.looseObject({
  merchant_id: z.string(),
  merchant_name: z.string(),
  role: userRoleSchema,
  is_active: z.boolean(),
});

export const sessionResponseSchema = z.looseObject({
  session_id: z.string(),
  user: userIdentitySchema,
  merchant_id: z.string(),
  role: userRoleSchema,
  permissions: z.array(z.string()),
  csrf_token: z.string(),
  expires_at: z.string(),
  idle_timeout_minutes: z.number().int(),
  mfa_available: z.boolean().default(false),
});

export const meResponseSchema = z.looseObject({
  user: userIdentitySchema,
  merchant_id: z.string(),
  role: userRoleSchema,
  permissions: z.array(z.string()),
  memberships: z.array(membershipSchema),
  mfa_available: z.boolean().default(false),
});

export const csrfResponseSchema = z.looseObject({ csrf_token: z.string() });

export const messageResponseSchema = z.looseObject({
  message: z.string(),
  dev_delivery_token: z.string().nullable().optional(),
});

export const teamMemberSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  email: z.string(),
  full_name: z.string(),
  role: z.string(),
  is_active: z.boolean(),
  created_at: z.string(),
});

export const teamListSchema = z.looseObject({
  items: z.array(teamMemberSchema),
  total: z.number().int(),
});

export const invitationSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  email: z.string(),
  role: userRoleSchema,
  expires_at: z.string(),
  dev_delivery_token: z.string().nullable().optional(),
});

export const securityEventSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  user_id: z.string().nullable(),
  event_type: z.string(),
  outcome: z.string(),
  details: z.record(z.string(), z.unknown()),
  created_at: z.string(),
});

export const securityEventListSchema = z.looseObject({
  items: z.array(securityEventSchema),
  total: z.number().int(),
});

export const securitySessionSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  user_id: z.string(),
  created_at: z.string(),
  last_seen_at: z.string(),
  expires_at: z.string(),
  revoked_at: z.string().nullable(),
  current: z.boolean(),
});

export const securitySessionListSchema = z.looseObject({
  items: z.array(securitySessionSchema),
  total: z.number().int(),
});

export type AuthSession = z.infer<typeof sessionResponseSchema>;
export type AuthMe = z.infer<typeof meResponseSchema>;
export type TeamMember = z.infer<typeof teamMemberSchema>;
export type Invitation = z.infer<typeof invitationSchema>;
export type SecurityEvent = z.infer<typeof securityEventSchema>;
export type SecuritySession = z.infer<typeof securitySessionSchema>;

export type LoginInput = { email: string; password: string };
export type InviteInput = { email: string; full_name: string; role: UserRole };
export type SecurityEventFilters = { limit?: number; offset?: number; event_type?: string };

export function getCsrf(): Promise<z.infer<typeof csrfResponseSchema>> {
  return requestJson("/api/v1/auth/csrf", csrfResponseSchema);
}

export function login(input: LoginInput): Promise<AuthSession> {
  return requestJson("/api/v1/auth/login", sessionResponseSchema, { method: "POST", body: input });
}

export function getSession(): Promise<AuthSession> {
  return requestJson("/api/v1/auth/session", sessionResponseSchema);
}

export function getMe(): Promise<AuthMe> {
  return requestJson("/api/v1/auth/me", meResponseSchema);
}

export function logout(): Promise<z.infer<typeof messageResponseSchema>> {
  return requestJson("/api/v1/auth/logout", messageResponseSchema, { method: "POST" });
}

export function switchMerchant(merchantId: string): Promise<AuthSession> {
  return requestJson("/api/v1/auth/switch-merchant", sessionResponseSchema, {
    method: "POST",
    body: { merchant_id: merchantId },
  });
}

export function forgotPassword(email: string): Promise<z.infer<typeof messageResponseSchema>> {
  return requestJson("/api/v1/auth/forgot-password", messageResponseSchema, {
    method: "POST",
    body: { email },
  });
}

export function resetPassword(token: string, newPassword: string): Promise<z.infer<typeof messageResponseSchema>> {
  return requestJson("/api/v1/auth/reset-password", messageResponseSchema, {
    method: "POST",
    body: { token, new_password: newPassword },
  });
}

export function acceptInvitation(input: {
  token: string;
  full_name: string;
  password: string;
}): Promise<z.infer<typeof messageResponseSchema>> {
  return requestJson("/api/v1/auth/accept-invitation", messageResponseSchema, {
    method: "POST",
    body: input,
  });
}

export function listTeam(): Promise<z.infer<typeof teamListSchema>> {
  return requestJson("/api/v1/team", teamListSchema);
}

export function inviteTeamMember(input: InviteInput): Promise<Invitation> {
  return requestJson("/api/v1/team/invite", invitationSchema, { method: "POST", body: input });
}

export function updateTeamMemberRole(userId: string, role: UserRole): Promise<TeamMember> {
  return requestJson(`/api/v1/team/${encodeURIComponent(userId)}/role`, teamMemberSchema, {
    method: "PATCH",
    body: { role },
  });
}

export function setTeamMemberActive(userId: string, active: boolean): Promise<TeamMember> {
  return requestJson(`/api/v1/team/${encodeURIComponent(userId)}/${active ? "activate" : "deactivate"}`, teamMemberSchema, {
    method: "POST",
  });
}

export function removeTeamMember(userId: string): Promise<z.infer<typeof messageResponseSchema>> {
  return requestJson(`/api/v1/team/${encodeURIComponent(userId)}`, messageResponseSchema, { method: "DELETE" });
}

function securityQuery(filters: SecurityEventFilters = {}): string {
  const search = new URLSearchParams();
  if (filters.limit !== undefined) search.set("limit", String(filters.limit));
  if (filters.offset !== undefined) search.set("offset", String(filters.offset));
  if (filters.event_type) search.set("event_type", filters.event_type);
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function listSecurityEvents(filters: SecurityEventFilters = {}): Promise<z.infer<typeof securityEventListSchema>> {
  return requestJson(`/api/v1/security/events${securityQuery(filters)}`, securityEventListSchema);
}

export function listSecuritySessions(): Promise<z.infer<typeof securitySessionListSchema>> {
  return requestJson("/api/v1/security/sessions", securitySessionListSchema);
}

export function revokeCurrentSession(): Promise<z.infer<typeof messageResponseSchema>> {
  return requestJson("/api/v1/security/sessions/current/revoke", messageResponseSchema, { method: "POST" });
}

export function revokeAllSessions(): Promise<z.infer<typeof messageResponseSchema>> {
  return requestJson("/api/v1/security/sessions/revoke-all", messageResponseSchema, { method: "POST" });
}
