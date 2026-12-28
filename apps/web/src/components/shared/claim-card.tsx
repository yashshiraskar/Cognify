import { StatusPill, type PillTone } from "@/components/shared/status-pill";
import { Card } from "@/components/ui/card";
import type { Claim, ClaimType } from "@/lib/types/decision";
import { cn } from "@/lib/utils";

const CLAIM_TYPE_LABEL: Record<ClaimType, string> = {
  "source-cited": "Source-Cited",
  estimate: "Estimate",
  assumption: "Assumption",
  opinion: "Opinion",
};

const CLAIM_TYPE_TONE: Record<ClaimType, PillTone> = {
  "source-cited": "source-cited",
  estimate: "estimate",
  assumption: "assumption",
  opinion: "opinion",
};

export interface ClaimCardProps {
  claim: Claim;
  onSelectSource?: (sourceId: string) => void;
  className?: string;
}

export function ClaimCard({ claim, onSelectSource, className }: ClaimCardProps) {
  const sourceIds = claim.source_ids ?? [];
  const agentKey = claim.agent_key ?? "unknown";

  return (
    <Card className={cn("p-4", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-[11px] font-medium text-secondary">
            #{claim.id}
          </span>
          <StatusPill tone={CLAIM_TYPE_TONE[claim.claim_type]}>
            {CLAIM_TYPE_LABEL[claim.claim_type]}
          </StatusPill>
          {claim.is_key_claim ? (
            <StatusPill tone="light">Key Claim</StatusPill>
          ) : null}
        </div>
        <span className="font-mono text-[10.5px] uppercase tracking-[0.06em] text-muted">
          {agentKey}
        </span>
      </div>

      <p className="mt-3 text-[13.5px] leading-relaxed text-ivory">{claim.text}</p>

      {claim.downgraded_reason ? (
        <div className="mt-3 rounded-[4px] border border-brass-ink/25 bg-brass-panel/70 px-3 py-2 text-[12px] leading-relaxed text-brass-ink">
          <span className="font-mono text-[10.5px] uppercase tracking-[0.06em]">
            Downgraded:{" "}
          </span>
          {claim.downgraded_reason}
        </div>
      ) : null}

      {sourceIds.length > 0 ? (
        <div className="mt-3 flex flex-wrap items-center gap-1.5">
          {sourceIds.map((sourceId) =>
            onSelectSource ? (
              <button
                key={sourceId}
                type="button"
                onClick={() => onSelectSource(sourceId)}
                className="rounded-full border border-emerald-ink/30 bg-emerald-deep/70 px-2.5 py-0.5 font-mono text-[10.5px] text-emerald-ink transition-colors hover:border-emerald-ink/60 hover:bg-emerald-panel focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-emerald-ink/60"
              >
                [{sourceId}]
              </button>
            ) : (
              <span
                key={sourceId}
                className="rounded-full border border-white/[0.12] bg-surface-elevated px-2.5 py-0.5 font-mono text-[10.5px] text-secondary"
              >
                [{sourceId}]
              </span>
            )
          )}
        </div>
      ) : null}
    </Card>
  );
}
