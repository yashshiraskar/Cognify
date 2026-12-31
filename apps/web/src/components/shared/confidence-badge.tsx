import { StatusPill, type PillTone } from "@/components/shared/status-pill";
import type { ConfidenceBreakdown, ConfidenceLevel, ResearchStatus } from "@/lib/types/decision";
import { cn } from "@/lib/utils";

const LEVEL_TONE: Record<ConfidenceLevel, PillTone> = {
  high: "source-cited",
  medium: "estimate",
  low: "unresolved",
};

const LEVEL_LABEL: Record<ConfidenceLevel, string> = {
  high: "HIGH",
  medium: "MEDIUM",
  low: "LOW",
};

const RESEARCH_LABEL: Record<ResearchStatus, string> = {
  ok: "Sources supplied",
  fixture: "Synthetic fixture",
  unavailable: "Research unavailable",
  failed: "Research failed",
};

export interface ConfidenceBadgeProps {
  confidence: ConfidenceBreakdown;
  compact?: boolean;
  className?: string;
}

export function ConfidenceBadge({
  confidence,
  compact = false,
  className,
}: ConfidenceBadgeProps) {
  const ratioLabel = `${confidence.sourced_key_claims}/${confidence.total_key_claims} sourced key claims`;
  const researchLabel = RESEARCH_LABEL[confidence.research_status];
  const reasons = confidence.reasons ?? [];

  if (compact) {
    return (
      <div className={cn("inline-flex flex-wrap items-center gap-2", className)}>
        <StatusPill tone={LEVEL_TONE[confidence.level]}>
          {LEVEL_LABEL[confidence.level]}
        </StatusPill>
        <span className="font-mono text-[11px] text-[#5c6259]">{ratioLabel}</span>
      </div>
    );
  }

  return (
    <div
      className={cn(
        "rounded-2xl border border-[#121412]/10 bg-white px-4 py-3.5 shadow-[0_4px_16px_rgba(18,20,18,0.03)]",
        className
      )}
    >
      <div className="flex flex-wrap items-center gap-2.5">
        <StatusPill tone={LEVEL_TONE[confidence.level]}>
          {LEVEL_LABEL[confidence.level]} Confidence
        </StatusPill>
        <span className="font-mono text-[11px] text-[#3a3f38]">{ratioLabel}</span>
        <span className="text-[11px] text-[#5c6259]">· {researchLabel}</span>
      </div>

      {(confidence.unresolved_high_objections > 0 ||
        confidence.unresolved_medium_objections > 0) ? (
        <div className="mt-2 flex flex-wrap gap-3 font-mono text-[11px] text-[#5c6259]">
          {confidence.unresolved_high_objections > 0 ? (
            <span className="text-[#9b2c3b]">
              {confidence.unresolved_high_objections} unresolved high
            </span>
          ) : null}
          {confidence.unresolved_medium_objections > 0 ? (
            <span className="text-[#7a5d14]">
              {confidence.unresolved_medium_objections} unresolved medium
            </span>
          ) : null}
        </div>
      ) : null}

      {reasons.length > 0 ? (
        <details className="mt-2.5 border-t border-[#121412]/8 pt-2">
          <summary className="cursor-pointer select-none font-mono text-[10.5px] uppercase tracking-[0.06em] text-[#5c6259] transition-colors hover:text-[#121412] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25">
            Confidence basis ({reasons.length})
          </summary>
          <ul className="mt-2 space-y-1 text-[12px] leading-relaxed text-[#4a4f48]">
            {reasons.map((reason, index) => (
              <li key={`${index}-${reason}`} className="flex items-start gap-2">
                <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-[#15251c]/40" />
                <span>{reason}</span>
              </li>
            ))}
          </ul>
        </details>
      ) : null}
    </div>
  );
}
