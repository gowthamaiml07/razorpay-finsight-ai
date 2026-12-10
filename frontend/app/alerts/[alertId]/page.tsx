"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { AlertDetailView } from "@/components/alerts/alert-detail-view";
import { DemoNotice } from "@/components/shared/demo-notice";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";

function decodeParam(value: string | string[] | undefined): string {
  const raw = Array.isArray(value) ? value[0] : value ?? "";
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export default function AlertDetailPage() {
  const params = useParams<{ alertId: string }>();
  const alertId = decodeParam(params?.alertId);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Alert intelligence"
        title={alertId ? `Alert ${alertId}` : "Alert detail"}
        description="Authoritative alert evidence, lifecycle timeline and assistant-ready context. Timestamps display in Asia/Kolkata."
        badge={<DemoNotice />}
        actions={
          <Link href="/alerts?view=active">
            <Button variant="secondary" size="sm">
              <ArrowLeft className="h-3.5 w-3.5" />
              Alert explorer
            </Button>
          </Link>
        }
      />
      <AlertDetailView alertId={alertId} />
    </div>
  );
}
