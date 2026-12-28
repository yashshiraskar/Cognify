import * as React from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps
  extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  helperText?: string;
  error?: string;
  options?: SelectOption[];
}

export const Select = React.forwardRef<HTMLSelectElement, SelectProps>(
  function Select(
    { className, id, label, helperText, error, options, children, ...props },
    ref
  ) {
    const generatedId = React.useId();
    const selectId = id ?? generatedId;
    const descId = helperText || error ? `${selectId}-desc` : undefined;

    return (
      <div className="flex w-full flex-col gap-1.5">
        {label ? (
          <label
            htmlFor={selectId}
            className="text-[12px] font-medium tracking-[0.01em] text-secondary"
          >
            {label}
          </label>
        ) : null}
        <div className="relative">
          <select
            ref={ref}
            id={selectId}
            aria-invalid={Boolean(error) || undefined}
            aria-describedby={descId}
            className={cn(
              "h-10 w-full appearance-none rounded-[4px] border bg-surface-elevated pl-3 pr-9 text-[13px] text-ivory transition-colors focus-visible:outline-none focus-visible:ring-1 disabled:cursor-not-allowed disabled:opacity-50",
              error
                ? "border-burgundy-ink/60 focus-visible:border-burgundy-ink focus-visible:ring-burgundy-ink/40"
                : "border-white/[0.12] hover:border-white/20 focus-visible:border-white/35 focus-visible:ring-white/25",
              className
            )}
            {...props}
          >
            {options
              ? options.map((opt) => (
                  <option
                    key={opt.value}
                    value={opt.value}
                    disabled={opt.disabled}
                    className="bg-surface text-ivory"
                  >
                    {opt.label}
                  </option>
                ))
              : children}
          </select>
          <ChevronDown
            className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted"
            strokeWidth={1.5}
          />
        </div>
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
