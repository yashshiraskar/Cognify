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
      className={cn("border-l-2 border-l-burgundy-ink/70 bg-burgundy-deep/65 p-5", className)}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-[11px] font-medium text-ivory">
            {ruling.objection_id}
          </span>
          <span className="font-mono text-[10.5px] text-muted">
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
        <div className="mt-4 rounded-[6px] border border-white/[0.08] bg-frame/45 p-3.5">
          <div className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-burgundy-ink">
            Objection Raised
          </div>
          <p className="mt-1.5 text-[13px] leading-relaxed text-ivory">
            {objection.argument}
          </p>
          {objection.suggested_fix ? (
            <p className="mt-2 text-[12px] leading-relaxed text-secondary">
              <span className="font-mono text-[10.5px] uppercase tracking-[0.06em] text-muted">
                Suggested Fix:{" "}
              </span>
              {objection.suggested_fix}
            </p>
          ) : null}
        </div>
      ) : null}

      <div className="mt-4">
        <div className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-secondary">
          Evidence-Based Ruling
        </div>
        <p className="mt-1.5 text-[13.5px] leading-relaxed text-ivory">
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
