"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { AlertCircle, ArrowRight, Clock, Plus } from "lucide-react";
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

const STATUS_BADGE_CLASS: Record<AnalysisStatus, string> = {
  draft: "border-[#121412]/12 bg-[#f6f4ee] text-[#4a4f48]",
  queued: "border-[#121412]/12 bg-[#f6f4ee] text-[#4a4f48]",
  running: "border-[#b08922]/30 bg-[#fbf5e3] text-[#7a5d14]",
  completed: "border-[#15251c]/15 bg-[#e8f0e6] text-[#15251c]",
  failed: "border-[#b43c4c]/25 bg-[#fdf1f2] text-[#9b2c3b]",
  cancelled: "border-[#121412]/12 bg-[#f6f4ee] text-[#5c6259]",
};

const STATUS_DOT_CLASS: Record<AnalysisStatus, string> = {
  draft: "bg-[#8e948a]",
  queued: "bg-[#8e948a]",
  running: "bg-[#b08922]",
  completed: "bg-[#4f8a12]",
  failed: "bg-[#b43c4c]",
  cancelled: "bg-[#8e948a]",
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

export function RecentAnalysesCard() {
  const [items, setItems] = useState<AnalysisSummaryResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{ message: string; status?: number } | null>(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const loadRecent = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<AnalysisListResponse>("/v1/analyses?limit=5&offset=0", {
        auth: true,
      });
      if (!mountedRef.current) return;
      setItems(data.items);
    } catch (err: unknown) {
      if (!mountedRef.current) return;
      if (err instanceof ApiClientError && err.status === 401) {
        setError({
          message: "Your session has expired. Sign in to view recent analyses.",
          status: 401,
        });
      } else {
        setError({
          message: "Unable to load recent analyses right now.",
        });
      }
    } finally {
      if (mountedRef.current) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    void loadRecent();
  }, [loadRecent]);

  if (loading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 3 }).map((_, index) => (
          <div
            key={index}
            className="rounded-[18px] border border-[#121412]/10 bg-white p-4 shadow-[0_6px_22px_rgba(18,20,18,0.03)]"
          >
            <div className="h-4 w-2/3 animate-pulse rounded bg-[#e8e4da]" />
            <div className="mt-2.5 flex gap-2">
              <div className="h-4 w-16 animate-pulse rounded-full bg-[#e8e4da]" />
              <div className="h-4 w-24 animate-pulse rounded-full bg-[#e8e4da]" />
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div
        role="alert"
        className="flex flex-col gap-3 rounded-[18px] border border-[#b43c4c]/25 bg-[#fdf1f2] px-5 py-4 text-[#7f2330] sm:flex-row sm:items-center sm:justify-between"
      >
        <div className="flex items-start gap-3">
          <AlertCircle
            className="mt-0.5 h-4 w-4 shrink-0 text-[#9b2c3b]"
            strokeWidth={1.75}
          />
          <div>
            <div className="font-mono text-[11px] font-medium uppercase tracking-[0.08em] text-[#9b2c3b]">
              {error.status === 401 ? "Authentication Required" : "Recent Analyses Unavailable"}
            </div>
            <p className="mt-1 text-[13px] leading-relaxed text-[#7f2330]">{error.message}</p>
          </div>
        </div>
        {error.status === 401 ? (
          <Link
            href="/login?next=/dashboard"
            className="inline-flex h-8 w-fit shrink-0 items-center justify-center rounded-full border border-[#b43c4c]/30 bg-white px-4 text-[12px] font-medium text-[#7f2330] transition-colors hover:bg-[#fff6f7] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#b43c4c]/35"
          >
            Sign In
          </Link>
        ) : (
          <button
            type="button"
            onClick={() => void loadRecent()}
            className="inline-flex h-8 w-fit shrink-0 items-center justify-center rounded-full border border-[#b43c4c]/30 bg-white px-4 text-[12px] font-medium text-[#7f2330] transition-colors hover:bg-[#fff6f7] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#b43c4c]/35"
          >
            Retry
          </button>
        )}
      </div>
    );
  }

  if (items.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-[22px] border border-dashed border-[#121412]/16 bg-white/80 px-6 py-12 text-center">
        <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-full border border-[#121412]/10 bg-[#f6f4ee] text-[#4a4f48]">
          <Clock className="h-4 w-4" strokeWidth={1.75} />
        </div>
        <h3 className="font-serif text-2xl font-medium uppercase tracking-[0.01em] text-[#121412]">
          No analyses yet
        </h3>
        <p className="mt-2 max-w-md text-[13.5px] leading-relaxed text-[#565c53]">
          Submit your first decision to track progress and review reports here.
        </p>
        <Link
          href="/analyses/new"
          className="mt-6 inline-flex h-9 items-center gap-1.5 rounded-full bg-[#121412] px-5 text-[12.5px] font-medium text-[#f6f4ee] transition-all duration-200 hover:-translate-y-0.5 hover:bg-[#15251c] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/30"
        >
          <Plus className="h-3.5 w-3.5 text-[#b8f151]" strokeWidth={2} />
          New Decision
        </Link>
      </div>
    );
  }

  return (
    <ul className="space-y-2.5" aria-label="Recent analyses">
      {items.map((item) => (
        <li key={item.id}>
          <Link
            href={`/analyses/${item.id}`}
            className="group block rounded-[18px] border border-[#121412]/10 bg-white px-5 py-4 shadow-[0_6px_22px_rgba(18,20,18,0.03)] transition-all duration-200 hover:-translate-y-0.5 hover:border-[#121412]/22 hover:shadow-[0_12px_28px_rgba(18,20,18,0.06)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25"
          >
            <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0">
                <div className="truncate text-[14.5px] font-semibold text-[#121412]">
                  {item.title}
                </div>
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[10px] font-medium uppercase tracking-[0.05em] ${STATUS_BADGE_CLASS[item.status]}`}
                  >
                    <span className={`h-1.5 w-1.5 rounded-full ${STATUS_DOT_CLASS[item.status]}`} />
                    {STATUS_LABEL[item.status]}
                  </span>
                  <span className="inline-flex items-center rounded-full border border-[#121412]/10 bg-[#f6f4ee] px-2.5 py-0.5 text-[10px] font-medium uppercase tracking-[0.05em] text-[#4a4f48]">
                    {item.category}
                  </span>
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
  );
}
