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
  text: string;
  label: string;
  icon: React.ComponentType<{ className?: string; strokeWidth?: number }>;
  spin?: boolean;
}

const STATE_STYLES: Record<BannerState, StateBannerStyle> = {
  queued: {
    container: "border-[#121412]/12 bg-[#f2f0ea]",
    accent: "text-[#3a3f38]",
    text: "text-[#4a4f48]",
    label: "Queued",
    icon: Clock,
  },
  running: {
    container: "border-[#15251c]/18 bg-[#e8f0e6]",
    accent: "text-[#15251c]",
    text: "text-[#29402e]",
    label: "Running",
    icon: Loader2,
    spin: true,
  },
  partial: {
    container: "border-[#b08922]/30 bg-[#fbf5e3]",
    accent: "text-[#7a5d14]",
    text: "text-[#5e470f]",
    label: "Partial Output",
    icon: AlertTriangle,
  },
  unverified: {
    container: "border-[#b08922]/30 bg-[#fbf5e3]",
    accent: "text-[#7a5d14]",
    text: "text-[#5e470f]",
    label: "No Sources Attached",
    icon: ShieldAlert,
  },
  failed: {
    container: "border-[#b43c4c]/25 bg-[#fdf1f2]",
    accent: "text-[#9b2c3b]",
    text: "text-[#7f2330]",
    label: "Failed",
    icon: XCircle,
  },
  cancelled: {
    container: "border-[#121412]/12 bg-[#f2f0ea]",
    accent: "text-[#3a3f38]",
    text: "text-[#4a4f48]",
    label: "Cancelled",
    icon: Ban,
  },
  limit_reached: {
    container: "border-[#b43c4c]/25 bg-[#fdf1f2]",
    accent: "text-[#9b2c3b]",
    text: "text-[#7f2330]",
    label: "Limit Reached",
    icon: ShieldAlert,
  },
  offline: {
    container: "border-[#b08922]/30 bg-[#fbf5e3]",
    accent: "text-[#7a5d14]",
    text: "text-[#5e470f]",
    label: "Reconnecting",
    icon: WifiOff,
  },
  info: {
    container: "border-[#15251c]/15 bg-[#eef5ea]",
    accent: "text-[#1d3422]",
    text: "text-[#2c4530]",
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
        "flex flex-col gap-3 rounded-[18px] border px-5 py-4 sm:flex-row sm:items-center sm:justify-between",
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
          strokeWidth={1.75}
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
            <p className={cn("mt-1 text-[13px] leading-relaxed", config.text)}>
              {description}
            </p>
          ) : null}
        </div>
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}
