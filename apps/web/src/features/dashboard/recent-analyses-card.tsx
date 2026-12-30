"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight, Clock, Plus } from "lucide-react";
import { EmptyState } from "@/components/shared/empty-state";
import { StateBanner } from "@/components/shared/state-banner";
import { StatusPill, type PillTone } from "@/components/shared/status-pill";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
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
          <Card key={index} className="p-4">
            <Skeleton className="h-4 w-2/3" />
            <div className="mt-2.5 flex gap-2">
              <Skeleton className="h-4 w-16" />
              <Skeleton className="h-4 w-24" />
            </div>
          </Card>
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <StateBanner
        state="failed"
        title={error.status === 401 ? "Authentication Required" : "Recent Analyses Unavailable"}
        description={error.message}
        action={
          error.status === 401 ? (
            <Link
              href="/login?next=/dashboard"
              className="inline-flex h-8 items-center rounded-[4px] border border-white/20 bg-surface px-3 text-[12px] font-medium text-ivory hover:bg-surface-hover"
            >
              Sign In
            </Link>
          ) : (
            <Button type="button" variant="secondary" size="sm" onClick={() => void loadRecent()}>
              Retry
            </Button>
          )
        }
      />
    );
  }

  if (items.length === 0) {
    return (
      <EmptyState
        icon={<Clock className="h-4 w-4" strokeWidth={1.5} />}
        title="No analyses yet"
        description="Submit your first decision to track progress and review reports here."
        action={
          <Link
            href="/analyses/new"
            className="inline-flex h-8 items-center gap-1.5 rounded-[4px] border border-white/20 bg-surface px-3 text-[12px] font-medium text-ivory hover:bg-surface-hover"
          >
            <Plus className="h-3.5 w-3.5" strokeWidth={1.75} />
            New Decision
          </Link>
        }
      />
    );
  }

  return (
    <ul className="space-y-2.5" aria-label="Recent analyses">
      {items.map((item) => (
        <li key={item.id}>
          <Link
            href={`/analyses/${item.id}`}
            className="block rounded-[8px] border border-white/[0.08] bg-surface px-4 py-3.5 transition-colors hover:border-white/[0.18] hover:bg-surface-elevated focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-white/35"
          >
            <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0">
                <div className="truncate text-[14px] font-medium text-ivory">
                  {item.title}
                </div>
                <div className="mt-1.5 flex flex-wrap items-center gap-2">
                  <StatusPill tone={STATUS_TONE[item.status]}>
                    {STATUS_LABEL[item.status]}
                  </StatusPill>
                  <StatusPill tone="neutral">{item.category}</StatusPill>
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-2 font-mono text-[11px] text-muted">
                <span>{formatCreatedAt(item.created_at)}</span>
                <ArrowRight className="h-3.5 w-3.5 text-secondary" strokeWidth={1.5} />
              </div>
            </div>
          </Link>
        </li>
      ))}
    </ul>
  );
}
