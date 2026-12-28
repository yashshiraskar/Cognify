import * as React from "react";
import {
  AlertTriangle,
  Ban,
  Clock,
  Info,
  Loader2,
  ShieldAlert,
  WifiOff,
  XCircle,
} from "lucide-react";
import { cn } from "@/lib/utils";

export type BannerState =
  | "queued"
  | "running"
  | "partial"
  | "unverified"
  | "failed"
  | "cancelled"
  | "limit_reached"
  | "offline"
  | "info";

interface StateBannerStyle {
  container: string;
  accent: string;
  label: string;
  icon: React.ComponentType<{ className?: string; strokeWidth?: number }>;
  spin?: boolean;
}

const STATE_STYLES: Record<BannerState, StateBannerStyle> = {
  queued: {
    container: "border-white/12 bg-slate-panel/80",
    accent: "text-slate-ink",
    label: "Queued",
    icon: Clock,
  },
  running: {
    container: "border-emerald-ink/25 bg-emerald-deep/80",
    accent: "text-emerald-ink",
    label: "Running",
    icon: Loader2,
    spin: true,
  },
  partial: {
    container: "border-brass-ink/30 bg-brass-panel/85",
    accent: "text-brass-ink",
    label: "Partial Output",
    icon: AlertTriangle,
  },
  unverified: {
    container: "border-brass-ink/30 bg-brass-panel/85",
    accent: "text-brass-ink",
    label: "No Sources Attached",
    icon: ShieldAlert,
  },
  failed: {
    container: "border-burgundy-ink/30 bg-burgundy-deep/90",
    accent: "text-burgundy-ink",
    label: "Failed",
    icon: XCircle,
  },
  cancelled: {
    container: "border-white/12 bg-slate-panel/80",
    accent: "text-slate-ink",
    label: "Cancelled",
    icon: Ban,
  },
  limit_reached: {
    container: "border-burgundy-ink/30 bg-burgundy-panel/80",
    accent: "text-burgundy-ink",
    label: "Limit Reached",
    icon: ShieldAlert,
  },
  offline: {
    container: "border-brass-ink/30 bg-brass-panel/80",
    accent: "text-brass-ink",
    label: "Reconnecting",
    icon: WifiOff,
  },
  info: {
    container: "border-white/12 bg-surface",
    accent: "text-secondary",
    label: "Notice",
    icon: Info,
  },
};

export interface StateBannerProps {
  state: BannerState;
  title?: string;
  description?: string;
  action?: React.ReactNode;
  className?: string;
}

export function StateBanner({
  state,
  title,
  description,
  action,
  className,
}: StateBannerProps) {
  const config = STATE_STYLES[state];
  const Icon = config.icon;
  const role = state === "failed" || state === "limit_reached" ? "alert" : "status";

  return (
    <div
      role={role}
      className={cn(
        "flex flex-col gap-3 rounded-[8px] border px-4 py-3.5 sm:flex-row sm:items-center sm:justify-between",
        config.container,
        className
      )}
    >
      <div className="flex items-start gap-3">
        <Icon
          className={cn(
            "mt-0.5 h-4 w-4 shrink-0",
            config.accent,
            config.spin && "animate-spin"
          )}
          strokeWidth={1.5}
        />
        <div className="min-w-0">
          <div
            className={cn(
              "font-mono text-[11px] font-medium uppercase tracking-[0.08em]",
              config.accent
            )}
          >
            {title ?? config.label}
          </div>
          {description ? (
            <p className="mt-1 text-[13px] leading-relaxed text-secondary">
              {description}
            </p>
          ) : null}
        </div>
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}
