import { z } from "zod";

const key = z.string().min(1).max(160);
const text = z.string().min(1).max(2400);
const integer = z.number().int().safe();
const base = { id: key, evidence_refs: z.array(key).max(16) };
const cell = z.discriminatedUnion("kind", [
  z.object({ kind: z.enum(["text", "status"]), value: z.string().max(240) }),
  z.object({ kind: z.literal("date"), value: z.string() }),
  z.object({ kind: z.literal("currency"), fact_id: key }),
  z.object({ kind: z.literal("record"), evidence_id: key }),
  z.object({ kind: z.literal("percentage"), change_fact_id: key, baseline_fact_id: key, basis_points: integer }),
]);

export const responseBlockSchema = z.discriminatedUnion("type", [
  z.object({ ...base, type: z.enum(["paragraph", "insight", "recommendation", "warning", "limitation"]), text }),
  z.object({ ...base, type: z.literal("heading"), text, level: z.union([z.literal(2), z.literal(3)]) }),
  z.object({ ...base, type: z.enum(["bullet_list", "numbered_list", "follow_up_questions"]), items: z.array(text).min(1).max(12) }),
  z.object({ ...base, type: z.enum(["metric_card", "metric_grid"]), fact_ids: z.array(key).min(1).max(8) }),
  z.object({ ...base, type: z.enum(["comparison_table", "data_table"]), title: text, columns: z.array(key).min(1).max(8), rows: z.array(z.array(cell).max(8)).min(1).max(30) }),
  z.object({ ...base, type: z.enum(["calculation", "financial_breakdown"]), title: text, trace_id: key, formula: text, rounding: text, fact_ids: z.array(key).min(1).max(24) }),
  z.object({ ...base, type: z.enum(["evidence", "citation"]) }),
  z.object({ ...base, type: z.literal("divider") }),
  z.object({ ...base, type: z.enum(["line_chart", "bar_chart", "donut_chart", "waterfall_chart"]), dataset_id: key, title: text, summary: text, x_field: z.literal("label"), y_fields: z.array(key).min(1).max(4) }),
]);

export const responseEnvelopeSchema = z.object({
  schema_version: z.literal("1"),
  message_id: key,
  conversation_id: key,
  response_status: key,
  response_mode: z.enum(["auto", "concise", "detailed", "deep_analysis"]),
  resolved_intent: key,
  generated_at: z.string(),
  data_as_of: z.string().nullable(),
  blocks: z.array(responseBlockSchema).min(1).max(20),
  facts: z.array(z.object({
    fact_id: key, metric: key, amount_paise: integer, currency: z.literal("INR"),
    start: z.string(), end: z.string(), evidence_id: key,
    calculation_ref: key, data_cutoff: z.string(),
  })).max(160),
  datasets: z.array(z.object({
    id: key, labels: z.array(key).min(1).max(30), series: z.record(key, z.array(key).max(30)),
  })).max(3),
  evidence_references: z.array(key).max(32),
  validation_summary: key,
  generation_origin: key,
});

export type ResponseEnvelope = z.infer<typeof responseEnvelopeSchema>;
export type ResponseBlock = z.infer<typeof responseBlockSchema>;

export function safeSourcePath(path: string | null | undefined): string | undefined {
  return path && /^\/(?:settlements|transactions|refunds|invoices|documents|reconciliation|reports)(?:\/[a-z0-9_-]+)*\/?$/i.test(path)
    ? path : undefined;
}
