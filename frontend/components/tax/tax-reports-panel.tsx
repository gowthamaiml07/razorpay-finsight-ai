"use client";

import { useState } from "react";
import { Download, FileText } from "lucide-react";
import { Button } from "@/components/ui/button";
import { TaxPanel } from "@/components/tax/tax-panel-primitives";
import { downloadTaxReport, TAX_COMPLIANCE_REPORTS, type TaxComplianceParams } from "@/lib/api/tax";

const REPORT_LABELS: Record<(typeof TAX_COMPLIANCE_REPORTS)[number], string> = {
  invoice_gst: "Invoice GST",
  processing_fees: "Processing fees",
  settlement_deductions: "Settlement deductions",
  refund_adjustments: "Refund adjustments",
  credit_adjustments: "Credit adjustments",
  reconciliation: "Reconciliation",
  missing_evidence: "Missing evidence",
  period_summary: "Period summary",
  accountant_review: "Accountant review",
};

export function TaxReportsPanel({
  params,
  generatedAt,
}: {
  params: TaxComplianceParams;
  generatedAt?: string;
}) {
  const [message, setMessage] = useState("");

  const download = async (report: (typeof TAX_COMPLIANCE_REPORTS)[number], format: "csv" | "pdf") => {
    try {
      setMessage(`Preparing ${REPORT_LABELS[report]} ${format.toUpperCase()}…`);
      await downloadTaxReport(report, format, params);
      setMessage(`${REPORT_LABELS[report]} ${format.toUpperCase()} downloaded.`);
    } catch {
      setMessage("Download failed. Check backend connectivity and the selected filters.");
    }
  };

  return (
    <TaxPanel
      title="Reports and exports"
      description="CSV extracts and a PDF period summary generated from the same authoritative cohort as the workspace."
      testId="tax-report-downloads"
      icon={<FileText className="h-4 w-4 text-primary" />}
    >
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-3">
        {TAX_COMPLIANCE_REPORTS.map((report) => (
          <Button
            key={report}
            variant="outline"
            size="sm"
            className="justify-start"
            data-testid={`tax-report-${report}-csv`}
            onClick={() => void download(report, "csv")}
          >
            <Download className="h-3.5 w-3.5" />
            {REPORT_LABELS[report]} CSV
          </Button>
        ))}
        <Button
          size="sm"
          className="justify-start"
          data-testid="tax-report-pdf-summary"
          onClick={() => void download("period_summary", "pdf")}
        >
          <FileText className="h-3.5 w-3.5" />
          Period summary PDF
        </Button>
      </div>
      {message ? <p className="text-[11px] font-medium text-primary" data-testid="tax-report-status">{message}</p> : null}
      {generatedAt ? (
        <p className="text-[11px] text-muted-foreground">Workspace generated at {new Date(generatedAt).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })} IST.</p>
      ) : null}
    </TaxPanel>
  );
}
