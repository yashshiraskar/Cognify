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
          className="text-[12.5px] font-medium tracking-[0.01em] text-[#2c302b]"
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
          "h-10 w-full rounded-xl border bg-[#faf9f6] px-3.5 text-[13.5px] text-[#121412] placeholder:text-[#7c8279] transition-all duration-200 focus-visible:bg-white focus-visible:outline-none focus-visible:ring-2 disabled:cursor-not-allowed disabled:opacity-55",
          error
            ? "border-[#b43c4c]/55 focus-visible:border-[#b43c4c] focus-visible:ring-[#b43c4c]/25"
            : "border-[#121412]/14 hover:border-[#121412]/25 focus-visible:border-[#121412]/40 focus-visible:ring-[#b8f151]/70",
          className
        )}
        {...props}
      />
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
});
