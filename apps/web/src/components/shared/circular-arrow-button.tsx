import * as React from "react";
import { ArrowRight } from "lucide-react";
import { cn } from "@/lib/utils";

export interface CircularArrowButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  label?: string;
}

export function CircularArrowButton({
  className,
  label = "Open",
  type = "button",
  ...props
}: CircularArrowButtonProps) {
  return (
    <button
      type={type}
      aria-label={label}
      className={cn(
        "group inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-white/[0.16] bg-frame/70 text-ivory transition-colors hover:border-white/35 hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/40 disabled:cursor-not-allowed disabled:opacity-40",
        className
      )}
      {...props}
    >
      <ArrowRight
        className="h-3.5 w-3.5 transition-transform duration-150 group-hover:translate-x-0.5"
        strokeWidth={1.5}
      />
    </button>
  );
}
