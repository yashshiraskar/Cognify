"use client";

import { useEffect, useRef } from "react";
import { ExternalLink, X } from "lucide-react";
import { StatusPill } from "@/components/shared/status-pill";
import type { Claim, EvidenceItem } from "@/lib/types/decision";
import { cn } from "@/lib/utils";

function getSafeHttpUrl(rawUrl?: string): string | null {
  if (!rawUrl) return null;
  const trimmed = rawUrl.trim();
  if (!trimmed) return null;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol === "https:" || parsed.protocol === "http:") {
      return parsed.toString();
    }
    return null;
  } catch {
    return null;
  }
}

function formatTimestamp(iso?: string): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleString("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export interface SourceDrawerProps {
  source: EvidenceItem | null;
  relatedClaims?: Claim[];
  open: boolean;
  onClose: () => void;
  className?: string;
}

export function SourceDrawer({
  source,
  relatedClaims = [],
  open,
  onClose,
  className,
}: SourceDrawerProps) {
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;

    previousFocusRef.current =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closeButtonRef.current?.focus();

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onClose();
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = previousOverflow;
      previousFocusRef.current?.focus();
    };
  }, [open, onClose]);

  if (!open || !source) return null;

  const safeUrl = getSafeHttpUrl(source.url);
  const retrievedLabel = formatTimestamp(source.retrieved_at);

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-labelledby="source-drawer-title"
    >
      <button
        type="button"
        aria-label="Close source drawer"
        onClick={onClose}
        className="absolute inset-0 bg-[#121412]/40 backdrop-blur-[2px]"
      />

      <aside
        className={cn(
          "relative flex h-full w-full max-w-md flex-col border-l border-[#121412]/12 bg-[#f6f4ee] text-[#121412] shadow-2xl",
          className
        )}
      >
        <div className="flex items-start justify-between gap-4 border-b border-[#121412]/10 bg-white px-6 py-5">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-[11px] font-medium text-[#15251c]">
                [{source.source_id}]
              </span>
              {source.is_synthetic ? (
                <StatusPill tone="estimate">Synthetic</StatusPill>
              ) : null}
            </div>
            <h2
              id="source-drawer-title"
              className="mt-2 font-serif text-2xl font-medium leading-tight text-[#121412]"
            >
              {source.title}
            </h2>
          </div>
          <button
            ref={closeButtonRef}
            type="button"
            onClick={onClose}
            aria-label="Close source evidence drawer"
            className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-[#121412]/12 bg-white text-[#4a4f48] transition-colors hover:bg-[#f2f0ea] hover:text-[#121412] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/30"
          >
            <X className="h-4 w-4" strokeWidth={1.75} />
          </button>
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto px-6 py-6">
          <dl className="grid gap-3 rounded-2xl border border-[#121412]/10 bg-white p-4 text-[12.5px]">
            <div>
              <dt className="font-mono text-[10.5px] uppercase tracking-[0.06em] text-[#5c6259]">
                Provenance
              </dt>
              <dd className="mt-0.5 text-[#2c302b]">{source.provenance}</dd>
            </div>
            {retrievedLabel ? (
              <div>
                <dt className="font-mono text-[10.5px] uppercase tracking-[0.06em] text-[#5c6259]">
                  Retrieved
                </dt>
                <dd className="mt-0.5 font-mono text-[11.5px] text-[#3a3f38]">
                  {retrievedLabel}
                </dd>
              </div>
            ) : null}
          </dl>

          {source.is_synthetic ? (
            <div className="rounded-2xl border border-[#b08922]/30 bg-[#fbf5e3] px-4 py-3 text-[12.5px] leading-relaxed text-[#5e470f]">
              This is synthetic fixture evidence used for testing, not a verified external source.
            </div>
          ) : null}

          <div>
            <div className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#5c6259]">
              Stored Excerpt
            </div>
            <blockquote className="mt-2 rounded-2xl border border-[#121412]/10 bg-white p-4 text-[13.5px] leading-relaxed text-[#121412]">
              {source.excerpt}
            </blockquote>
          </div>

          {safeUrl ? (
            <a
              href={safeUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 rounded-full border border-[#121412]/14 bg-white px-4 py-2 text-[12.5px] font-medium text-[#121412] transition-colors hover:border-[#121412]/25 hover:bg-[#faf9f6] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/30"
            >
              Open external source
              <ExternalLink className="h-3.5 w-3.5" strokeWidth={1.75} />
            </a>
          ) : null}

          {relatedClaims.length > 0 ? (
            <div>
              <div className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#5c6259]">
                Related Claims ({relatedClaims.length})
              </div>
              <ul className="mt-2.5 space-y-2">
                {relatedClaims.map((claim) => (
                  <li
                    key={claim.id}
                    className="rounded-2xl border border-[#121412]/10 bg-white px-3.5 py-2.5"
                  >
                    <div className="font-mono text-[10.5px] text-[#5c6259]">
                      #{claim.id}
                    </div>
                    <p className="mt-1 text-[12.5px] leading-relaxed text-[#121412]">
                      {claim.text}
                    </p>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      </aside>
    </div>
  );
}
