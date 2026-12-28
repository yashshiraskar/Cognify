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
        <span className="font-mono text-[11px] text-muted">{ratioLabel}</span>
      </div>
    );
  }

  return (
    <div
      className={cn(
        "rounded-[8px] border border-white/[0.08] bg-surface px-4 py-3",
        className
      )}
    >
      <div className="flex flex-wrap items-center gap-2.5">
        <StatusPill tone={LEVEL_TONE[confidence.level]}>
          {LEVEL_LABEL[confidence.level]} Confidence
        </StatusPill>
        <span className="font-mono text-[11px] text-secondary">{ratioLabel}</span>
        <span className="text-[11px] text-muted">· {researchLabel}</span>
      </div>

      {(confidence.unresolved_high_objections > 0 ||
        confidence.unresolved_medium_objections > 0) ? (
        <div className="mt-2 flex flex-wrap gap-3 font-mono text-[11px] text-muted">
          {confidence.unresolved_high_objections > 0 ? (
            <span className="text-burgundy-ink">
              {confidence.unresolved_high_objections} unresolved high
            </span>
          ) : null}
          {confidence.unresolved_medium_objections > 0 ? (
            <span className="text-brass-ink">
              {confidence.unresolved_medium_objections} unresolved medium
            </span>
          ) : null}
        </div>
      ) : null}

      {reasons.length > 0 ? (
        <details className="mt-2.5 border-t border-white/[0.06] pt-2">
          <summary className="cursor-pointer select-none font-mono text-[10.5px] uppercase tracking-[0.06em] text-muted transition-colors hover:text-ivory focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-white/35">
            Confidence basis ({reasons.length})
          </summary>
          <ul className="mt-2 space-y-1 text-[12px] leading-relaxed text-secondary">
            {reasons.map((reason, index) => (
              <li key={`${index}-${reason}`} className="flex items-start gap-2">
                <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-white/35" />
                <span>{reason}</span>
              </li>
            ))}
          </ul>
        </details>
      ) : null}
    </div>
  );
}
