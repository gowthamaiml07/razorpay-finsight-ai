"use client";

import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { RefundInitiationForm } from "@/components/refunds/refund-initiation-form";
import { DemoNotice } from "@/components/shared/demo-notice";
import { PageHeader } from "@/components/shared/page-header";
import { buttonVariants } from "@/components/ui/button";

export default function NewRefundPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Money movement"
        title="Initiate refund"
        description="Synthetic refund initiation with database-backed eligibility, reservations, validation and idempotency."
        badge={<DemoNotice />}
        actions={
          <Link className={buttonVariants({ variant: "secondary", size: "sm" })} href="/refunds">
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to refunds
          </Link>
        }
      />
      <RefundInitiationForm />
    </div>
  );
}
