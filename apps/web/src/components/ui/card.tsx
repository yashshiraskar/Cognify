import * as React from "react";
import { cn } from "@/lib/utils";

export type CardTone = "default" | "elevated" | "emerald" | "burgundy" | "brass" | "slate";

const toneStyles: Record<CardTone, string> = {
  default: "bg-white border-[#121412]/10",
  elevated: "bg-[#faf9f6] border-[#121412]/12",
  emerald: "bg-[#edf4ec] border-[#15251c]/15",
  burgundy: "bg-[#fdf1f2] border-[#b43c4c]/25",
  brass: "bg-[#fbf5e3] border-[#b08922]/30",
  slate: "bg-[#f2f0ea] border-[#121412]/10",
};

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  tone?: CardTone;
}

export function Card({ className, tone = "default", ...props }: CardProps) {
  return (
    <div
      className={cn(
        "rounded-[20px] border p-6 text-[#121412] shadow-[0_8px_28px_rgba(18,20,18,0.04)] transition-colors duration-200",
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
        "font-serif text-2xl font-medium tracking-[-0.01em] text-[#121412]",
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
      className={cn("text-[13.5px] leading-relaxed text-[#565c53]", className)}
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
        "mt-5 flex items-center justify-between gap-3 border-t border-[#121412]/10 pt-4",
        className
      )}
      {...props}
    />
  );
}
