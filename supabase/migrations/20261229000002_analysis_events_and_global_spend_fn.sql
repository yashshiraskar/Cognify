create or replace function public.get_global_daily_spend_state()
returns table (
  recorded_spend_usd numeric,
  inflight_count bigint
)
language sql
stable
security definer
set search_path = ''
as $$
  select
    coalesce(
      (
        select pg_catalog.sum(u.cost_usd)
        from public.usage_records u
        where u.created_at >= pg_catalog.date_trunc('day', pg_catalog.now() at time zone 'UTC') at time zone 'UTC'
      ),
      0
    )::numeric as recorded_spend_usd,
    (
      select pg_catalog.count(*)::bigint
      from public.analyses a
      where a.status in ('queued', 'running')
    ) as inflight_count;
$$;

revoke all on function public.get_global_daily_spend_state() from public, anon;
grant execute on function public.get_global_daily_spend_state() to authenticated;

create or replace function public.emit_analysis_queued_event()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if new.status = 'queued' then
    insert into public.analysis_events (analysis_id, seq, type, payload)
    values (new.id, 1, 'run.status', '{"status":"queued"}'::jsonb)
    on conflict (analysis_id, seq) do nothing;
  end if;
  return new;
end;
$$;

revoke all on function public.emit_analysis_queued_event() from public, anon, authenticated;

drop trigger if exists trg_analyses_emit_queued_event on public.analyses;
create trigger trg_analyses_emit_queued_event
  after insert on public.analyses
  for each row
  execute function public.emit_analysis_queued_event();

create or replace function public.emit_analysis_cancelled_event()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  next_seq integer;
begin
  if old.status is distinct from 'cancelled' and new.status = 'cancelled' then
    select coalesce(pg_catalog.max(e.seq), 0) + 1
      into next_seq
    from public.analysis_events e
    where e.analysis_id = new.id;

    insert into public.analysis_events (analysis_id, seq, type, payload)
    values (new.id, next_seq, 'run.status', '{"status":"cancelled"}'::jsonb);
  end if;
  return new;
end;
$$;

revoke all on function public.emit_analysis_cancelled_event() from public, anon, authenticated;

drop trigger if exists trg_analyses_emit_cancelled_event on public.analyses;
create trigger trg_analyses_emit_cancelled_event
  after update on public.analyses
  for each row
  execute function public.emit_analysis_cancelled_event();
