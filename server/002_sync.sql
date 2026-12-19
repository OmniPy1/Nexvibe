-- NexVibe account sync v2. Apply after the v1 schema in server/NexVibe.sql. Already installed on the managed project.
alter function public.nexvibe_health() security invoker;
alter function public.get_avatar_catalog() security invoker;
alter function public.get_member_profile_avatar_catalog() security invoker;
alter function public.get_member_profile_background_catalog() security invoker;
alter function public.get_my_member_access() security invoker;
alter function public.get_my_membership_overview() security invoker;

create or replace function nexvibe.mutate(s integer,k text,entries jsonb,erase boolean)
returns void language plpgsql security definer set search_path='' as $$
declare u uuid := nexvibe.require_slot(s); v jsonb; ident text; payload jsonb;
begin
 if jsonb_typeof(entries) is distinct from 'array' or jsonb_array_length(entries)>4000 then raise exception 'Expected an array'; end if;
 for v in select value from jsonb_array_elements(entries) loop
  payload:=v;
  if k='watch_progress' then
    ident:=case when erase then v #>> '{}' else v->>'progress_key' end;
    if erase then payload:=jsonb_build_object('progress_key',ident); end if;
  else
    if coalesce(v->>'content_id','')='' then raise exception 'Missing content ID'; end if;
    ident:=case k when 'library' then jsonb_build_array(v->>'content_id',v->>'content_type')::text
            when 'watched_items' then jsonb_build_array(v->>'content_id',v->>'season',v->>'episode')::text
            when 'calendar' then v->>'content_id' end;
    if k='watched_items' and erase then
      -- Android sends a deletion key without a type. Preserve the original type for other devices.
      payload:=v||jsonb_build_object('content_type',coalesce(
        (select data->>'content_type' from nexvibe.items
         where owner=u and slot=s and kind=k and item_key=ident),
        nullif(v->>'content_type',''),
        case when v->>'season' is not null or v->>'episode' is not null then 'series' else 'movie' end));
    end if;
  end if;
  if jsonb_typeof(payload) is distinct from 'object' then raise exception 'Invalid item'; end if;
  insert into nexvibe.items as i(owner,slot,kind,item_key,data,removed)
  values(u,s,k,ident,payload,erase) on conflict(owner,slot,kind,item_key) do update set
    data=excluded.data,removed=excluded.removed,event_id=default,updated_at=clock_timestamp()
  where (i.removed,i.data) is distinct from (excluded.removed,excluded.data)
  and (erase or i.removed or case k
    when 'watch_progress' then coalesce((excluded.data->>'last_watched')::bigint,0)>=coalesce((i.data->>'last_watched')::bigint,0)
    when 'watched_items' then coalesce((excluded.data->>'watched_at')::bigint,0)>=coalesce((i.data->>'watched_at')::bigint,0)
    when 'calendar' then coalesce((excluded.data->>'fetched_at')::bigint,0)>=coalesce((i.data->>'fetched_at')::bigint,0)
    else true end);
 end loop;
end; $$;

revoke all on function nexvibe.mutate(integer,text,jsonb,boolean) from public,anon,authenticated;
notify pgrst,'reload schema';
