"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { InvoiceForm } from "@/components/invoices/invoice-form";
import { DemoNotice } from "@/components/shared/demo-notice";
import { ErrorState } from "@/components/shared/error-state";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { invoiceQueries } from "@/lib/api/queries";

function decodeParam(value: string | string[] | undefined): string {
  const raw = Array.isArray(value) ? value[0] : value ?? "";
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export default function EditInvoicePage() {
  const params = useParams<{ invoiceId: string }>();
  const invoiceId = decodeParam(params?.invoiceId);
  const query = useQuery({ ...invoiceQueries.detail(invoiceId), enabled: Boolean(invoiceId) });

  const header = (
    <PageHeader
      eyebrow="Billing"
      title="Edit invoice"
      description="Draft invoices can be edited; posted invoices remain immutable."
      badge={<DemoNotice />}
      actions={
        <Link href={invoiceId ? `/invoices/${encodeURIComponent(invoiceId)}` : "/invoices"}>
          <Button variant="secondary" size="sm">
            <ArrowLeft className="h-3.5 w-3.5" />
            Back
          </Button>
        </Link>
      }
    />
  );

  if (query.isLoading) {
    return (
      <div className="space-y-6">
        {header}
        <LoadingState cards={2} />
      </div>
    );
  }

  if (query.isError || !query.data) {
    return (
      <div className="space-y-6">
        {header}
        <ErrorState
          title="Invoice unavailable"
          message={query.error instanceof Error ? query.error.message : "The invoice detail request failed."}
          onRetry={() => void query.refetch()}
        />
      </div>
    );
  }

  if (query.data.invoice_status !== "draft") {
    return (
      <div className="space-y-6">
        {header}
        <ErrorState
          title="Invoice is not editable"
          message={`${query.data.invoice_number} is ${query.data.invoice_status}. Only draft invoices can be updated.`}
        />
      </div>
    );
  }

  return <InvoiceForm invoice={query.data} mode="edit" />;
}
