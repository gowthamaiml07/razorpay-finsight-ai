import Link from "next/link";
import { ExternalLink, FileSearch, ShieldCheck, ShieldQuestion } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { AIEvidence } from "@/lib/api/ai";
import { formatPaise } from "@/lib/format";

export function EvidenceList({
  evidence,
  evidenceStatus = "unverified",
}: {
  evidence?: AIEvidence[];
  evidenceStatus?: "verified" | "insufficient" | "unverified";
}) {
  const statusVariant = evidenceStatus === "verified" ? "success" : evidenceStatus === "insufficient" ? "warning" : "neutral";
  const statusLabel = evidenceStatus === "verified" ? "Verified" : evidenceStatus === "insufficient" ? "Insufficient" : "Not evaluated";

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Citation architecture</p>
        <Badge variant={statusVariant}>{statusLabel}</Badge>
      </div>
      {!evidence || evidence.length === 0 ? (
        <p className="text-[11px] leading-relaxed text-muted-foreground">
          No validated evidence was attached to this response. No answer is marked verified.
        </p>
      ) : (
        <div className="space-y-2">
          {evidence.map((item) => (
            <div key={`${item.ref}-${item.source_path}`} className="flex items-start gap-2.5 rounded-lg border border-border bg-card p-2.5">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-muted text-[10px] font-semibold text-muted-foreground">
                {item.ref}
              </span>
              <div className="min-w-0 flex-1">
                <p className="flex items-center gap-1.5 text-[11px] font-medium text-foreground">
                  <FileSearch className="h-3 w-3 text-muted-foreground" />
                  {item.label}
                </p>
                <p className="mt-0.5 text-[10px] leading-relaxed text-muted-foreground">{item.description}</p>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-[10px] text-muted-foreground">
                  <span>{item.kind}</span>
                  {item.amount_paise !== null && item.amount_paise !== undefined ? (
                    <span className="financial-number tabular-nums">{formatPaise(item.amount_paise, { signed: true })}</span>
                  ) : null}
                  {item.source_path.startsWith("/") ? (
                    <Link href={item.source_path} className="inline-flex items-center gap-1 text-primary hover:underline">
                      Open source <ExternalLink className="h-3 w-3" />
                    </Link>
                  ) : (
                    <span className="tabular-nums">{item.source_path}</span>
                  )}
                </div>
              </div>
              <Badge variant={item.verified ? "success" : "warning"}>{item.verified ? "Verified" : "Review"}</Badge>
            </div>
          ))}
        </div>
      )}
      <div className="flex items-start gap-2 rounded-lg bg-muted/40 p-2.5 text-[10px] leading-relaxed text-muted-foreground">
        {evidenceStatus === "verified" ? (
          <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-success" />
        ) : (
          <ShieldQuestion className="mt-0.5 h-3.5 w-3.5 shrink-0" />
        )}
        <span>
          Evidence references are validated against merchant-scoped PostgreSQL records. Generated explanations are never treated as authoritative financial evidence.
        </span>
      </div>
    </div>
  );
}
