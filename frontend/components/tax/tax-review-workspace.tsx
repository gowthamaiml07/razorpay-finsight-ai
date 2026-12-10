"use client";

import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ClipboardCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { TaxPanel, TaxStatusBadge } from "@/components/tax/tax-panel-primitives";
import {
  createTaxReviewReminderWithInvalidation,
  patchTaxReviewReminderWithInvalidation,
  saveTaxReviewNoteWithInvalidation,
} from "@/lib/api/queries";
import {
  TAX_REVIEW_STATUSES,
  type TaxReviewNote,
  type TaxReviewReminder,
  type TaxReviewStatus,
} from "@/lib/api/tax";
import { formatDateIST, formatDateTimeIST } from "@/lib/format";

export function TaxReviewWorkspace({
  financialYear,
  taxPeriod,
  note,
  reminders,
}: {
  financialYear: string;
  taxPeriod?: string;
  note?: TaxReviewNote;
  reminders?: TaxReviewReminder[];
}) {
  const queryClient = useQueryClient();
  const [statusOverride, setStatusOverride] = useState<TaxReviewStatus | null>(null);
  const [textOverride, setTextOverride] = useState<string | null>(null);
  const status = statusOverride ?? note?.status ?? "not_reviewed";
  const text = textOverride ?? note?.note ?? "";
  const [title, setTitle] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [message, setMessage] = useState("");

  const saveMutation = useMutation({
    mutationFn: () =>
      saveTaxReviewNoteWithInvalidation(queryClient, {
        financialYear,
        taxPeriod: taxPeriod || null,
        status,
        note: text.trim(),
      }),
    onSuccess: () => setMessage("Review note saved."),
    onError: () => setMessage("Unable to save the review note. Check backend connectivity."),
  });

  const addMutation = useMutation({
    mutationFn: () =>
      createTaxReviewReminderWithInvalidation(queryClient, {
        title: title.trim(),
        financialYear,
        taxPeriod: taxPeriod || null,
        dueDate,
      }),
    onSuccess: () => {
      setTitle("");
      setDueDate("");
      setMessage("Reminder added.");
    },
    onError: () => setMessage("Unable to add the reminder. Check backend connectivity."),
  });

  const completeMutation = useMutation({
    mutationFn: (id: string) => patchTaxReviewReminderWithInvalidation(queryClient, id, { completed: true }),
    onSuccess: () => setMessage("Reminder marked complete."),
    onError: () => setMessage("Unable to update the reminder. Check backend connectivity."),
  });

  const disabled = !financialYear;
  return (
    <TaxPanel
      title="Accountant review workspace"
      description="Internal-only review status, notes and follow-up reminders for the selected financial year."
      testId="tax-review-workspace"
      icon={<ClipboardCheck className="h-4 w-4 text-primary" />}
    >
      {disabled ? (
        <p className="rounded-lg border border-border bg-muted/20 p-3 text-xs text-muted-foreground">
          Select a financial year to write a review note or reminder.
        </p>
      ) : null}
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
        <label className="flex flex-col gap-1">
          <span className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Review status</span>
          <NativeSelect
            aria-label="Accountant review status"
            data-testid="tax-review-status"
            value={status}
            disabled={disabled}
            onChange={(event) => setStatusOverride(event.target.value as TaxReviewStatus)}
          >
            {TAX_REVIEW_STATUSES.map((value) => (
              <option key={value} value={value}>
                {value.replaceAll("_", " ")}
              </option>
            ))}
          </NativeSelect>
        </label>
        <label className="flex flex-col gap-1 lg:col-span-2">
          <span className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Internal note</span>
          <textarea
            aria-label="Accountant internal note"
            data-testid="tax-review-note"
            value={text}
            disabled={disabled}
            onChange={(event) => setTextOverride(event.target.value)}
            rows={3}
            className="flex min-h-[76px] w-full resize-y rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground shadow-sm placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/40 disabled:cursor-not-allowed disabled:opacity-50"
            placeholder="Record accountant review observations"
          />
        </label>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Button
          size="sm"
          data-testid="tax-review-save"
          disabled={disabled || saveMutation.isPending}
          onClick={() => saveMutation.mutate()}
        >
          Save review note
        </Button>
        {note ? <TaxStatusBadge status={note.status} /> : null}
        <span className="text-[11px] text-muted-foreground">
          {note?.updated_at ? `Updated ${formatDateTimeIST(note.updated_at)}` : "No saved note"}
        </span>
      </div>
      <div className="grid grid-cols-1 gap-2 border-t border-border pt-3 lg:grid-cols-[1fr_180px_auto]">
        <Input
          aria-label="Reminder title"
          data-testid="tax-reminder-title"
          value={title}
          disabled={disabled}
          placeholder="Request GST component evidence"
          onChange={(event) => setTitle(event.target.value)}
        />
        <Input
          type="date"
          aria-label="Reminder due date"
          data-testid="tax-reminder-due-date"
          value={dueDate}
          disabled={disabled}
          onChange={(event) => setDueDate(event.target.value)}
        />
        <Button
          size="sm"
          data-testid="tax-reminder-add"
          disabled={disabled || !title.trim() || !dueDate || addMutation.isPending}
          onClick={() => addMutation.mutate()}
        >
          Add reminder
        </Button>
      </div>
      {message ? (
        <p className="text-[11px] font-medium text-primary" data-testid="tax-review-save-status">{message}</p>
      ) : null}
      {(reminders ?? []).length === 0 ? (
        <p className="py-3 text-center text-xs text-muted-foreground">No follow-up reminders for this financial year.</p>
      ) : (
        <div className="space-y-2">
          {(reminders ?? []).map((reminder) => (
            <div
              key={reminder.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border p-3 text-xs"
              data-testid="tax-reminder-row"
            >
              <div className="min-w-0">
                <div className={reminder.completed ? "font-medium text-muted-foreground line-through" : "font-medium text-foreground"}>
                  {reminder.title}
                </div>
                <div className="text-muted-foreground">Due {formatDateIST(reminder.due_date)}</div>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-[11px] text-muted-foreground">{reminder.completed ? "Completed" : "Open"}</span>
                {!reminder.completed ? (
                  <Button
                    size="sm"
                    variant="outline"
                    data-testid="tax-reminder-complete"
                    disabled={completeMutation.isPending}
                    onClick={() => completeMutation.mutate(reminder.id)}
                  >
                    Mark complete
                  </Button>
                ) : null}
              </div>
            </div>
          ))}
        </div>
      )}
    </TaxPanel>
  );
}
