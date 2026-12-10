import { FlaskConical } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

export function DemoNotice({ compact = false }: { compact?: boolean }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Badge variant="ai" className="cursor-help" role="button" tabIndex={0} aria-label="Simulated data details">
          <FlaskConical className="h-3 w-3" />
          {compact ? "Simulated" : "Simulated data"}
        </Badge>
      </TooltipTrigger>
      <TooltipContent>
        Deterministic synthetic PostgreSQL dataset and simulation. Not live merchant data.
      </TooltipContent>
    </Tooltip>
  );
}
