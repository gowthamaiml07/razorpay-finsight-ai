"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ColumnDef } from "@tanstack/react-table";
import { KeyRound } from "lucide-react";
import { toast } from "sonner";
import { useAuth } from "@/components/auth/auth-provider";
import {
  ConfirmActionDialog,
  KeyValueList,
  SettingsCard,
  SettingsError,
  SettingsField,
  SettingsLoading,
  SettingsSurface,
} from "@/components/settings/settings-ui";
import { DataTable } from "@/components/shared/data-table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import {
  inviteTeamMember,
  listSecurityEvents,
  listSecuritySessions,
  listTeam,
  removeTeamMember,
  revokeAllSessions,
  revokeCurrentSession,
  setTeamMemberActive,
  updateTeamMemberRole,
  type SecurityEvent,
  type SecuritySession,
  type TeamMember,
  type UserRole,
} from "@/lib/api/auth";
import { formatDateTimeWithPreferences } from "@/lib/format";
import { SYNTHETIC_NOTICE } from "@/lib/settings/constants";

const ROLE_OPTIONS: UserRole[] = ["owner", "admin", "analyst", "viewer"];

function describe(error: unknown): string {
  return error instanceof Error ? error.message : "The operation could not be completed.";
}

function MfaUnavailableCard() {
  return (
    <SettingsCard title="Multi-factor authentication" badge="Unavailable">
      <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-relaxed text-warning">
        <KeyRound className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>MFA is not implemented in this prototype. No MFA enrollment or verification controls are available.</span>
      </div>
      <p className="mt-3 text-xs text-muted-foreground">{SYNTHETIC_NOTICE}</p>
    </SettingsCard>
  );
}

export function SecurityPanel() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { session, can, clearLocalSession } = useAuth();
  const allowed = can("security:read");
  const [confirmation, setConfirmation] = useState<"current" | "all" | null>(null);

  const eventsQuery = useQuery({
    queryKey: ["phase16", "security", "events"],
    queryFn: () => listSecurityEvents({ limit: 100 }),
    enabled: allowed,
  });
  const sessionsQuery = useQuery({
    queryKey: ["phase16", "security", "sessions"],
    queryFn: listSecuritySessions,
    enabled: allowed,
  });

  const invalidate = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["phase16", "security", "events"] }),
      queryClient.invalidateQueries({ queryKey: ["phase16", "security", "sessions"] }),
    ]);
  };

  const revoke = useMutation({
    mutationFn: (scope: "current" | "all") => (scope === "current" ? revokeCurrentSession() : revokeAllSessions()),
    onSuccess: async () => {
      await invalidate();
      clearLocalSession();
      router.replace("/login");
    },
  });

  const eventColumns: ColumnDef<SecurityEvent>[] = [
    {
      accessorKey: "created_at",
      header: "Observed",
      cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeWithPreferences(row.original.created_at)}</span>,
    },
    { accessorKey: "event_type", header: "Event", cell: ({ row }) => <span className="font-mono text-[11px]">{row.original.event_type}</span> },
    {
      accessorKey: "outcome",
      header: "Outcome",
      cell: ({ row }) => <Badge variant={row.original.outcome === "success" ? "success" : "warning"}>{row.original.outcome}</Badge>,
    },
    {
      accessorKey: "details",
      header: "Details",
      cell: ({ row }) => <span className="text-xs text-muted-foreground">{JSON.stringify(row.original.details)}</span>,
    },
  ];

  const sessionColumns: ColumnDef<SecuritySession>[] = [
    {
      accessorKey: "id",
      header: "Session",
      cell: ({ row }) => (
        <span className="flex items-center gap-2 font-mono text-[11px]">
          {row.original.id}
          {row.original.current ? <Badge variant="ai">Current</Badge> : null}
        </span>
      ),
    },
    {
      accessorKey: "created_at",
      header: "Created",
      cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeWithPreferences(row.original.created_at)}</span>,
    },
    {
      accessorKey: "last_seen_at",
      header: "Last seen",
      cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeWithPreferences(row.original.last_seen_at)}</span>,
    },
    {
      accessorKey: "expires_at",
      header: "Expires",
      cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeWithPreferences(row.original.expires_at)}</span>,
    },
    {
      id: "state",
      header: "State",
      cell: ({ row }) => <Badge variant={row.original.revoked_at ? "neutral" : "success"}>{row.original.revoked_at ? "Revoked" : "Active"}</Badge>,
    },
  ];

  return (
    <SettingsSurface
      title="Security"
      description="Local session lifecycle, security activity and explicit authentication limitations."
      actions={<Badge variant="neutral">{session?.role ?? "viewer"}</Badge>}
    >
      <MfaUnavailableCard />
      {!allowed ? (
        <SettingsCard title="Access restricted" description="Your role can open settings but cannot inspect security records.">
          <p className="text-xs text-muted-foreground">An owner or admin can review security events and sessions.</p>
        </SettingsCard>
      ) : (
        <>
          <SettingsCard title="Current session" badge={session?.role ?? "viewer"}>
            <KeyValueList
              items={[
                { label: "Signed in as", value: session?.user.email ?? "—" },
                { label: "Merchant", value: session?.user.merchant_name ?? "—" },
                { label: "Idle timeout", value: `${session?.idle_timeout_minutes ?? "—"} minutes` },
                { label: "Expires", value: session ? formatDateTimeWithPreferences(session.expires_at) : "—" },
              ]}
            />
            <div className="mt-4 flex flex-wrap gap-2">
              <Button type="button" size="sm" variant="outline" onClick={() => setConfirmation("current")}>Revoke current session</Button>
              <Button type="button" size="sm" variant="destructive" onClick={() => setConfirmation("all")}>Revoke all my sessions</Button>
            </div>
            {revoke.error ? <p role="alert" className="mt-3 text-xs text-destructive">{describe(revoke.error)}</p> : null}
          </SettingsCard>
          <SettingsCard title="Sessions" description="Sessions are scoped to the active merchant membership.">
            {sessionsQuery.isError ? <SettingsError message="Sessions could not be loaded." onRetry={() => void sessionsQuery.refetch()} /> : null}
            {sessionsQuery.isLoading ? <SettingsLoading label="Loading sessions" /> : null}
            {sessionsQuery.data ? (
              <DataTable columns={sessionColumns} data={sessionsQuery.data.items} emptyMessage="No sessions found." maxHeight="320px" />
            ) : null}
          </SettingsCard>
          <SettingsCard title="Security activity" description="Authentication and session events recorded by the backend.">
            {eventsQuery.isError ? <SettingsError message="Security activity could not be loaded." onRetry={() => void eventsQuery.refetch()} /> : null}
            {eventsQuery.isLoading ? <SettingsLoading label="Loading security activity" /> : null}
            {eventsQuery.data ? (
              <DataTable columns={eventColumns} data={eventsQuery.data.items} emptyMessage="No security events recorded." maxHeight="360px" />
            ) : null}
          </SettingsCard>
        </>
      )}
      <ConfirmActionDialog
        open={confirmation !== null}
        onOpenChange={(open) => !open && setConfirmation(null)}
        title={confirmation === "all" ? "Revoke all active sessions?" : "Revoke the current session?"}
        description="This signs you out of this browser and invalidates the selected local session records."
        confirmLabel="Revoke"
        destructive
        pending={revoke.isPending}
        onConfirm={() => {
          if (!confirmation) return;
          revoke.mutate(confirmation);
        }}
      />
    </SettingsSurface>
  );
}

export function TeamPanel() {
  const queryClient = useQueryClient();
  const { can } = useAuth();
  const canRead = can("team:read");
  const canManage = can("team:manage");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState<UserRole>("viewer");
  const [inviteToken, setInviteToken] = useState<string | null>(null);
  const [removalTarget, setRemovalTarget] = useState<TeamMember | null>(null);

  const membersQuery = useQuery({
    queryKey: ["phase16", "team", "members"],
    queryFn: listTeam,
    enabled: canRead,
  });

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["phase16", "team", "members"] });
  const invite = useMutation({
    mutationFn: () => inviteTeamMember({ email, full_name: fullName, role }),
    onSuccess: (result) => {
      setInviteToken(result.dev_delivery_token ?? null);
      setEmail("");
      setFullName("");
      setRole("viewer");
      void invalidate();
      toast.success("Invitation created", { description: "The member can sign in after accepting the local invitation." });
    },
  });
  const changeRole = useMutation({
    mutationFn: ({ userId, nextRole }: { userId: string; nextRole: UserRole }) => updateTeamMemberRole(userId, nextRole),
    onSuccess: invalidate,
  });
  const toggleActive = useMutation({
    mutationFn: ({ userId, active }: { userId: string; active: boolean }) => setTeamMemberActive(userId, active),
    onSuccess: invalidate,
  });
  const remove = useMutation({
    mutationFn: (userId: string) => removeTeamMember(userId),
    onSuccess: () => {
      setRemovalTarget(null);
      void invalidate();
    },
  });

  const columns: ColumnDef<TeamMember>[] = [
    {
      accessorKey: "full_name",
      header: "Member",
      cell: ({ row }) => (
        <div className="min-w-0">
          <p className="truncate text-xs font-medium text-foreground">{row.original.full_name}</p>
          <p className="truncate text-[11px] text-muted-foreground">{row.original.email}</p>
        </div>
      ),
    },
    {
      accessorKey: "role",
      header: "Role",
      cell: ({ row }) =>
        canManage ? (
          <NativeSelect
            aria-label={`Role for ${row.original.email}`}
            value={row.original.role}
            disabled={changeRole.isPending}
            onChange={(event) => changeRole.mutate({ userId: row.original.id, nextRole: event.target.value as UserRole })}
          >
            {ROLE_OPTIONS.map((option) => <option key={option} value={option}>{option}</option>)}
          </NativeSelect>
        ) : (
          <Badge variant="neutral">{row.original.role}</Badge>
        ),
    },
    {
      accessorKey: "is_active",
      header: "State",
      cell: ({ row }) => <Badge variant={row.original.is_active ? "success" : "neutral"}>{row.original.is_active ? "Active" : "Inactive"}</Badge>,
    },
    {
      accessorKey: "created_at",
      header: "Added",
      cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeWithPreferences(row.original.created_at)}</span>,
    },
    {
      id: "actions",
      header: "Actions",
      cell: ({ row }) =>
        canManage ? (
          <div className="flex flex-wrap gap-1">
            <Button
              type="button"
              size="sm"
              variant="secondary"
              disabled={toggleActive.isPending || row.original.is_active}
              onClick={() => toggleActive.mutate({ userId: row.original.id, active: true })}
            >
              Activate
            </Button>
            <Button
              type="button"
              size="sm"
              variant="ghost"
              disabled={toggleActive.isPending || !row.original.is_active}
              onClick={() => toggleActive.mutate({ userId: row.original.id, active: false })}
            >
              Deactivate
            </Button>
            <Button type="button" size="sm" variant="ghost" onClick={() => setRemovalTarget(row.original)}>Remove</Button>
          </div>
        ) : (
          <span className="text-[11px] text-muted-foreground">Read only</span>
        ),
    },
  ];

  const mutationError = invite.error ?? changeRole.error ?? toggleActive.error ?? remove.error;

  return (
    <SettingsSurface title="Team" description="Merchant-scoped workspace membership and local invitations.">
      <MfaUnavailableCard />
      {!canRead ? (
        <SettingsCard title="Access restricted" description="Only owners and admins can inspect workspace membership.">
          <p className="text-xs text-muted-foreground">Your role does not include team:read.</p>
        </SettingsCard>
      ) : (
        <>
          {canManage ? (
            <SettingsCard title="Invite a member" description="Invitations are local development records and do not send external email.">
              <form
                className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4"
                onSubmit={(event) => {
                  event.preventDefault();
                  invite.mutate();
                }}
              >
                <SettingsField label="Email">
                  <Input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required disabled={invite.isPending} />
                </SettingsField>
                <SettingsField label="Full name">
                  <Input value={fullName} onChange={(event) => setFullName(event.target.value)} required disabled={invite.isPending} />
                </SettingsField>
                <SettingsField label="Role">
                  <NativeSelect value={role} onChange={(event) => setRole(event.target.value as UserRole)} disabled={invite.isPending}>
                    {ROLE_OPTIONS.map((option) => <option key={option} value={option}>{option}</option>)}
                  </NativeSelect>
                </SettingsField>
                <div className="flex items-end">
                  <Button type="submit" className="w-full" disabled={invite.isPending}>Create invitation</Button>
                </div>
              </form>
              {inviteToken ? (
                <div className="mt-4 rounded-lg border border-blue-200 bg-primary-soft/50 px-3 py-2 text-xs text-primary">
                  <p className="font-medium">Development invitation token</p>
                  <p className="mt-1 break-all font-mono text-[11px]">{inviteToken}</p>
                  <p className="mt-1 text-[11px]">Store it securely before leaving this page. It is not shown again.</p>
                </div>
              ) : null}
            </SettingsCard>
          ) : null}
          <SettingsCard title="Members" badge={`${membersQuery.data?.total ?? 0} members`}>
            {membersQuery.isError ? <SettingsError message="Team members could not be loaded." onRetry={() => void membersQuery.refetch()} /> : null}
            {membersQuery.isLoading ? <SettingsLoading label="Loading team members" /> : null}
            {membersQuery.data ? (
              <DataTable columns={columns} data={membersQuery.data.items} emptyMessage="No workspace members found." maxHeight="420px" />
            ) : null}
            {mutationError ? <p role="alert" className="mt-3 text-xs text-destructive">{describe(mutationError)}</p> : null}
          </SettingsCard>
        </>
      )}
      <ConfirmActionDialog
        open={removalTarget !== null}
        onOpenChange={(open) => !open && setRemovalTarget(null)}
        title="Remove workspace member?"
        description={`This removes ${removalTarget?.email ?? "the member"} and revokes their local sessions. It cannot be undone.`}
        confirmLabel="Remove member"
        destructive
        pending={remove.isPending}
        onConfirm={() => {
          if (removalTarget) remove.mutate(removalTarget.id);
        }}
      />
    </SettingsSurface>
  );
}
