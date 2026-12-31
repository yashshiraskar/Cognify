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
            className="text-[12.5px] font-medium tracking-[0.01em] text-[#2c302b]"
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
              "h-10 w-full appearance-none rounded-xl border bg-[#faf9f6] pl-3.5 pr-9 text-[13.5px] text-[#121412] transition-all duration-200 focus-visible:bg-white focus-visible:outline-none focus-visible:ring-2 disabled:cursor-not-allowed disabled:opacity-55",
              error
                ? "border-[#b43c4c]/55 focus-visible:border-[#b43c4c] focus-visible:ring-[#b43c4c]/25"
                : "border-[#121412]/14 hover:border-[#121412]/25 focus-visible:border-[#121412]/40 focus-visible:ring-[#b8f151]/70",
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
                    className="bg-white text-[#121412]"
                  >
                    {opt.label}
                  </option>
                ))
              : children}
          </select>
          <ChevronDown
            className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#5c6259]"
            strokeWidth={1.75}
          />
        </div>
        {error ? (
          <p id={descId} role="alert" className="text-[12px] text-[#9b2c3b]">
            {error}
          </p>
        ) : helperText ? (
          <p id={descId} className="text-[12px] text-[#5c6259]">
            {helperText}
          </p>
        ) : null}
      </div>
    );
  }
);
