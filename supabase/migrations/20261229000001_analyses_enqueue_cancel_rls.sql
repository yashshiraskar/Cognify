-- =============================================================================
-- Cognify Migration: Narrowly Scoped Enqueue & Cancellation RLS Policies
-- REVIEW REQUIRED BEFORE APPLYING TO ANY LIVE SUPABASE/POSTGRESQL DATABASE.
-- Does not modify 20261228000001_initial_schema.sql.
-- =============================================================================

create policy analyses_owner_insert_queued on public.analyses
  for insert
  with check (
    user_id = auth.uid()
    and status = 'queued'
    and degraded = false
    and attempt = 0
    and error_code is null
    and started_at is null
    and completed_at is null
    and heartbeat_at is null
  );

create policy analyses_owner_cancel on public.analyses
  for update
  using (
    user_id = auth.uid()
    and status in ('draft', 'queued', 'running')
  )
  with check (
    user_id = auth.uid()
    and status = 'cancelled'
  );

create or replace function public.enforce_owner_cancel_columns()
returns trigger
language plpgsql
as $$
begin
  if current_user = 'authenticated' then
    if new.status <> 'cancelled' then
      raise exception 'Authenticated role may only transition analysis status to cancelled.';
    end if;

    if new.id is distinct from old.id
      or new.user_id is distinct from old.user_id
      or new.project_id is distinct from old.project_id
      or new.title is distinct from old.title
      or new.question is distinct from old.question
      or new.category is distinct from old.category
      or new.context is distinct from old.context
      or new.depth is distinct from old.depth
      or new.agents is distinct from old.agents
      or new.degraded is distinct from old.degraded
      or new.is_saved is distinct from old.is_saved
      or new.attempt is distinct from old.attempt
      or new.heartbeat_at is distinct from old.heartbeat_at
      or new.started_at is distinct from old.started_at
      or new.completed_at is distinct from old.completed_at
      or new.error_code is distinct from old.error_code
      or new.idempotency_key is distinct from old.idempotency_key
      or new.created_at is distinct from old.created_at
    then
      raise exception 'Authenticated cancellation cannot modify protected analysis columns.';
    end if;
  end if;

  new.updated_at := now();
  return new;
end;
$$;

drop trigger if exists trg_analyses_owner_cancel_columns on public.analyses;
create trigger trg_analyses_owner_cancel_columns
  before update on public.analyses
  for each row
  execute function public.enforce_owner_cancel_columns();
