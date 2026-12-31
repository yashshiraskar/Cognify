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
    iconClass: "text-[#7c8279]",
  },
  running: {
    label: "Running",
    tone: "estimate",
    icon: Loader2,
    iconClass: "text-[#9c7615]",
    spin: true,
  },
  succeeded: {
    label: "Completed",
    tone: "source-cited",
    icon: Check,
    iconClass: "text-[#15251c]",
  },
  skipped: {
    label: "Skipped",
    tone: "neutral",
    icon: Minus,
    iconClass: "text-[#5c6259]",
  },
  failed: {
    label: "Failed",
    tone: "unresolved",
    icon: X,
    iconClass: "text-[#9b2c3b]",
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
                  "flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-[#121412]/12 bg-white",
                  step.status === "succeeded" && "border-[#15251c]/25 bg-[#e8f0e6]",
                  step.status === "running" && "border-[#b08922]/35 bg-[#fbf5e3]",
                  step.status === "failed" && "border-[#b43c4c]/30 bg-[#fdf1f2]"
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
                  className="mt-1 w-px flex-1 bg-[#121412]/12"
                />
              ) : null}
            </div>

            <div className="min-w-0 flex-1 rounded-2xl border border-[#121412]/10 bg-[#faf9f6] px-4 py-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[13.5px] font-semibold text-[#121412]">
                    {step.label}
                  </span>
                  {step.codeOnly ? (
                    <span className="font-mono text-[10px] uppercase tracking-[0.06em] text-[#5c6259]">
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
                <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] text-[#5c6259]">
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
                    <span className="text-[#9b2c3b]">error: {step.errorCode}</span>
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
