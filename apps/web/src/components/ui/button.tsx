import * as React from "react";
import { cn } from "@/lib/utils";

type ButtonVariant = "primary" | "secondary" | "danger" | "ghost";
type ButtonSize = "default" | "sm";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

const variantStyles: Record<ButtonVariant, string> = {
  primary:
    "bg-[#15251c] text-[#f6f4ee] shadow-[0_6px_18px_rgba(21,37,28,0.16)] hover:bg-[#1f3629]",
  secondary:
    "bg-white text-[#121412] border border-[#121412]/14 shadow-[0_2px_10px_rgba(18,20,18,0.03)] hover:bg-[#faf9f6] hover:border-[#121412]/25",
  danger:
    "bg-[#fdf1f2] text-[#9b2c3b] border border-[#b43c4c]/30 hover:bg-[#f9e1e4] hover:border-[#b43c4c]/45",
  ghost: "text-[#4a4f48] hover:text-[#121412] hover:bg-[#121412]/[0.05]",
};

const sizeStyles: Record<ButtonSize, string> = {
  default: "px-5 py-2.5 text-[13.5px]",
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
        "inline-flex items-center justify-center gap-2 rounded-full font-medium tracking-[0.01em] transition-all duration-200 hover:-translate-y-0.5 active:translate-y-0 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/30 disabled:pointer-events-none disabled:opacity-45 disabled:cursor-not-allowed whitespace-nowrap",
        variantStyles[variant],
        sizeStyles[size],
        className
      )}
      {...props}
    />
  );
}
