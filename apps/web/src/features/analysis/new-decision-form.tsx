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

  const [agents, setAgents] = useState<AgentCatalogItem[] | null>(null);
  const [agentsLoading, setAgentsLoading] = useState(true);
  const [agentsError, setAgentsError] = useState<string | null>(null);

  const loadAgents = useCallback(async () => {
    setAgentsLoading(true);
    setAgentsError(null);
    try {
      const data = await fetchAgentCatalog();
      setAgents(data);
    } catch (err: unknown) {
      setAgents(null);
      setAgentsError(
        err instanceof Error
          ? err.message
          : "Unable to load the agent catalog from the backend."
      );
    } finally {
      setAgentsLoading(false);
    }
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
      <header className="border-b border-white/[0.075] pb-6">
        <div className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-muted">
          Decision Intake
        </div>
        <h1 className="mt-2 font-serif text-4xl font-normal uppercase leading-none tracking-[-0.01em] text-ivory sm:text-5xl">
          New Decision
        </h1>
        <p className="mt-2.5 max-w-2xl text-[13.5px] leading-relaxed text-muted">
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
                className="inline-flex h-8 items-center rounded-[4px] border border-white/20 bg-surface px-3 text-[12px] font-medium text-ivory hover:bg-surface-hover"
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
              <div className="mt-1.5 flex items-center justify-between font-mono text-[11px] text-muted">
                <span>Minimum {QUESTION_MIN_LENGTH} characters required</span>
                <span
                  className={cn(
                    questionLength > 0 && questionLength < QUESTION_MIN_LENGTH
                      ? "text-brass-ink"
                      : questionLength >= QUESTION_MIN_LENGTH
                        ? "text-emerald-ink"
                        : "text-muted"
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
                <span className="text-[12px] font-medium tracking-[0.01em] text-secondary">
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
                        onClick={() => setDepth(option.value)}
                        className={cn(
                          "rounded-[4px] border px-3 py-2 text-[12.5px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-white/40",
                          selected
                            ? "border-white/35 bg-surface-elevated text-ivory"
                            : "border-white/[0.1] bg-frame/40 text-muted hover:border-white/20 hover:text-secondary"
                        )}
                      >
                        {option.label}
                      </button>
                    );
                  })}
                </div>
                <p className="text-[12px] text-muted">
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
              <div className="mt-1.5 flex justify-end font-mono text-[11px] text-muted">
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
                      className="flex items-center justify-between gap-3 rounded-[4px] border border-white/[0.08] bg-surface-elevated/60 px-3 py-2 text-[13px] text-ivory"
                    >
                      <span className="min-w-0 break-words">{item}</span>
                      <button
                        type="button"
                        onClick={() => handleRemoveConstraint(index)}
                        aria-label={`Remove constraint ${item}`}
                        className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-[4px] text-muted transition-colors hover:bg-white/[0.08] hover:text-ivory focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-white/35"
                      >
                        <X className="h-3.5 w-3.5" strokeWidth={1.5} />
                      </button>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-[12px] text-muted">
                  No constraints added yet. Add up to {MAX_CONSTRAINTS} non-empty boundaries.
                </p>
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row flex-wrap items-start justify-between gap-4">
            <div>
              <div className="font-mono text-[10.5px] uppercase tracking-[0.1em] text-muted">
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
                    className="rounded-[6px] border border-white/[0.075] bg-surface-elevated/60 p-4"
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
                          "flex h-full flex-col rounded-[6px] border p-4 transition-colors",
                          enabled
                            ? "border-white/[0.12] bg-surface-elevated/65"
                            : "border-white/[0.06] bg-frame/35 opacity-75"
                        )}
                      >
                        <div className="flex items-start justify-between gap-3">
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-serif text-xl font-medium leading-tight text-ivory">
                                {agent.name}
                              </span>
                              {agent.code_only ? (
                                <StatusPill tone="neutral">Code-Only</StatusPill>
                              ) : null}
                            </div>
                            <div className="mt-0.5 font-mono text-[10.5px] text-muted">
                              {agent.key}
                            </div>
                          </div>

                          {locked ? (
                            <span
                              className="inline-flex shrink-0 items-center gap-1 rounded-full border border-emerald-ink/30 bg-emerald-panel/75 px-2.5 py-0.5 font-mono text-[10px] uppercase tracking-[0.04em] text-emerald-ink"
                              aria-label={`${agent.name} is required for ${depth} depth`}
                            >
                              <Lock className="h-3 w-3" strokeWidth={1.75} />
                              Required
                            </span>
                          ) : (
                            <label className="inline-flex shrink-0 cursor-pointer items-center gap-2 text-[12px] text-secondary">
                              <input
                                type="checkbox"
                                checked={enabled}
                                onChange={() => handleToggleOptionalAgent(agent)}
                                aria-label={`Enable ${agent.name}`}
                                className="h-4 w-4 rounded border-white/25 bg-frame accent-ivory focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-white/40"
                              />
                              <span>{enabled ? "On" : "Off"}</span>
                            </label>
                          )}
                        </div>

                        <p className="mt-2.5 text-[12.5px] leading-relaxed text-secondary">
                          {agent.description}
                        </p>
                      </div>
                    );
                  })}
                </div>
                {errors.enabled_agents ? (
                  <p role="alert" className="text-[12px] text-burgundy-ink">
                    {errors.enabled_agents}
                  </p>
                ) : null}
              </div>
            )}
          </CardContent>
        </Card>

        <div className="flex flex-col gap-3 rounded-[8px] border border-white/[0.08] bg-surface px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <StatusPill tone={isValid && agentsReady ? "source-cited" : "estimate"}>
                {submitting
                  ? "Submitting"
                  : isValid && agentsReady
                    ? "Ready to Submit"
                    : "Incomplete"}
              </StatusPill>
              <span className="font-mono text-[11px] text-muted">
                POST /v1/analyses
              </span>
            </div>
            <p className="mt-1 text-[12px] text-muted">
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
