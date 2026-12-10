import { MessageSquareText } from "lucide-react";
import { Button } from "@/components/ui/button";

const QUESTIONS = [
  "Why did net payout differ from expected this month?",
  "Show the fee breakdown for the last 12 months.",
  "Which settlements need reconciliation?",
  "How is the refund trend changing?",
];

export function SuggestedQuestions({
  onSelect,
  disabled = false,
  questions = QUESTIONS,
}: {
  onSelect: (question: string) => void;
  disabled?: boolean;
  questions?: string[];
}) {
  return (
    <div className="space-y-2">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Suggested questions</p>
      {questions.map((question) => (
        <Button
          key={question}
          type="button"
          variant="secondary"
          size="sm"
          disabled={disabled}
          onClick={() => onSelect(question)}
          className="h-auto w-full justify-start whitespace-normal px-3 py-2 text-left text-xs font-normal leading-relaxed"
        >
          <MessageSquareText className="h-3.5 w-3.5 shrink-0 text-primary" />
          {question}
        </Button>
      ))}
    </div>
  );
}
