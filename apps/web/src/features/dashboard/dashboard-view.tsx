"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Clock,
  Cpu,
  Database,
  Folder,
  Plus,
  RefreshCw,
} from "lucide-react";
import { PipelineAgentsCard } from "@/features/dashboard/pipeline-agents-card";
import { RecentAnalysesCard } from "@/features/dashboard/recent-analyses-card";
import {
  fetchAgentCatalog,
  fetchApiHealth,
  type AgentCatalogItem,
  type HealthResponse,
} from "@/lib/api/client";

const QUICK_ACTIONS = [
  {
    key: "new-decision",
    title: "New Decision",
    description:
      "Frame a question, configure depth and constraints, and submit an authenticated analysis.",
    icon: Plus,
    href: "/analyses/new",
    available: true,
  },
  {
    key: "history",
    title: "Decision History",
    description:
      "Browse persisted analyses, filter by category or status, and open completed reports.",
    icon: Clock,
    href: "/history",
    available: true,
  },
  {
    key: "projects",
    title: "Projects",
    description:
      "Create, inspect, edit, and delete projects with short, user-approved context summaries.",
    icon: Folder,
    href: "/projects",
    available: true,
  },
] as const;

export function DashboardView() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthLoading, setHealthLoading] = useState(true);
  const [healthError, setHealthError] = useState<string | null>(null);

  const [agents, setAgents] = useState<AgentCatalogItem[] | null>(null);
  const [agentsLoading, setAgentsLoading] = useState(true);
  const [agentsError, setAgentsError] = useState<string | null>(null);

  const loadHealth = useCallback(async (bypassCache = false) => {
    setHealthLoading(true);
    setHealthError(null);
    try {
      const data = await fetchApiHealth({ bypassCache });
      setHealth(data);
    } catch (err: unknown) {
      setHealth(null);
      setHealthError(
        err instanceof Error ? err.message : "Unable to reach the backend health endpoint."
      );
    } finally {
      setHealthLoading(false);
    }
  }, []);

  const loadAgents = useCallback(async (bypassCache = false) => {
    setAgentsLoading(true);
    setAgentsError(null);
    try {
      const data = await fetchAgentCatalog({ bypassCache });
      setAgents(data);
    } catch (err: unknown) {
      setAgents(null);
      setAgentsError(
        err instanceof Error ? err.message : "Unable to load the agent catalog from the backend."
      );
    } finally {
      setAgentsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadHealth();
    void loadAgents();
  }, [loadHealth, loadAgents]);

  return (
    <div className="mx-auto max-w-6xl space-y-10 overflow-x-hidden text-[#121412]">
      <header className="flex flex-col gap-4 border-b border-[#121412]/10 pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="inline-flex items-center gap-2 font-mono text-[10.5px] font-medium uppercase tracking-[0.14em] text-[#5c6259]">
            <span className="h-1.5 w-1.5 rounded-full bg-[#7ec418]" aria-hidden="true" />
            Cognify Workspace
          </div>
          <h1 className="mt-2 font-sans text-3xl font-semibold uppercase leading-[1.04] tracking-[-0.03em] text-[#121412] sm:text-5xl">
            Workspace Dashboard
          </h1>
          <p className="mt-2.5 max-w-2xl text-[14.5px] leading-relaxed text-[#565c53]">
            Live backend status, configured pipeline agents, and upcoming workspace workflows.
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            void loadHealth(true);
            void loadAgents(true);
          }}
          disabled={healthLoading && agentsLoading}
          className="inline-flex h-10 w-fit items-center justify-center gap-2 rounded-full border border-[#121412]/12 bg-white px-5 text-[13px] font-medium text-[#121412] shadow-[0_4px_14px_rgba(18,20,18,0.04)] transition-all duration-200 hover:-translate-y-0.5 hover:border-[#121412]/25 hover:bg-[#faf9f6] active:translate-y-0 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25 disabled:pointer-events-none disabled:opacity-50"
        >
          <RefreshCw
            className={
              healthLoading || agentsLoading ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"
            }
            strokeWidth={1.75}
          />
          Refresh Status
        </button>
      </header>

      <section aria-labelledby="system-status-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2
            id="system-status-heading"
            className="font-serif text-2xl font-medium uppercase tracking-[0.01em] text-[#121412]"
          >
            Live System Status
          </h2>
          <span className="rounded-full border border-[#121412]/10 bg-[#efece4] px-3 py-1 font-mono text-[10px] font-medium uppercase tracking-[0.08em] text-[#52584f]">
            Backend-reported only
          </span>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div className="rounded-[20px] border border-[#121412]/10 bg-white p-5 shadow-[0_8px_28px_rgba(18,20,18,0.04)] transition-all duration-200 hover:border-[#121412]/18">
            <div className="flex items-center justify-between gap-2">
              <div className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#5c6259]">
                API Health
              </div>
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#f6f4ee] text-[#15251c]">
                <Activity className="h-4 w-4" strokeWidth={1.75} />
              </span>
            </div>
            {healthLoading ? (
              <div className="mt-4 space-y-2.5">
                <div className="h-6 w-24 animate-pulse rounded-full bg-[#e8e4da]" />
                <div className="h-3.5 w-36 animate-pulse rounded bg-[#e8e4da]" />
              </div>
            ) : healthError ? (
              <div className="mt-4 space-y-2.5">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-[#b43c4c]/25 bg-[#fdf1f2] px-2.5 py-0.5 text-[10.5px] font-medium uppercase tracking-[0.04em] text-[#9b2c3b]">
                  <span className="h-1.5 w-1.5 rounded-full bg-[#b43c4c]" />
                  Offline
                </span>
                <p className="text-[12.5px] leading-relaxed text-[#5c6259]">{healthError}</p>
              </div>
            ) : health ? (
              <div className="mt-4 space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-[#15251c]/15 bg-[#e8f0e6] px-2.5 py-0.5 text-[10.5px] font-medium uppercase tracking-[0.04em] text-[#15251c]">
                    <span className="h-1.5 w-1.5 rounded-full bg-[#4f8a12]" />
                    Online
                  </span>
                  <span className="font-mono text-[11px] text-[#3a3f38]">
                    v{health.version}
                  </span>
                </div>
                <div className="font-mono text-[11px] text-[#5c6259]">
                  env: {health.environment}
                </div>
              </div>
            ) : null}
          </div>

          <div className="rounded-[20px] border border-[#121412]/10 bg-white p-5 shadow-[0_8px_28px_rgba(18,20,18,0.04)] transition-all duration-200 hover:border-[#121412]/18">
            <div className="flex items-center justify-between gap-2">
              <div className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#5c6259]">
                Database Configuration
              </div>
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#f6f4ee] text-[#15251c]">
                <Database className="h-4 w-4" strokeWidth={1.75} />
              </span>
            </div>
            {healthLoading ? (
              <div className="mt-4 space-y-2.5">
                <div className="h-6 w-28 animate-pulse rounded-full bg-[#e8e4da]" />
                <div className="h-3.5 w-44 animate-pulse rounded bg-[#e8e4da]" />
              </div>
            ) : healthError ? (
              <div className="mt-4 space-y-2.5">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-[#b08922]/30 bg-[#fbf5e3] px-2.5 py-0.5 text-[10.5px] font-medium uppercase tracking-[0.04em] text-[#7a5d14]">
                  <span className="h-1.5 w-1.5 rounded-full bg-[#b08922]" />
                  Unknown
                </span>
                <p className="text-[12.5px] leading-relaxed text-[#5c6259]">
                  Requires a live response from <span className="font-mono">/health</span>.
                </p>
              </div>
            ) : health ? (
              <div className="mt-4 space-y-2">
                <span
                  className={
                    health.database_configured
                      ? "inline-flex items-center gap-1.5 rounded-full border border-[#15251c]/15 bg-[#e8f0e6] px-2.5 py-0.5 text-[10.5px] font-medium uppercase tracking-[0.04em] text-[#15251c]"
                      : "inline-flex items-center gap-1.5 rounded-full border border-[#b08922]/30 bg-[#fbf5e3] px-2.5 py-0.5 text-[10.5px] font-medium uppercase tracking-[0.04em] text-[#7a5d14]"
                  }
                >
                  <span
                    className={
                      health.database_configured
                        ? "h-1.5 w-1.5 rounded-full bg-[#4f8a12]"
                        : "h-1.5 w-1.5 rounded-full bg-[#b08922]"
                    }
                  />
                  {health.database_configured ? "Configured" : "Not Configured"}
                </span>
                <p className="text-[12.5px] leading-relaxed text-[#5c6259]">
                  {health.database_configured
                    ? "Backend reports database URL configured."
                    : "Backend reports database persistence is not yet configured."}
                </p>
              </div>
            ) : null}
          </div>

          <div className="rounded-[20px] border border-[#121412]/10 bg-white p-5 shadow-[0_8px_28px_rgba(18,20,18,0.04)] transition-all duration-200 hover:border-[#121412]/18 sm:col-span-2 lg:col-span-1">
            <div className="flex items-center justify-between gap-2">
              <div className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#5c6259]">
                Pipeline Agents
              </div>
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#f6f4ee] text-[#15251c]">
                <Cpu className="h-4 w-4" strokeWidth={1.75} />
              </span>
            </div>
            {agentsLoading ? (
              <div className="mt-4 space-y-2.5">
                <div className="h-8 w-16 animate-pulse rounded bg-[#e8e4da]" />
                <div className="h-3.5 w-44 animate-pulse rounded bg-[#e8e4da]" />
              </div>
            ) : agentsError ? (
              <div className="mt-4 space-y-2.5">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-[#b43c4c]/25 bg-[#fdf1f2] px-2.5 py-0.5 text-[10.5px] font-medium uppercase tracking-[0.04em] text-[#9b2c3b]">
                  <span className="h-1.5 w-1.5 rounded-full bg-[#b43c4c]" />
                  Unavailable
                </span>
                <p className="text-[12.5px] leading-relaxed text-[#5c6259]">{agentsError}</p>
              </div>
            ) : agents ? (
              <div className="mt-4 space-y-1.5">
                <div className="font-sans text-4xl font-semibold leading-none tracking-[-0.03em] text-[#121412]">
                  {agents.length}
                </div>
                <p className="text-[12.5px] text-[#5c6259]">
                  Agents reported by <span className="font-mono">/v1/agents</span>.
                </p>
              </div>
            ) : null}
          </div>
        </div>

        {healthError ? (
          <div
            role="status"
            className="flex flex-col gap-3 rounded-[18px] border border-[#b08922]/30 bg-[#fbf5e3] px-5 py-4 text-[#5e470f] sm:flex-row sm:items-center sm:justify-between"
          >
            <div className="flex items-start gap-3">
              <AlertTriangle
                className="mt-0.5 h-4 w-4 shrink-0 text-[#9c7615]"
                strokeWidth={1.75}
              />
              <div>
                <div className="font-mono text-[11px] font-medium uppercase tracking-[0.08em] text-[#7a5d14]">
                  Health Endpoint Unreachable
                </div>
                <p className="mt-1 text-[13px] leading-relaxed text-[#5e470f]">
                  {healthError}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => void loadHealth()}
              className="inline-flex h-8 w-fit shrink-0 items-center justify-center rounded-full border border-[#b08922]/35 bg-white px-4 text-[12px] font-medium text-[#5e470f] transition-colors hover:bg-[#fffaf0] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#b08922]/40"
            >
              Retry
            </button>
          </div>
        ) : null}
      </section>

      <section aria-labelledby="recent-activity-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2
            id="recent-activity-heading"
            className="font-serif text-2xl font-medium uppercase tracking-[0.01em] text-[#121412]"
          >
            Recent Decision Activity
          </h2>
          <Link
            href="/history"
            className="group inline-flex items-center gap-1.5 font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#3a3f38] transition-colors hover:text-[#121412]"
          >
            View All
            <ArrowRight
              className="h-3.5 w-3.5 transition-transform duration-150 group-hover:translate-x-0.5"
              strokeWidth={1.75}
            />
          </Link>
        </div>
        <RecentAnalysesCard />
      </section>

      <section aria-labelledby="quick-actions-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2
            id="quick-actions-heading"
            className="font-serif text-2xl font-medium uppercase tracking-[0.01em] text-[#121412]"
          >
            Workspace Workflows
          </h2>
          <span className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#5c6259]">
            Core Modules
          </span>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          {QUICK_ACTIONS.map(({ key, title, description, icon: Icon, href, available }) => {
            const inner = (
              <div>
                <div className="flex items-center justify-between gap-3">
                  <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#15251c] text-[#b8f151]">
                    <Icon className="h-4 w-4" strokeWidth={1.75} />
                  </span>
                  <span
                    className={
                      available
                        ? "inline-flex items-center gap-1.5 rounded-full border border-[#15251c]/15 bg-[#e8f0e6] px-2.5 py-0.5 text-[10px] font-medium uppercase tracking-[0.05em] text-[#15251c]"
                        : "inline-flex items-center gap-1.5 rounded-full border border-[#121412]/12 bg-[#f6f4ee] px-2.5 py-0.5 text-[10px] font-medium uppercase tracking-[0.05em] text-[#5c6259]"
                    }
                  >
                    <span
                      className={
                        available
                          ? "h-1.5 w-1.5 rounded-full bg-[#4f8a12]"
                          : "h-1.5 w-1.5 rounded-full bg-[#8e948a]"
                      }
                    />
                    {available ? "Available" : "Coming Soon"}
                  </span>
                </div>
                <h3 className="mt-5 font-sans text-[18px] font-semibold tracking-[-0.02em] text-[#121412]">
                  {title}
                </h3>
                <p className="mt-2 text-[13.5px] leading-relaxed text-[#565c53]">
                  {description}
                </p>
              </div>
            );

            return href ? (
              <Link
                key={key}
                href={href}
                className="group block rounded-[22px] border border-[#121412]/10 bg-white p-6 shadow-[0_8px_28px_rgba(18,20,18,0.04)] transition-all duration-200 hover:-translate-y-0.5 hover:border-[#121412]/22 hover:shadow-[0_14px_34px_rgba(18,20,18,0.07)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25"
              >
                {inner}
              </Link>
            ) : (
              <div
                key={key}
                className="flex h-full flex-col justify-between rounded-[22px] border border-[#121412]/10 bg-white p-6 shadow-[0_8px_28px_rgba(18,20,18,0.04)]"
              >
                {inner}
              </div>
            );
          })}
        </div>
      </section>

      <section aria-label="Configured pipeline agents">
        <PipelineAgentsCard
          agents={agents}
          loading={agentsLoading}
          error={agentsError}
          onRetry={() => void loadAgents()}
        />
      </section>
    </div>
  );
}
