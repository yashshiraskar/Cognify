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
            className="text-[12.5px] font-medium tracking-[0.01em] text-[#2c302b]"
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
            "w-full resize-y rounded-xl border bg-[#faf9f6] px-3.5 py-2.5 text-[13.5px] leading-relaxed text-[#121412] placeholder:text-[#7c8279] transition-all duration-200 focus-visible:bg-white focus-visible:outline-none focus-visible:ring-2 disabled:cursor-not-allowed disabled:opacity-55",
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
  }
);
