import { formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

type FinancialAmountProps = {
  value: number | bigint | null | undefined;
  compact?: boolean;
  showPaise?: boolean;
  signed?: boolean;
  className?: string;
  titleValue?: number | bigint | null | undefined;
};

export function FinancialAmount({
  value,
  compact = false,
  showPaise = false,
  signed = false,
  className,
  titleValue,
}: FinancialAmountProps) {
  if (value === null || value === undefined) return <span className={cn("text-muted-foreground", className)}>—</span>;
  const numeric = typeof value === "bigint" ? value : value;
  const title = formatPaise(titleValue ?? numeric, { showPaise: true, signed });
  return (
    <span className={cn("financial-number whitespace-nowrap", className)} title={title}>
      {formatPaise(numeric, { compact, showPaise, signed })}
    </span>
  );
}
