import * as React from "react";
import { cn } from "@/lib/utils";

export interface TextareaProps
  extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string;
  helperText?: string;
  error?: string;
}

export const Textarea = React.forwardRef<HTMLTextAreaElement, TextareaProps>(
  function Textarea(
    { className, id, label, helperText, error, rows = 4, ...props },
    ref
  ) {
    const generatedId = React.useId();
    const textareaId = id ?? generatedId;
    const descId = helperText || error ? `${textareaId}-desc` : undefined;

    return (
      <div className="flex w-full flex-col gap-1.5">
        {label ? (
          <label
            htmlFor={textareaId}
            className="text-[12px] font-medium tracking-[0.01em] text-secondary"
          >
            {label}
          </label>
        ) : null}
        <textarea
          ref={ref}
          id={textareaId}
          rows={rows}
          aria-invalid={Boolean(error) || undefined}
          aria-describedby={descId}
          className={cn(
            "w-full resize-y rounded-[4px] border bg-surface-elevated px-3 py-2.5 text-[13px] leading-relaxed text-ivory placeholder:text-muted transition-colors focus-visible:outline-none focus-visible:ring-1 disabled:cursor-not-allowed disabled:opacity-50",
            error
              ? "border-burgundy-ink/60 focus-visible:border-burgundy-ink focus-visible:ring-burgundy-ink/40"
              : "border-white/[0.12] hover:border-white/20 focus-visible:border-white/35 focus-visible:ring-white/25",
            className
          )}
          {...props}
        />
        {error ? (
          <p id={descId} role="alert" className="text-[12px] text-burgundy-ink">
            {error}
          </p>
        ) : helperText ? (
          <p id={descId} className="text-[12px] text-muted">
            {helperText}
          </p>
        ) : null}
      </div>
    );
  }
);
