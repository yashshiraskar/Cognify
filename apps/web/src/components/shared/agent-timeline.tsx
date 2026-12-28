import type { ComponentType } from "react";
import { Check, Circle, Loader2, Minus, X } from "lucide-react";
import { StatusPill, type PillTone } from "@/components/shared/status-pill";
import type { AgentStepStatus, AgentTimelineStep } from "@/lib/types/decision";
import { cn } from "@/lib/utils";

interface StatusConfig {
  label: string;
  tone: PillTone;
  icon: ComponentType<{ className?: string; strokeWidth?: number }>;
  iconClass: string;
  spin?: boolean;
}

const STEP_STATUS: Record<AgentStepStatus, StatusConfig> = {
  pending: {
    label: "Pending",
    tone: "neutral",
    icon: Circle,
    iconClass: "text-muted",
  },
  running: {
    label: "Running",
    tone: "estimate",
    icon: Loader2,
    iconClass: "text-brass-ink",
    spin: true,
  },
  succeeded: {
    label: "Completed",
    tone: "source-cited",
    icon: Check,
    iconClass: "text-emerald-ink",
  },
  skipped: {
    label: "Skipped",
    tone: "neutral",
    icon: Minus,
    iconClass: "text-slate-ink",
  },
  failed: {
    label: "Failed",
    tone: "unresolved",
    icon: X,
    iconClass: "text-burgundy-ink",
  },
};

function formatLatency(latencyMs: number): string {
  if (latencyMs < 1000) return `${Math.round(latencyMs)}ms`;
  return `${(latencyMs / 1000).toFixed(1)}s`;
}

export interface AgentTimelineProps {
  steps: AgentTimelineStep[];
  className?: string;
}

export function AgentTimeline({ steps, className }: AgentTimelineProps) {
  return (
    <ol
      aria-label="Pipeline execution timeline"
      className={cn("relative space-y-2", className)}
    >
      {steps.map((step, index) => {
        const config = STEP_STATUS[step.status];
        const Icon = config.icon;
        const isLast = index === steps.length - 1;

        return (
          <li key={step.key} className="relative flex gap-3.5 pb-2">
            <div className="flex flex-col items-center">
              <span
                className={cn(
                  "flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-white/[0.12] bg-surface-elevated",
                  step.status === "succeeded" && "border-emerald-ink/40 bg-emerald-deep/70",
                  step.status === "running" && "border-brass-ink/40 bg-brass-panel/70",
                  step.status === "failed" && "border-burgundy-ink/40 bg-burgundy-deep/70"
                )}
              >
                <Icon
                  className={cn(
                    "h-3.5 w-3.5",
                    config.iconClass,
                    config.spin && "animate-spin"
                  )}
                  strokeWidth={1.75}
                />
              </span>
              {!isLast ? (
                <span
                  aria-hidden="true"
                  className="mt-1 w-px flex-1 bg-white/[0.08]"
                />
              ) : null}
            </div>

            <div className="min-w-0 flex-1 rounded-[6px] border border-white/[0.075] bg-surface px-4 py-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[13.5px] font-medium text-ivory">
                    {step.label}
                  </span>
                  {step.codeOnly ? (
                    <span className="font-mono text-[10px] uppercase tracking-[0.06em] text-muted">
                      Code-Only
                    </span>
                  ) : null}
                </div>
                <StatusPill tone={config.tone}>{config.label}</StatusPill>
              </div>

              {(step.promptVersion !== undefined ||
                step.latencyMs !== undefined ||
                step.attempts !== undefined ||
                step.errorCode !== undefined) ? (
                <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] text-muted">
                  {step.promptVersion !== undefined ? (
                    <span>prompt: {step.promptVersion}</span>
                  ) : null}
                  {step.latencyMs !== undefined ? (
                    <span>latency: {formatLatency(step.latencyMs)}</span>
                  ) : null}
                  {step.attempts !== undefined ? (
                    <span>attempts: {step.attempts}</span>
                  ) : null}
                  {step.errorCode !== undefined ? (
                    <span className="text-burgundy-ink">error: {step.errorCode}</span>
                  ) : null}
                </div>
              ) : null}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
