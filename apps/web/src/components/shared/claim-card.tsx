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
          <span className="font-mono text-[11px] font-medium text-[#4a4f48]">
            #{claim.id}
          </span>
          <StatusPill tone={CLAIM_TYPE_TONE[claim.claim_type]}>
            {CLAIM_TYPE_LABEL[claim.claim_type]}
          </StatusPill>
          {claim.is_key_claim ? (
            <StatusPill tone="light">Key Claim</StatusPill>
          ) : null}
        </div>
        <span className="font-mono text-[10.5px] uppercase tracking-[0.06em] text-[#5c6259]">
          {agentKey}
        </span>
      </div>

      <p className="mt-3 text-[13.5px] leading-relaxed text-[#121412]">{claim.text}</p>

      {claim.downgraded_reason ? (
        <div className="mt-3 rounded-xl border border-[#b08922]/30 bg-[#fbf5e3] px-3 py-2 text-[12px] leading-relaxed text-[#5e470f]">
          <span className="font-mono text-[10.5px] font-medium uppercase tracking-[0.06em] text-[#7a5d14]">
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
                className="rounded-full border border-[#15251c]/20 bg-[#e8f0e6] px-2.5 py-0.5 font-mono text-[10.5px] text-[#15251c] transition-colors hover:border-[#15251c]/40 hover:bg-[#dce8da] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#15251c]/30"
              >
                [{sourceId}]
              </button>
            ) : (
              <span
                key={sourceId}
                className="rounded-full border border-[#121412]/12 bg-[#f6f4ee] px-2.5 py-0.5 font-mono text-[10.5px] text-[#4a4f48]"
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
