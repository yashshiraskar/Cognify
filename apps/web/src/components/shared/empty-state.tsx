import * as React from "react";
import { cn } from "@/lib/utils";

export interface EmptyStateProps {
  title: string;
  description: string;
  icon?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}

export function EmptyState({
  title,
  description,
  icon,
  action,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-[8px] border border-dashed border-white/[0.12] bg-surface/70 px-6 py-12 text-center",
        className
      )}
    >
      {icon ? (
        <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-full border border-white/[0.1] bg-surface-elevated text-muted">
          {icon}
        </div>
      ) : null}
      <h2 className="font-serif text-2xl font-normal uppercase tracking-[0.01em] text-ivory">
        {title}
      </h2>
      <p className="mt-2 max-w-md text-[13px] leading-relaxed text-muted">
        {description}
      </p>
      {action ? <div className="mt-6">{action}</div> : null}
    </div>
  );
}
