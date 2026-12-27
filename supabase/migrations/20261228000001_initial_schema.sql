-- =============================================================================
-- Cognify Initial Schema Migration (Phase 1 Blueprint — Apply in Phase 3)
-- Source of truth: docs/DATABASE_SCHEMA.md
-- Every table enables Row Level Security (RLS).
-- LangGraph checkpoints live in private schema `langgraph_private` (not exposed).
-- =============================================================================

create extension if not exists pgcrypto;

create schema if not exists langgraph_private;

-- 1. profiles
create table if not exists public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  display_name text not null check (char_length(display_name) between 1 and 80),
  onboarded_at timestamptz null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 2. user_settings
create table if not exists public.user_settings (
  user_id uuid primary key references public.profiles (id) on delete cascade,
  default_depth text not null default 'standard' check (default_depth in ('quick', 'standard', 'deep')),
  default_agents text[] not null default array['planner','research','financial','strategist','devils_advocate','judge','verifier'],
  daily_limit int not null default 10 check (daily_limit >= 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 3. projects
create table if not exists public.projects (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  name text not null check (char_length(name) between 1 and 100),
  context_summary text check (context_summary is null or char_length(context_summary) <= 2000),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (id, user_id)
);
create index if not exists idx_projects_user_created on public.projects (user_id, created_at desc);

-- 4. analyses
create table if not exists public.analyses (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  project_id uuid null,
  title text not null,
  question text not null check (char_length(question) between 20 and 4000),
  category text not null check (category in ('business','product','technical','financial','career','other')),
  context jsonb not null default '{}'::jsonb,
  depth text not null check (depth in ('quick','standard','deep')),
  agents text[] not null,
  status text not null default 'draft' check (status in ('draft','queued','running','completed','failed','cancelled')),
  degraded boolean not null default false,
  is_saved boolean not null default false,
  attempt int not null default 0,
  heartbeat_at timestamptz null,
  started_at timestamptz null,
  completed_at timestamptz null,
  error_code text null,
  idempotency_key text null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint fk_analyses_project_same_user
    foreign key (project_id, user_id)
    references public.projects (id, user_id)
    on delete set null (project_id)
);
create index if not exists idx_analyses_user_created on public.analyses (user_id, created_at desc);
create index if not exists idx_analyses_status on public.analyses (status);
create unique index if not exists idx_analyses_idempotency
  on public.analyses (user_id, idempotency_key)
  where idempotency_key is not null;

-- 5. agent_executions
create table if not exists public.agent_executions (
  id uuid primary key default gen_random_uuid(),
  analysis_id uuid not null references public.analyses (id) on delete cascade,
  agent_key text not null,
  round int not null default 0,
  attempt int not null default 1,
  status text not null check (status in ('running','succeeded','failed','skipped')),
  output jsonb null,
  error_code text null,
  model text null,
  prompt_version text null,
  started_at timestamptz null,
  ended_at timestamptz null,
  created_at timestamptz not null default now(),
  unique (analysis_id, agent_key, round, attempt)
);
create index if not exists idx_agent_executions_analysis_started
  on public.agent_executions (analysis_id, started_at);

-- 6. analysis_events
create table if not exists public.analysis_events (
  id uuid primary key default gen_random_uuid(),
  analysis_id uuid not null references public.analyses (id) on delete cascade,
  seq int not null,
  type text not null,
  payload jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  unique (analysis_id, seq)
);

-- 7. decision_reports
create table if not exists public.decision_reports (
  id uuid primary key default gen_random_uuid(),
  analysis_id uuid not null unique references public.analyses (id) on delete cascade,
  content jsonb not null,
  confidence text not null check (confidence in ('low','medium','high')),
  schema_version int not null default 1,
  quality_scores jsonb null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 8. report_evidence
create table if not exists public.report_evidence (
  id uuid primary key default gen_random_uuid(),
  report_id uuid not null references public.decision_reports (id) on delete cascade,
  source_ref text not null,
  url text not null,
  title text not null,
  excerpt text not null check (char_length(excerpt) <= 1000),
  retrieved_at timestamptz not null,
  created_at timestamptz not null default now(),
  unique (report_id, source_ref)
);

-- 9. usage_records
create table if not exists public.usage_records (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  analysis_id uuid null references public.analyses (id) on delete set null,
  kind text not null check (kind in ('llm','search')),
  model text null,
  tokens_in int not null default 0,
  tokens_out int not null default 0,
  cost_usd numeric(10,6) not null default 0,
  latency_ms int not null default 0,
  created_at timestamptz not null default now()
);
create index if not exists idx_usage_records_user_created on public.usage_records (user_id, created_at desc);

-- =============================================================================
-- Enable Row Level Security (RLS) on every public table
-- Detailed write restrictions and two-user isolation tests complete in Phase 3.
-- =============================================================================
alter table public.profiles enable row level security;
alter table public.user_settings enable row level security;
alter table public.projects enable row level security;
alter table public.analyses enable row level security;
alter table public.agent_executions enable row level security;
alter table public.analysis_events enable row level security;
alter table public.decision_reports enable row level security;
alter table public.report_evidence enable row level security;
alter table public.usage_records enable row level security;

create policy profiles_owner_all on public.profiles
  for all using (id = auth.uid()) with check (id = auth.uid());

create policy user_settings_owner_select on public.user_settings
  for select using (user_id = auth.uid());

create policy projects_owner_all on public.projects
  for all using (user_id = auth.uid()) with check (user_id = auth.uid());

create policy analyses_owner_select on public.analyses
  for select using (user_id = auth.uid());

create policy analyses_owner_insert_draft on public.analyses
  for insert with check (user_id = auth.uid() and status = 'draft');

create policy analyses_owner_delete on public.analyses
  for delete using (user_id = auth.uid());

create policy agent_executions_owner_select on public.agent_executions
  for select using (
    exists (select 1 from public.analyses a where a.id = analysis_id and a.user_id = auth.uid())
  );

create policy analysis_events_owner_select on public.analysis_events
  for select using (
    exists (select 1 from public.analyses a where a.id = analysis_id and a.user_id = auth.uid())
  );

create policy decision_reports_owner_select on public.decision_reports
  for select using (
    exists (select 1 from public.analyses a where a.id = analysis_id and a.user_id = auth.uid())
  );

create policy report_evidence_owner_select on public.report_evidence
  for select using (
    exists (
      select 1
      from public.decision_reports r
      join public.analyses a on a.id = r.analysis_id
      where r.id = report_id and a.user_id = auth.uid()
    )
  );

create policy usage_records_owner_select on public.usage_records
  for select using (user_id = auth.uid());

