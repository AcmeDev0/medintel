-- Private recovery credentials. Only the authenticated account service can issue/redeem.
create table mi_lab.recovery (
  researcher uuid primary key references auth.users(id) on delete cascade,
  digest text unique not null check(digest ~ '^[0-9a-f]{64}$'),
  expires timestamptz not null default now()+interval '365 days'
);
alter table mi_lab.recovery enable row level security;
revoke all on mi_lab.recovery from public, anon, authenticated;
grant select, insert, update, delete on mi_lab.recovery to service_role;
create function public.mi_recovery(account_id uuid, secret_digest text)
returns uuid language plpgsql security invoker set search_path='' as $$
declare owner uuid;
begin
 if account_id is null then
   delete from mi_lab.recovery where digest=secret_digest and expires>now() returning researcher into owner;
   return owner;
 end if;
 insert into mi_lab.recovery(researcher,digest) values(account_id,secret_digest)
   on conflict(researcher) do update set digest=excluded.digest,expires=excluded.expires;
 return account_id;
end $$;
revoke all on function public.mi_recovery(uuid,text) from public,anon,authenticated;
grant execute on function public.mi_recovery(uuid,text) to service_role;

-- Optional usability cohort. No research content, device IDs, IPs or clinical records.
create table mi_lab.participants (
 researcher uuid primary key references auth.users(id) on delete cascade,
 joined date not null default current_date
);
create table mi_lab.milestones (
 researcher uuid references mi_lab.participants(researcher) on delete cascade,
 event_day date default current_date,
 feature text check(feature in ('visit','project','question','citation','map','proposal','regulatory')),
 primary key(researcher,event_day,feature)
);
alter table mi_lab.participants enable row level security;
alter table mi_lab.milestones enable row level security;
revoke all on mi_lab.participants,mi_lab.milestones from public,anon,authenticated;
create function mi_lab.adoption(action text)
returns boolean language plpgsql security definer set search_path='' as $$
declare who uuid:=auth.uid();
begin
 if who is null or (auth.jwt()->'app_metadata'->>'mi_lab') is distinct from 'researcher'
 then raise exception 'Researcher required' using errcode='42501'; end if;
 if action='withdraw' then
   delete from mi_lab.participants where researcher=who;
   return false;
 elsif action='join' then
   insert into mi_lab.participants(researcher) values(who) on conflict do nothing;
   action:='visit';
 end if;
 if not exists(select 1 from mi_lab.participants where researcher=who) then return false; end if;
 if action<>'status' then
   insert into mi_lab.milestones(researcher,feature) values(who,action) on conflict do nothing;
 end if;
 return true;
end $$;
revoke all on function mi_lab.adoption(text) from public,anon;
grant execute on function mi_lab.adoption(text) to authenticated;
create function public.mi_adoption(action text)
returns boolean language sql security invoker set search_path='' as $$
 select mi_lab.adoption(action)
$$;
revoke all on function public.mi_adoption(text) from public,anon;
grant execute on function public.mi_adoption(text) to authenticated;
notify pgrst,'reload schema';
