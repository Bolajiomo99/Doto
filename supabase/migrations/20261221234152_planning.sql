-- Due dates and an order people choose themselves.

alter table public.items
  add column due_on date,
  -- New tasks go last: the clock is always larger than anything already there.
  add column position bigint not null
    default (extract(epoch from clock_timestamp()) * 1000000)::bigint;

update public.items set position = (extract(epoch from created_at) * 1000000)::bigint;

create index items_by_due_date on public.items (user_id, due_on)
  where due_on is not null and not is_done;

grant insert (due_on, position) on public.items to authenticated;
grant update (due_on, position) on public.items to authenticated;

-- Puts the given items of one list in the given order. They share out the
-- positions they already had, so items left out stay where they are. Runs as
-- the caller, so row level security still decides which items can change.
create function public.reorder_items(in_list uuid, ids uuid[]) returns void
  language sql security invoker set search_path = '' as $$
  with wanted as (
    select i.id, row_number() over (order by w.place) as place
    from unnest(ids) with ordinality as w (id, place)
    join public.items i on i.id = w.id and i.list_id = in_list
  ), slots as (
    select i.position, row_number() over (order by i.position, i.id) as place
    from public.items i join wanted w on w.id = i.id
  )
  update public.items i set position = s.position
  from wanted w join slots s using (place)
  where i.id = w.id;
$$;
revoke all on function public.reorder_items(uuid, uuid[]) from public, anon;
grant execute on function public.reorder_items(uuid, uuid[]) to authenticated;
