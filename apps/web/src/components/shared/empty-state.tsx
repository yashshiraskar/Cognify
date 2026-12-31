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
        "flex flex-col items-center justify-center rounded-[22px] border border-dashed border-[#121412]/16 bg-white/80 px-6 py-12 text-center",
        className
      )}
    >
      {icon ? (
        <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-full border border-[#121412]/10 bg-[#f6f4ee] text-[#4a4f48]">
          {icon}
        </div>
      ) : null}
      <h2 className="font-serif text-2xl font-medium uppercase tracking-[0.01em] text-[#121412]">
        {title}
      </h2>
      <p className="mt-2 max-w-md text-[13.5px] leading-relaxed text-[#565c53]">
        {description}
      </p>
      {action ? <div className="mt-6">{action}</div> : null}
    </div>
  );
}
