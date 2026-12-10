"use client";

import { useMutation, useQuery, useQueryClient, type UseQueryOptions } from "@tanstack/react-query";
import { toast } from "sonner";
import type { z } from "zod";
import {
  getModelManagement,
  getSettingsCategory,
  getSettingsDataSummary,
  getSettingsDiagnostics,
  getSettingsSystemHealth,
  patchSettingsCategory,
  restoreSettingsDefaults,
} from "@/lib/api/settings-phase15";
import { phase15Keys } from "@/lib/settings/queries";

export function describeSettingsError(error: unknown): string {
  if (error instanceof Error) return error.message;
  return "The settings request failed.";
}

export function useSettingsCategory<T>(category: string, schema: z.ZodType<T>) {
  return useQuery({
    queryKey: phase15Keys.settingsCategory(category),
    queryFn: async () => {
      const payload = await getSettingsCategory(category);
      const parsed = schema.safeParse(payload);
      if (!parsed.success) throw new Error("The settings response did not match the expected schema.");
      return parsed.data;
    },
  });
}

export function useSystemHealth() {
  return useQuery({ queryKey: phase15Keys.settingsHealth(), queryFn: getSettingsSystemHealth });
}

export function useDataSummary() {
  return useQuery({ queryKey: phase15Keys.settingsData(), queryFn: getSettingsDataSummary, staleTime: 60_000 });
}

export function useDiagnostics(options: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: phase15Keys.settingsDiagnostics(),
    queryFn: getSettingsDiagnostics,
    ...options,
  } satisfies UseQueryOptions);
}

export function useModelManagement() {
  return useQuery({ queryKey: phase15Keys.modelManagement(), queryFn: getModelManagement });
}

export function usePatchSettings(category: string, successMessage: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: Record<string, unknown>) => patchSettingsCategory(category, body),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: phase15Keys.settingsAggregate() });
      await queryClient.invalidateQueries({ queryKey: phase15Keys.settingsCategory(category) });
      await queryClient.invalidateQueries({ queryKey: phase15Keys.settingsActivity({}) });
      toast.success(successMessage);
    },
    onError: (error: unknown) => toast.error("Settings update failed", { description: describeSettingsError(error) }),
  });
}

export function useRestoreDefaults() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (categories: string[]) => restoreSettingsDefaults(categories),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: phase15Keys.settingsAggregate() });
      await queryClient.invalidateQueries({ queryKey: ["phase15-settings", "settings", "category"] });
      await queryClient.invalidateQueries({ queryKey: phase15Keys.settingsActivity({}) });
      toast.success("Defaults restored");
    },
    onError: (error: unknown) => toast.error("Restore failed", { description: describeSettingsError(error) }),
  });
}
