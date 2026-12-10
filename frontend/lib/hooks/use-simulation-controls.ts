"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  ApiError,
  pauseSimulation,
  resumeSimulation,
  startSimulation,
  stopSimulation,
  triggerSimulationAnomaly,
  updateSimulationConfig,
  type SimulationStatusResponse,
} from "@/lib/api/client";
import { invalidateSimulationData, simulationKeys } from "@/lib/api/queries";

function describeError(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Simulation request failed.";
}

export function useSimulationControls() {
  const queryClient = useQueryClient();

  const succeeded = (message: string) => (data: SimulationStatusResponse) => {
    queryClient.setQueryData(simulationKeys.status(), data);
    void invalidateSimulationData(queryClient);
    toast.success(message, { description: `Engine status: ${data.status}` });
  };

  const failed = (error: unknown) => {
    toast.error("Simulation control failed", { description: describeError(error) });
  };

  const start = useMutation({
    mutationFn: startSimulation,
    onSuccess: succeeded("Simulation started"),
    onError: failed,
  });

  const pause = useMutation({
    mutationFn: pauseSimulation,
    onSuccess: succeeded("Simulation paused"),
    onError: failed,
  });

  const resume = useMutation({
    mutationFn: resumeSimulation,
    onSuccess: succeeded("Simulation resumed"),
    onError: failed,
  });

  const stop = useMutation({
    mutationFn: stopSimulation,
    onSuccess: succeeded("Simulation stopped"),
    onError: failed,
  });

  const configure = useMutation({
    mutationFn: updateSimulationConfig,
    onSuccess: succeeded("Simulation speed updated"),
    onError: failed,
  });

  const anomaly = useMutation({
    mutationFn: triggerSimulationAnomaly,
    onSuccess: async (result) => {
      await invalidateSimulationData(queryClient);
      if (result.scheduled) {
        toast.success("Anomaly scheduled", { description: result.operation_id ?? undefined });
      } else {
        toast.warning("Anomaly not scheduled", {
          description: "Start the engine before triggering a simulated scenario.",
        });
      }
    },
    onError: failed,
  });

  const error = start.error ?? pause.error ?? resume.error ?? stop.error ?? configure.error ?? anomaly.error;

  return {
    start,
    pause,
    resume,
    stop,
    configure,
    anomaly,
    isBusy:
      start.isPending || pause.isPending || resume.isPending || stop.isPending || configure.isPending || anomaly.isPending,
    errorMessage: error ? describeError(error) : null,
  };
}
