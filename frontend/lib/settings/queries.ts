import { useQuery } from "@tanstack/react-query";
import {
  getLiveMonitor,
  getModelManagement,
  getScenarioDefinitions,
  getScenarioExecution,
  listScenarioExecutions,
  getSettingsActivity,
  getSettingsAggregate,
  getSettingsCategory,
  getSettingsDataSummary,
  getSettingsDiagnostics,
  getSettingsSystemHealth,
  getSimulationConfig,
  getSimulationMetrics,
  getSimulationSession,
  getSimulationSessions,
  getSimulationStatus,
  type SimulationSessionFilters,
} from "@/lib/api/settings-phase15";

export const phase15Keys = {
  all: ["phase15-settings"] as const,
  settingsAggregate: () => [...phase15Keys.all, "settings", "aggregate"] as const,
  settingsCategory: (category: string) => [...phase15Keys.all, "settings", "category", category] as const,
  settingsActivity: (params: Record<string, unknown>) => [...phase15Keys.all, "settings", "activity", params] as const,
  settingsHealth: () => [...phase15Keys.all, "settings", "system-health"] as const,
  settingsData: () => [...phase15Keys.all, "settings", "data-summary"] as const,
  settingsDiagnostics: () => [...phase15Keys.all, "settings", "diagnostics"] as const,
  modelManagement: () => [...phase15Keys.all, "settings", "model-management"] as const,
  simulationConfig: () => [...phase15Keys.all, "simulation", "config"] as const,
  simulationStatus: () => [...phase15Keys.all, "simulation", "status"] as const,
  simulationMetrics: () => [...phase15Keys.all, "simulation", "metrics"] as const,
  liveMonitor: () => [...phase15Keys.all, "simulation", "live-monitor"] as const,
  sessions: (params: Record<string, unknown>) => [...phase15Keys.all, "simulation", "sessions", params] as const,
  session: (id: string) => [...phase15Keys.all, "simulation", "session", id] as const,
  scenarioDefinitions: () => [...phase15Keys.all, "simulation", "scenario-definitions"] as const,
  scenarioExecutions: (params: Record<string, unknown>) =>
    [...phase15Keys.all, "simulation", "scenario-executions", params] as const,
  scenarioExecution: (id: string) => [...phase15Keys.all, "simulation", "scenario-execution", id] as const,
};

export const phase15InvalidationKeys = {
  settings: [
    phase15Keys.all,
    phase15Keys.settingsAggregate(),
    phase15Keys.settingsCategory("general"),
    phase15Keys.settingsCategory("merchant"),
    phase15Keys.settingsCategory("appearance"),
    phase15Keys.settingsCategory("financial"),
    phase15Keys.settingsCategory("notifications"),
    phase15Keys.settingsCategory("reports"),
    phase15Keys.settingsCategory("anomaly-detection"),
    phase15Keys.settingsActivity({}),
  ],
  simulation: [
    phase15Keys.simulationConfig(),
    phase15Keys.simulationStatus(),
    phase15Keys.simulationMetrics(),
    phase15Keys.liveMonitor(),
    phase15Keys.sessions({}),
    phase15Keys.scenarioDefinitions(),
    phase15Keys.scenarioExecutions({}),
  ],
  model: [phase15Keys.modelManagement()],
  health: [phase15Keys.settingsHealth(), phase15Keys.settingsData(), phase15Keys.settingsDiagnostics()],
};

export function usePhase15Query<TQueryFn extends (...args: never[]) => Promise<unknown>>(
  queryKey: readonly unknown[],
  queryFn: TQueryFn,
  options: { enabled?: boolean; refetchInterval?: number | false; staleTime?: number } = {},
) {
  return useQuery({
    queryKey,
    queryFn: queryFn as () => Promise<Awaited<ReturnType<TQueryFn>>>,
    retry: 1,
    ...options,
  });
}

export const phase15Queries = {
  settingsAggregate: () => ({
    queryKey: phase15Keys.settingsAggregate(),
    queryFn: getSettingsAggregate,
    staleTime: 15_000,
  }),
  settingsCategory: (category: string) => ({
    queryKey: phase15Keys.settingsCategory(category),
    queryFn: () => getSettingsCategory(category),
    staleTime: 15_000,
  }),
  settingsActivity: (params: { page: number; page_size: number; category?: string }) => ({
    queryKey: phase15Keys.settingsActivity(params),
    queryFn: () => getSettingsActivity(params),
  }),
  settingsHealth: () => ({ queryKey: phase15Keys.settingsHealth(), queryFn: getSettingsSystemHealth }),
  settingsData: () => ({ queryKey: phase15Keys.settingsData(), queryFn: getSettingsDataSummary, staleTime: 60_000 }),
  settingsDiagnostics: () => ({ queryKey: phase15Keys.settingsDiagnostics(), queryFn: getSettingsDiagnostics }),
  modelManagement: () => ({ queryKey: phase15Keys.modelManagement(), queryFn: getModelManagement }),
  simulationConfig: () => ({ queryKey: phase15Keys.simulationConfig(), queryFn: getSimulationConfig }),
  simulationStatus: () => ({
    queryKey: phase15Keys.simulationStatus(),
    queryFn: getSimulationStatus,
    refetchInterval: 5_000,
  }),
  simulationMetrics: () => ({
    queryKey: phase15Keys.simulationMetrics(),
    queryFn: getSimulationMetrics,
    refetchInterval: 5_000,
  }),
  liveMonitor: () => ({ queryKey: phase15Keys.liveMonitor(), queryFn: getLiveMonitor, refetchInterval: 3_000 }),
  sessions: (params: SimulationSessionFilters) => ({
    queryKey: phase15Keys.sessions(params),
    queryFn: () => getSimulationSessions(params),
  }),
  session: (id: string) => ({ queryKey: phase15Keys.session(id), queryFn: () => getSimulationSession(id) }),
  scenarioDefinitions: () => ({ queryKey: phase15Keys.scenarioDefinitions(), queryFn: getScenarioDefinitions }),
  scenarioExecutions: (params: { page: number; page_size: number; status?: string }) => ({
    queryKey: phase15Keys.scenarioExecutions(params),
    queryFn: () => listScenarioExecutions(params),
  }),
  scenarioExecution: (id: string) => ({
    queryKey: phase15Keys.scenarioExecution(id),
    queryFn: () => getScenarioExecution(id),
    refetchInterval: (query: { state: { data?: { status?: string } } }) =>
      query.state.data?.status === "pending" || query.state.data?.status === "running" ? 1_500 : false,
  }),
};
