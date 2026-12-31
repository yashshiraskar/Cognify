"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight, Clock, Plus, RefreshCw } from "lucide-react";
import { EmptyState } from "@/components/shared/empty-state";
import { StateBanner } from "@/components/shared/state-banner";
import { StatusPill, type PillTone } from "@/components/shared/status-pill";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Select, type SelectOption } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiClientError, apiGet } from "@/lib/api/client";
import type { AnalysisCategory, AnalysisDepth } from "@/lib/types/decision";

type AnalysisStatus =
  | "draft"
  | "queued"
  | "running"
  | "completed"
  | "failed"
  | "cancelled";

interface AnalysisSummaryResponse {
  id: string;
  title: string;
  category: AnalysisCategory;
  depth: AnalysisDepth;
  status: AnalysisStatus;
  degraded: boolean;
  is_saved: boolean;
  project_id: string | null;
  created_at: string;
}

interface AnalysisListResponse {
  items: AnalysisSummaryResponse[];
  limit: number;
  offset: number;
}

const PAGE_SIZE = 20;

const CATEGORY_FILTER_OPTIONS: SelectOption[] = [
  { value: "", label: "All categories" },
  { value: "business", label: "Business" },
  { value: "product", label: "Product" },
  { value: "technical", label: "Technical" },
  { value: "financial", label: "Financial" },
  { value: "career", label: "Career" },
  { value: "other", label: "Other" },
];

const STATUS_FILTER_OPTIONS: SelectOption[] = [
  { value: "", label: "All statuses" },
  { value: "draft", label: "Draft" },
  { value: "queued", label: "Queued" },
  { value: "running", label: "Running" },
  { value: "completed", label: "Completed" },
  { value: "failed", label: "Failed" },
  { value: "cancelled", label: "Cancelled" },
];

const STATUS_TONE: Record<AnalysisStatus, PillTone> = {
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

function formatCreatedAt(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function buildListPath(
  limit: number,
  offset: number,
  category: string,
  status: string
): string {
  const params = new URLSearchParams();
  params.set("limit", String(limit));
  params.set("offset", String(offset));
  if (category) params.set("category", category);
  if (status) params.set("status", status);
  return `/v1/analyses?${params.toString()}`;
}

function toSafeListError(error: unknown): { message: string; status?: number } {
  if (error instanceof ApiClientError) {
    if (error.status === 401) {
      return {
        message: "Your session has expired. Please sign in to view your history.",
        status: 401,
      };
    }
    if (error.status === 404) {
      return {
        message: "Analysis history is currently unavailable.",
        status: 404,
      };
    }
    return {
      message: error.message || "Unable to load analysis history.",
      status: error.status,
    };
  }
  return {
    message: "Unable to reach the analysis service. Please try again.",
  };
}

export function HistoryView() {
  const [category, setCategory] = useState("");
  const [status, setStatus] = useState("");
  const [items, setItems] = useState<AnalysisSummaryResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState<{ message: string; status?: number } | null>(null);
  const [errorSource, setErrorSource] = useState<"initial" | "more" | null>(null);

  const mountedRef = useRef(true);
  const requestSeqRef = useRef(0);
  const loadingMoreRef = useRef(false);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const loadFirstPage = useCallback(async () => {
    const seq = requestSeqRef.current + 1;
    requestSeqRef.current = seq;
    loadingMoreRef.current = false;
    setLoading(true);
    setLoadingMore(false);
    setItems([]);
    setHasMore(false);
    setError(null);
    setErrorSource(null);

    try {
      const path = buildListPath(PAGE_SIZE, 0, category, status);
      const data = await apiGet<AnalysisListResponse>(path, { auth: true });
      if (!mountedRef.current || requestSeqRef.current !== seq) return;
      setItems(data.items);
      setHasMore(data.items.length === PAGE_SIZE);
      setErrorSource(null);
    } catch (err: unknown) {
      if (!mountedRef.current || requestSeqRef.current !== seq) return;
      setError(toSafeListError(err));
      setErrorSource("initial");
      setHasMore(false);
    } finally {
      if (mountedRef.current && requestSeqRef.current === seq) {
        setLoading(false);
      }
    }
  }, [category, status]);

  useEffect(() => {
    void loadFirstPage();
  }, [loadFirstPage]);

  async function handleLoadMore() {
    if (loading || loadingMore || loadingMoreRef.current || !hasMore) return;
    const seq = requestSeqRef.current;
    loadingMoreRef.current = true;
    setLoadingMore(true);
    setError(null);
    setErrorSource(null);

    try {
      const path = buildListPath(PAGE_SIZE, items.length, category, status);
      const data = await apiGet<AnalysisListResponse>(path, { auth: true });
      if (!mountedRef.current || requestSeqRef.current !== seq) return;

      setItems((prev) => {
        const seen = new Set(prev.map((row) => row.id));
        const next = [...prev];
        for (const row of data.items) {
          if (!seen.has(row.id)) {
            seen.add(row.id);
            next.push(row);
          }
        }
        return next;
      });
      setHasMore(data.items.length === PAGE_SIZE);
      setErrorSource(null);
    } catch (err: unknown) {
      if (!mountedRef.current || requestSeqRef.current !== seq) return;
      setError(toSafeListError(err));
      setErrorSource("more");
    } finally {
      if (requestSeqRef.current === seq) {
        loadingMoreRef.current = false;
        if (mountedRef.current) {
          setLoadingMore(false);
        }
      }
    }
  }

  const hasFilters = Boolean(category || status);

  return (
    <div className="mx-auto max-w-5xl space-y-8 overflow-x-hidden">
      <header className="flex flex-col gap-4 border-b border-[#121412]/10 pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="inline-flex items-center gap-2 font-mono text-[10.5px] font-medium uppercase tracking-[0.14em] text-[#5c6259]">
            <span className="h-1.5 w-1.5 rounded-full bg-[#7ec418]" aria-hidden="true" />
            Decision Archive
          </div>
          <h1 className="mt-2 font-sans text-3xl font-semibold uppercase leading-[1.04] tracking-[-0.03em] text-[#121412] sm:text-5xl">
            History
          </h1>
          <p className="mt-2.5 max-w-2xl text-[14.5px] leading-relaxed text-[#565c53]">
            Review past analyses, filter by category or status, and open any decision report.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => void loadFirstPage()}
            disabled={loading}
          >
            <RefreshCw
              className={loading ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"}
              strokeWidth={1.75}
            />
            Refresh
          </Button>
          <Link
            href="/analyses/new"
            className="inline-flex h-8 items-center gap-1.5 rounded-full bg-[#15251c] px-4 text-[12px] font-medium text-[#f6f4ee] shadow-[0_6px_18px_rgba(21,37,28,0.16)] transition-all duration-200 hover:-translate-y-0.5 hover:bg-[#1f3629]"
          >
            <Plus className="h-3.5 w-3.5 text-[#b8f151]" strokeWidth={2} />
            New Decision
          </Link>
        </div>
      </header>

      <div className="grid gap-4 sm:grid-cols-2 lg:max-w-xl">
        <Select
          id="history-category-filter"
          label="Category"
          value={category}
          onChange={(event) => setCategory(event.target.value)}
          options={CATEGORY_FILTER_OPTIONS}
        />
        <Select
          id="history-status-filter"
          label="Status"
          value={status}
          onChange={(event) => setStatus(event.target.value)}
          options={STATUS_FILTER_OPTIONS}
        />
      </div>

      {error ? (
        <StateBanner
          state="failed"
          title={error.status === 401 ? "Authentication Required" : "Unable to Load History"}
          description={error.message}
          action={
            error.status === 401 ? (
              <Link
                href="/login?next=/history"
                className="inline-flex h-8 items-center rounded-full border border-[#b43c4c]/30 bg-white px-4 text-[12px] font-medium text-[#7f2330] transition-colors hover:bg-[#fff6f7]"
              >
                Sign In
              </Link>
            ) : (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() =>
                  void (errorSource === "more" ? handleLoadMore() : loadFirstPage())
                }
              >
                Retry
              </Button>
            )
          }
        />
      ) : null}

      {loading ? (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, index) => (
            <Card key={index} className="p-5">
              <Skeleton className="h-5 w-2/3" />
              <div className="mt-3 flex gap-2">
                <Skeleton className="h-4 w-20" />
                <Skeleton className="h-4 w-20" />
                <Skeleton className="h-4 w-28" />
              </div>
            </Card>
          ))}
        </div>
      ) : items.length === 0 && !error ? (
        <EmptyState
          icon={<Clock className="h-4 w-4" strokeWidth={1.5} />}
          title={hasFilters ? "No matching analyses" : "No analyses yet"}
          description={
            hasFilters
              ? "Try clearing your category or status filter to view more analyses."
              : "Start a new decision to see your persisted analysis history here."
          }
          action={
            hasFilters ? (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => {
                  setCategory("");
                  setStatus("");
                }}
              >
                Clear Filters
              </Button>
            ) : (
              <Link
                href="/analyses/new"
                className="inline-flex h-9 items-center gap-1.5 rounded-full bg-[#15251c] px-5 text-[12.5px] font-medium text-[#f6f4ee] transition-all duration-200 hover:-translate-y-0.5 hover:bg-[#1f3629]"
              >
                <Plus className="h-3.5 w-3.5 text-[#b8f151]" strokeWidth={2} />
                New Decision
              </Link>
            )
          }
        />
      ) : items.length > 0 ? (
        <div className="space-y-3">
          <ul className="space-y-3" aria-label="Analysis history">
            {items.map((item) => (
              <li key={item.id}>
                <Link
                  href={`/analyses/${item.id}`}
                  className="group block rounded-[20px] border border-[#121412]/10 bg-white p-5 shadow-[0_6px_22px_rgba(18,20,18,0.03)] transition-all duration-200 hover:-translate-y-0.5 hover:border-[#121412]/22 hover:shadow-[0_12px_28px_rgba(18,20,18,0.06)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25"
                >
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                    <div className="min-w-0">
                      <h2 className="truncate font-serif text-2xl font-medium leading-tight text-[#121412]">
                        {item.title}
                      </h2>
                      <div className="mt-2.5 flex flex-wrap items-center gap-2">
                        <StatusPill tone={STATUS_TONE[item.status]}>
                          {STATUS_LABEL[item.status]}
                        </StatusPill>
                        <StatusPill tone="neutral">{item.category}</StatusPill>
                        <StatusPill tone="neutral">{item.depth}</StatusPill>
                        {item.degraded ? <StatusPill tone="estimate">Degraded</StatusPill> : null}
                      </div>
                    </div>
                    <div className="flex shrink-0 items-center gap-2 font-mono text-[11px] text-[#5c6259]">
                      <span>{formatCreatedAt(item.created_at)}</span>
                      <ArrowRight
                        className="h-3.5 w-3.5 text-[#3a3f38] transition-transform duration-150 group-hover:translate-x-0.5"
                        strokeWidth={1.75}
                      />
                    </div>
                  </div>
                </Link>
              </li>
            ))}
          </ul>

          {hasMore ? (
            <div className="flex justify-center pt-2">
              <Button
                type="button"
                variant="secondary"
                onClick={() => void handleLoadMore()}
                disabled={loadingMore}
              >
                {loadingMore ? "Loading..." : "Load More"}
              </Button>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
