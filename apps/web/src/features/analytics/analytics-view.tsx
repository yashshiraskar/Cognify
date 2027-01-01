"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Activity,
  BarChart3,
  CheckCircle2,
  Coins,
  Cpu,
  Plus,
  RefreshCw,
} from "lucide-react";
import { EmptyState } from "@/components/shared/empty-state";
import { StateBanner } from "@/components/shared/state-banner";
import { StatusPill } from "@/components/shared/status-pill";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiClientError, apiGet } from "@/lib/api/client";

type WindowDays = 7 | 30 | 90;

interface AnalyticsCountItem {
  key: string;
  count: number;
}

interface AnalyticsAgentBreakdownItem {
  agent_key: string;
  total: number;
  succeeded: number;
  failed: number;
  skipped: number;
  running: number;
}

interface AnalyticsModelUsageItem {
  kind: string;
  model: string | null;
  calls: number;
  tokens_in: number;
  tokens_out: number;
  cost_usd: string;
}

interface AnalyticsDailyPoint {
  date: string;
  analyses: number;
  tokens_in: number;
  tokens_out: number;
  cost_usd: string;
}

interface AnalyticsSummaryResponse {
  window_days: WindowDays;
  window_start: string;
  window_end: string;
  total_analyses: number;
  completed_analyses: number;
  failed_analyses: number;
  cancelled_analyses: number;
  degraded_analyses: number;
  completion_rate: number | null;
  total_tokens_in: number;
  total_tokens_out: number;
  total_cost_usd: string;
  p50_latency_ms: number | null;
  p95_latency_ms: number | null;
  status_breakdown: AnalyticsCountItem[];
  category_breakdown: AnalyticsCountItem[];
  depth_breakdown: AnalyticsCountItem[];
  confidence_breakdown: AnalyticsCountItem[];
  agent_breakdown: AnalyticsAgentBreakdownItem[];
  usage_by_model: AnalyticsModelUsageItem[];
  daily_series: AnalyticsDailyPoint[];
}

const WINDOW_OPTIONS: readonly WindowDays[] = [7, 30, 90];

function formatInt(value: number): string {
  return value.toLocaleString("en-US");
}

function formatUsd(raw: string): string {
  const num = Number(raw);
  if (!Number.isFinite(num)) return `$${raw}`;
  if (num === 0) return "$0.00";
  if (num < 0.01) return `$${num.toFixed(6)}`;
  return `$${num.toFixed(4)}`;
}

function formatPercent(value: number | null): string {
  if (value === null) return "—";
  return `${(value * 100).toFixed(1)}%`;
}

function formatLatency(value: number | null): string {
  if (value === null) return "—";
  if (value >= 1000) return `${(value / 1000).toFixed(2)}s`;
  return `${Math.round(value)}ms`;
}

function formatShortDate(isoDate: string): string {
  const date = new Date(`${isoDate}T00:00:00Z`);
  if (Number.isNaN(date.getTime())) return isoDate;
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
}

function DistributionCard({
  title,
  items,
  emptyLabel,
  barClass = "bg-[#15251c]",
}: {
  title: string;
  items: AnalyticsCountItem[];
  emptyLabel: string;
  barClass?: string;
}) {
  const max = items.reduce((acc, item) => Math.max(acc, item.count), 0);
  const total = items.reduce((acc, item) => acc + item.count, 0);

  return (
    <Card className="p-5 sm:p-6">
      <div className="flex items-center justify-between gap-2 border-b border-[#121412]/8 pb-3">
        <h3 className="font-serif text-xl font-medium uppercase tracking-[0.01em] text-[#121412]">
          {title}
        </h3>
        <span className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#5c6259]">
          {formatInt(total)} total
        </span>
      </div>
      {items.length === 0 ? (
        <p className="mt-4 text-[13px] text-[#5c6259]">{emptyLabel}</p>
      ) : (
        <ul className="mt-4 space-y-3">
          {items.map((item) => {
            const pct = max > 0 ? Math.max(4, Math.round((item.count / max) * 100)) : 0;
            return (
              <li key={item.key} className="space-y-1.5">
                <div className="flex items-center justify-between gap-2 text-[12.5px]">
                  <span className="font-medium capitalize text-[#121412]">{item.key}</span>
                  <span className="font-mono text-[11px] text-[#5c6259]">
                    {formatInt(item.count)}
                  </span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-[#efece4]">
                  <div
                    className={`h-full rounded-full transition-all duration-300 ${barClass}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}

function DailyBarChart({
  title,
  subtitle,
  points,
  getValue,
  formatValue,
  accentMax = false,
}: {
  title: string;
  subtitle: string;
  points: AnalyticsDailyPoint[];
  getValue: (point: AnalyticsDailyPoint) => number;
  formatValue: (value: number, point: AnalyticsDailyPoint) => string;
  accentMax?: boolean;
}) {
  const maxVal = points.reduce((acc, point) => Math.max(acc, getValue(point)), 0);
  const firstLabel = points.length > 0 ? formatShortDate(points[0].date) : "";
  const lastLabel =
    points.length > 0 ? formatShortDate(points[points.length - 1].date) : "";

  return (
    <Card className="p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[#121412]/8 pb-4">
        <div>
          <h2 className="font-serif text-xl font-medium uppercase tracking-[0.01em] text-[#121412]">
            {title}
          </h2>
          <p className="mt-0.5 text-[12.5px] text-[#565c53]">{subtitle}</p>
        </div>
        <span className="rounded-full border border-[#121412]/10 bg-[#f6f4ee] px-2.5 py-0.5 font-mono text-[10px] uppercase tracking-[0.08em] text-[#5c6259]">
          UTC Daily
        </span>
      </div>

      <div className="mt-5 flex h-44 items-end gap-[3px] sm:gap-1" role="img" aria-label={title}>
        {points.map((point) => {
          const val = getValue(point);
          const heightPct = maxVal > 0 && val > 0 ? Math.max(6, Math.round((val / maxVal) * 100)) : 2;
          const isPeak = accentMax && maxVal > 0 && val === maxVal;
          return (
            <div
              key={point.date}
              title={`${formatShortDate(point.date)}: ${formatValue(val, point)}`}
              className="group relative flex h-full flex-1 items-end"
            >
              <div
                className={`w-full rounded-t-[4px] transition-all duration-200 ${
                  val === 0
                    ? "bg-[#efece4]"
                    : isPeak
                      ? "bg-[#8ad11b] group-hover:bg-[#77ba11]"
                      : "bg-[#15251c] group-hover:bg-[#2a4736]"
                }`}
                style={{ height: `${heightPct}%` }}
              />
            </div>
          );
        })}
      </div>

      <div className="mt-2.5 flex items-center justify-between font-mono text-[10.5px] text-[#5c6259]">
        <span>{firstLabel}</span>
        <span>Peak: {maxVal > 0 ? formatValue(maxVal, points[0]) : "0"}</span>
        <span>{lastLabel}</span>
      </div>
    </Card>
  );
}

export function AnalyticsView() {
  const [days, setDays] = useState<WindowDays>(30);
  const [data, setData] = useState<AnalyticsSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{ message: string; status?: number } | null>(null);

  const mountedRef = useRef(true);
  const seqRef = useRef(0);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const loadAnalytics = useCallback(async () => {
    const seq = seqRef.current + 1;
    seqRef.current = seq;
    setLoading(true);
    setError(null);

    try {
      const response = await apiGet<AnalyticsSummaryResponse>(
        `/v1/analytics?days=${days}`,
        { auth: true }
      );
      if (!mountedRef.current || seqRef.current !== seq) return;
      setData(response);
    } catch (err: unknown) {
      if (!mountedRef.current || seqRef.current !== seq) return;
      if (err instanceof ApiClientError) {
        setError({
          message:
            err.status === 401
              ? "Your session has expired. Please sign in to view analytics."
              : err.message || "Unable to load analytics right now.",
          status: err.status,
        });
      } else {
        setError({ message: "Unable to reach the analytics service. Please try again." });
      }
      setData(null);
    } finally {
      if (mountedRef.current && seqRef.current === seq) {
        setLoading(false);
      }
    }
  }, [days]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const isEmpty =
    data !== null &&
    data.total_analyses === 0 &&
    data.total_tokens_in === 0 &&
    data.total_tokens_out === 0 &&
    Number(data.total_cost_usd) === 0;

  return (
    <div className="mx-auto max-w-6xl space-y-8 overflow-x-hidden">
      <header className="flex flex-col gap-4 border-b border-[#121412]/10 pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="inline-flex items-center gap-2 font-mono text-[10.5px] font-medium uppercase tracking-[0.14em] text-[#5c6259]">
            <span className="h-1.5 w-1.5 rounded-full bg-[#7ec418]" aria-hidden="true" />
            Workspace Telemetry
          </div>
          <h1 className="mt-2 font-sans text-3xl font-semibold uppercase leading-[1.04] tracking-[-0.03em] text-[#121412] sm:text-5xl">
            Analytics
          </h1>
          <p className="mt-2.5 max-w-2xl text-[14.5px] leading-relaxed text-[#565c53]">
            Usage, token volume, recorded spend, latency percentiles, and agent reliability
            scoped strictly to your account.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            role="group"
            aria-label="Analytics time window"
            className="inline-flex items-center rounded-full border border-[#121412]/12 bg-[#efece4] p-1"
          >
            {WINDOW_OPTIONS.map((option) => {
              const active = days === option;
              return (
                <button
                  key={option}
                  type="button"
                  onClick={() => setDays(option)}
                  aria-pressed={active}
                  className={`rounded-full px-3.5 py-1 text-[12px] font-medium transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25 ${
                    active
                      ? "bg-[#15251c] text-[#f6f4ee] shadow-sm"
                      : "text-[#4a4f48] hover:text-[#121412]"
                  }`}
                >
                  {option}d
                </button>
              );
            })}
          </div>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => void loadAnalytics()}
            disabled={loading}
          >
            <RefreshCw
              className={loading ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"}
              strokeWidth={1.75}
            />
            Refresh
          </Button>
        </div>
      </header>

      {error ? (
        <StateBanner
          state="failed"
          title={error.status === 401 ? "Authentication Required" : "Unable to Load Analytics"}
          description={error.message}
          action={
            error.status === 401 ? (
              <Link
                href="/login?next=/analytics"
                className="inline-flex h-8 items-center rounded-full border border-[#b43c4c]/30 bg-white px-4 text-[12px] font-medium text-[#7f2330] transition-colors hover:bg-[#fff6f7]"
              >
                Sign In
              </Link>
            ) : (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => void loadAnalytics()}
              >
                Retry
              </Button>
            )
          }
        />
      ) : null}

      {loading ? (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {Array.from({ length: 4 }).map((_, index) => (
              <Card key={index} className="p-5">
                <Skeleton className="h-3.5 w-24" />
                <Skeleton className="mt-4 h-9 w-20" />
                <Skeleton className="mt-3 h-3 w-32" />
              </Card>
            ))}
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="p-6">
              <Skeleton className="h-44 w-full" />
            </Card>
            <Card className="p-6">
              <Skeleton className="h-44 w-full" />
            </Card>
          </div>
        </div>
      ) : isEmpty ? (
        <EmptyState
          icon={<BarChart3 className="h-4 w-4" strokeWidth={1.75} />}
          title={`No activity in the last ${days} days`}
          description="Submit an analysis to begin recording usage, spend, latency percentiles, and agent outcomes."
          action={
            <Link
              href="/analyses/new"
              className="inline-flex h-9 items-center gap-1.5 rounded-full bg-[#15251c] px-5 text-[12.5px] font-medium text-[#f6f4ee] transition-all duration-200 hover:-translate-y-0.5 hover:bg-[#1f3629]"
            >
              <Plus className="h-3.5 w-3.5 text-[#b8f151]" strokeWidth={2} />
              New Decision
            </Link>
          }
        />
      ) : data ? (
        <div className="space-y-6">
          <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" aria-label="Key metrics">
            <Card className="p-5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#5c6259]">
                  Total Analyses
                </span>
                <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#f6f4ee] text-[#15251c]">
                  <Activity className="h-4 w-4" strokeWidth={1.75} />
                </span>
              </div>
              <div className="mt-3 font-sans text-4xl font-semibold leading-none tracking-[-0.03em] text-[#121412]">
                {formatInt(data.total_analyses)}
              </div>
              <p className="mt-2.5 text-[12px] text-[#5c6259]">
                {data.degraded_analyses > 0
                  ? `${formatInt(data.degraded_analyses)} degraded run${data.degraded_analyses === 1 ? "" : "s"}`
                  : `Last ${data.window_days} days`}
              </p>
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#5c6259]">
                  Completion Rate
                </span>
                <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#e8f0e6] text-[#15251c]">
                  <CheckCircle2 className="h-4 w-4" strokeWidth={1.75} />
                </span>
              </div>
              <div className="mt-3 font-sans text-4xl font-semibold leading-none tracking-[-0.03em] text-[#121412]">
                {formatPercent(data.completion_rate)}
              </div>
              <p className="mt-2.5 text-[12px] text-[#5c6259]">
                {formatInt(data.completed_analyses)} done · {formatInt(data.failed_analyses)} failed ·{" "}
                {formatInt(data.cancelled_analyses)} cancelled
              </p>
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#5c6259]">
                  Total Tokens
                </span>
                <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#f6f4ee] text-[#15251c]">
                  <Cpu className="h-4 w-4" strokeWidth={1.75} />
                </span>
              </div>
              <div className="mt-3 font-sans text-4xl font-semibold leading-none tracking-[-0.03em] text-[#121412]">
                {formatInt(data.total_tokens_in + data.total_tokens_out)}
              </div>
              <p className="mt-2.5 font-mono text-[11px] text-[#5c6259]">
                {formatInt(data.total_tokens_in)} in / {formatInt(data.total_tokens_out)} out
              </p>
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#5c6259]">
                  Recorded Spend
                </span>
                <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#b8f151]/55 text-[#121412]">
                  <Coins className="h-4 w-4" strokeWidth={1.75} />
                </span>
              </div>
              <div className="mt-3 font-sans text-3xl font-semibold leading-none tracking-[-0.03em] text-[#121412] sm:text-[2.1rem]">
                {formatUsd(data.total_cost_usd)}
              </div>
              <p className="mt-2.5 font-mono text-[11px] text-[#5c6259]">
                p50 {formatLatency(data.p50_latency_ms)} · p95 {formatLatency(data.p95_latency_ms)}
              </p>
            </Card>
          </section>

          <section className="grid gap-4 lg:grid-cols-2" aria-label="Time series charts">
            <DailyBarChart
              title="Daily Analyses"
              subtitle={`Runs submitted over the last ${data.window_days} days.`}
              points={data.daily_series}
              getValue={(point) => point.analyses}
              formatValue={(value) => `${formatInt(value)} run${value === 1 ? "" : "s"}`}
              accentMax
            />
            <DailyBarChart
              title="Daily Recorded Cost"
              subtitle="Includes orphaned usage records retained after analysis deletion."
              points={data.daily_series}
              getValue={(point) => Number(point.cost_usd)}
              formatValue={(value) => formatUsd(value.toFixed(6))}
            />
          </section>

          <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4" aria-label="Distributions">
            <DistributionCard
              title="By Status"
              items={data.status_breakdown}
              emptyLabel="No analyses recorded."
            />
            <DistributionCard
              title="By Category"
              items={data.category_breakdown}
              emptyLabel="No analyses recorded."
            />
            <DistributionCard
              title="By Depth"
              items={data.depth_breakdown}
              emptyLabel="No analyses recorded."
            />
            <DistributionCard
              title="Confidence"
              items={data.confidence_breakdown}
              emptyLabel="No completed reports yet."
              barClass="bg-[#4f8a12]"
            />
          </section>

          <section className="grid gap-4 lg:grid-cols-2" aria-label="Agent and model usage">
            <Card className="p-5 sm:p-6">
              <div className="flex items-center justify-between gap-2 border-b border-[#121412]/8 pb-3">
                <h2 className="font-serif text-xl font-medium uppercase tracking-[0.01em] text-[#121412]">
                  Agent Executions
                </h2>
                <StatusPill tone="neutral">{data.agent_breakdown.length} agents</StatusPill>
              </div>
              {data.agent_breakdown.length === 0 ? (
                <p className="mt-4 text-[13px] text-[#5c6259]">
                  No agent execution records in this window.
                </p>
              ) : (
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full min-w-[360px] text-left text-[12.5px]">
                    <thead>
                      <tr className="border-b border-[#121412]/8 font-mono text-[10px] uppercase tracking-[0.08em] text-[#5c6259]">
                        <th className="py-2 pr-3 font-medium">Agent</th>
                        <th className="py-2 px-2 text-right font-medium">Total</th>
                        <th className="py-2 px-2 text-right font-medium">OK</th>
                        <th className="py-2 px-2 text-right font-medium">Failed</th>
                        <th className="py-2 pl-2 text-right font-medium">Skip</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#121412]/6">
                      {data.agent_breakdown.map((row) => (
                        <tr key={row.agent_key}>
                          <td className="py-2.5 pr-3 font-mono text-[11.5px] text-[#121412]">
                            {row.agent_key}
                          </td>
                          <td className="py-2.5 px-2 text-right font-mono text-[#3a3f38]">
                            {formatInt(row.total)}
                          </td>
                          <td className="py-2.5 px-2 text-right font-mono text-[#15251c]">
                            {formatInt(row.succeeded)}
                          </td>
                          <td
                            className={`py-2.5 px-2 text-right font-mono ${
                              row.failed > 0 ? "font-semibold text-[#9b2c3b]" : "text-[#5c6259]"
                            }`}
                          >
                            {formatInt(row.failed)}
                          </td>
                          <td className="py-2.5 pl-2 text-right font-mono text-[#5c6259]">
                            {formatInt(row.skipped)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>

            <Card className="p-5 sm:p-6">
              <div className="flex items-center justify-between gap-2 border-b border-[#121412]/8 pb-3">
                <h2 className="font-serif text-xl font-medium uppercase tracking-[0.01em] text-[#121412]">
                  Usage by Model
                </h2>
                <StatusPill tone="neutral">{data.usage_by_model.length} entries</StatusPill>
              </div>
              {data.usage_by_model.length === 0 ? (
                <p className="mt-4 text-[13px] text-[#5c6259]">
                  No provider usage records in this window.
                </p>
              ) : (
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full min-w-[380px] text-left text-[12.5px]">
                    <thead>
                      <tr className="border-b border-[#121412]/8 font-mono text-[10px] uppercase tracking-[0.08em] text-[#5c6259]">
                        <th className="py-2 pr-3 font-medium">Model</th>
                        <th className="py-2 px-2 text-right font-medium">Calls</th>
                        <th className="py-2 px-2 text-right font-medium">Tokens</th>
                        <th className="py-2 pl-2 text-right font-medium">Cost</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#121412]/6">
                      {data.usage_by_model.map((row, index) => (
                        <tr key={`${row.kind}-${row.model ?? "unknown"}-${index}`}>
                          <td className="py-2.5 pr-3">
                            <div className="font-mono text-[11.5px] text-[#121412]">
                              {row.model ?? "unspecified"}
                            </div>
                            <div className="font-mono text-[10px] uppercase text-[#5c6259]">
                              {row.kind}
                            </div>
                          </td>
                          <td className="py-2.5 px-2 text-right font-mono text-[#3a3f38]">
                            {formatInt(row.calls)}
                          </td>
                          <td className="py-2.5 px-2 text-right font-mono text-[#5c6259]">
                            {formatInt(row.tokens_in + row.tokens_out)}
                          </td>
                          <td className="py-2.5 pl-2 text-right font-mono text-[#121412]">
                            {formatUsd(row.cost_usd)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          </section>

          <StateBanner
            state="info"
            title="Evaluation Quality Scores Unavailable"
            description="Evaluation quality scores are intentionally omitted until evaluation runs populate decision_reports.quality_scores. All metrics shown above are computed directly from your persisted records."
          />
        </div>
      ) : null}
    </div>
  );
}
