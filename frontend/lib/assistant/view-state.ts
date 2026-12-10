export const ASSISTANT_VIEW_IDS = ["conversation", "activity", "saved", "diagnostics"] as const;

export type AssistantViewId = (typeof ASSISTANT_VIEW_IDS)[number];

export const DEFAULT_ASSISTANT_VIEW: AssistantViewId = "conversation";

export function parseAssistantView(value: string | null | undefined): AssistantViewId {
  return ASSISTANT_VIEW_IDS.find((item) => item === value) ?? DEFAULT_ASSISTANT_VIEW;
}

export function assistantViewHref(view: AssistantViewId, conversationId?: string): string {
  const base = conversationId ? `/assistant/${encodeURIComponent(conversationId)}` : "/assistant";
  return `${base}?view=${view}`;
}
