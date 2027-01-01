"use client";

import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { Lock, RefreshCw, RotateCcw } from "lucide-react";
import { StateBanner } from "@/components/shared/state-banner";
import { StatusPill } from "@/components/shared/status-pill";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select, type SelectOption } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  ApiClientError,
  apiGet,
  apiPatch,
  fetchAgentCatalog,
  type AgentCatalogItem,
} from "@/lib/api/client";
import type { AnalysisDepth } from "@/lib/types/decision";
import { cn } from "@/lib/utils";

interface SettingsResponse {
  user_id: string;
  email: string | null;
  display_name: string;
  default_depth: AnalysisDepth;
  default_agents: string[];
  daily_limit: number;
  created_at: string;
  updated_at: string;
}

interface SettingsUpdatePayload {
  display_name?: string;
  default_depth?: AnalysisDepth;
  default_agents?: string[];
}

const DISPLAY_NAME_MAX_LENGTH = 80;

const DEPTH_OPTIONS: SelectOption[] = [
  { value: "quick", label: "Quick" },
  { value: "standard", label: "Standard" },
  { value: "deep", label: "Deep" },
];

const DEPTH_DESCRIPTIONS: Record<AnalysisDepth, string> = {
  quick: "Fast pass with core agents. Devil's Advocate and Financial Analyst remain optional.",
  standard: "Balanced multi-agent review. Devil's Advocate is required and locked.",
  deep: "Thorough evaluation with full challenge and verification loops.",
};

function isAgentRequiredForDepth(agent: AgentCatalogItem, depth: AnalysisDepth): boolean {
  return depth === "quick" ? agent.required_in_quick : agent.required_in_standard_deep;
}

function canonicalizeSelection(agents: string[], catalog: AgentCatalogItem[]): string[] {
  const selected = new Set(agents);
  return catalog.filter((item) => selected.has(item.key)).map((item) => item.key);
}

function ensureRequiredAgents(
  agents: string[],
  depth: AnalysisDepth,
  catalog: AgentCatalogItem[]
): string[] {
  const selected = new Set(agents);
  for (const agent of catalog) {
    if (isAgentRequiredForDepth(agent, depth)) {
      selected.add(agent.key);
    }
  }
  return catalog.filter((item) => selected.has(item.key)).map((item) => item.key);
}

function arraysEqual(left: string[], right: string[]): boolean {
  if (left.length !== right.length) return false;
  return left.every((item, index) => item === right[index]);
}

function toSafeError(error: unknown, fallback: string): { message: string; requiresAuth: boolean } {
  if (error instanceof ApiClientError) {
    if (error.status === 401) {
      return {
        message: "Your session has expired. Please sign in again to manage settings.",
        requiresAuth: true,
      };
    }
    if (error.status === 422) {
      const firstFieldMessage = error.fields ? Object.values(error.fields)[0] : null;
      return {
        message: firstFieldMessage || error.message || "Please review your settings and try again.",
        requiresAuth: false,
      };
    }
    if (error.status === 404) {
      return {
        message: error.message || "Your profile or settings record could not be found.",
        requiresAuth: false,
      };
    }
    if (error.status >= 500) {
      return {
        message: "The settings service encountered an unexpected error. Please retry.",
        requiresAuth: false,
      };
    }
    return {
      message: error.message || fallback,
      requiresAuth: false,
    };
  }
  return {
    message: "Unable to reach the settings service. Check your connection and retry.",
    requiresAuth: false,
  };
}

export function SettingsView() {
  const [savedSettings, setSavedSettings] = useState<SettingsResponse | null>(null);
  const [catalog, setCatalog] = useState<AgentCatalogItem[]>([]);
  const [displayName, setDisplayName] = useState("");
  const [defaultDepth, setDefaultDepth] = useState<AnalysisDepth>("standard");
  const [defaultAgents, setDefaultAgents] = useState<string[]>([]);

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<{ message: string; requiresAuth: boolean } | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<{ message: string; requiresAuth: boolean } | null>(null);
  const [saveSuccess, setSaveSuccess] = useState<string | null>(null);

  const mountedRef = useRef(true);
  const loadSeqRef = useRef(0);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const applySettings = useCallback(
    (settings: SettingsResponse, agentsCatalog: AgentCatalogItem[]) => {
      setSavedSettings(settings);
      setDisplayName(settings.display_name);
      setDefaultDepth(settings.default_depth);
      setDefaultAgents(canonicalizeSelection(settings.default_agents, agentsCatalog));
    },
    []
  );

  const loadSettings = useCallback(async () => {
    const seq = ++loadSeqRef.current;
    setLoading(true);
    setLoadError(null);
    setSaveError(null);
    setSaveSuccess(null);

    try {
      const [settings, agentsCatalog] = await Promise.all([
        apiGet<SettingsResponse>("/v1/settings", { auth: true }),
        fetchAgentCatalog(),
      ]);
      if (!mountedRef.current || seq !== loadSeqRef.current) return;
      setCatalog(agentsCatalog);
      applySettings(settings, agentsCatalog);
    } catch (error) {
      if (!mountedRef.current || seq !== loadSeqRef.current) return;
      setLoadError(toSafeError(error, "Unable to load your settings."));
    } finally {
      if (mountedRef.current && seq === loadSeqRef.current) {
        setLoading(false);
      }
    }
  }, [applySettings]);

  useEffect(() => {
    void loadSettings();
  }, [loadSettings]);

  const trimmedDisplayName = displayName.trim();
  const displayNameError = useMemo(() => {
    if (!savedSettings) return null;
    if (!trimmedDisplayName) return "Display name cannot be blank.";
    if (trimmedDisplayName.length > DISPLAY_NAME_MAX_LENGTH) {
      return `Display name must be at most ${DISPLAY_NAME_MAX_LENGTH} characters.`;
    }
    return null;
  }, [savedSettings, trimmedDisplayName]);

  const normalizedSavedAgents = useMemo(
    () => (savedSettings ? canonicalizeSelection(savedSettings.default_agents, catalog) : []),
    [savedSettings, catalog]
  );

  const normalizedCurrentAgents = useMemo(
    () => canonicalizeSelection(defaultAgents, catalog),
    [defaultAgents, catalog]
  );

  const isDirty = useMemo(() => {
    if (!savedSettings) return false;
    return (
      trimmedDisplayName !== savedSettings.display_name ||
      defaultDepth !== savedSettings.default_depth ||
      !arraysEqual(normalizedCurrentAgents, normalizedSavedAgents)
    );
  }, [
    savedSettings,
    trimmedDisplayName,
    defaultDepth,
    normalizedCurrentAgents,
    normalizedSavedAgents,
  ]);

  useEffect(() => {
    if (!isDirty) return;
    const handleBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => {
      window.removeEventListener("beforeunload", handleBeforeUnload);
    };
  }, [isDirty]);

  const handleDepthChange = (value: string) => {
    const nextDepth = value as AnalysisDepth;
    setSaveError(null);
    setSaveSuccess(null);
    setDefaultDepth(nextDepth);
    setDefaultAgents((current) => ensureRequiredAgents(current, nextDepth, catalog));
  };

  const handleToggleAgent = (agent: AgentCatalogItem) => {
    if (isAgentRequiredForDepth(agent, defaultDepth)) return;
    setSaveError(null);
    setSaveSuccess(null);
    setDefaultAgents((current) => {
      const next = new Set(current);
      if (next.has(agent.key)) {
        next.delete(agent.key);
      } else {
        next.add(agent.key);
      }
      return canonicalizeSelection(Array.from(next), catalog);
    });
  };

  const handleReset = () => {
    if (!savedSettings) return;
    setSaveError(null);
    setSaveSuccess(null);
    applySettings(savedSettings, catalog);
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!savedSettings || saving || !isDirty || displayNameError) return;

    const payload: SettingsUpdatePayload = {};
    if (trimmedDisplayName !== savedSettings.display_name) {
      payload.display_name = trimmedDisplayName;
    }
    if (defaultDepth !== savedSettings.default_depth) {
      payload.default_depth = defaultDepth;
    }
    if (!arraysEqual(normalizedCurrentAgents, normalizedSavedAgents)) {
      payload.default_agents = normalizedCurrentAgents;
    }

    if (Object.keys(payload).length === 0) return;

    setSaving(true);
    setSaveError(null);
    setSaveSuccess(null);

    try {
      const updated = await apiPatch<SettingsResponse>("/v1/settings", payload, { auth: true });
      if (!mountedRef.current) return;
      applySettings(updated, catalog);
      setSaveSuccess("Settings saved.");
    } catch (error) {
      if (!mountedRef.current) return;
      setSaveError(toSafeError(error, "Unable to save your settings."));
    } finally {
      if (mountedRef.current) {
        setSaving(false);
      }
    }
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="space-y-2">
          <Skeleton className="h-8 w-40" />
          <Skeleton className="h-4 w-80" />
        </div>
        <Card>
          <CardHeader>
            <Skeleton className="h-5 w-32" />
            <Skeleton className="h-4 w-64" />
          </CardHeader>
          <CardContent className="space-y-4">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <Skeleton className="h-5 w-48" />
            <Skeleton className="h-4 w-72" />
          </CardHeader>
          <CardContent className="space-y-3">
            <Skeleton className="h-10 w-56" />
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
          </CardContent>
        </Card>
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="font-display text-3xl font-medium tracking-tight text-ink">
            Settings
          </h1>
          <p className="mt-1 text-sm text-ink-soft">
            Manage your profile details and default decision-analysis preferences.
          </p>
        </div>

        <StateBanner
          state="failed"
          title="Unable to Load Settings"
          description={loadError.message}
          action={
            loadError.requiresAuth ? (
              <Link
                href="/login"
                className="inline-flex h-8 items-center rounded-full border border-black/15 bg-white px-3.5 text-xs font-medium text-ink transition-colors hover:bg-surface-warm"
              >
                Sign in
              </Link>
            ) : (
              <Button variant="secondary" size="sm" onClick={() => void loadSettings()}>
                <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
                Retry
              </Button>
            )
          }
        />
      </div>
    );
  }

  if (!savedSettings) return null;

  return (
    <form onSubmit={handleSubmit} className="space-y-6" noValidate>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-display text-3xl font-medium tracking-tight text-ink">
            Settings
          </h1>
          <p className="mt-1 text-sm text-ink-soft">
            Manage your profile details and default decision-analysis preferences.
          </p>
        </div>
        {isDirty ? (
          <StatusPill tone="estimate">Unsaved changes</StatusPill>
        ) : null}
      </div>

      {saveError ? (
        <StateBanner
          state="failed"
          title="Unable to Save Settings"
          description={saveError.message}
          action={
            saveError.requiresAuth ? (
              <Link
                href="/login"
                className="inline-flex h-8 items-center rounded-full border border-black/15 bg-white px-3.5 text-xs font-medium text-ink transition-colors hover:bg-surface-warm"
              >
                Sign in
              </Link>
            ) : undefined
          }
        />
      ) : null}

      {saveSuccess ? (
        <StateBanner
          state="info"
          title="Changes Saved"
          description={saveSuccess}
        />
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Profile</CardTitle>
          <CardDescription>
            Your account identity and server-assigned analysis quota.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <div className="grid gap-5 md:grid-cols-2">
            <div className="space-y-1.5">
              <label
                htmlFor="settings-email"
                className="text-xs font-medium uppercase tracking-wider text-ink-muted"
              >
                Email Address
              </label>
              <Input
                id="settings-email"
                type="email"
                value={savedSettings.email ?? "Unavailable from current session"}
                readOnly
                disabled
                aria-describedby="settings-email-hint"
              />
              <p id="settings-email-hint" className="text-xs text-ink-muted">
                Managed by your authentication provider.
              </p>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="settings-daily-limit"
                className="text-xs font-medium uppercase tracking-wider text-ink-muted"
              >
                Daily Analysis Limit
              </label>
              <div className="flex h-10 items-center justify-between rounded-xl border border-border-default bg-surface-warm/70 px-3.5">
                <span
                  id="settings-daily-limit"
                  className="font-mono text-sm font-medium text-ink"
                >
                  {savedSettings.daily_limit} per day
                </span>
                <StatusPill tone="neutral">Server-set</StatusPill>
              </div>
              <p className="text-xs text-ink-muted">
                Applied automatically across queued decision runs.
              </p>
            </div>
          </div>

          <div className="max-w-md space-y-1.5">
            <label
              htmlFor="settings-display-name"
              className="text-xs font-medium uppercase tracking-wider text-ink-muted"
            >
              Display Name
            </label>
            <Input
              id="settings-display-name"
              type="text"
              value={displayName}
              maxLength={DISPLAY_NAME_MAX_LENGTH}
              onChange={(event) => {
                setDisplayName(event.target.value);
                setSaveError(null);
                setSaveSuccess(null);
              }}
              aria-invalid={Boolean(displayNameError)}
              aria-describedby="settings-display-name-hint"
              placeholder="Your name"
            />
            <div className="flex items-center justify-between gap-3">
              <p
                id="settings-display-name-hint"
                className={cn(
                  "text-xs",
                  displayNameError ? "text-rose-700" : "text-ink-muted"
                )}
              >
                {displayNameError || "Shown in your Cognify workspace (1–80 characters)."}
              </p>
              <span className="font-mono text-xs text-ink-muted">
                {trimmedDisplayName.length}/{DISPLAY_NAME_MAX_LENGTH}
              </span>
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Analysis Preferences</CardTitle>
          <CardDescription>
            Choose your default analysis depth and pipeline agents for new decisions.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="max-w-sm space-y-1.5">
            <label
              htmlFor="settings-default-depth"
              className="text-xs font-medium uppercase tracking-wider text-ink-muted"
            >
              Default Depth
            </label>
            <Select
              id="settings-default-depth"
              value={defaultDepth}
              options={DEPTH_OPTIONS}
              onChange={(event) => handleDepthChange(event.target.value)}
            />
            <p className="text-xs text-ink-muted">{DEPTH_DESCRIPTIONS[defaultDepth]}</p>
          </div>

          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-medium uppercase tracking-wider text-ink-muted">
                Default Agents
              </span>
              <span className="text-xs text-ink-muted">
                {normalizedCurrentAgents.length} of {catalog.length} enabled
              </span>
            </div>

            <div className="grid gap-3 md:grid-cols-2">
              {catalog.map((agent) => {
                const required = isAgentRequiredForDepth(agent, defaultDepth);
                const checked = required || defaultAgents.includes(agent.key);
                const inputId = `settings-agent-${agent.key}`;

                return (
                  <label
                    key={agent.key}
                    htmlFor={inputId}
                    className={cn(
                      "flex items-start gap-3 rounded-2xl border p-4 transition-colors",
                      required
                        ? "cursor-not-allowed border-border-default bg-surface-warm/70"
                        : checked
                          ? "cursor-pointer border-forest/30 bg-forest/[0.04]"
                          : "cursor-pointer border-border-default bg-white hover:border-border-strong"
                    )}
                  >
                    <input
                      id={inputId}
                      type="checkbox"
                      checked={checked}
                      disabled={required}
                      onChange={() => handleToggleAgent(agent)}
                      className="mt-1 h-4 w-4 rounded border-border-strong accent-[#15251c] disabled:cursor-not-allowed"
                    />
                    <div className="min-w-0 flex-1 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-medium text-ink">{agent.name}</span>
                        {required ? (
                          <span className="inline-flex items-center gap-1 rounded-full border border-border-default bg-white px-2 py-0.5 text-[11px] font-medium text-ink-muted">
                            <Lock className="h-3 w-3" />
                            Required
                          </span>
                        ) : (
                          <span className="inline-flex items-center rounded-full border border-lime/60 bg-lime/20 px-2 py-0.5 text-[11px] font-medium text-forest">
                            Optional
                          </span>
                        )}
                      </div>
                      <p className="text-xs leading-relaxed text-ink-soft">
                        {agent.description}
                      </p>
                    </div>
                  </label>
                );
              })}
            </div>
          </div>
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center justify-end gap-3 border-t border-border-default pt-4">
        <Button
          type="button"
          variant="secondary"
          onClick={handleReset}
          disabled={!isDirty || saving}
        >
          <RotateCcw className="mr-1.5 h-3.5 w-3.5" />
          Reset
        </Button>
        <Button
          type="submit"
          disabled={!isDirty || saving || Boolean(displayNameError)}
        >
          {saving ? "Saving…" : "Save Changes"}
        </Button>
      </div>
    </form>
  );
}
