import { cn } from "@/lib/utils";

export type PillTone =
  | "source-cited"
  | "estimate"
  | "assumption"
  | "opinion"
  | "unresolved"
  | "neutral"
  | "light"
  | "verified";

const toneStyles: Record<PillTone, string> = {
  "source-cited": "bg-[#e8f0e6] text-[#15251c] border-[#15251c]/15",
  verified: "bg-[#e8f0e6] text-[#15251c] border-[#15251c]/15",
  estimate: "bg-[#fbf5e3] text-[#7a5d14] border-[#b08922]/30",
  assumption: "bg-[#f2f0ea] text-[#4a4f48] border-[#121412]/12",
  opinion: "bg-[#f2f0ea] text-[#4a4f48] border-[#121412]/12",
  unresolved: "bg-[#fdf1f2] text-[#9b2c3b] border-[#b43c4c]/25",
  neutral: "bg-[#f6f4ee] text-[#4a4f48] border-[#121412]/12",
  light: "bg-[#15251c] text-[#b8f151] border-transparent font-semibold",
};

export function StatusPill({
  tone = "neutral",
  children,
  className,
}: {
  tone?: PillTone;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[10.5px] font-medium uppercase tracking-[0.04em] whitespace-nowrap",
        toneStyles[tone],
        className
      )}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {children}
    </span>
  );
}
