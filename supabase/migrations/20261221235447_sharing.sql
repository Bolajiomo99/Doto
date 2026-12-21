-- Sharing a list. The owner makes an invitation, passes the link on, and the
-- person it is for joins as someone who can edit or only view.
--
-- A task still belongs to the owner of its list, whoever typed it, so tasks
-- stay when a person leaves and go when the owner deletes the list.

create table public.list_members (
  list_id uuid not null references public.lists (id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  can_edit boolean not null default false,
  joined_at timestamptz not null default now(),
  primary key (list_id, user_id)
);
create index list_members_by_person on public.list_members (user_id);

create table public.list_invites (
  id uuid primary key default gen_random_uuid(),
  list_id uuid not null references public.lists (id) on delete cascade,
  email text not null
    check (char_length(email) between 3 and 254 and email like '%_@_%' and email = lower(email)),
  can_edit boolean not null default false,
  -- Only a fingerprint of the link is kept, so the table cannot be used to join.
  token_hash text not null unique check (token_hash ~ '^[0-9a-f]{64}$'),
  created_at timestamptz not null default now(),
  expires_at timestamptz not null default now() + interval '7 days',
  unique (list_id, email)
);

alter table public.list_members enable row level security;
alter table public.list_invites enable row level security;

-- Who may do what -------------------------------------------------------------

-- Lists other people share with the caller. It reads the table directly
-- because a rule on lists that read a table whose rule reads lists would loop.
create function private.shared_lists(to_edit boolean default false) returns setof uuid
  language sql stable security definer set search_path = '' as $$
  select list_id from public.list_members
  where user_id = (select auth.uid()) and (can_edit or not to_edit);
$$;
revoke all on function private.shared_lists(boolean) from public, anon;
grant execute on function private.shared_lists(boolean) to authenticated;

create function private.owners_sharing_with_me() returns setof uuid
  language sql stable security definer set search_path = '' as $$
  select l.user_id from public.list_members m
  join public.lists l on l.id = m.list_id
  where m.user_id = (select auth.uid());
$$;
revoke all on function private.owners_sharing_with_me() from public, anon;
grant execute on function private.owners_sharing_with_me() to authenticated;

create policy "Owners and members see who is on a list" on public.list_members
  for select to authenticated using (
    (select auth.uid()) = user_id
    or list_id in (select id from public.lists where user_id = (select auth.uid()))
  );
create policy "Owners change what a member can do" on public.list_members
  for update to authenticated
  using (list_id in (select id from public.lists where user_id = (select auth.uid())))
  with check (list_id in (select id from public.lists where user_id = (select auth.uid())));
create policy "Owners remove members, and members leave" on public.list_members
  for delete to authenticated using (
    (select auth.uid()) = user_id
    or list_id in (select id from public.lists where user_id = (select auth.uid()))
  );
-- Nobody can add a member directly. That only happens through an invitation.
grant select, delete on public.list_members to authenticated;
grant update (can_edit) on public.list_members to authenticated;

create policy "Owners see invitations" on public.list_invites
  for select to authenticated
  using (list_id in (select id from public.lists where user_id = (select auth.uid())));
create policy "Owners invite people" on public.list_invites
  for insert to authenticated
  with check (list_id in (select id from public.lists where user_id = (select auth.uid())));
create policy "Owners cancel invitations" on public.list_invites
  for delete to authenticated
  using (list_id in (select id from public.lists where user_id = (select auth.uid())));
grant select (id, list_id, email, can_edit, created_at, expires_at)
  on public.list_invites to authenticated;
grant insert (list_id, email, can_edit, token_hash) on public.list_invites to authenticated;
grant delete on public.list_invites to authenticated;

drop policy "Owners read their lists" on public.lists;
create policy "Owners and members read a list" on public.lists
  for select to authenticated using (
    (select auth.uid()) = user_id or id in (select private.shared_lists())
  );

drop policy "People read their own profile" on public.profiles;
create policy "People read their own profile and the owners sharing with them" on public.profiles
  for select to authenticated using (
    (select auth.uid()) = id or id in (select private.owners_sharing_with_me())
  );

drop policy "Owners read their items" on public.items;
create policy "Owners and members read items" on public.items
  for select to authenticated using (
    (select auth.uid()) = user_id or list_id in (select private.shared_lists())
  );
drop policy "Owners add items" on public.items;
create policy "Owners and editors add items" on public.items
  for insert to authenticated with check (
    (select auth.uid()) = user_id or list_id in (select private.shared_lists(true))
  );
drop policy "Owners change their items" on public.items;
create policy "Owners and editors change items" on public.items
  for update to authenticated
  using ((select auth.uid()) = user_id or list_id in (select private.shared_lists(true)))
  with check ((select auth.uid()) = user_id or list_id in (select private.shared_lists(true)));
drop policy "Owners delete their items" on public.items;
create policy "Owners and editors delete items" on public.items
  for delete to authenticated using (
    (select auth.uid()) = user_id or list_id in (select private.shared_lists(true))
  );

-- A new task is given to the owner of its list. It runs as the caller, so a
-- list they cannot see is never found and the rules above refuse the task.
create function private.give_item_to_list_owner() returns trigger
  language plpgsql set search_path = '' as $$
begin
  new.user_id := coalesce(
    (select l.user_id from public.lists l where l.id = new.list_id), new.user_id
  );
  return new;
end;
$$;
revoke all on function private.give_item_to_list_owner() from public, anon, authenticated;

create trigger give_item_to_list_owner before insert on public.items
  for each row execute function private.give_item_to_list_owner();

-- The summary now says whose list it is and what the caller can do with it.
create or replace view public.list_summaries with (security_invoker = true) as
  select l.id, l.name, l.icon, l.created_at,
    count(i.id)::int as total_count,
    (count(i.id) filter (where not i.is_done))::int as open_count,
    l.user_id = (select auth.uid()) as is_mine,
    l.user_id = (select auth.uid())
      or l.id in (select private.shared_lists(true)) as can_edit,
    (select p.name from public.profiles p where p.id = l.user_id) as owner_name,
    (select count(*) from public.list_members m where m.list_id = l.id)::int as member_count
  from public.lists l
  left join public.items i on i.list_id = l.id
  group by l.id;

-- People on a list ------------------------------------------------------------

-- The owner sees everyone. A member sees the owner and themselves.
create function private.list_people(in_list uuid)
  returns table (user_id uuid, name text, email text, can_edit boolean, is_owner boolean)
  language sql stable security definer set search_path = '' as $$
  with here as (
    select l.id, l.user_id as owner from public.lists l
    where l.id = in_list and (
      l.user_id = (select auth.uid()) or l.id in (select private.shared_lists())
    )
  ), people as (
    select h.owner as person, true as can_edit, true as is_owner, null::timestamptz as joined_at
    from here h
    union all
    select m.user_id, m.can_edit, false, m.joined_at
    from public.list_members m join here h on h.id = m.list_id
    where (select auth.uid()) in (h.owner, m.user_id)
  )
  select p.person, f.name, u.email::text, p.can_edit, p.is_owner
  from people p
  join public.profiles f on f.id = p.person
  join auth.users u on u.id = p.person
  order by p.is_owner desc, p.joined_at, p.person;
$$;
revoke all on function private.list_people(uuid) from public, anon;
grant execute on function private.list_people(uuid) to authenticated;

create function public.list_people(in_list uuid)
  returns table (user_id uuid, name text, email text, can_edit boolean, is_owner boolean)
  language sql stable security invoker set search_path = '' as $$
  select * from private.list_people(in_list);
$$;
revoke all on function public.list_people(uuid) from public, anon;
grant execute on function public.list_people(uuid) to authenticated;

-- Using an invitation -----------------------------------------------------------

-- What the link is for. Someone it is not for learns only that.
create function private.open_invite(in_hash text)
  returns table (state text, list_id uuid, list_name text, owner_name text, can_edit boolean)
  language sql stable security definer set search_path = '' as $$
  with found as (
    select l.id, l.name, p.name as owner, i.can_edit,
      case
        when l.user_id = (select auth.uid()) then 'mine'
        when i.email = (select lower(u.email) from auth.users u where u.id = (select auth.uid()))
          then 'ready'
        else 'someone-else'
      end as state
    from public.list_invites i
    join public.lists l on l.id = i.list_id
    join public.profiles p on p.id = l.user_id
    where i.token_hash = in_hash and i.expires_at > now() and (select auth.uid()) is not null
  )
  select f.state,
    case when f.state <> 'someone-else' then f.id end,
    case when f.state <> 'someone-else' then f.name end,
    case when f.state <> 'someone-else' then f.owner end,
    case when f.state <> 'someone-else' then f.can_edit end
  from found f;
$$;
revoke all on function private.open_invite(text) from public, anon;
grant execute on function private.open_invite(text) to authenticated;

create function public.open_invite(in_hash text)
  returns table (state text, list_id uuid, list_name text, owner_name text, can_edit boolean)
  language sql stable security invoker set search_path = '' as $$
  select * from private.open_invite(in_hash);
$$;
revoke all on function public.open_invite(text) from public, anon;
grant execute on function public.open_invite(text) to authenticated;

-- Uses up the invitation. Gives back the list joined, or nothing.
create function private.answer_invite(in_hash text, accept boolean) returns uuid
  language plpgsql security definer set search_path = '' as $$
declare
  me uuid := auth.uid();
  invite public.list_invites;
begin
  delete from public.list_invites i
    using auth.users u, public.lists l
    where i.token_hash = in_hash and i.expires_at > now()
      and u.id = me and lower(u.email) = i.email
      and l.id = i.list_id and l.user_id <> me
    returning i.* into invite;
  if invite.id is null then
    return null;
  end if;
  if accept then
    insert into public.list_members (list_id, user_id, can_edit)
      values (invite.list_id, me, invite.can_edit)
      on conflict on constraint list_members_pkey do update set can_edit = excluded.can_edit;
  end if;
  return invite.list_id;
end;
$$;
revoke all on function private.answer_invite(text, boolean) from public, anon;
grant execute on function private.answer_invite(text, boolean) to authenticated;

create function public.answer_invite(in_hash text, accept boolean) returns uuid
  language sql security invoker set search_path = '' as $$
  select private.answer_invite(in_hash, accept);
$$;
revoke all on function public.answer_invite(text, boolean) from public, anon;
grant execute on function public.answer_invite(text, boolean) to authenticated;

-- An invitation holds an email address, so it goes once it has expired.
do $$
begin
  if exists (select from pg_catalog.pg_extension where extname = 'pg_cron') then
    perform cron.schedule(
      'delete-expired-invitations', '37 3 * * *',
      'delete from public.list_invites where expires_at < now()'
    );
  end if;
end;
$$;
