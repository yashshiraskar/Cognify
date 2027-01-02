-- =============================================================================
-- Test-Only Supabase Compatibility Bootstrap for Isolated PostgreSQL 16
-- Run BEFORE applying supabase/migrations/*.sql.
--
-- Usage (requires psql variables; never hardcode real passwords):
--   psql -v ON_ERROR_STOP=1 \
--     -v cognify_app_password="$COGNIFY_PG_APP_PASSWORD" \
--     -v cognify_worker_password="$COGNIFY_PG_WORKER_PASSWORD" \
--     -f tests/integration/postgres/00_supabase_bootstrap.sql
--
-- Must be run as the migration-owner role (e.g. `postgres`), which owns the
-- SECURITY DEFINER functions created later by the migrations.
-- =============================================================================

create extension if not exists pgcrypto;

-- Minimal auth schema & users table mirroring Supabase Auth FK target
create schema if not exists auth;

create table if not exists auth.users (
  id uuid primary key default gen_random_uuid(),
  email text unique,
  raw_user_meta_data jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

-- Minimal auth.uid() helper reading transaction-local request.jwt.claims
create or replace function auth.uid()
returns uuid
language sql
stable
as $$
  select nullif(
    nullif(
      pg_catalog.current_setting('request.jwt.claims', true),
      ''
    )::jsonb ->> 'sub',
    ''
  )::uuid;
$$;

-- Supabase-equivalent non-login roles
do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'anon') then
    create role anon nologin noinherit nosuperuser nocreatedb nocreaterole nobypassrls;
  end if;

  if not exists (select 1 from pg_roles where rolname = 'authenticated') then
    create role authenticated nologin noinherit nosuperuser nocreatedb nocreaterole nobypassrls;
  end if;

  if not exists (select 1 from pg_roles where rolname = 'cognify_app') then
    create role cognify_app login nosuperuser nocreatedb nocreaterole nobypassrls;
  end if;

  if not exists (select 1 from pg_roles where rolname = 'cognify_worker') then
    create role cognify_worker login nosuperuser nocreatedb nocreaterole nobypassrls;
  end if;
end;
$$;

-- Ensure role attributes remain strictly scoped even on re-runs
alter role anon nologin noinherit nosuperuser nocreatedb nocreaterole nobypassrls;
alter role authenticated nologin noinherit nosuperuser nocreatedb nocreaterole nobypassrls;
alter role cognify_app login nosuperuser nocreatedb nocreaterole nobypassrls;
alter role cognify_worker login nosuperuser nocreatedb nocreaterole nobypassrls;

-- Assign disposable passwords passed via psql variables
alter role cognify_app with password :'cognify_app_password';
alter role cognify_worker with password :'cognify_worker_password';

-- Allow request login role to execute `SET LOCAL ROLE authenticated`
grant authenticated to cognify_app;

-- Minimal auth schema permissions so RLS policies can call auth.uid()
revoke all on schema auth from public, anon;
grant usage on schema auth to authenticated;
revoke all on function auth.uid() from public, anon;
grant execute on function auth.uid() to authenticated;
revoke all on table auth.users from public, anon, authenticated, cognify_app, cognify_worker;
