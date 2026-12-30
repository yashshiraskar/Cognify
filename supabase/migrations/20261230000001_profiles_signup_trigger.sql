-- =============================================================================
-- Cognify Migration: Auto-Provision Profiles & User Settings on Auth Signup
-- REVIEW REQUIRED BEFORE APPLYING TO ANY LIVE SUPABASE/POSTGRESQL DATABASE.
-- Does not modify existing migrations.
--
-- Security design:
-- - Runs as SECURITY DEFINER with fixed empty `search_path = ''`.
-- - Uses fully schema-qualified table and catalog references.
-- - Derives display_name safely within the 1..80 character constraint.
-- - Duplicate-safe via ON CONFLICT DO NOTHING.
-- - Runs inside the auth.users INSERT transaction, so any failure rolls back
--   the signup atomically rather than leaving an orphan auth.users row.
-- =============================================================================

create or replace function public.handle_new_auth_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  derived_display_name text;
begin
  derived_display_name := coalesce(
    nullif(
      pg_catalog.left(
        pg_catalog.btrim(
          coalesce(
            new.raw_user_meta_data ->> 'display_name',
            new.raw_user_meta_data ->> 'full_name',
            ''
          )
        ),
        80
      ),
      ''
    ),
    nullif(
      pg_catalog.left(
        pg_catalog.btrim(pg_catalog.split_part(coalesce(new.email, ''), '@', 1)),
        80
      ),
      ''
    ),
    'Cognify User'
  );

  insert into public.profiles (id, display_name)
  values (new.id, derived_display_name)
  on conflict (id) do nothing;

  insert into public.user_settings (user_id)
  values (new.id)
  on conflict (user_id) do nothing;

  return new;
end;
$$;

revoke all on function public.handle_new_auth_user() from public, anon, authenticated;

drop trigger if exists trg_auth_users_provision_profile on auth.users;
create trigger trg_auth_users_provision_profile
  after insert on auth.users
  for each row
  execute function public.handle_new_auth_user();
