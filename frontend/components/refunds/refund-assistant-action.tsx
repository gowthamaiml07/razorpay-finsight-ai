import Link from "next/link";
import { ExternalLink, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { formatReference } from "@/lib/format";

export function RefundAssistantAction({ refundId, reference }: { refundId: string; reference?: string | null }) {
  const params = new URLSearchParams({ refund_id: refundId });
  if (reference) params.set("reference", reference);
  return (
    <Card data-testid="refund-assistant-action">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-accent" aria-hidden="true" />
            Ask about this refund
          </CardTitle>
          <Badge variant="neutral">Gemini not configured</Badge>
        </div>
        <CardDescription className="mt-1">
          Open the AI workspace with this refund in context. Explanations are not generated until Gemini is configured and
          evidence-grounded.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-wrap items-center gap-2">
        <Link
          className={buttonVariants({ size: "sm" })}
          href={`/assistant?${params.toString()}`}
          data-testid="refund-assistant-link"
        >
          Open AI workspace
          <ExternalLink className="h-3.5 w-3.5" />
        </Link>
        <span className="text-xs text-muted-foreground">Context: {formatReference(reference ?? refundId)}</span>
      </CardContent>
    </Card>
  );
}
