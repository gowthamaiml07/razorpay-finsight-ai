"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import type { AssistantStructuredResponse } from "@/lib/api/assistant";
import { responseEnvelopeSchema, safeSourcePath, type ResponseBlock, type ResponseEnvelope } from "@/lib/assistant/response-composition";
import { formatBps, formatPaise } from "@/lib/format";

type Props = {
  envelope: unknown;
  citations: AssistantStructuredResponse["citations"];
  onEvidence: () => void;
  onFollowUp?: (question: string) => void;
};

function RichText({ text, context }: { text: string; context: RenderContext }) {
  return text.split(/(\[\[(?:fact|cite):[a-zA-Z0-9:_-]{1,160}\]\]|\*\*[^*\n]+\*\*|\*[^*\n]+\*)/g).map((part, index) => (
    part.startsWith("[[fact:") ? amount(context, part.slice(7, -2))
      : part.startsWith("[[cite:") ? context.cite(part.slice(7, -2)) :
    part.startsWith("**") && part.endsWith("**") ? <strong key={index}>{part.slice(2, -2)}</strong>
      : part.startsWith("*") && part.endsWith("*") && part.length > 2 ? <em key={index}>{part.slice(1, -1)}</em>
        : part
  ));
}

function DataTable({ title, columns, rows }: { title: string; columns: string[]; rows: ReactNode[][] }) {
  return (
    <div className="max-w-full overflow-x-auto rounded-lg border border-border" tabIndex={0} aria-label={title}>
      <table className="w-full border-collapse text-left text-sm">
        <caption className="px-3 py-2 text-left font-medium">{title}</caption>
        <thead className="bg-muted">
          <tr>{columns.map((column, index) => <th key={index} scope="col" className="px-3 py-2">{column}</th>)}</tr>
        </thead>
        <tbody>{rows.map((row, index) => (
          <tr key={index} className="border-t border-border">
            {row.map((cell, column) => <td key={column} className="px-3 py-2 tabular-nums">{cell}</td>)}
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}

type RenderContext = {
  facts: Map<string, ResponseEnvelope["facts"][number]>;
  datasets: Map<string, ResponseEnvelope["datasets"][number]>;
  cite: (id: string) => ReactNode;
  onFollowUp: Props["onFollowUp"];
};

function amount(context: RenderContext, id: string): string {
  const fact = context.facts.get(id);
  return fact ? formatPaise(fact.amount_paise, { showPaise: true }) : "Unavailable";
}

function renderBlock(block: ResponseBlock, context: RenderContext): ReactNode {
  switch (block.type) {
    case "paragraph":
    case "insight":
    case "recommendation":
      return <p className="whitespace-pre-wrap leading-relaxed"><RichText text={block.text} context={context} /></p>;
    case "warning":
    case "limitation":
      return <p className="border-l-2 border-border pl-3 text-muted-foreground"><RichText text={block.text} context={context} /></p>;
    case "heading":
      return block.level === 2 ? <h2 className="font-semibold">{block.text}</h2> : <h3 className="font-medium">{block.text}</h3>;
    case "bullet_list":
    case "numbered_list": {
      const List = block.type === "bullet_list" ? "ul" : "ol";
      return <List className={block.type === "bullet_list" ? "list-disc pl-5" : "list-decimal pl-5"}>{block.items.map((item, index) => <li key={index}><RichText text={item} context={context} /></li>)}</List>;
    }
    case "follow_up_questions":
      return context.onFollowUp && <div className="flex flex-wrap gap-2">{block.items.map((item, index) => (
        <button key={index} type="button" onClick={() => context.onFollowUp?.(item)} className="rounded-md border border-border px-3 py-1.5 text-left text-primary hover:bg-muted">{item}</button>
      ))}</div>;
    case "metric_card":
    case "metric_grid":
      return <dl className="grid gap-3 sm:grid-cols-2">{block.fact_ids.map((id) => {
        const fact = context.facts.get(id);
        return fact && <div key={id} className="min-w-0"><dt>{fact.metric}</dt><dd className="text-lg font-semibold tabular-nums">{amount(context, id)}</dd><dd className="text-xs text-muted-foreground">{fact.start} to {fact.end}</dd></div>;
      })}</dl>;
    case "comparison_table":
    case "data_table":
      return <DataTable title={block.title} columns={block.columns} rows={block.rows.map((row) => row.map((cell) => {
        switch (cell.kind) {
          case "currency": return <span className="whitespace-nowrap">{amount(context, cell.fact_id)}</span>;
          case "record": return context.cite(cell.evidence_id);
          case "percentage": return formatBps(cell.basis_points);
          case "date": return <time dateTime={cell.value} className="whitespace-nowrap">{cell.value}</time>;
          default: return cell.value;
        }
      }))} />;
    case "calculation":
    case "financial_breakdown":
      return <section className="space-y-2"><p>{block.formula}</p><DataTable title={block.title} columns={["Component", "Amount"]} rows={block.fact_ids.map((id) => [context.facts.get(id)?.metric, <span key={id} className="whitespace-nowrap">{amount(context, id)}</span>])} /><p className="text-xs text-muted-foreground">{block.rounding}</p></section>;
    case "evidence":
    case "citation":
      return <div aria-label="Sources" className="flex flex-wrap gap-2">{block.evidence_refs.map(context.cite)}</div>;
    case "divider":
      return <hr className="border-border" />;
    default: {
      const dataset = context.datasets.get(block.dataset_id);
      return dataset && <section className="space-y-2"><p>{block.summary}</p><DataTable title={block.title} columns={["Period", ...block.y_fields]} rows={dataset.labels.map((label, index) => [label, ...block.y_fields.map((field) => amount(context, dataset.series[field]?.[index] ?? ""))])} /></section>;
    }
  }
}

export function AssistantResponseRenderer({ envelope, citations, onEvidence, onFollowUp }: Props) {
  const parsed = responseEnvelopeSchema.safeParse(envelope);
  if (!parsed.success) return null;
  const { facts, datasets, blocks } = parsed.data;
  const cite = (id: string) => {
    const index = citations.findIndex((item) => item.evidence_id === id);
    if (index < 0) return null;
    const citation = citations[index];
    const path = safeSourcePath(citation.source_url);
    const label = `Source ${index + 1}`;
    const style = "inline-flex whitespace-nowrap rounded border border-border px-2 py-1 text-xs text-primary hover:bg-muted";
    return path ? <Link key={id} href={path} className={style}>{label}</Link>
      : <button key={id} type="button" className={style} onClick={onEvidence}>{label}</button>;
  };
  const context = {
    facts: new Map(facts.map((fact) => [fact.fact_id, fact])),
    datasets: new Map(datasets.map((dataset) => [dataset.id, dataset])),
    cite, onFollowUp,
  };
  return <div data-testid="assistant-composed-response" className="min-w-0 scroll-mt-20 space-y-3 break-words text-sm">{blocks.map((block) => (
    <div key={block.id} data-response-block={block.type}>{renderBlock(block, context)}</div>
  ))}</div>;
}
