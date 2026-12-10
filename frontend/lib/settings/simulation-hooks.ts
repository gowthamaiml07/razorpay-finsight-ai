"use client";

import { useMutation, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  cancelScenarioExecution,
  patchSimulationConfig,
  queueScenario,
  resetCircuitBreaker,
  restoreSimulationConfig,
  triggerSimulationAnomaly,
  type ScenarioRun,
  type SimulationConfig,
  type SimulationConfigPatch,
} from "@/lib/api/settings-phase15";
import { phase15Keys } from "@/lib/settings/queries";
import { describeSettingsError } from "@/lib/settings/hooks";

function invalidatedSimulationKeys(queryClient: QueryClient): Promise<unknown>[] {
  return [
    queryClient.invalidateQueries({ queryKey: phase15Keys.simulationConfig() }),
    queryClient.invalidateQueries({ queryKey: phase15Keys.simulationStatus() }),
    queryClient.invalidateQueries({ queryKey: phase15Keys.simulationMetrics() }),
    queryClient.invalidateQueries({ queryKey: phase15Keys.liveMonitor() }),
    queryClient.invalidateQueries({ queryKey: phase15Keys.sessions({}) }),
    queryClient.invalidateQueries({ queryKey: phase15Keys.scenarioExecutions({}) }),
  ];
}

export function usePatchSimulationConfig() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (patch: SimulationConfigPatch) => patchSimulationConfig(patch),
    onSuccess: async (data: SimulationConfig) => {
      queryClient.setQueryData(phase15Keys.simulationConfig(), data);
      await Promise.all(invalidatedSimulationKeys(queryClient));
      toast.success("Simulation configuration saved", { description: `Configuration version ${data.version}` });
    },
    onError: (error: unknown) => toast.error("Configuration update failed", { description: describeSettingsError(error) }),
  });
}

export function useRestoreSimulationConfig() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: restoreSimulationConfig,
    onSuccess: async () => {
      await Promise.all(invalidatedSimulationKeys(queryClient));
      toast.success("Simulation configuration restored to defaults");
    },
    onError: (error: unknown) => toast.error("Restore failed", { description: describeSettingsError(error) }),
  });
}

export function useResetCircuitBreaker() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: resetCircuitBreaker,
    onSuccess: async () => {
      await Promise.all(invalidatedSimulationKeys(queryClient));
      toast.success("Circuitbreaker reset");
    },
    onError: (error: unknown) => toast.error("Circuitbreaker reset failed", { description: describeSettingsError(error) }),
  });
}

export function useQueueScenario() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ScenarioRun) => queueScenario(payload),
    onSuccess: async () => {
      await Promise.all(invalidatedSimulationKeys(queryClient));
      toast.success("Scenario queued", { description: "Execution detail is polled while pending or running." });
    },
    onError: (error: unknown) => toast.error("Scenario could not be queued", { description: describeSettingsError(error) }),
  });
}

export function useCancelScenario() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (executionId: string) => cancelScenarioExecution(executionId),
    onSuccess: async () => {
      await Promise.all(invalidatedSimulationKeys(queryClient));
      toast.success("Scenario cancelled");
    },
    onError: (error: unknown) => toast.error("Scenario cancellation failed", { description: describeSettingsError(error) }),
  });
}

export function useDevAnomalyTrigger() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: triggerSimulationAnomaly,
    onSuccess: async (result) => {
      await Promise.all(invalidatedSimulationKeys(queryClient));
      if (result.scheduled) toast.success("Simulated anomaly scheduled");
      else toast.warning("Anomaly not scheduled", { description: "Start the engine before triggering a simulated scenario." });
    },
    onError: (error: unknown) => toast.error("Anomaly trigger failed", { description: describeSettingsError(error) }),
  });
}
