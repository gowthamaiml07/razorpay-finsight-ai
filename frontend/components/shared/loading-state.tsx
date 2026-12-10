import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

export function LoadingState({ cards = 4 }: { cards?: number }) {
  return (
    <div className="space-y-4" aria-label="Loading financial data">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: cards }).map((_, index) => (
          <Card key={index} className="space-y-4 p-5">
            <Skeleton className="h-3 w-24" />
            <Skeleton className="h-8 w-36" />
            <Skeleton className="h-3 w-28" />
          </Card>
        ))}
      </div>
      <Card className="h-72 p-5">
        <Skeleton className="mb-6 h-4 w-40" />
        <Skeleton className="h-52 w-full" />
      </Card>
    </div>
  );
}
