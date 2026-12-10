export const KNOWLEDGE_VIEW_IDS = [
  "overview",
  "sources",
  "retrieval",
  "answers",
  "evaluation",
  "diagnostics",
] as const;

export type KnowledgeViewId = (typeof KNOWLEDGE_VIEW_IDS)[number];

export const DEFAULT_KNOWLEDGE_VIEW: KnowledgeViewId = "overview";

export function parseKnowledgeView(value: string | null | undefined): KnowledgeViewId {
  return KNOWLEDGE_VIEW_IDS.find((item) => item === value) ?? DEFAULT_KNOWLEDGE_VIEW;
}

export function knowledgeViewHref(view: KnowledgeViewId): string {
  return `${"/knowledge"}?view=${view}`;
}
