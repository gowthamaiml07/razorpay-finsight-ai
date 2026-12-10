import { describe, expect, it } from "vitest";
import { ragInvalidationKeys, ragKeys, ragQueries } from "@/lib/rag/queries";

describe("phase 20 RAG query keys", () => {
  it("keeps all RAG queries under one invalidation root", () => {
    expect(ragKeys.all).toEqual(["rag-intelligence"]);
    expect(ragKeys.knowledgeSummary()).toEqual(["rag-intelligence", "knowledge", "summary"]);
    expect(ragKeys.embeddingStatus()).toEqual(["rag-intelligence", "knowledge", "embedding-status"]);
    expect(ragKeys.workerStatus()).toEqual(["rag-intelligence", "knowledge", "worker-status"]);
    expect(ragKeys.knowledgeDiagnostics()).toEqual(["rag-intelligence", "knowledge", "diagnostics"]);
    expect(ragKeys.capabilities()).toEqual(["rag-intelligence", "capabilities"]);
    expect(ragKeys.diagnostics()).toEqual(["rag-intelligence", "diagnostics"]);
    expect(ragKeys.dataset()).toEqual(["rag-intelligence", "dataset"]);
  });

  it("includes filters and identifiers in parameterized keys", () => {
    expect(ragKeys.sources({ search: "settlement", page: 2, page_size: 20 })).toEqual([
      "rag-intelligence",
      "knowledge",
      "sources",
      { search: "settlement", page: 2, page_size: 20 },
    ]);
    expect(ragKeys.source("source/1")).toEqual(["rag-intelligence", "knowledge", "source", "source/1"]);
    expect(ragKeys.evidence("req/1")).toEqual(["rag-intelligence", "evidence", "req/1"]);
    expect(ragKeys.evaluationCases("run/1", { page: 1, page_size: 10 })).toEqual([
      "rag-intelligence",
      "evaluation",
      "cases",
      "run/1",
      { page: 1, page_size: 10 },
    ]);
  });

  it("defines invalidation groups derived from the root key", () => {
    expect(ragInvalidationKeys).toEqual({
      all: ["rag-intelligence"],
      knowledge: ["rag-intelligence", "knowledge"],
      retrieval: ["rag-intelligence", "retrieval"],
      requests: ["rag-intelligence", "requests"],
      evaluation: ["rag-intelligence", "evaluation"],
    });
  });

  it("configures polling and enabled guards for authoritative RAG data", () => {
    expect(ragQueries.jobs({ page: 1, page_size: 20 })).toMatchObject({
      queryKey: ragKeys.jobs({ page: 1, page_size: 20 }),
      refetchInterval: 8_000,
    });
    expect(ragQueries.evaluationRuns({ page: 1, page_size: 20 })).toMatchObject({
      queryKey: ragKeys.evaluationRuns({ page: 1, page_size: 20 }),
      refetchInterval: 15_000,
    });
    expect(ragQueries.source("source/1")).toMatchObject({ enabled: true });
    expect(ragQueries.source("")).toMatchObject({ enabled: false });
    expect(ragQueries.answer("req/1")).toMatchObject({ enabled: true });
    expect(ragQueries.answer("")).toMatchObject({ enabled: false });
  });
});
