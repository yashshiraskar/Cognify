import { RefreshCw } from "lucide-react";
import { EmptyState } from "@/components/shared/empty-state";
import { StateBanner } from "@/components/shared/state-banner";
import { StatusPill } from "@/components/shared/status-pill";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { AgentCatalogItem } from "@/lib/api/client";

export interface PipelineAgentsCardProps {
  agents: AgentCatalogItem[] | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}

export function PipelineAgentsCard({
  agents,
  loading,
  error,
  onRetry,
}: PipelineAgentsCardProps) {
  return (
    <Card>
      <CardHeader className="flex-row flex-wrap items-start justify-between gap-4">
        <div>
          <div className="font-mono text-[10.5px] uppercase tracking-[0.1em] text-muted">
            Live Catalog · GET /v1/agents
          </div>
          <CardTitle className="mt-1">Configured Pipeline Agents</CardTitle>
          <CardDescription>
            Versioned execution agents returned directly by the backend service.
          </CardDescription>
        </div>
        <Button
          variant="secondary"
          size="sm"
          onClick={onRetry}
          disabled={loading}
          aria-label="Refresh configured pipeline agents"
        >
          <RefreshCw
            className={loading ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"}
            strokeWidth={1.5}
          />
          Refresh
        </Button>
      </CardHeader>

      <CardContent>
        {loading ? (
          <div className="grid gap-3 md:grid-cols-2">
            {Array.from({ length: 4 }).map((_, index) => (
              <div
                key={index}
                className="rounded-[6px] border border-white/[0.075] bg-surface-elevated/60 p-4"
              >
                <Skeleton className="h-4 w-32" />
                <Skeleton className="mt-2.5 h-3 w-full" />
                <Skeleton className="mt-1.5 h-3 w-3/4" />
                <div className="mt-3 flex gap-2">
                  <Skeleton className="h-5 w-20 rounded-full" />
                  <Skeleton className="h-5 w-24 rounded-full" />
                </div>
              </div>
            ))}
          </div>
        ) : error ? (
          <StateBanner
            state="offline"
            title="Agent Catalog Unavailable"
            description={error}
            action={
              <Button variant="secondary" size="sm" onClick={onRetry}>
                Retry
              </Button>
            }
          />
        ) : !agents || agents.length === 0 ? (
          <EmptyState
            title="No Agents Returned"
            description="The backend responded successfully, but no pipeline agents are currently registered."
          />
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {agents.map((agent) => (
              <article
                key={agent.key}
                className="flex h-full flex-col rounded-[6px] border border-white/[0.075] bg-surface-elevated/55 p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h4 className="font-serif text-xl font-medium leading-tight text-ivory">
                      {agent.name}
                    </h4>
                    <div className="mt-0.5 font-mono text-[10.5px] text-muted">
                      {agent.key}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {agent.code_only ? (
                      <StatusPill tone="neutral">Code-Only</StatusPill>
                    ) : null}
                    {agent.required_in_quick ? (
                      <StatusPill tone="source-cited">Required · All Depths</StatusPill>
                    ) : agent.required_in_standard_deep ? (
                      <StatusPill tone="estimate">Required · Std/Deep</StatusPill>
                    ) : (
                      <StatusPill tone="assumption">Optional</StatusPill>
                    )}
                  </div>
                </div>

                <p className="mt-3 text-[13px] leading-relaxed text-secondary">
                  {agent.description}
                </p>

                {agent.tools.length > 0 ? (
                  <div className="mt-auto flex flex-wrap items-center gap-1.5 pt-3.5">
                    {agent.tools.map((tool) => (
                      <span
                        key={tool}
                        className="rounded-full border border-white/[0.1] bg-frame/70 px-2.5 py-0.5 font-mono text-[10.5px] text-secondary"
                      >
                        {tool}
                      </span>
                    ))}
                  </div>
                ) : null}
              </article>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
