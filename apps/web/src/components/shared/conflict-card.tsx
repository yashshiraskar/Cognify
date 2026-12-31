import { StatusPill, type PillTone } from "@/components/shared/status-pill";
import { Card } from "@/components/ui/card";
import type {
  Objection,
  ObjectionRuling,
  ObjectionSeverity,
  ObjectionStatus,
} from "@/lib/types/decision";
import { cn } from "@/lib/utils";

const SEVERITY_TONE: Record<ObjectionSeverity, PillTone> = {
  high: "unresolved",
  medium: "estimate",
  low: "neutral",
};

const STATUS_TONE: Record<ObjectionStatus, PillTone> = {
  open: "estimate",
  addressed: "source-cited",
  unresolved: "unresolved",
};

const STATUS_LABEL: Record<ObjectionStatus, string> = {
  open: "Open",
  addressed: "Addressed",
  unresolved: "Unresolved",
};

export interface ConflictCardProps {
  ruling: ObjectionRuling;
  objection?: Objection;
  onSelectSource?: (sourceId: string) => void;
  className?: string;
}

export function ConflictCard({
  ruling,
  objection,
  onSelectSource,
  className,
}: ConflictCardProps) {
  const supportingSourceIds = ruling.supporting_source_ids ?? [];

  return (
    <Card
      tone="burgundy"
      className={cn("border-l-4 border-l-[#b43c4c] p-5", className)}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-[11px] font-medium text-[#121412]">
            {ruling.objection_id}
          </span>
          <span className="font-mono text-[10.5px] text-[#5c6259]">
            → #{ruling.target_claim_id}
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <StatusPill tone={SEVERITY_TONE[ruling.severity]}>
            {ruling.severity} severity
          </StatusPill>
          <StatusPill tone={STATUS_TONE[ruling.status]}>
            {STATUS_LABEL[ruling.status]}
          </StatusPill>
        </div>
      </div>

      {objection ? (
        <div className="mt-4 rounded-xl border border-[#121412]/10 bg-white/80 p-3.5">
          <div className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#9b2c3b]">
            Objection Raised
          </div>
          <p className="mt-1.5 text-[13px] leading-relaxed text-[#121412]">
            {objection.argument}
          </p>
          {objection.suggested_fix ? (
            <p className="mt-2 text-[12px] leading-relaxed text-[#4a4f48]">
              <span className="font-mono text-[10.5px] uppercase tracking-[0.06em] text-[#5c6259]">
                Suggested Fix:{" "}
              </span>
              {objection.suggested_fix}
            </p>
          ) : null}
        </div>
      ) : null}

      <div className="mt-4">
        <div className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#4a4f48]">
          Evidence-Based Ruling
        </div>
        <p className="mt-1.5 text-[13.5px] leading-relaxed text-[#121412]">
          {ruling.ruling}
        </p>
      </div>

      {supportingSourceIds.length > 0 ? (
        <div className="mt-3.5 flex flex-wrap items-center gap-1.5">
          {supportingSourceIds.map((sourceId) =>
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
                className="rounded-full border border-[#121412]/12 bg-white px-2.5 py-0.5 font-mono text-[10.5px] text-[#4a4f48]"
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
