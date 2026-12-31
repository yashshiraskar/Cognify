import * as React from "react";
import { cn } from "@/lib/utils";

export type CardTone = "default" | "elevated" | "emerald" | "burgundy" | "brass" | "slate";

const toneStyles: Record<CardTone, string> = {
  default: "bg-surface border-white/[0.075]",
  elevated: "bg-surface-elevated border-white/[0.1]",
  emerald: "bg-emerald-panel border-white/[0.08]",
  burgundy: "bg-burgundy-panel border-white/[0.08]",
  brass: "bg-brass-panel border-white/[0.08]",
  slate: "bg-slate-panel border-white/[0.08]",
};

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  tone?: CardTone;
}

export function Card({ className, tone = "default", ...props }: CardProps) {
  return (
    <div
      className={cn(
        "rounded-[12px] border p-6 shadow-[0_6px_24px_rgba(0,0,0,0.18)] transition-colors duration-200",
        toneStyles[tone],
        className
      )}
      {...props}
    />
  );
}

export function CardHeader({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("flex flex-col gap-1.5", className)} {...props} />;
}

export function CardTitle({
  className,
  ...props
}: React.HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h3
      className={cn(
        "font-serif text-2xl font-medium tracking-[-0.01em] text-ivory",
        className
      )}
      {...props}
    />
  );
}

export function CardDescription({
  className,
  ...props
}: React.HTMLAttributes<HTMLParagraphElement>) {
  return (
    <p
      className={cn("text-[13px] leading-relaxed text-muted", className)}
      {...props}
    />
  );
}

export function CardContent({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("mt-4", className)} {...props} />;
}

export function CardFooter({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "mt-5 flex items-center justify-between gap-3 border-t border-white/[0.075] pt-4",
        className
      )}
      {...props}
    />
  );
}
