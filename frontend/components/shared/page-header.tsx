import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

type PageHeaderProps = {
  title: string;
  description: string;
  eyebrow?: string;
  actions?: ReactNode;
  badge?: ReactNode;
  className?: string;
};

export function PageHeader({ title, description, eyebrow, actions, badge, className }: PageHeaderProps) {
  return (
    <div className={cn("flex flex-col gap-4 border-b border-border/70 pb-5 lg:flex-row lg:items-start lg:justify-between", className)}>
      <div className="min-w-0 space-y-2">
        {eyebrow ? <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-primary">{eyebrow}</p> : null}
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="truncate text-[28px] font-semibold leading-tight tracking-tight text-foreground sm:text-[32px]">{title}</h1>
          {badge}
        </div>
        <p className="max-w-3xl text-[13px] leading-relaxed text-muted-foreground">{description}</p>
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2 lg:pt-1">{actions}</div> : null}
    </div>
  );
}
