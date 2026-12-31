"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Clock, Folder, Plus, RefreshCw } from "lucide-react";
import { StateBanner } from "@/components/shared/state-banner";
import { StatusPill } from "@/components/shared/status-pill";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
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

  const loadHealth = useCallback(async () => {
    setHealthLoading(true);
    setHealthError(null);
    try {
      const data = await fetchApiHealth();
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

  const loadAgents = useCallback(async () => {
    setAgentsLoading(true);
    setAgentsError(null);
    try {
      const data = await fetchAgentCatalog();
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
    <div className="mx-auto max-w-6xl space-y-8 overflow-x-hidden">
      <header className="flex flex-col gap-4 border-b border-white/[0.075] pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-muted">
            Cognify Workspace
          </div>
          <h1 className="mt-2 font-serif text-4xl font-normal uppercase leading-none tracking-[-0.01em] text-ivory sm:text-5xl">
            Workspace Dashboard
          </h1>
          <p className="mt-2.5 max-w-2xl text-[13.5px] leading-relaxed text-muted">
            Live backend status, configured pipeline agents, and upcoming workspace workflows.
          </p>
        </div>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => {
            void loadHealth();
            void loadAgents();
          }}
          disabled={healthLoading && agentsLoading}
        >
          <RefreshCw
            className={
              healthLoading || agentsLoading ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"
            }
            strokeWidth={1.5}
          />
          Refresh Status
        </Button>
      </header>

      <section aria-labelledby="system-status-heading" className="space-y-4">
        <div className="flex items-center justify-between gap-3">
          <h2
            id="system-status-heading"
            className="font-serif text-2xl font-normal uppercase tracking-[0.01em] text-ivory"
          >
            Live System Status
          </h2>
          <span className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-muted">
            Backend-reported only
          </span>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Card className="p-5">
            <div className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-muted">
              API Health
            </div>
            {healthLoading ? (
              <div className="mt-3 space-y-2">
                <Skeleton className="h-7 w-28" />
                <Skeleton className="h-3.5 w-40" />
              </div>
            ) : healthError ? (
              <div className="mt-3 space-y-2.5">
                <StatusPill tone="unresolved">Offline</StatusPill>
                <p className="text-[12px] leading-relaxed text-muted">{healthError}</p>
              </div>
            ) : health ? (
              <div className="mt-3 space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusPill tone="source-cited">Online</StatusPill>
                  <span className="font-mono text-[11px] text-secondary">
                    v{health.version}
                  </span>
                </div>
                <div className="font-mono text-[11px] text-muted">
                  env: {health.environment}
                </div>
              </div>
            ) : null}
          </Card>

          <Card className="p-5">
            <div className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-muted">
              Database Configuration
            </div>
            {healthLoading ? (
              <div className="mt-3 space-y-2">
                <Skeleton className="h-7 w-32" />
                <Skeleton className="h-3.5 w-44" />
              </div>
            ) : healthError ? (
              <div className="mt-3 space-y-2.5">
                <StatusPill tone="neutral">Unknown</StatusPill>
                <p className="text-[12px] leading-relaxed text-muted">
                  Requires a live response from <span className="font-mono">/health</span>.
                </p>
              </div>
            ) : health ? (
              <div className="mt-3 space-y-2">
                <StatusPill tone={health.database_configured ? "source-cited" : "estimate"}>
                  {health.database_configured ? "Configured" : "Not Configured"}
                </StatusPill>
                <p className="text-[12px] leading-relaxed text-muted">
                  {health.database_configured
                    ? "Backend reports database URL configured."
                    : "Backend reports database persistence is not yet configured."}
                </p>
              </div>
            ) : null}
          </Card>

          <Card className="p-5 sm:col-span-2 lg:col-span-1">
            <div className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-muted">
              Pipeline Agents
            </div>
            {agentsLoading ? (
              <div className="mt-3 space-y-2">
                <Skeleton className="h-8 w-16" />
                <Skeleton className="h-3.5 w-44" />
              </div>
            ) : agentsError ? (
              <div className="mt-3 space-y-2.5">
                <StatusPill tone="unresolved">Unavailable</StatusPill>
                <p className="text-[12px] leading-relaxed text-muted">{agentsError}</p>
              </div>
            ) : agents ? (
              <div className="mt-3 space-y-1.5">
                <div className="font-serif text-4xl font-normal leading-none text-ivory">
                  {agents.length}
                </div>
                <p className="text-[12px] text-muted">
                  Agents reported by <span className="font-mono">/v1/agents</span>.
                </p>
              </div>
            ) : null}
          </Card>
        </div>

        {healthError ? (
          <StateBanner
            state="offline"
            title="Health Endpoint Unreachable"
            description={healthError}
            action={
              <Button variant="secondary" size="sm" onClick={() => void loadHealth()}>
                Retry
              </Button>
            }
          />
        ) : null}
      </section>

      <section aria-labelledby="recent-activity-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2
            id="recent-activity-heading"
            className="font-serif text-2xl font-normal uppercase tracking-[0.01em] text-ivory"
          >
            Recent Decision Activity
          </h2>
          <Link
            href="/history"
            className="inline-flex items-center gap-1.5 font-mono text-[10.5px] uppercase tracking-[0.08em] text-secondary hover:text-ivory"
          >
            View All
            <ArrowRight className="h-3 w-3" strokeWidth={1.5} />
          </Link>
        </div>
        <RecentAnalysesCard />
      </section>

      <section aria-labelledby="quick-actions-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2
            id="quick-actions-heading"
            className="font-serif text-2xl font-normal uppercase tracking-[0.01em] text-ivory"
          >
            Workspace Workflows
          </h2>
          <span className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-muted">
            Core Modules
          </span>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          {QUICK_ACTIONS.map(({ key, title, description, icon: Icon, href, available }) => {
            const inner = (
              <CardHeader>
                <div className="flex items-center justify-between gap-3">
                  <span className="flex h-9 w-9 items-center justify-center rounded-[4px] border border-white/[0.1] bg-surface-elevated text-secondary">
                    <Icon className="h-4 w-4" strokeWidth={1.5} />
                  </span>
                  <StatusPill tone={available ? "source-cited" : "neutral"}>
                    {available ? "Available" : "Coming Soon"}
                  </StatusPill>
                </div>
                <CardTitle className="mt-4">{title}</CardTitle>
                <CardDescription>{description}</CardDescription>
              </CardHeader>
            );

            return href ? (
              <Link
                key={key}
                href={href}
                className="block rounded-[8px] border border-white/[0.08] bg-surface p-5 transition-colors hover:border-white/[0.18] hover:bg-surface-elevated focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-white/35"
              >
                {inner}
              </Link>
            ) : (
              <Card key={key} className="flex h-full flex-col justify-between p-5">
                {inner}
              </Card>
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
