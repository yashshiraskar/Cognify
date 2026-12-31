"use client";

import { useEffect, useState } from "react";
import { StatusPill } from "@/components/shared/status-pill";
import { fetchApiHealth, type HealthResponse } from "@/lib/api/client";

export function ApiHealthBadge({
  variant = "dark",
}: {
  variant?: "dark" | "light";
}) {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchApiHealth()
      .then((data) => {
        if (active) setHealth(data);
      })
      .catch((err: unknown) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Backend unreachable");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  if (variant === "light") {
    if (health) {
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full border border-[#15251c]/15 bg-[#e8f0e6] px-2.5 py-1 text-[10.5px] font-medium uppercase tracking-[0.04em] text-[#15251c] whitespace-nowrap">
          <span className="h-1.5 w-1.5 rounded-full bg-[#4f8a12]" />
          API Online · v{health.version}
        </span>
      );
    }
    if (error) {
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full border border-[#b08922]/30 bg-[#fbf5e3] px-2.5 py-1 text-[10.5px] font-medium uppercase tracking-[0.04em] text-[#7a5d14] whitespace-nowrap">
          <span className="h-1.5 w-1.5 rounded-full bg-[#b08922]" />
          API Offline
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-[#121412]/12 bg-white px-2.5 py-1 text-[10.5px] font-medium uppercase tracking-[0.04em] text-[#5c6259] whitespace-nowrap">
        <span className="h-1.5 w-1.5 rounded-full bg-[#8e948a]" />
        Checking API…
      </span>
    );
  }

  if (health) {
    return (
      <StatusPill tone="verified">
        API Online · v{health.version}
      </StatusPill>
    );
  }
  if (error) {
    return <StatusPill tone="estimate">API Offline</StatusPill>;
  }
  return <StatusPill tone="neutral">Checking API…</StatusPill>;
}

