import { Badge } from "@/components/ui/badge";
import { getStatusDescriptor, statusToneToBadgeVariant, type StatusBadgeProps } from "@/components/shared/status-map";
import { cn } from "@/lib/utils";

export function StatusBadge({ status, className, children }: StatusBadgeProps) {
  const descriptor = getStatusDescriptor(status);
  return (
    <Badge variant={statusToneToBadgeVariant(descriptor.tone)} className={cn("whitespace-nowrap", className)}>
      <span className={`h-1.5 w-1.5 rounded-full ${descriptor.dotClassName}`} aria-hidden="true" />
      {children ?? descriptor.label}
    </Badge>
  );
}
