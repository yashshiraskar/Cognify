import * as React from "react";
import { cn } from "@/lib/utils";

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  helperText?: string;
  error?: string;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(function Input(
  { className, id, label, helperText, error, type = "text", ...props },
  ref
) {
  const generatedId = React.useId();
  const inputId = id ?? generatedId;
  const descId = helperText || error ? `${inputId}-desc` : undefined;

  return (
    <div className="flex w-full flex-col gap-1.5">
      {label ? (
        <label
          htmlFor={inputId}
          className="text-[12px] font-medium tracking-[0.01em] text-secondary"
        >
          {label}
        </label>
      ) : null}
      <input
        ref={ref}
        id={inputId}
        type={type}
        aria-invalid={Boolean(error) || undefined}
        aria-describedby={descId}
        className={cn(
          "h-10 w-full rounded-[4px] border bg-surface-elevated px-3 text-[13px] text-ivory placeholder:text-muted transition-colors focus-visible:outline-none focus-visible:ring-1 disabled:cursor-not-allowed disabled:opacity-50",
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
});
