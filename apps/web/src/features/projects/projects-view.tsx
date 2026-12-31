"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Folder, Pencil, Plus, RefreshCw, Trash2, X } from "lucide-react";
import { EmptyState } from "@/components/shared/empty-state";
import { StateBanner } from "@/components/shared/state-banner";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import {
  ApiClientError,
  apiDelete,
  apiGet,
  apiPatch,
  apiPost,
} from "@/lib/api/client";

export interface ProjectResponse {
  id: string;
  name: string;
  context_summary: string | null;
  created_at: string;
  updated_at: string;
}

interface ProjectListResponse {
  items: ProjectResponse[];
  limit: number;
  offset: number;
}

interface SafeError {
  message: string;
  status?: number;
  fields?: Record<string, string> | null;
}

interface FieldErrors {
  name?: string;
  context_summary?: string;
}

const PAGE_SIZE = 20;
const MAX_NAME_LENGTH = 100;
const MAX_SUMMARY_LENGTH = 2000;

function formatTimestamp(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function buildListPath(limit: number, offset: number): string {
  const params = new URLSearchParams();
  params.set("limit", String(limit));
  params.set("offset", String(offset));
  return `/v1/projects?${params.toString()}`;
}

function extractFieldErrors(fields: Record<string, string> | null | undefined): FieldErrors {
  if (!fields) return {};
  const result: FieldErrors = {};
  for (const [rawKey, message] of Object.entries(fields)) {
    const key = rawKey.includes(".") ? rawKey.split(".").pop() ?? rawKey : rawKey;
    if (key === "name" && typeof message === "string") {
      result.name = message;
    }
    if (key === "context_summary" && typeof message === "string") {
      result.context_summary = message;
    }
  }
  return result;
}

function toSafeProjectError(error: unknown, fallback: string): SafeError {
  if (error instanceof ApiClientError) {
    if (error.status === 401) {
      return {
        message: "Your session has expired. Please sign in to manage your projects.",
        status: 401,
      };
    }
    if (error.status === 404) {
      return {
        message: "This project could not be found or is no longer accessible.",
        status: 404,
      };
    }
    if (error.status === 422) {
      return {
        message: error.message || "Please review the highlighted project fields.",
        status: 422,
        fields: error.fields,
      };
    }
    return {
      message: error.message || fallback,
      status: error.status,
    };
  }
  return { message: "Unable to reach the projects service. Please try again." };
}

function validateProjectFields(name: string, summary: string): FieldErrors {
  const errors: FieldErrors = {};
  const trimmedName = name.trim();
  if (!trimmedName) {
    errors.name = "Project name is required.";
  } else if (trimmedName.length > MAX_NAME_LENGTH) {
    errors.name = `Project name must not exceed ${MAX_NAME_LENGTH} characters.`;
  }
  if (summary.length > MAX_SUMMARY_LENGTH) {
    errors.context_summary = `Context summary must not exceed ${MAX_SUMMARY_LENGTH} characters.`;
  }
  return errors;
}

export function ProjectsView() {
  const [items, setItems] = useState<ProjectResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [listError, setListError] = useState<SafeError | null>(null);
  const [listErrorSource, setListErrorSource] = useState<"initial" | "more" | null>(null);

  const [notice, setNotice] = useState<string | null>(null);

  const [showCreate, setShowCreate] = useState(false);
  const [createName, setCreateName] = useState("");
  const [createSummary, setCreateSummary] = useState("");
  const [createFieldErrors, setCreateFieldErrors] = useState<FieldErrors>({});
  const [createError, setCreateError] = useState<SafeError | null>(null);
  const [creating, setCreating] = useState(false);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedProject, setSelectedProject] = useState<ProjectResponse | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<SafeError | null>(null);

  const [editing, setEditing] = useState(false);
  const [editName, setEditName] = useState("");
  const [editSummary, setEditSummary] = useState("");
  const [editFieldErrors, setEditFieldErrors] = useState<FieldErrors>({});
  const [editError, setEditError] = useState<SafeError | null>(null);
  const [saving, setSaving] = useState(false);

  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleteError, setDeleteError] = useState<SafeError | null>(null);
  const [deleting, setDeleting] = useState(false);

  const mountedRef = useRef(true);
  const listSeqRef = useRef(0);
  const detailSeqRef = useRef(0);
  const loadingMoreRef = useRef(false);
  const creatingRef = useRef(false);
  const savingRef = useRef(false);
  const deletingRef = useRef(false);
  const deleteTriggerRef = useRef<HTMLButtonElement | null>(null);
  const cancelDeleteButtonRef = useRef<HTMLButtonElement | null>(null);
  const wasConfirmDeleteOpenRef = useRef(false);
  const shouldRestoreDeleteFocusRef = useRef(false);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    if (confirmDelete) {
      wasConfirmDeleteOpenRef.current = true;
      cancelDeleteButtonRef.current?.focus();
      return;
    }
    if (wasConfirmDeleteOpenRef.current) {
      wasConfirmDeleteOpenRef.current = false;
      if (shouldRestoreDeleteFocusRef.current && mountedRef.current) {
        shouldRestoreDeleteFocusRef.current = false;
        deleteTriggerRef.current?.focus();
      } else {
        shouldRestoreDeleteFocusRef.current = false;
      }
    }
  }, [confirmDelete]);

  useEffect(() => {
    if (!confirmDelete) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && !deletingRef.current) {
        shouldRestoreDeleteFocusRef.current = true;
        setConfirmDelete(false);
        setDeleteError(null);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [confirmDelete]);

  const loadFirstPage = useCallback(async () => {
    const seq = listSeqRef.current + 1;
    listSeqRef.current = seq;
    loadingMoreRef.current = false;
    setLoading(true);
    setLoadingMore(false);
    setListError(null);
    setListErrorSource(null);

    try {
      const data = await apiGet<ProjectListResponse>(buildListPath(PAGE_SIZE, 0), {
        auth: true,
      });
      if (!mountedRef.current || listSeqRef.current !== seq) return;
      setItems(data.items);
      setHasMore(data.items.length === PAGE_SIZE);
      setListErrorSource(null);
    } catch (err: unknown) {
      if (!mountedRef.current || listSeqRef.current !== seq) return;
      setItems([]);
      setHasMore(false);
      setListError(toSafeProjectError(err, "Unable to load projects."));
      setListErrorSource("initial");
    } finally {
      if (mountedRef.current && listSeqRef.current === seq) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    void loadFirstPage();
  }, [loadFirstPage]);

  async function handleLoadMore() {
    if (loading || loadingMore || loadingMoreRef.current || !hasMore) return;
    const seq = listSeqRef.current;
    loadingMoreRef.current = true;
    setLoadingMore(true);
    setListError(null);
    setListErrorSource(null);

    try {
      const data = await apiGet<ProjectListResponse>(
        buildListPath(PAGE_SIZE, items.length),
        { auth: true }
      );
      if (!mountedRef.current || listSeqRef.current !== seq) return;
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
      setListErrorSource(null);
    } catch (err: unknown) {
      if (!mountedRef.current || listSeqRef.current !== seq) return;
      setListError(toSafeProjectError(err, "Unable to load more projects."));
      setListErrorSource("more");
    } finally {
      if (listSeqRef.current === seq) {
        loadingMoreRef.current = false;
        if (mountedRef.current) {
          setLoadingMore(false);
        }
      }
    }
  }

  async function selectProject(projectId: string) {
    const seq = detailSeqRef.current + 1;
    detailSeqRef.current = seq;
    setSelectedId(projectId);
    setSelectedProject(null);
    setDetailLoading(true);
    setDetailError(null);
    setEditing(false);
    setEditError(null);
    setEditFieldErrors({});
    shouldRestoreDeleteFocusRef.current = false;
    setConfirmDelete(false);
    setDeleteError(null);

    try {
      const data = await apiGet<ProjectResponse>(`/v1/projects/${projectId}`, {
        auth: true,
      });
      if (!mountedRef.current || detailSeqRef.current !== seq) return;
      setSelectedProject(data);
      setItems((prev) => prev.map((row) => (row.id === data.id ? data : row)));
    } catch (err: unknown) {
      if (!mountedRef.current || detailSeqRef.current !== seq) return;
      const safe = toSafeProjectError(err, "Unable to load project details.");
      setDetailError(safe);
      if (safe.status === 404) {
        setItems((prev) => prev.filter((row) => row.id !== projectId));
      }
    } finally {
      if (mountedRef.current && detailSeqRef.current === seq) {
        setDetailLoading(false);
      }
    }
  }

  function openCreateForm() {
    setShowCreate(true);
    setCreateError(null);
    setCreateFieldErrors({});
    setNotice(null);
  }

  function closeCreateForm() {
    setShowCreate(false);
    setCreateName("");
    setCreateSummary("");
    setCreateError(null);
    setCreateFieldErrors({});
  }

  async function handleCreateSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (creatingRef.current) return;

    const fieldErrors = validateProjectFields(createName, createSummary);
    if (fieldErrors.name || fieldErrors.context_summary) {
      setCreateFieldErrors(fieldErrors);
      setCreateError(null);
      return;
    }

    creatingRef.current = true;
    setCreating(true);
    setCreateFieldErrors({});
    setCreateError(null);
    setNotice(null);

    const trimmedName = createName.trim();
    const trimmedSummary = createSummary.trim();
    const payload: { name: string; context_summary?: string | null } = {
      name: trimmedName,
      context_summary: trimmedSummary ? trimmedSummary : null,
    };

    try {
      const created = await apiPost<ProjectResponse>("/v1/projects", payload, {
        auth: true,
      });
      if (!mountedRef.current) return;
      closeCreateForm();
      setNotice(`Project "${created.name}" created.`);
      detailSeqRef.current += 1;
      setDetailLoading(false);
      setSelectedId(created.id);
      setSelectedProject(created);
      setDetailError(null);
      setEditing(false);
      shouldRestoreDeleteFocusRef.current = false;
      setConfirmDelete(false);
      await loadFirstPage();
    } catch (err: unknown) {
      if (!mountedRef.current) return;
      const safe = toSafeProjectError(err, "Unable to create project.");
      setCreateError(safe);
      setCreateFieldErrors(extractFieldErrors(safe.fields));
    } finally {
      creatingRef.current = false;
      if (mountedRef.current) {
        setCreating(false);
      }
    }
  }

  function startEditing() {
    if (!selectedProject) return;
    setEditing(true);
    setEditName(selectedProject.name);
    setEditSummary(selectedProject.context_summary ?? "");
    setEditFieldErrors({});
    setEditError(null);
    setConfirmDelete(false);
    setDeleteError(null);
    setNotice(null);
  }

  function cancelEditing() {
    setEditing(false);
    setEditFieldErrors({});
    setEditError(null);
  }

  async function handleSaveEdit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject || savingRef.current) return;

    const fieldErrors = validateProjectFields(editName, editSummary);
    if (fieldErrors.name || fieldErrors.context_summary) {
      setEditFieldErrors(fieldErrors);
      setEditError(null);
      return;
    }

    const nextName = editName.trim();
    const trimmedSummary = editSummary.trim();
    const nextSummary: string | null = trimmedSummary ? trimmedSummary : null;
    const currentSummary: string | null = selectedProject.context_summary ?? null;

    const payload: { name?: string; context_summary?: string | null } = {};
    if (nextName !== selectedProject.name) {
      payload.name = nextName;
    }
    if (nextSummary !== currentSummary) {
      payload.context_summary = nextSummary;
    }

    if (Object.keys(payload).length === 0) {
      setEditFieldErrors({});
      setEditError({ message: "No changes to save." });
      return;
    }

    savingRef.current = true;
    setSaving(true);
    setEditFieldErrors({});
    setEditError(null);
    setNotice(null);

    const targetId = selectedProject.id;
    try {
      const updated = await apiPatch<ProjectResponse>(
        `/v1/projects/${targetId}`,
        payload,
        { auth: true }
      );
      if (!mountedRef.current) return;
      setSelectedProject(updated);
      setItems((prev) => prev.map((row) => (row.id === updated.id ? updated : row)));
      setEditing(false);
      setNotice(`Project "${updated.name}" updated.`);
    } catch (err: unknown) {
      if (!mountedRef.current) return;
      const safe = toSafeProjectError(err, "Unable to update project.");
      setEditError(safe);
      setEditFieldErrors(extractFieldErrors(safe.fields));
      if (safe.status === 404) {
        setItems((prev) => prev.filter((row) => row.id !== targetId));
        setSelectedProject(null);
        setEditing(false);
        setDetailError(safe);
      }
    } finally {
      savingRef.current = false;
      if (mountedRef.current) {
        setSaving(false);
      }
    }
  }

  async function handleConfirmDelete() {
    if (!selectedProject || deletingRef.current) return;
    deletingRef.current = true;
    setDeleting(true);
    setDeleteError(null);
    setNotice(null);

    const targetId = selectedProject.id;
    const targetName = selectedProject.name;
    try {
      await apiDelete(`/v1/projects/${targetId}`, { auth: true });
      if (!mountedRef.current) return;
      detailSeqRef.current += 1;
      setDetailLoading(false);
      shouldRestoreDeleteFocusRef.current = false;
      setItems((prev) => prev.filter((row) => row.id !== targetId));
      setSelectedId(null);
      setSelectedProject(null);
      setDetailError(null);
      setEditing(false);
      setConfirmDelete(false);
      setNotice(`Project "${targetName}" deleted.`);
    } catch (err: unknown) {
      if (!mountedRef.current) return;
      const safe = toSafeProjectError(err, "Unable to delete project.");
      if (safe.status === 404) {
        detailSeqRef.current += 1;
        setDetailLoading(false);
        shouldRestoreDeleteFocusRef.current = false;
        setItems((prev) => prev.filter((row) => row.id !== targetId));
        setSelectedId(null);
        setSelectedProject(null);
        setEditing(false);
        setConfirmDelete(false);
        setDetailError(safe);
      } else {
        setDeleteError(safe);
      }
    } finally {
      deletingRef.current = false;
      if (mountedRef.current) {
        setDeleting(false);
      }
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-8 overflow-x-hidden">
      <header className="flex flex-col gap-4 border-b border-[#121412]/10 pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="inline-flex items-center gap-2 font-mono text-[10.5px] font-medium uppercase tracking-[0.14em] text-[#5c6259]">
            <span className="h-1.5 w-1.5 rounded-full bg-[#7ec418]" aria-hidden="true" />
            Context Organization
          </div>
          <h1 className="mt-2 font-sans text-3xl font-semibold uppercase leading-[1.04] tracking-[-0.03em] text-[#121412] sm:text-5xl">
            Projects
          </h1>
          <p className="mt-2.5 max-w-2xl text-[14.5px] leading-relaxed text-[#565c53]">
            Create and manage projects with short, user-approved context summaries.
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
              strokeWidth={1.5}
            />
            Refresh
          </Button>
          <Button
            type="button"
            variant="primary"
            size="sm"
            onClick={openCreateForm}
          >
            <Plus className="h-3.5 w-3.5" strokeWidth={1.75} />
            New Project
          </Button>
        </div>
      </header>

      {notice ? (
        <StateBanner
          state="info"
          title="Success"
          description={notice}
          action={
            <button
              type="button"
              onClick={() => setNotice(null)}
              aria-label="Dismiss message"
              className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-[#121412]/12 bg-white text-[#4a4f48] transition-colors hover:bg-[#f2f0ea] hover:text-[#121412]"
            >
              <X className="h-3.5 w-3.5" strokeWidth={1.5} />
            </button>
          }
        />
      ) : null}

      {showCreate ? (
        <Card className="p-5 sm:p-6">
          <div className="flex items-start justify-between gap-3 border-b border-[#121412]/10 pb-4">
            <div>
              <h2 className="font-serif text-2xl font-medium uppercase tracking-[0.01em] text-[#121412]">
                Create Project
              </h2>
              <p className="mt-1 text-[13.5px] text-[#565c53]">
                Provide a project name and an optional context summary.
              </p>
            </div>
            <button
              type="button"
              onClick={closeCreateForm}
              disabled={creating}
              aria-label="Close create project form"
              className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-[#121412]/12 bg-white text-[#4a4f48] transition-colors hover:bg-[#f2f0ea] hover:text-[#121412] disabled:opacity-50"
            >
              <X className="h-4 w-4" strokeWidth={1.75} />
            </button>
          </div>

          <form onSubmit={handleCreateSubmit} className="mt-5 space-y-4" noValidate>
            {createError ? (
              <StateBanner
                state="failed"
                title={
                  createError.status === 401
                    ? "Authentication Required"
                    : "Unable to Create Project"
                }
                description={createError.message}
                action={
                  createError.status === 401 ? (
                    <Link
                      href="/login?next=/projects"
                      className="inline-flex h-8 items-center rounded-full border border-[#b43c4c]/30 bg-white px-4 text-[12px] font-medium text-[#7f2330] transition-colors hover:bg-[#fff6f7]"
                    >
                      Sign In
                    </Link>
                  ) : undefined
                }
              />
            ) : null}

            <Input
              id="create-project-name"
              label="Project Name"
              value={createName}
              onChange={(event) => {
                setCreateName(event.target.value);
                if (createFieldErrors.name) {
                  setCreateFieldErrors((prev) => ({ ...prev, name: undefined }));
                }
              }}
              placeholder="e.g., EU Market Expansion"
              maxLength={MAX_NAME_LENGTH}
              required
              disabled={creating}
              error={createFieldErrors.name}
              helperText={`${createName.trim().length}/${MAX_NAME_LENGTH} characters`}
            />

            <Textarea
              id="create-project-summary"
              label="Context Summary (Optional)"
              value={createSummary}
              onChange={(event) => {
                setCreateSummary(event.target.value);
                if (createFieldErrors.context_summary) {
                  setCreateFieldErrors((prev) => ({
                    ...prev,
                    context_summary: undefined,
                  }));
                }
              }}
              placeholder="Key assumptions, goals, or constraints for this project."
              rows={4}
              maxLength={MAX_SUMMARY_LENGTH}
              disabled={creating}
              error={createFieldErrors.context_summary}
              helperText={`${createSummary.length}/${MAX_SUMMARY_LENGTH} characters`}
            />

            <div className="flex flex-wrap items-center justify-end gap-2 pt-1">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={closeCreateForm}
                disabled={creating}
              >
                Cancel
              </Button>
              <Button type="submit" variant="primary" size="sm" disabled={creating}>
                {creating ? "Creating..." : "Create Project"}
              </Button>
            </div>
          </form>
        </Card>
      ) : null}

      {listError ? (
        <StateBanner
          state="failed"
          title={listError.status === 401 ? "Authentication Required" : "Unable to Load Projects"}
          description={listError.message}
          action={
            listError.status === 401 ? (
              <Link
                href="/login?next=/projects"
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
                  void (listErrorSource === "more" ? handleLoadMore() : loadFirstPage())
                }
              >
                Retry
              </Button>
            )
          }
        />
      ) : null}

      {loading ? (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
          <div className="space-y-3">
            {Array.from({ length: 4 }).map((_, index) => (
              <Card key={index} className="p-5">
                <Skeleton className="h-5 w-1/2" />
                <Skeleton className="mt-2.5 h-3.5 w-3/4" />
                <Skeleton className="mt-3 h-3 w-32" />
              </Card>
            ))}
          </div>
          <Card className="hidden p-6 lg:block">
            <Skeleton className="h-7 w-1/2" />
            <Skeleton className="mt-4 h-20 w-full" />
            <Skeleton className="mt-6 h-4 w-48" />
          </Card>
        </div>
      ) : items.length === 0 && !listError ? (
        <EmptyState
          icon={<Folder className="h-4 w-4" strokeWidth={1.5} />}
          title="No projects yet"
          description="Create your first project to organize related context summaries in one place."
          action={
            <Button type="button" variant="primary" size="sm" onClick={openCreateForm}>
              <Plus className="h-3.5 w-3.5" strokeWidth={1.75} />
              Create Project
            </Button>
          }
        />
      ) : items.length > 0 ? (
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)] lg:items-start">
          <div className="space-y-3">
            <ul className="space-y-3" aria-label="Projects list">
              {items.map((project) => {
                const isSelected = selectedId === project.id;
                return (
                  <li key={project.id}>
                    <button
                      type="button"
                      onClick={() => void selectProject(project.id)}
                      aria-pressed={isSelected}
                      className={`w-full rounded-[20px] border p-5 text-left transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25 ${
                        isSelected
                          ? "border-[#15251c]/35 bg-[#edf4ec] shadow-[0_10px_28px_rgba(21,37,28,0.08)]"
                          : "border-[#121412]/10 bg-white shadow-[0_6px_22px_rgba(18,20,18,0.03)] hover:-translate-y-0.5 hover:border-[#121412]/22 hover:shadow-[0_12px_28px_rgba(18,20,18,0.06)]"
                      }`}
                    >
                      <h2 className="truncate font-serif text-2xl font-medium leading-tight text-[#121412]">
                        {project.name}
                      </h2>
                      <p className="mt-1.5 line-clamp-2 text-[13px] leading-relaxed text-[#565c53]">
                        {project.context_summary || "No context summary added yet."}
                      </p>
                      <div className="mt-3 font-mono text-[11px] text-[#5c6259]">
                        Updated {formatTimestamp(project.updated_at)}
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>

            {hasMore ? (
              <div className="flex justify-center pt-2">
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => void handleLoadMore()}
                  disabled={loadingMore}
                >
                  {loadingMore ? "Loading..." : "Load More"}
                </Button>
              </div>
            ) : null}
          </div>

          <section aria-label="Project details" className="lg:sticky lg:top-8">
            <Card className="p-5 sm:p-6">
              {!selectedId ? (
                <div className="py-10 text-center">
                  <Folder className="mx-auto h-5 w-5 text-[#5c6259]" strokeWidth={1.75} />
                  <p className="mt-3 text-[13.5px] text-[#565c53]">
                    Select a project to view details, edit its context summary, or delete it.
                  </p>
                </div>
              ) : detailLoading ? (
                <div className="space-y-4">
                  <Skeleton className="h-7 w-2/3" />
                  <Skeleton className="h-20 w-full" />
                  <div className="grid gap-2 sm:grid-cols-2">
                    <Skeleton className="h-4 w-40" />
                    <Skeleton className="h-4 w-40" />
                  </div>
                </div>
              ) : detailError ? (
                <StateBanner
                  state="failed"
                  title={
                    detailError.status === 401
                      ? "Authentication Required"
                      : detailError.status === 404
                        ? "Project Not Found"
                        : "Unable to Load Project"
                  }
                  description={detailError.message}
                  action={
                    detailError.status === 401 ? (
                      <Link
                        href="/login?next=/projects"
                        className="inline-flex h-8 items-center rounded-full border border-[#b43c4c]/30 bg-white px-4 text-[12px] font-medium text-[#7f2330] transition-colors hover:bg-[#fff6f7]"
                      >
                        Sign In
                      </Link>
                    ) : detailError.status === 404 ? (
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        onClick={() => {
                          setSelectedId(null);
                          setDetailError(null);
                        }}
                      >
                        Dismiss
                      </Button>
                    ) : (
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        onClick={() => void selectProject(selectedId)}
                      >
                        Retry
                      </Button>
                    )
                  }
                />
              ) : selectedProject ? (
                editing ? (
                  <form onSubmit={handleSaveEdit} className="space-y-4" noValidate>
                    <div className="flex items-start justify-between gap-3 border-b border-[#121412]/10 pb-4">
                      <h2 className="font-serif text-2xl font-medium uppercase tracking-[0.01em] text-[#121412]">
                        Edit Project
                      </h2>
                      <button
                        type="button"
                        onClick={cancelEditing}
                        disabled={saving}
                        aria-label="Cancel editing"
                        className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-[#121412]/12 bg-white text-[#4a4f48] transition-colors hover:bg-[#f2f0ea] hover:text-[#121412] disabled:opacity-50"
                      >
                        <X className="h-4 w-4" strokeWidth={1.75} />
                      </button>
                    </div>

                    {editError ? (
                      <StateBanner
                        state={editError.status ? "failed" : "info"}
                        title={
                          editError.status === 401
                            ? "Authentication Required"
                            : editError.status
                              ? "Unable to Update Project"
                              : "No Changes"
                        }
                        description={editError.message}
                        action={
                          editError.status === 401 ? (
                            <Link
                              href="/login?next=/projects"
                              className="inline-flex h-8 items-center rounded-full border border-[#b43c4c]/30 bg-white px-4 text-[12px] font-medium text-[#7f2330] transition-colors hover:bg-[#fff6f7]"
                            >
                              Sign In
                            </Link>
                          ) : undefined
                        }
                      />
                    ) : null}

                    <Input
                      id="edit-project-name"
                      label="Project Name"
                      value={editName}
                      onChange={(event) => {
                        setEditName(event.target.value);
                        if (editFieldErrors.name) {
                          setEditFieldErrors((prev) => ({ ...prev, name: undefined }));
                        }
                      }}
                      maxLength={MAX_NAME_LENGTH}
                      required
                      disabled={saving}
                      error={editFieldErrors.name}
                      helperText={`${editName.trim().length}/${MAX_NAME_LENGTH} characters`}
                    />

                    <Textarea
                      id="edit-project-summary"
                      label="Context Summary (Optional)"
                      value={editSummary}
                      onChange={(event) => {
                        setEditSummary(event.target.value);
                        if (editFieldErrors.context_summary) {
                          setEditFieldErrors((prev) => ({
                            ...prev,
                            context_summary: undefined,
                          }));
                        }
                      }}
                      rows={5}
                      maxLength={MAX_SUMMARY_LENGTH}
                      disabled={saving}
                      error={editFieldErrors.context_summary}
                      helperText={`${editSummary.length}/${MAX_SUMMARY_LENGTH} characters. Clear this field to remove the summary.`}
                    />

                    <div className="flex flex-wrap items-center justify-end gap-2 pt-1">
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={cancelEditing}
                        disabled={saving}
                      >
                        Cancel
                      </Button>
                      <Button type="submit" variant="primary" size="sm" disabled={saving}>
                        {saving ? "Saving..." : "Save Changes"}
                      </Button>
                    </div>
                  </form>
                ) : (
                  <div className="space-y-5">
                    <div className="flex flex-col gap-3 border-b border-[#121412]/10 pb-4 sm:flex-row sm:items-start sm:justify-between">
                      <h2 className="min-w-0 break-words font-serif text-3xl font-medium leading-tight text-[#121412]">
                        {selectedProject.name}
                      </h2>
                      <div className="flex shrink-0 flex-wrap items-center gap-2">
                        <Button
                          type="button"
                          variant="secondary"
                          size="sm"
                          onClick={startEditing}
                          disabled={deleting}
                        >
                          <Pencil className="h-3.5 w-3.5" strokeWidth={1.75} />
                          Edit
                        </Button>
                        <button
                          ref={deleteTriggerRef}
                          type="button"
                          onClick={() => {
                            shouldRestoreDeleteFocusRef.current = true;
                            setConfirmDelete(true);
                            setDeleteError(null);
                            setNotice(null);
                          }}
                          disabled={deleting}
                          className="inline-flex items-center justify-center gap-2 rounded-full border border-[#b43c4c]/30 bg-[#fdf1f2] px-3.5 py-1.5 text-xs font-medium tracking-[0.01em] text-[#9b2c3b] whitespace-nowrap transition-all duration-200 hover:-translate-y-0.5 hover:border-[#b43c4c]/45 hover:bg-[#f9e1e4] active:translate-y-0 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#b43c4c]/35 disabled:cursor-not-allowed disabled:opacity-45"
                        >
                          <Trash2 className="h-3.5 w-3.5" strokeWidth={1.75} />
                          Delete
                        </button>
                      </div>
                    </div>

                    <div>
                      <div className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#5c6259]">
                        Context Summary
                      </div>
                      <p className="mt-2 whitespace-pre-wrap break-words text-[13.5px] leading-relaxed text-[#2c302b]">
                        {selectedProject.context_summary || "No context summary provided."}
                      </p>
                    </div>

                    <dl className="grid gap-3 border-t border-[#121412]/10 pt-4 text-[12px] sm:grid-cols-2">
                      <div>
                        <dt className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#5c6259]">
                          Created
                        </dt>
                        <dd className="mt-1 text-[#2c302b]">
                          {formatTimestamp(selectedProject.created_at)}
                        </dd>
                      </div>
                      <div>
                        <dt className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#5c6259]">
                          Last Updated
                        </dt>
                        <dd className="mt-1 text-[#2c302b]">
                          {formatTimestamp(selectedProject.updated_at)}
                        </dd>
                      </div>
                    </dl>
                  </div>
                )
              ) : null}
            </Card>
          </section>
        </div>
      ) : null}

      {confirmDelete && selectedProject ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          role="alertdialog"
          aria-modal="true"
          aria-labelledby="delete-project-title"
          aria-describedby="delete-project-description"
        >
          <button
            type="button"
            aria-label="Cancel deletion"
            disabled={deleting}
            onClick={() => {
              if (!deleting) {
                setConfirmDelete(false);
                setDeleteError(null);
              }
            }}
            className="absolute inset-0 bg-[#121412]/45 backdrop-blur-[2px]"
          />
          <Card className="relative z-10 w-full max-w-md space-y-4 rounded-[24px] border-[#121412]/12 bg-white p-6 shadow-2xl">
            <h2
              id="delete-project-title"
              className="font-serif text-2xl font-medium uppercase tracking-[0.01em] text-[#121412]"
            >
              Delete Project
            </h2>
            <p
              id="delete-project-description"
              className="text-[13.5px] leading-relaxed text-[#4e544b]"
            >
              Are you sure you want to delete{" "}
              <span className="font-semibold text-[#121412]">{selectedProject.name}</span>?
              Deleting a project detaches any linked analyses, but does not delete the
              analyses themselves.
            </p>
            {deleteError ? (
              <StateBanner
                state="failed"
                title={
                  deleteError.status === 401
                    ? "Authentication Required"
                    : "Unable to Delete Project"
                }
                description={deleteError.message}
                action={
                  deleteError.status === 401 ? (
                    <Link
                      href="/login?next=/projects"
                      className="inline-flex h-8 items-center rounded-full border border-[#b43c4c]/30 bg-white px-4 text-[12px] font-medium text-[#7f2330] transition-colors hover:bg-[#fff6f7]"
                    >
                      Sign In
                    </Link>
                  ) : undefined
                }
              />
            ) : null}
            <div className="flex flex-wrap items-center justify-end gap-2 pt-2">
              <button
                ref={cancelDeleteButtonRef}
                type="button"
                onClick={() => {
                  shouldRestoreDeleteFocusRef.current = true;
                  setConfirmDelete(false);
                  setDeleteError(null);
                }}
                disabled={deleting}
                className="inline-flex items-center justify-center gap-2 rounded-full px-3.5 py-1.5 text-xs font-medium tracking-[0.01em] text-[#4a4f48] whitespace-nowrap transition-colors hover:bg-[#121412]/[0.05] hover:text-[#121412] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25 disabled:cursor-not-allowed disabled:opacity-45"
              >
                Cancel
              </button>
              <Button
                type="button"
                variant="danger"
                size="sm"
                onClick={() => void handleConfirmDelete()}
                disabled={deleting}
              >
                {deleting ? "Deleting..." : "Confirm Delete"}
              </Button>
            </div>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
