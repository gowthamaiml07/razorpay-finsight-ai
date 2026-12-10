export const SYNTHETIC_NOTICE =
  "Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications.";

export const DARK_THEME_REASON =
  "Dark theme is not enabled because not all financial modules have verified dark tokens.";

export const DETECTION_INDEPENDENT_NOTICE =
  "Notification preferences affect display only; financial anomaly detection and alert creation remain active.";

export const MODEL_THRESHOLD_NOTE = "Anomaly scores are not fraud probabilities.";

export const SETTINGS_VIEWS = [
  "overview",
  "merchant",
  "general",
  "appearance",
  "financial",
  "simulation",
  "transactions",
  "payment-methods",
  "settlement",
  "refund",
  "invoice",
  "scenarios",
  "sessions",
  "security",
  "team",
  "live-monitor",
  "notifications",
  "anomaly-detection",
  "model-management",
  "ai-provider",
  "ai-configuration",
  "ai-models",
  "ai-usage",
  "ai-diagnostics",
  "ai-playground",
  "ai-tools",
  "reports",
  "system",
  "data",
  "activity",
  "about",
  "restore-defaults",
  "diagnostics",
] as const;

export type SettingsView = (typeof SETTINGS_VIEWS)[number];

export const DEFAULT_SETTINGS_VIEW: SettingsView = "simulation";

export type SettingsNavGroup = {
  label: string;
  items: { id: SettingsView; label: string }[];
};

export const SETTINGS_NAV_GROUPS: SettingsNavGroup[] = [
  {
    label: "Merchant",
    items: [
      { id: "overview", label: "Overview" },
      { id: "merchant", label: "Merchant profile" },
      { id: "general", label: "General preferences" },
      { id: "appearance", label: "Appearance" },
      { id: "financial", label: "Financial preferences" },
    ],
  },
  {
    label: "Preferences",
    items: [
      { id: "notifications", label: "Notifications" },
      { id: "anomaly-detection", label: "Anomaly detection" },
      { id: "reports", label: "Reports" },
      { id: "restore-defaults", label: "Restore defaults" },
    ],
  },
  {
    label: "AI",
    items: [
      { id: "ai-provider", label: "Provider" },
      { id: "ai-configuration", label: "Configuration" },
      { id: "ai-models", label: "Models" },
      { id: "ai-usage", label: "Usage" },
      { id: "ai-diagnostics", label: "AI Diagnostics" },
      { id: "ai-playground", label: "Playground" },
      { id: "ai-tools", label: "Tools" },
    ],
  },
  {
    label: "Simulation",
    items: [
      { id: "simulation", label: "Engine controls" },
      { id: "transactions", label: "Transactions" },
      { id: "payment-methods", label: "Payment methods" },
      { id: "settlement", label: "Settlement" },
      { id: "refund", label: "Refund" },
      { id: "invoice", label: "Invoice" },
      { id: "scenarios", label: "Scenario library" },
      { id: "sessions", label: "Sessions" },
    ],
  },
  {
    label: "Security",
    items: [
      { id: "security", label: "Security & sessions" },
      { id: "team", label: "Team access" },
    ],
  },
  {
    label: "Monitoring",
    items: [
      { id: "live-monitor", label: "Live monitor" },
      { id: "model-management", label: "Model management" },
      { id: "diagnostics", label: "Diagnostics" },
    ],
  },
  {
    label: "Integrations",
    items: [{ id: "activity", label: "Activity log" }],
  },
  {
    label: "System",
    items: [
      { id: "system", label: "System health" },
      { id: "data", label: "Data management" },
      { id: "about", label: "About" },
    ],
  },
];

export const VIEW_LABELS: Record<SettingsView, string> = {
  overview: "Overview",
  merchant: "Merchant profile",
  general: "General preferences",
  appearance: "Appearance",
  financial: "Financial preferences",
  simulation: "Engine controls",
  transactions: "Transaction simulation",
  "payment-methods": "Payment method distribution",
  settlement: "Settlement simulation",
  refund: "Refund simulation",
  invoice: "Invoice simulation",
  scenarios: "Scenario library",
  sessions: "Simulation sessions",
  security: "Security & sessions",
  team: "Team access",
  "live-monitor": "Live monitor",
  notifications: "Notifications",
  "anomaly-detection": "Anomaly detection",
  "model-management": "Model management",
  "ai-provider": "AI provider",
  "ai-configuration": "AI configuration",
  "ai-models": "AI models",
  "ai-usage": "AI usage",
  "ai-diagnostics": "AI diagnostics",
  "ai-playground": "AI playground",
  "ai-tools": "AI tools",
  reports: "Report preferences",
  system: "System health",
  data: "Data management",
  activity: "Activity log",
  about: "About",
  "restore-defaults": "Restore defaults",
  diagnostics: "Performance diagnostics",
};
