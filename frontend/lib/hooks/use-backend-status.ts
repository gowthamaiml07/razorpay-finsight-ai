"use client";

import { useQuery } from "@tanstack/react-query";
import {
  ApiError,
  type ConfigResponse,
  type DatabaseHealthResponse,
  type HealthResponse,
  type SimulationStatusResponse,
} from "@/lib/api/client";
import { backendQueries } from "@/lib/api/queries";

function errorMessage(error: Error | null): string {
  if (!error) return "Backend request failed.";
  if (error instanceof ApiError) return error.message;
  return error.message;
}

export function useBackendStatus() {
  const healthQuery = useQuery(backendQueries.health());
  const configQuery = useQuery(backendQueries.config());
  const databaseQuery = useQuery(backendQueries.database());
  const simulationQuery = useQuery(backendQueries.simulation());
  const isLoading =
    healthQuery.isLoading || configQuery.isLoading || databaseQuery.isLoading || simulationQuery.isLoading;
  const isError =
    healthQuery.isError || configQuery.isError || databaseQuery.isError || simulationQuery.isError;
  const error =
    healthQuery.error ??
    configQuery.error ??
    databaseQuery.error ??
    simulationQuery.error;

  return {
    health: healthQuery.data as HealthResponse | undefined,
    config: configQuery.data as ConfigResponse | undefined,
    database: databaseQuery.data as DatabaseHealthResponse | undefined,
    simulation: simulationQuery.data as SimulationStatusResponse | undefined,
    isLoading,
    isFetching:
      healthQuery.isFetching || configQuery.isFetching || databaseQuery.isFetching || simulationQuery.isFetching,
    isError,
    errorMessage: errorMessage(error as Error | null),
    refetch: () => {
      void healthQuery.refetch();
      void configQuery.refetch();
      void databaseQuery.refetch();
      void simulationQuery.refetch();
    },
  };
}
