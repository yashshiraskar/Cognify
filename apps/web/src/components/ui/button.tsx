import * as React from "react";
import { cn } from "@/lib/utils";

type ButtonVariant = "primary" | "secondary" | "danger" | "ghost";
type ButtonSize = "default" | "sm";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

const variantStyles: Record<ButtonVariant, string> = {
  primary: "bg-white text-[#111111] font-semibold hover:bg-[#e8e8e4]",
  secondary:
    "bg-[#252525] text-ivory border border-white/15 hover:bg-[#2f2f2f] hover:border-white/25",
  danger:
    "bg-burgundy-panel text-[#f3c4cd] border border-burgundy-ink/25 hover:bg-[#5a2732]",
  ghost: "text-secondary hover:text-ivory hover:bg-white/5",
};

const sizeStyles: Record<ButtonSize, string> = {
  default: "px-5 py-2.5 text-[13px]",
  sm: "px-3.5 py-1.5 text-xs",
};

export function Button({
  className,
  variant = "primary",
  size = "default",
  type = "button",
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-[6px] font-medium tracking-[0.01em] transition-all duration-200 hover:-translate-y-0.5 active:translate-y-0 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/30 disabled:pointer-events-none disabled:opacity-45 disabled:cursor-not-allowed whitespace-nowrap",
        variantStyles[variant],
        sizeStyles[size],
        className
      )}
      {...props}
    />
  );
}

