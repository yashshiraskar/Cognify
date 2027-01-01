"use client";

import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Lock, Plus, RefreshCw, X } from "lucide-react";
import { EmptyState } from "@/components/shared/empty-state";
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
import { Textarea } from "@/components/ui/textarea";
import {
  ApiClientError,
  apiGet,
  apiPost,
  fetchAgentCatalog,
  type AgentCatalogItem,
} from "@/lib/api/client";
import type {
  AnalysisCategory,
  AnalysisDepth,
  AnalysisRequest,
} from "@/lib/types/decision";

interface AnalysisSubmitResponse {
  id: string;
  status: string;
  created_at: string | null;
  idempotent_replay: boolean;
}

interface UserSettingsDefaults {
  default_depth: AnalysisDepth;
  default_agents: string[];
}

function generateIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `req-${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
}

function toSafeSubmitError(error: unknown): { message: string; requiresAuth: boolean } {
  if (error instanceof ApiClientError) {
    if (error.status === 401) {
      return {
        message: "Your session has expired. Please sign in again to submit this decision.",
        requiresAuth: true,
      };
    }
    if (error.status === 422) {
      const firstFieldMessage = error.fields ? Object.values(error.fields)[0] : null;
      return {
        message: firstFieldMessage || error.message || "Please review the decision fields and try again.",
        requiresAuth: false,
      };
    }
    if (error.status === 429) {
      return {
        message:
          error.message ||
          "Daily analysis limit or platform spending limit has been reached. Please try again later.",
        requiresAuth: false,
      };
    }
    if (error.status >= 500) {
      return {
        message: "The analysis service encountered an unexpected error. You can safely retry.",
        requiresAuth: false,
      };
    }
    return {
      message: error.message || "Unable to submit your decision. Please try again.",
      requiresAuth: false,
    };
  }
  return {
    message: "Unable to reach the analysis service. Check your connection and retry.",
    requiresAuth: false,
  };
}
import { cn } from "@/lib/utils";

const QUESTION_MIN_LENGTH = 20;
const QUESTION_MAX_LENGTH = 4000;
const CONTEXT_MAX_LENGTH = 2000;
const MAX_CONSTRAINTS = 10;
const MAX_CLARIFICATIONS = 3;
const CLARIFICATION_MIN_LENGTH = 1;
const CLARIFICATION_MAX_LENGTH = 1000;

const CATEGORY_OPTIONS: SelectOption[] = [
  { value: "business", label: "Business" },
  { value: "product", label: "Product" },
  { value: "technical", label: "Technical" },
  { value: "financial", label: "Financial" },
  { value: "career", label: "Career" },
  { value: "other", label: "Other" },
];

const DEPTH_OPTIONS: Array<{
  value: AnalysisDepth;
  label: string;
  description: string;
}> = [
  {
    value: "quick",
    label: "Quick",
    description: "Faster scope using agents required for quick runs plus optional picks.",
  },
  {
    value: "standard",
    label: "Standard",
    description: "Balanced default enforcing agents required for standard and deep analysis.",
  },
  {
    value: "deep",
    label: "Deep",
    description: "Thorough evaluation enforcing all standard and deep required agents.",
  },
];

interface ValidationErrors {
  question?: string;
  context?: string;
  constraints?: string;
  clarifications?: string;
  enabled_agents?: string;
}

function isAgentRequiredForDepth(agent: AgentCatalogItem, depth: AnalysisDepth): boolean {
  return depth === "quick" ? agent.required_in_quick : agent.required_in_standard_deep;
}

function validateAnalysisRequest(
  request: AnalysisRequest,
  agents: AgentCatalogItem[] | null,
  depth: AnalysisDepth
): ValidationErrors {
  const errors: ValidationErrors = {};
  const trimmedQuestion = request.question.trim();

  if (trimmedQuestion.length < QUESTION_MIN_LENGTH) {
    errors.question = `Enter at least ${QUESTION_MIN_LENGTH} characters (${trimmedQuestion.length}/${QUESTION_MIN_LENGTH}).`;
  } else if (trimmedQuestion.length > QUESTION_MAX_LENGTH) {
    errors.question = `Question must not exceed ${QUESTION_MAX_LENGTH} characters.`;
  }

  const context = request.context ?? "";
  if (context.length > CONTEXT_MAX_LENGTH) {
    errors.context = `Context must not exceed ${CONTEXT_MAX_LENGTH} characters.`;
  }

  const constraints = request.constraints ?? [];
  if (constraints.length > MAX_CONSTRAINTS) {
    errors.constraints = `You can add at most ${MAX_CONSTRAINTS} constraints.`;
  } else if (constraints.some((item) => item.trim().length === 0)) {
    errors.constraints = "Constraints cannot be empty.";
  }

  const clarifications = request.clarifications ?? [];
  if (clarifications.length > MAX_CLARIFICATIONS) {
    errors.clarifications = `At most ${MAX_CLARIFICATIONS} clarifying answers are supported.`;
  } else if (
    clarifications.some(
      (item) =>
        item.text.trim().length < CLARIFICATION_MIN_LENGTH ||
        item.text.trim().length > CLARIFICATION_MAX_LENGTH
    )
  ) {
    errors.clarifications = `Clarifying answers must be between ${CLARIFICATION_MIN_LENGTH} and ${CLARIFICATION_MAX_LENGTH} characters.`;
  }

  if (agents && agents.length > 0) {
    const enabledSet = new Set(request.enabled_agents ?? []);
    const missingRequired = agents
      .filter((agent) => isAgentRequiredForDepth(agent, depth) && !enabledSet.has(agent.key))
      .map((agent) => agent.name);
    if (missingRequired.length > 0) {
      errors.enabled_agents = `Required agents must remain enabled: ${missingRequired.join(", ")}.`;
    }
  }

  return errors;
}

export function NewDecisionForm() {
  const router = useRouter();
  const [question, setQuestion] = useState("");
  const [category, setCategory] = useState<AnalysisCategory>("business");
  const [depth, setDepth] = useState<AnalysisDepth>("standard");
  const [context, setContext] = useState("");
  const [constraints, setConstraints] = useState<string[]>([]);
  const [constraintDraft, setConstraintDraft] = useState("");
  const [constraintError, setConstraintError] = useState<string | null>(null);
  const [optionalSelections, setOptionalSelections] = useState<Record<string, boolean>>({});
  const [touched, setTouched] = useState<{ question?: boolean; context?: boolean }>({});
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [requiresAuth, setRequiresAuth] = useState(false);
  const isSubmittingRef = useRef(false);
  const pendingSubmissionRef = useRef<{ fingerprint: string; key: string } | null>(null);
  const mountedRef = useRef(true);
  const depthTouchedRef = useRef(false);
  const agentsTouchedRef = useRef(false);
  const savedSettingsRef = useRef<UserSettingsDefaults | null>(null);

  const [agents, setAgents] = useState<AgentCatalogItem[] | null>(null);
  const [agentsLoading, setAgentsLoading] = useState(true);
  const [agentsError, setAgentsError] = useState<string | null>(null);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const loadAgents = useCallback(async () => {
    setAgentsLoading(true);
    setAgentsError(null);

    const [catalogResult, settingsResult] = await Promise.allSettled([
      fetchAgentCatalog(),
      savedSettingsRef.current
        ? Promise.resolve(savedSettingsRef.current)
        : apiGet<UserSettingsDefaults>("/v1/settings", { auth: true }),
    ]);

    if (!mountedRef.current) return;

    if (settingsResult.status === "fulfilled") {
      savedSettingsRef.current = settingsResult.value;
      if (!depthTouchedRef.current) {
        setDepth(settingsResult.value.default_depth);
      }
    }

    if (catalogResult.status === "fulfilled") {
      const catalog = catalogResult.value;
      setAgents(catalog);
      if (savedSettingsRef.current && !agentsTouchedRef.current) {
        const savedSet = new Set(savedSettingsRef.current.default_agents);
        const nextSelections: Record<string, boolean> = {};
        for (const agent of catalog) {
          nextSelections[agent.key] = savedSet.has(agent.key);
        }
        setOptionalSelections(nextSelections);
      }
    } else {
      const err: unknown = catalogResult.reason;
      setAgents(null);
      setAgentsError(
        err instanceof Error
          ? err.message
          : "Unable to load the agent catalog from the backend."
      );
    }

    setAgentsLoading(false);
  }, []);

  useEffect(() => {
    void loadAgents();
  }, [loadAgents]);

  const enabledAgentKeys = useMemo(() => {
    if (!agents) return [];
    return agents
      .filter((agent) => {
        if (isAgentRequiredForDepth(agent, depth)) return true;
        return optionalSelections[agent.key] ?? true;
      })
      .map((agent) => agent.key);
  }, [agents, depth, optionalSelections]);

  const requestDraft = useMemo<AnalysisRequest>(
    () => ({
      question: question.trim(),
      category,
      depth,
      context,
      constraints,
      clarifications: [],
      project_context: "",
      enabled_agents: enabledAgentKeys,
    }),
    [question, category, depth, context, constraints, enabledAgentKeys]
  );

  const errors = useMemo(
    () => validateAnalysisRequest(requestDraft, agents, depth),
    [requestDraft, agents, depth]
  );
  const isValid = Object.keys(errors).length === 0;
  const agentsReady = Boolean(agents && agents.length > 0);
  const canSubmit = isValid && agentsReady && !agentsLoading && !submitting;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isSubmittingRef.current || submitting) return;

    setTouched({ question: true, context: true });
    if (!isValid || !agentsReady) {
      setSubmitError(
        !agentsReady
          ? "Wait for the agent catalog to load before submitting."
          : "Complete all required decision fields before submitting."
      );
      setRequiresAuth(false);
      return;
    }

    const fingerprint = JSON.stringify(requestDraft);
    const idempotencyKey =
      pendingSubmissionRef.current?.fingerprint === fingerprint
        ? pendingSubmissionRef.current.key
        : generateIdempotencyKey();
    pendingSubmissionRef.current = { fingerprint, key: idempotencyKey };

    isSubmittingRef.current = true;
    setSubmitting(true);
    setSubmitError(null);
    setRequiresAuth(false);

    try {
      const result = await apiPost<AnalysisSubmitResponse>("/v1/analyses", requestDraft, {
        auth: true,
        idempotencyKey,
        retryOnUnauthorized: true,
      });
      pendingSubmissionRef.current = null;
      router.push(`/analyses/${result.id}`);
    } catch (error: unknown) {
      const mapped = toSafeSubmitError(error);
      setSubmitError(mapped.message);
      setRequiresAuth(mapped.requiresAuth);
    } finally {
      isSubmittingRef.current = false;
      setSubmitting(false);
    }
  }

  function handleAddConstraint() {
    const trimmed = constraintDraft.trim();
    if (!trimmed) {
      setConstraintError("Enter a constraint before adding it.");
      return;
    }
    if (constraints.length >= MAX_CONSTRAINTS) {
      setConstraintError(`Maximum of ${MAX_CONSTRAINTS} constraints reached.`);
      return;
    }
    setConstraints((prev) => [...prev, trimmed]);
    setConstraintDraft("");
    setConstraintError(null);
  }

  function handleRemoveConstraint(indexToRemove: number) {
    setConstraints((prev) => prev.filter((_, index) => index !== indexToRemove));
    setConstraintError(null);
  }

  function handleToggleOptionalAgent(agent: AgentCatalogItem) {
    if (isAgentRequiredForDepth(agent, depth)) return;
    agentsTouchedRef.current = true;
    setOptionalSelections((prev) => {
      const current = prev[agent.key] ?? true;
      return { ...prev, [agent.key]: !current };
    });
  }

  const questionLength = question.trim().length;
  const visibleQuestionError =
    touched.question || question.length > QUESTION_MAX_LENGTH ? errors.question : undefined;
  const visibleContextError =
    touched.context || context.length > CONTEXT_MAX_LENGTH ? errors.context : undefined;

  return (
    <div className="mx-auto max-w-4xl space-y-8 overflow-x-hidden">
      <header className="border-b border-[#121412]/10 pb-6">
        <div className="inline-flex items-center gap-2 font-mono text-[10.5px] font-medium uppercase tracking-[0.14em] text-[#5c6259]">
          <span className="h-1.5 w-1.5 rounded-full bg-[#7ec418]" aria-hidden="true" />
          Decision Intake
        </div>
        <h1 className="mt-2 font-sans text-3xl font-semibold uppercase leading-[1.04] tracking-[-0.03em] text-[#121412] sm:text-5xl">
          New Decision
        </h1>
        <p className="mt-2.5 max-w-2xl text-[14.5px] leading-relaxed text-[#565c53]">
          Frame the question, constraints, depth, and participating pipeline agents using the
          canonical analysis contract.
        </p>
      </header>

      {submitError ? (
        <StateBanner
          state="failed"
          title={requiresAuth ? "Authentication Required" : "Submission Failed"}
          description={submitError}
          action={
            requiresAuth ? (
              <Link
                href="/login?next=/analyses/new"
                className="inline-flex h-8 items-center rounded-full border border-[#b43c4c]/30 bg-white px-4 text-[12px] font-medium text-[#7f2330] transition-colors hover:bg-[#fff6f7]"
              >
                Sign In
              </Link>
            ) : undefined
          }
        />
      ) : null}

      <form noValidate onSubmit={(event) => void handleSubmit(event)} className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Decision Statement</CardTitle>
            <CardDescription>
              State the choice you need to make along with the primary trade-off or horizon.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <div>
              <Textarea
                id="decision-question"
                label="Decision question"
                required
                rows={4}
                maxLength={QUESTION_MAX_LENGTH}
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                onBlur={() => setTouched((prev) => ({ ...prev, question: true }))}
                placeholder="Example: Should we delay our hardware purchase by one quarter to validate regulatory requirements first?"
                error={visibleQuestionError}
              />
              <div className="mt-1.5 flex items-center justify-between font-mono text-[11px] text-[#5c6259]">
                <span>Minimum {QUESTION_MIN_LENGTH} characters required</span>
                <span
                  className={cn(
                    questionLength > 0 && questionLength < QUESTION_MIN_LENGTH
                      ? "text-[#9c7615]"
                      : questionLength >= QUESTION_MIN_LENGTH
                        ? "text-[#15251c]"
                        : "text-[#5c6259]"
                  )}
                >
                  {questionLength} / {QUESTION_MAX_LENGTH}
                </span>
              </div>
            </div>

            <div className="grid gap-5 sm:grid-cols-2">
              <Select
                id="decision-category"
                label="Category"
                required
                value={category}
                onChange={(event) => setCategory(event.target.value as AnalysisCategory)}
                options={CATEGORY_OPTIONS}
                helperText="Select the domain that best describes this decision."
              />

              <div className="flex flex-col gap-1.5">
                <span className="text-[12.5px] font-medium tracking-[0.01em] text-[#2c302b]">
                  Analysis depth
                </span>
                <div
                  role="radiogroup"
                  aria-label="Analysis depth"
                  className="grid grid-cols-3 gap-2"
                >
                  {DEPTH_OPTIONS.map((option) => {
                    const selected = depth === option.value;
                    return (
                      <button
                        key={option.value}
                        type="button"
                        role="radio"
                        aria-checked={selected}
                        onClick={() => {
                          depthTouchedRef.current = true;
                          setDepth(option.value);
                        }}
                        className={cn(
                          "rounded-xl border px-3 py-2 text-[12.5px] font-medium transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25",
                          selected
                            ? "border-[#15251c] bg-[#15251c] text-[#f6f4ee] shadow-[0_4px_14px_rgba(21,37,28,0.16)]"
                            : "border-[#121412]/12 bg-[#faf9f6] text-[#4a4f48] hover:border-[#121412]/25 hover:text-[#121412]"
                        )}
                      >
                        {option.label}
                      </button>
                    );
                  })}
                </div>
                <p className="text-[12px] text-[#5c6259]">
                  {DEPTH_OPTIONS.find((option) => option.value === depth)?.description}
                </p>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Context &amp; Constraints</CardTitle>
            <CardDescription>
              Optional background details and explicit boundaries to frame the analysis.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <div>
              <Textarea
                id="decision-context"
                label="Additional context (optional)"
                rows={3}
                maxLength={CONTEXT_MAX_LENGTH}
                value={context}
                onChange={(event) => setContext(event.target.value)}
                onBlur={() => setTouched((prev) => ({ ...prev, context: true }))}
                placeholder="Share relevant background, timeline pressures, or baseline assumptions."
                error={visibleContextError}
              />
              <div className="mt-1.5 flex justify-end font-mono text-[11px] text-[#5c6259]">
                <span>
                  {context.length} / {CONTEXT_MAX_LENGTH}
                </span>
              </div>
            </div>

            <div className="space-y-3">
              <div className="flex items-end gap-2">
                <div className="min-w-0 flex-1">
                  <Input
                    id="constraint-input"
                    label={`Constraints (${constraints.length}/${MAX_CONSTRAINTS})`}
                    value={constraintDraft}
                    onChange={(event) => {
                      setConstraintDraft(event.target.value);
                      if (constraintError) setConstraintError(null);
                    }}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") {
                        event.preventDefault();
                        handleAddConstraint();
                      }
                    }}
                    placeholder="Example: Keep upfront spend under $50,000"
                    disabled={constraints.length >= MAX_CONSTRAINTS}
                    error={constraintError ?? errors.constraints}
                  />
                </div>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={handleAddConstraint}
                  disabled={constraints.length >= MAX_CONSTRAINTS}
                  className="mb-[1px] h-10 shrink-0"
                >
                  <Plus className="h-3.5 w-3.5" strokeWidth={1.75} />
                  Add
                </Button>
              </div>

              {constraints.length > 0 ? (
                <ul className="space-y-2" aria-label="Added constraints">
                  {constraints.map((item, index) => (
                    <li
                      key={`${index}-${item}`}
                      className="flex items-center justify-between gap-3 rounded-xl border border-[#121412]/10 bg-[#faf9f6] px-3.5 py-2.5 text-[13px] text-[#121412]"
                    >
                      <span className="min-w-0 break-words">{item}</span>
                      <button
                        type="button"
                        onClick={() => handleRemoveConstraint(index)}
                        aria-label={`Remove constraint ${item}`}
                        className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-lg text-[#5c6259] transition-colors hover:bg-[#121412]/[0.06] hover:text-[#121412] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25"
                      >
                        <X className="h-3.5 w-3.5" strokeWidth={1.75} />
                      </button>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-[12px] text-[#5c6259]">
                  No constraints added yet. Add up to {MAX_CONSTRAINTS} non-empty boundaries.
                </p>
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row flex-wrap items-start justify-between gap-4">
            <div>
              <div className="font-mono text-[10.5px] font-medium uppercase tracking-[0.1em] text-[#5c6259]">
                Live Catalog · GET /v1/agents
              </div>
              <CardTitle className="mt-1">Pipeline Agents</CardTitle>
              <CardDescription>
                Required agents are locked automatically for the selected depth. Optional agents
                may be toggled.
              </CardDescription>
            </div>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => void loadAgents()}
              disabled={agentsLoading}
              aria-label="Refresh agent catalog"
            >
              <RefreshCw
                className={agentsLoading ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"}
                strokeWidth={1.5}
              />
              Refresh
            </Button>
          </CardHeader>

          <CardContent>
            {agentsLoading ? (
              <div className="grid gap-3 md:grid-cols-2">
                {Array.from({ length: 4 }).map((_, index) => (
                  <div
                    key={index}
                    className="rounded-[18px] border border-[#121412]/8 bg-[#f6f4ee]/70 p-4"
                  >
                    <Skeleton className="h-4 w-32" />
                    <Skeleton className="mt-2.5 h-3 w-full" />
                    <Skeleton className="mt-1.5 h-3 w-2/3" />
                  </div>
                ))}
              </div>
            ) : agentsError ? (
              <StateBanner
                state="offline"
                title="Agent Catalog Unavailable"
                description={agentsError}
                action={
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    onClick={() => void loadAgents()}
                  >
                    Retry
                  </Button>
                }
              />
            ) : !agents || agents.length === 0 ? (
              <EmptyState
                title="No Agents Returned"
                description="The backend returned an empty agent catalog. Refresh to try again."
              />
            ) : (
              <div className="space-y-3">
                <div className="grid gap-3 md:grid-cols-2">
                  {agents.map((agent) => {
                    const locked = isAgentRequiredForDepth(agent, depth);
                    const enabled = locked ? true : (optionalSelections[agent.key] ?? true);

                    return (
                      <div
                        key={agent.key}
                        className={cn(
                          "flex h-full flex-col rounded-[18px] border p-4 transition-colors",
                          enabled
                            ? "border-[#121412]/12 bg-[#f6f4ee]/85"
                            : "border-[#121412]/8 bg-[#f6f4ee]/45 opacity-70"
                        )}
                      >
                        <div className="flex items-start justify-between gap-3">
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-sans text-[15.5px] font-semibold leading-tight text-[#121412]">
                                {agent.name}
                              </span>
                              {agent.code_only ? (
                                <StatusPill tone="neutral">Code-Only</StatusPill>
                              ) : null}
                            </div>
                            <div className="mt-0.5 font-mono text-[10.5px] text-[#5c6259]">
                              {agent.key}
                            </div>
                          </div>

                          {locked ? (
                            <span
                              className="inline-flex shrink-0 items-center gap-1 rounded-full border border-[#15251c]/15 bg-[#e8f0e6] px-2.5 py-0.5 font-mono text-[10px] uppercase tracking-[0.04em] text-[#15251c]"
                              aria-label={`${agent.name} is required for ${depth} depth`}
                            >
                              <Lock className="h-3 w-3" strokeWidth={1.75} />
                              Required
                            </span>
                          ) : (
                            <label className="inline-flex shrink-0 cursor-pointer items-center gap-2 text-[12px] font-medium text-[#3a3f38]">
                              <input
                                type="checkbox"
                                checked={enabled}
                                onChange={() => handleToggleOptionalAgent(agent)}
                                aria-label={`Enable ${agent.name}`}
                                className="h-4 w-4 rounded border-[#121412]/25 bg-white accent-[#15251c] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25"
                              />
                              <span>{enabled ? "On" : "Off"}</span>
                            </label>
                          )}
                        </div>

                        <p className="mt-2.5 text-[12.5px] leading-relaxed text-[#4e544b]">
                          {agent.description}
                        </p>
                      </div>
                    );
                  })}
                </div>
                {errors.enabled_agents ? (
                  <p role="alert" className="text-[12px] text-[#9b2c3b]">
                    {errors.enabled_agents}
                  </p>
                ) : null}
              </div>
            )}
          </CardContent>
        </Card>

        <div className="flex flex-col gap-3 rounded-[20px] border border-[#121412]/10 bg-white px-5 py-4 shadow-[0_8px_28px_rgba(18,20,18,0.04)] sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <StatusPill tone={isValid && agentsReady ? "source-cited" : "estimate"}>
                {submitting
                  ? "Submitting"
                  : isValid && agentsReady
                    ? "Ready to Submit"
                    : "Incomplete"}
              </StatusPill>
              <span className="font-mono text-[11px] text-[#5c6259]">
                POST /v1/analyses
              </span>
            </div>
            <p className="mt-1 text-[12.5px] text-[#565c53]">
              {submitting
                ? "Submitting your decision with idempotency protection."
                : isValid && agentsReady
                  ? "Input matches the AnalysisRequest contract. Retries reuse the same idempotency key."
                  : "Complete the required decision fields and load the agent catalog to submit."}
            </p>
          </div>
          <Button type="submit" disabled={!canSubmit} className="shrink-0">
            {submitting ? "Submitting..." : "Run Analysis"}
          </Button>
        </div>
      </form>
    </div>
  );
}
