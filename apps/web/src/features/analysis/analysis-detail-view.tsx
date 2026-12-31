"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Ban, RefreshCw } from "lucide-react";
import { AgentTimeline } from "@/components/shared/agent-timeline";
import { ClaimCard } from "@/components/shared/claim-card";
import { ConfidenceBadge } from "@/components/shared/confidence-badge";
import { ConflictCard } from "@/components/shared/conflict-card";
import { SourceDrawer } from "@/components/shared/source-drawer";
import { StateBanner, type BannerState } from "@/components/shared/state-banner";
import { StatusPill, type PillTone } from "@/components/shared/status-pill";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiClientError, apiGet, apiPost } from "@/lib/api/client";
import {
  isTerminalAnalysisStatus,
  streamAnalysisEvents,
  type AnalysisStreamEvent,
} from "@/lib/api/sse";
import type {
  AgentStepStatus,
  AgentTimelineStep,
  AnalysisCategory,
  AnalysisDepth,
  DecisionReport,
  EvidenceItem,
} from "@/lib/types/decision";

type AnalysisStatus =
  | "draft"
  | "queued"
  | "running"
  | "completed"
  | "failed"
  | "cancelled";

interface AnalysisDetailResponse {
  id: string;
  title: string;
  question: string;
  category: AnalysisCategory;
  depth: AnalysisDepth;
  agents: string[];
  context: Record<string, unknown>;
  status: AnalysisStatus;
  degraded: boolean;
  is_saved: boolean;
  attempt: number;
  project_id: string | null;
  started_at: string | null;
  completed_at: string | null;
  error_code: string | null;
  created_at: string;
  updated_at: string;
}

interface AnalysisReportResponse {
  id: string;
  analysis_id: string;
  content: DecisionReport;
  confidence: "low" | "medium" | "high";
  schema_version: number;
  created_at: string;
  updated_at: string;
}

interface AnalysisCancelResponse {
  id: string;
  status: AnalysisStatus;
}

const STATUS_PILL_TONE: Record<AnalysisStatus, PillTone> = {
  draft: "neutral",
  queued: "neutral",
  running: "estimate",
  completed: "source-cited",
  failed: "unresolved",
  cancelled: "neutral",
};

const STATUS_LABEL: Record<AnalysisStatus, string> = {
  draft: "Draft",
  queued: "Queued",
  running: "Running",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
};

function formatAgentLabel(key: string): string {
  return key
    .split("_")
    .map((part) => (part ? `${part[0].toUpperCase()}${part.slice(1)}` : part))
    .join(" ");
}

function buildRunLevelTimeline(agents: string[], status: AnalysisStatus): AgentTimelineStep[] {
  const stepStatus: AgentStepStatus =
    status === "completed"
      ? "succeeded"
      : status === "failed"
        ? "failed"
        : status === "cancelled"
          ? "skipped"
          : status === "running"
            ? "running"
            : "pending";

  return agents.map((key) => ({
    key,
    label: formatAgentLabel(key),
    status: stepStatus,
    codeOnly: key === "verifier",
  }));
}

function toSafeLoadError(error: unknown): { message: string; status?: number } {
  if (error instanceof ApiClientError) {
    if (error.status === 401) {
      return { message: "Your session has expired. Please sign in again.", status: 401 };
    }
    if (error.status === 404) {
      return { message: "This analysis does not exist or is unavailable.", status: 404 };
    }
    return { message: error.message || "Unable to load this analysis.", status: error.status };
  }
  return { message: "Unable to reach the analysis service. Please try again." };
}

export function AnalysisDetailView({ analysisId }: { analysisId: string }) {
  const [detail, setDetail] = useState<AnalysisDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<{ message: string; status?: number } | null>(null);

  const [report, setReport] = useState<AnalysisReportResponse | null>(null);
  const [reportLoading, setReportLoading] = useState(false);
  const [reportError, setReportError] = useState<string | null>(null);

  const [cancelling, setCancelling] = useState(false);
  const [cancelError, setCancelError] = useState<string | null>(null);
  const isCancellingRef = useRef(false);

  const [streamState, setStreamState] = useState<
    "idle" | "connecting" | "connected" | "reconnecting" | "closed"
  >("idle");
  const [streamError, setStreamError] = useState<string | null>(null);
  const [authExpired, setAuthExpired] = useState(false);
  const streamAbortRef = useRef<AbortController | null>(null);

  const [selectedSourceId, setSelectedSourceId] = useState<string | null>(null);

  const activeAnalysisIdRef = useRef(analysisId);
  const mountedRef = useRef(true);
  const detailRequestSeqRef = useRef(0);
  const lastEventIdRef = useRef(0);
  const reportInFlightRef = useRef(false);
  const reportLoadedRef = useRef(false);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    activeAnalysisIdRef.current = analysisId;
    detailRequestSeqRef.current += 1;
    lastEventIdRef.current = 0;
    reportInFlightRef.current = false;
    reportLoadedRef.current = false;
    setDetail(null);
    setReport(null);
    setLoadError(null);
    setReportError(null);
    setCancelError(null);
    setStreamError(null);
    setAuthExpired(false);
    setSelectedSourceId(null);
  }, [analysisId]);

  const loadReport = useCallback(
    async (force = false) => {
      if (reportInFlightRef.current) return;
      if (reportLoadedRef.current && !force) return;

      const targetId = analysisId;
      reportInFlightRef.current = true;
      setReportLoading(true);
      setReportError(null);
      try {
        const data = await apiGet<AnalysisReportResponse>(
          `/v1/analyses/${encodeURIComponent(targetId)}/report`,
          { auth: true }
        );
        if (!mountedRef.current || activeAnalysisIdRef.current !== targetId) return;
        reportLoadedRef.current = true;
        setReport(data);
      } catch (error: unknown) {
        if (!mountedRef.current || activeAnalysisIdRef.current !== targetId) return;
        reportLoadedRef.current = false;
        if (error instanceof ApiClientError && error.status === 401) {
          setAuthExpired(true);
          setReportError("Your session has expired. Please sign in again.");
        } else {
          setReportError("Unable to load the completed report right now.");
        }
      } finally {
        if (activeAnalysisIdRef.current === targetId) {
          reportInFlightRef.current = false;
          if (mountedRef.current) {
            setReportLoading(false);
          }
        }
      }
    },
    [analysisId]
  );

  const loadDetail = useCallback(async () => {
    const targetId = analysisId;
    const reqSeq = detailRequestSeqRef.current + 1;
    detailRequestSeqRef.current = reqSeq;

    setLoading(true);
    setLoadError(null);
    setAuthExpired(false);
    try {
      const data = await apiGet<AnalysisDetailResponse>(
        `/v1/analyses/${encodeURIComponent(targetId)}`,
        { auth: true }
      );
      if (
        !mountedRef.current ||
        activeAnalysisIdRef.current !== targetId ||
        detailRequestSeqRef.current !== reqSeq
      ) {
        return;
      }
      setDetail(data);
      if (data.status === "completed") {
        void loadReport();
      }
    } catch (error: unknown) {
      if (
        !mountedRef.current ||
        activeAnalysisIdRef.current !== targetId ||
        detailRequestSeqRef.current !== reqSeq
      ) {
        return;
      }
      const mapped = toSafeLoadError(error);
      setLoadError(mapped);
      if (mapped.status === 401) setAuthExpired(true);
    } finally {
      if (
        mountedRef.current &&
        activeAnalysisIdRef.current === targetId &&
        detailRequestSeqRef.current === reqSeq
      ) {
        setLoading(false);
      }
    }
  }, [analysisId, loadReport]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const shouldStream = Boolean(detail && !isTerminalAnalysisStatus(detail.status));

  useEffect(() => {
    if (!shouldStream) {
      setStreamState("idle");
      return;
    }

    const targetId = analysisId;
    const controller = new AbortController();
    streamAbortRef.current = controller;
    setStreamError(null);

    const handleEvent = (event: AnalysisStreamEvent) => {
      if (!mountedRef.current || activeAnalysisIdRef.current !== targetId) return;
      if (event.seq <= lastEventIdRef.current) return;
      lastEventIdRef.current = event.seq;

      if (event.type === "report.ready") {
        void loadReport();
        return;
      }
      if (event.type === "run.status") {
        const nextStatus = event.payload.status;
        if (typeof nextStatus === "string") {
          setDetail((prev) =>
            prev
              ? {
                  ...prev,
                  status: nextStatus as AnalysisStatus,
                  degraded:
                    typeof event.payload.degraded === "boolean"
                      ? event.payload.degraded
                      : prev.degraded,
                  error_code:
                    typeof event.payload.error_code === "string"
                      ? event.payload.error_code
                      : prev.error_code,
                }
              : prev
          );
          if (nextStatus === "completed") {
            void loadReport();
          }
          if (isTerminalAnalysisStatus(nextStatus)) {
            void loadDetail();
          }
        }
      }
      if (event.type === "run.failed" && typeof event.payload.error_code === "string") {
        const code = event.payload.error_code;
        setDetail((prev) => (prev ? { ...prev, status: "failed", error_code: code } : prev));
      }
    };

    void streamAnalysisEvents({
      analysisId: targetId,
      initialLastEventId: lastEventIdRef.current,
      signal: controller.signal,
      onEvent: handleEvent,
      onConnectionState: (state) => {
        if (mountedRef.current && activeAnalysisIdRef.current === targetId) {
          setStreamState(state);
        }
      },
      onAuthError: () => {
        if (mountedRef.current && activeAnalysisIdRef.current === targetId) {
          setAuthExpired(true);
          setStreamError("Your session has expired. Please sign in again to resume updates.");
        }
      },
      onStreamError: (message) => {
        if (mountedRef.current && activeAnalysisIdRef.current === targetId) {
          setStreamError(message);
        }
      },
    });

    return () => {
      controller.abort();
      if (streamAbortRef.current === controller) {
        streamAbortRef.current = null;
      }
    };
  }, [analysisId, shouldStream, loadDetail, loadReport]);

  async function handleCancel() {
    if (!detail || isTerminalAnalysisStatus(detail.status) || isCancellingRef.current) return;
    isCancellingRef.current = true;
    setCancelling(true);
    setCancelError(null);

    try {
      const response = await apiPost<AnalysisCancelResponse>(
        `/v1/analyses/${encodeURIComponent(analysisId)}/cancel`,
        {},
        { auth: true, retryOnUnauthorized: false }
      );
      streamAbortRef.current?.abort();
      setDetail((prev) => (prev ? { ...prev, status: response.status } : prev));
      await loadDetail();
    } catch (error: unknown) {
      if (error instanceof ApiClientError) {
        if (error.status === 401) {
          setAuthExpired(true);
          setCancelError("Your session has expired. Please sign in again.");
        } else if (error.status === 404) {
          setCancelError("This analysis could not be found.");
        } else if (error.status === 409) {
          setCancelError("This analysis has already finished and cannot be cancelled.");
          await loadDetail();
        } else {
          setCancelError("Unable to cancel this analysis right now.");
        }
      } else {
        setCancelError("Unable to reach the service to cancel this analysis.");
      }
    } finally {
      isCancellingRef.current = false;
      setCancelling(false);
    }
  }

  const reportContent = report?.content ?? null;
  const sourcesById = useMemo(() => {
    const map = new Map<string, EvidenceItem>();
    for (const source of reportContent?.sources ?? []) {
      map.set(source.source_id, source);
    }
    return map;
  }, [reportContent]);

  const selectedSource = selectedSourceId ? (sourcesById.get(selectedSourceId) ?? null) : null;
  const relatedClaims = useMemo(() => {
    if (!selectedSourceId || !reportContent?.claims) return [];
    return reportContent.claims.filter((claim) =>
      (claim.source_ids ?? []).includes(selectedSourceId)
    );
  }, [reportContent, selectedSourceId]);

  if (loading && !detail) {
    return (
      <div className="mx-auto max-w-4xl space-y-6">
        <Skeleton className="h-5 w-32" />
        <Skeleton className="h-12 w-3/4" />
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }

  if (loadError && !detail) {
    return (
      <div className="mx-auto max-w-3xl space-y-6">
        <Link
          href="/dashboard"
          className="inline-flex w-fit items-center gap-1.5 rounded-full border border-[#121412]/12 bg-white px-3.5 py-1.5 text-xs font-medium text-[#3a3f38] transition-colors hover:border-[#121412]/25 hover:text-[#121412]"
        >
          <ArrowLeft className="h-3.5 w-3.5" strokeWidth={1.5} />
          Back to dashboard
        </Link>
        <StateBanner
          state={loadError.status === 404 ? "info" : "failed"}
          title={loadError.status === 404 ? "Analysis Not Found" : "Unable to Load Analysis"}
          description={loadError.message}
          action={
            authExpired ? (
              <Link
                href={`/login?next=${encodeURIComponent(`/analyses/${analysisId}`)}`}
                className="inline-flex h-8 items-center rounded-full border border-[#b43c4c]/30 bg-white px-4 text-[12px] font-medium text-[#7f2330] transition-colors hover:bg-[#fff6f7]"
              >
                Sign In
              </Link>
            ) : (
              <Button type="button" variant="secondary" size="sm" onClick={() => void loadDetail()}>
                Retry
              </Button>
            )
          }
        />
      </div>
    );
  }

  if (!detail) return null;

  const isTerminal = isTerminalAnalysisStatus(detail.status);
  const bannerState: BannerState | null =
    detail.status === "queued"
      ? "queued"
      : detail.status === "running"
        ? "running"
        : detail.status === "failed"
          ? "failed"
          : detail.status === "cancelled"
            ? "cancelled"
            : null;

  return (
    <div className="mx-auto max-w-4xl space-y-8 overflow-x-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/dashboard"
          className="inline-flex w-fit items-center gap-1.5 rounded-full border border-[#121412]/12 bg-white px-3.5 py-1.5 text-xs font-medium text-[#3a3f38] transition-colors hover:border-[#121412]/25 hover:text-[#121412]"
        >
          <ArrowLeft className="h-3.5 w-3.5" strokeWidth={1.5} />
          Back to dashboard
        </Link>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => void loadDetail()}
            disabled={loading}
          >
            <RefreshCw className={loading ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"} />
            Refresh
          </Button>
          {!isTerminal ? (
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => void handleCancel()}
              disabled={cancelling}
            >
              <Ban className="h-3.5 w-3.5" strokeWidth={1.5} />
              {cancelling ? "Cancelling..." : "Cancel"}
            </Button>
          ) : null}
        </div>
      </div>

      <header className="border-b border-[#121412]/10 pb-6">
        <div className="flex flex-wrap items-center gap-2">
          <StatusPill tone={STATUS_PILL_TONE[detail.status]}>
            {STATUS_LABEL[detail.status]}
          </StatusPill>
          <StatusPill tone="neutral">{detail.category}</StatusPill>
          <StatusPill tone="neutral">{detail.depth}</StatusPill>
          {detail.degraded ? <StatusPill tone="estimate">Degraded</StatusPill> : null}
        </div>
        <h1 className="mt-3 font-serif text-3xl font-medium leading-tight text-[#121412] sm:text-4xl">
          {detail.question}
        </h1>
        <div className="mt-2.5 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] text-[#5c6259]">
          <span>ID: {detail.id}</span>
          <span>Attempt: {detail.attempt}</span>
          {streamState === "connected" ? (
            <span className="text-[#15251c]">Live updates connected</span>
          ) : streamState === "reconnecting" ? (
            <span className="text-[#9c7615]">Reconnecting to live updates...</span>
          ) : null}
        </div>
      </header>

      {bannerState ? (
        <StateBanner
          state={bannerState}
          description={
            detail.status === "queued"
              ? "Your analysis is queued and waiting for a worker."
              : detail.status === "running"
                ? "Your analysis is currently executing."
                : detail.status === "failed"
                  ? `Execution failed${detail.error_code ? ` (${detail.error_code})` : ""}.`
                  : "This analysis was cancelled."
          }
        />
      ) : null}

      {cancelError ? (
        <StateBanner state="failed" title="Cancellation Error" description={cancelError} />
      ) : null}

      {streamError ? (
        <StateBanner
          state="offline"
          title="Live Updates Unavailable"
          description={streamError}
          action={
            authExpired ? (
              <Link
                href={`/login?next=${encodeURIComponent(`/analyses/${analysisId}`)}`}
                className="inline-flex h-8 items-center rounded-full border border-[#b43c4c]/30 bg-white px-4 text-[12px] font-medium text-[#7f2330] transition-colors hover:bg-[#fff6f7]"
              >
                Sign In
              </Link>
            ) : undefined
          }
        />
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Pipeline Scope</CardTitle>
          <CardDescription>
            Status reflects overall analysis state. Per-agent streaming events are not emitted.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <AgentTimeline steps={buildRunLevelTimeline(detail.agents, detail.status)} />
        </CardContent>
      </Card>

      {detail.status === "completed" ? (
        reportLoading ? (
          <Card>
            <CardContent className="space-y-3 py-6">
              <Skeleton className="h-5 w-48" />
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-2/3" />
            </CardContent>
          </Card>
        ) : reportError ? (
          <StateBanner
            state="failed"
            title="Report Unavailable"
            description={reportError}
            action={
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => void loadReport(true)}
              >
                Retry
              </Button>
            }
          />
        ) : reportContent ? (
          <div className="space-y-6">
            <ConfidenceBadge confidence={reportContent.confidence} />

            {reportContent.is_synthetic_evidence ? (
              <StateBanner
                state="unverified"
                title="Synthetic Evidence"
                description="This report references synthetic fixture evidence rather than live verified sources."
              />
            ) : null}

            <Card>
              <CardHeader>
                <CardTitle>Recommendation</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="text-[15px] leading-relaxed text-[#121412]">
                  {reportContent.recommendation}
                </p>
                <div className="border-t border-[#121412]/10 pt-4">
                  <div className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#5c6259]">
                    Summary
                  </div>
                  <p className="mt-1.5 text-[13.5px] leading-relaxed text-[#2c302b]">
                    {reportContent.summary}
                  </p>
                </div>
                <div className="border-t border-[#121412]/10 pt-4">
                  <div className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#5c6259]">
                    Rationale
                  </div>
                  <p className="mt-1.5 text-[13.5px] leading-relaxed text-[#2c302b]">
                    {reportContent.rationale}
                  </p>
                </div>
              </CardContent>
            </Card>

            {(reportContent.options ?? []).length > 0 ? (
              <section className="space-y-3">
                <h2 className="font-serif text-2xl font-medium text-[#121412]">Options</h2>
                <div className="grid gap-4 md:grid-cols-2">
                  {reportContent.options.map((option) => (
                    <Card key={option.id}>
                      <CardHeader>
                        <CardTitle>{option.title}</CardTitle>
                        <CardDescription>{option.summary}</CardDescription>
                      </CardHeader>
                    </Card>
                  ))}
                </div>
              </section>
            ) : null}

            {(reportContent.claims ?? []).length > 0 ? (
              <section className="space-y-3">
                <h2 className="font-serif text-2xl font-medium text-[#121412]">Key Claims</h2>
                <div className="space-y-3">
                  {reportContent.claims!.map((claim) => (
                    <ClaimCard
                      key={claim.id}
                      claim={claim}
                      onSelectSource={(sourceId) => setSelectedSourceId(sourceId)}
                    />
                  ))}
                </div>
              </section>
            ) : null}

            {(reportContent.conflicts ?? []).length > 0 ? (
              <section className="space-y-3">
                <h2 className="font-serif text-2xl font-medium text-[#121412]">
                  Conflicts &amp; Rulings
                </h2>
                <div className="space-y-3">
                  {reportContent.conflicts!.map((ruling) => (
                    <ConflictCard
                      key={ruling.objection_id}
                      ruling={ruling}
                      onSelectSource={(sourceId) => setSelectedSourceId(sourceId)}
                    />
                  ))}
                </div>
              </section>
            ) : null}

            {(reportContent.missing_evidence ?? []).length > 0 ||
            (reportContent.limitations ?? []).length > 0 ? (
              <Card>
                <CardHeader>
                  <CardTitle>Evidence Gaps &amp; Limitations</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  {(reportContent.missing_evidence ?? []).length > 0 ? (
                    <div>
                      <div className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#5c6259]">
                        Missing Evidence
                      </div>
                      <ul className="mt-2 list-disc space-y-1 pl-5 text-[13px] text-[#2c302b]">
                        {reportContent.missing_evidence!.map((item, idx) => (
                          <li key={`${idx}-${item}`}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  ) : null}
                  {(reportContent.limitations ?? []).length > 0 ? (
                    <div>
                      <div className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#5c6259]">
                        Limitations
                      </div>
                      <ul className="mt-2 list-disc space-y-1 pl-5 text-[13px] text-[#2c302b]">
                        {reportContent.limitations!.map((item, idx) => (
                          <li key={`${idx}-${item}`}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  ) : null}
                </CardContent>
              </Card>
            ) : null}
          </div>
        ) : null
      ) : null}

      <SourceDrawer
        source={selectedSource}
        relatedClaims={relatedClaims}
        open={Boolean(selectedSource)}
        onClose={() => setSelectedSourceId(null)}
      />
    </div>
  );
}
