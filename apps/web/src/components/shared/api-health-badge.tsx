"use client";

import { useEffect, useState } from "react";
import { StatusPill } from "@/components/shared/status-pill";
import { fetchApiHealth, type HealthResponse } from "@/lib/api/client";

export function ApiHealthBadge() {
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

