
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
