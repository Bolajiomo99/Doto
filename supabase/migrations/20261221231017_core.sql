-- Doto core: profiles, lists, items and support messages.
-- Every table has row level security. The app always connects with the
-- signed-in person's own token, so these rules apply to every request.

create schema if not exists private;
revoke all on schema private from public, anon;
grant usage on schema private to authenticated;

-- New tables get no access by default. Each grant below is on purpose.
alter default privileges for role postgres in schema public
  revoke all on tables from anon, authenticated;
alter default privileges for role postgres in schema public
  revoke execute on functions from public, anon, authenticated;

-- Profiles ------------------------------------------------------------------

create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  name text not null check (char_length(btrim(name)) between 1 and 80),
  created_at timestamptz not null default now()
);

alter table public.profiles enable row level security;

create policy "People read their own profile" on public.profiles
  for select to authenticated using ((select auth.uid()) = id);
create policy "People change their own profile" on public.profiles
  for update to authenticated
  using ((select auth.uid()) = id) with check ((select auth.uid()) = id);

grant select on public.profiles to authenticated;
grant update (name) on public.profiles to authenticated;

-- Every new account gets a profile. The name typed at sign-up is only a label.
create function private.create_profile() returns trigger
  language plpgsql security definer set search_path = '' as $$
begin
  insert into public.profiles (id, name)
  values (
    new.id,
    coalesce(
      nullif(btrim(left(btrim(new.raw_user_meta_data ->> 'name'), 80)), ''),
      nullif(left(split_part(new.email, '@', 1), 80), ''),
      'You'
    )
  );
  return new;
end;
$$;
revoke all on function private.create_profile() from public, anon, authenticated;

create trigger create_profile_after_signup
  after insert on auth.users
  for each row execute function private.create_profile();

-- Lists ---------------------------------------------------------------------

create table public.lists (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  name text not null check (char_length(btrim(name)) between 1 and 80),
  icon text not null default 'list-todo' check (icon ~ '^[a-z0-9-]{1,40}$'),
  -- The real clock, so lists made together keep their order.
  created_at timestamptz not null default clock_timestamp(),
  -- Lets items point at a list and its owner together.
  unique (id, user_id)
);

create unique index lists_one_name_per_person on public.lists (user_id, lower(btrim(name)));

alter table public.lists enable row level security;

create policy "Owners read their lists" on public.lists
  for select to authenticated using ((select auth.uid()) = user_id);
create policy "Owners create lists" on public.lists
  for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "Owners change their lists" on public.lists
  for update to authenticated
  using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "Owners delete their lists" on public.lists
  for delete to authenticated using ((select auth.uid()) = user_id);

grant select, delete on public.lists to authenticated;
grant insert (name, icon) on public.lists to authenticated;
grant update (name, icon) on public.lists to authenticated;

-- Items ---------------------------------------------------------------------

create table public.items (
  id uuid primary key default gen_random_uuid(),
  list_id uuid not null,
  user_id uuid not null default auth.uid(),
  text text not null check (char_length(btrim(text)) between 1 and 500),
  is_done boolean not null default false,
  done_at timestamptz,
  created_at timestamptz not null default now(),
  -- An item can never sit in a list that belongs to someone else.
  foreign key (list_id, user_id) references public.lists (id, user_id) on delete cascade
);

create index items_by_list on public.items (list_id, user_id);
create index items_by_owner on public.items (user_id);

alter table public.items enable row level security;

create policy "Owners read their items" on public.items
  for select to authenticated using ((select auth.uid()) = user_id);
create policy "Owners add items" on public.items
  for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "Owners change their items" on public.items
  for update to authenticated
  using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "Owners delete their items" on public.items
  for delete to authenticated using ((select auth.uid()) = user_id);

grant select, delete on public.items to authenticated;
grant insert (list_id, text) on public.items to authenticated;
grant update (text, is_done) on public.items to authenticated;

create function private.stamp_done() returns trigger
  language plpgsql set search_path = '' as $$
begin
  if new.is_done and not old.is_done then
    new.done_at := now();
  elsif not new.is_done then
    new.done_at := null;
  end if;
  return new;
end;
$$;
revoke all on function private.stamp_done() from public, anon, authenticated;

create trigger stamp_done before update on public.items
  for each row execute function private.stamp_done();

-- Lists with their counts. Counted from the items each time, so never stale.
create view public.list_summaries with (security_invoker = true) as
  select l.id, l.name, l.icon, l.created_at,
    count(i.id)::int as total_count,
    (count(i.id) filter (where not i.is_done))::int as open_count
  from public.lists l
  left join public.items i on i.list_id = l.id
  group by l.id;

grant select on public.list_summaries to authenticated;

-- Support messages: anyone can send one, nobody can read them through the API.

create table public.support_messages (
  id uuid primary key default gen_random_uuid(),
  email text not null check (char_length(email) between 3 and 254 and email like '%_@_%'),
  topic text not null check (char_length(btrim(topic)) between 1 and 80),
  message text not null check (char_length(btrim(message)) between 1 and 4000),
  created_at timestamptz not null default now()
);

alter table public.support_messages enable row level security;

create policy "Anyone can send a support message" on public.support_messages
  for insert to anon, authenticated with check (true);

grant insert (email, topic, message) on public.support_messages to anon, authenticated;

-- Deleting an account --------------------------------------------------------

-- Removes the caller's own account. Profile, lists and items go with it.
create function private.delete_my_account() returns void
  language plpgsql security definer set search_path = '' as $$
declare
  me uuid := auth.uid();
begin
  if me is null then
    raise exception 'Not signed in' using errcode = '42501';
  end if;
  delete from auth.users where id = me;
end;
$$;
revoke all on function private.delete_my_account() from public, anon;
grant execute on function private.delete_my_account() to authenticated;

create function public.delete_my_account() returns void
  language sql security invoker set search_path = '' as $$
  select private.delete_my_account();
$$;
revoke all on function public.delete_my_account() from public, anon;
grant execute on function public.delete_my_account() to authenticated;
