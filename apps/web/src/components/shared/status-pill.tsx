import { cn } from "@/lib/utils";

export type PillTone =
  | "source-cited"
  | "estimate"
  | "assumption"
  | "opinion"
  | "unresolved"
  | "neutral"
  | "light"
  /** @deprecated Prefer "source-cited" for evidence-backed claims. Kept for existing callers. */
  | "verified";

const toneStyles: Record<PillTone, string> = {
  "source-cited": "bg-emerald-panel/85 text-emerald-ink border-emerald-ink/30",
  verified: "bg-emerald-panel/85 text-emerald-ink border-emerald-ink/30",
  estimate: "bg-brass-panel/90 text-brass-ink border-brass-ink/30",
  assumption: "bg-slate-panel/90 text-slate-ink border-white/12",
  opinion: "bg-slate-panel/90 text-slate-ink border-white/12",
  unresolved: "bg-burgundy-panel/90 text-burgundy-ink border-burgundy-ink/30",
  neutral: "bg-slate-panel/90 text-slate-ink border-white/12",
  light: "bg-ivory text-[#141414] border-transparent font-semibold",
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

