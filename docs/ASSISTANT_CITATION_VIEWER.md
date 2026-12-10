# Phase 21 assistant citation viewer

> Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase21`. Migration: `f21a1b2c3d4e` (down revision `e20a1b2c3d4e`). Citation persistence: `ai_citations.citation_metadata`. Evidence API: `GET /api/v1/assistant/messages/{message_id}/evidence`.

## Evidence sources

A response combines two merchant-scoped evidence streams:

1. **Phase 20 RAG evidence** — retrieved chunks and financial records with verification status, source authority, untrusted flag, score, rank, signals and a `CitationOut` object.
2. **Deterministic tool evidence** — verified outputs from the Phase 19 allowlist, normalized to `EvidenceOut` with `verification_status="verified"`, `source_authority="authoritative_database_record"`, `untrusted=false` and score `1.0`. Refs are deduplicated and ranked deterministically.

RAG validation removes claims with missing or invalid evidence IDs and clears monetary values not present in retrieved evidence or tool output. Generated prose is never accepted as an authoritative source.

## Citation persistence

`_persist_citations()` writes up to 12 `AICitation` rows per assistant message. Each row carries merchant ID, message ID, optional merchant-owned document ID, optional page number, a source reference and JSONB metadata containing `evidence_id`, `source_type`, `source_url` and `assertion`. The message stores up to 12 evidence refs in `ai_messages.evidence_refs`. The viewer reads the validated structured response through `message_evidence()`, so it shows the same evidence used to validate that answer.

## Viewer behavior

The workspace detail pane has an **Evidence** tab and the conversation list exposes an **Evidence** action on assistant messages. It displays title, excerpt, verification badge, source type and source reference. Only internal paths beginning with `/` render as links; other references are text. Selecting a message with no evidence produces an explicit empty state and never marks the answer verified.

The legacy Financial Q&A panel retains its separate `EvidenceList` view for Phase 19 responses, including `verified`, `insufficient` and `unverified` labels. The new persistent workspace is kept distinct under `assistant-workspace`; the legacy playground remains under `data-testid="legacy-assistant-playground"`.

## Verification model

- `verified` means the citation refers to allowed merchant-scoped evidence and, for tool evidence, an authoritative database record.
- `untrusted` evidence is flagged in the underlying `EvidenceOut`; it is review data and cannot change configuration, authorization, merchant context or financial records.
- Assistant message verification becomes `VERIFIED` only when the answer status is `supported`; partial, insufficient, conflicting, cancelled and failed answers remain `UNVERIFIED`.
- Conflicts and missing evidence are surfaced beside the answer rather than hidden.

## Authorization and limitations

Evidence reads require `ASSISTANT_READ`; conversation and message IDs are checked against the server-controlled merchant and conversation owner. Foreign or unknown IDs return `403`/`404`. Page and chunk metadata are displayed only when present; the assistant citation writer does not fabricate page numbers or chunk IDs. Citation viewing does not execute payments, filings or bank instructions and does not turn document content into official records.
