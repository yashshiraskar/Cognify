import { AlertTriangle, RefreshCw } from "lucide-react";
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
    <div className="rounded-[24px] border border-[#121412]/10 bg-white p-6 shadow-[0_10px_34px_rgba(18,20,18,0.04)] sm:p-7">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#121412]/8 pb-5">
        <div>
          <div className="font-mono text-[10.5px] font-medium uppercase tracking-[0.1em] text-[#5c6259]">
            Live Catalog · GET /v1/agents
          </div>
          <h3 className="mt-1.5 font-serif text-2xl font-medium uppercase tracking-[0.01em] text-[#121412]">
            Configured Pipeline Agents
          </h3>
          <p className="mt-1 text-[13.5px] leading-relaxed text-[#565c53]">
            Versioned execution agents returned directly by the backend service.
          </p>
        </div>
        <button
          type="button"
          onClick={onRetry}
          disabled={loading}
          aria-label="Refresh configured pipeline agents"
          className="inline-flex h-9 items-center justify-center gap-2 rounded-full border border-[#121412]/12 bg-[#f6f4ee] px-4 text-[12.5px] font-medium text-[#121412] transition-colors hover:border-[#121412]/25 hover:bg-[#efece4] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25 disabled:pointer-events-none disabled:opacity-50"
        >
          <RefreshCw
            className={loading ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"}
            strokeWidth={1.75}
          />
          Refresh
        </button>
      </div>

      <div className="mt-5">
        {loading ? (
          <div className="grid gap-3 md:grid-cols-2">
            {Array.from({ length: 4 }).map((_, index) => (
              <div
                key={index}
                className="rounded-[18px] border border-[#121412]/8 bg-[#f6f4ee]/70 p-4"
              >
                <div className="h-4 w-32 animate-pulse rounded bg-[#e8e4da]" />
                <div className="mt-2.5 h-3 w-full animate-pulse rounded bg-[#e8e4da]" />
                <div className="mt-1.5 h-3 w-3/4 animate-pulse rounded bg-[#e8e4da]" />
                <div className="mt-3 flex gap-2">
                  <div className="h-5 w-20 animate-pulse rounded-full bg-[#e8e4da]" />
                  <div className="h-5 w-24 animate-pulse rounded-full bg-[#e8e4da]" />
                </div>
              </div>
            ))}
          </div>
        ) : error ? (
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
                  Agent Catalog Unavailable
                </div>
                <p className="mt-1 text-[13px] leading-relaxed text-[#5e470f]">{error}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={onRetry}
              className="inline-flex h-8 w-fit shrink-0 items-center justify-center rounded-full border border-[#b08922]/35 bg-white px-4 text-[12px] font-medium text-[#5e470f] transition-colors hover:bg-[#fffaf0] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#b08922]/40"
            >
              Retry
            </button>
          </div>
        ) : !agents || agents.length === 0 ? (
          <div className="rounded-[18px] border border-dashed border-[#121412]/16 bg-[#f6f4ee]/60 px-6 py-10 text-center">
            <h4 className="font-serif text-xl font-medium uppercase text-[#121412]">
              No Agents Returned
            </h4>
            <p className="mt-1.5 text-[13px] text-[#565c53]">
              The backend responded successfully, but no pipeline agents are currently registered.
            </p>
          </div>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {agents.map((agent) => (
              <article
                key={agent.key}
                className="flex h-full flex-col rounded-[18px] border border-[#121412]/10 bg-[#f6f4ee]/85 p-4 transition-colors duration-200 hover:border-[#121412]/18 hover:bg-[#f6f4ee]"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h4 className="font-sans text-[15.5px] font-semibold leading-tight text-[#121412]">
                      {agent.name}
                    </h4>
                    <div className="mt-0.5 font-mono text-[10.5px] text-[#5c6259]">
                      {agent.key}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {agent.code_only ? (
                      <span className="inline-flex items-center rounded-full border border-[#121412]/12 bg-white px-2.5 py-0.5 text-[10px] font-medium uppercase tracking-[0.04em] text-[#4a4f48]">
                        Code-Only
                      </span>
                    ) : null}
                    {agent.required_in_quick ? (
                      <span className="inline-flex items-center gap-1.5 rounded-full border border-[#15251c]/15 bg-[#e8f0e6] px-2.5 py-0.5 text-[10px] font-medium uppercase tracking-[0.04em] text-[#15251c]">
                        <span className="h-1.5 w-1.5 rounded-full bg-[#4f8a12]" />
                        Required · All Depths
                      </span>
                    ) : agent.required_in_standard_deep ? (
                      <span className="inline-flex items-center gap-1.5 rounded-full border border-[#b08922]/30 bg-[#fbf5e3] px-2.5 py-0.5 text-[10px] font-medium uppercase tracking-[0.04em] text-[#7a5d14]">
                        <span className="h-1.5 w-1.5 rounded-full bg-[#b08922]" />
                        Required · Std/Deep
                      </span>
                    ) : (
                      <span className="inline-flex items-center rounded-full border border-[#121412]/12 bg-white px-2.5 py-0.5 text-[10px] font-medium uppercase tracking-[0.04em] text-[#5c6259]">
                        Optional
                      </span>
                    )}
                  </div>
                </div>

                <p className="mt-3 text-[13px] leading-relaxed text-[#4e544b]">
                  {agent.description}
                </p>

                {agent.tools.length > 0 ? (
                  <div className="mt-auto flex flex-wrap items-center gap-1.5 pt-3.5">
                    {agent.tools.map((tool) => (
                      <span
                        key={tool}
                        className="rounded-full border border-[#121412]/10 bg-white px-2.5 py-0.5 font-mono text-[10.5px] text-[#3a3f38]"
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
      </div>
    </div>
  );
}
