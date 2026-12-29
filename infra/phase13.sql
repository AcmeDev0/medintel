-- Separate from mi_review. The owner can invite a second account to review
-- a route, never the private files or research project.
create table public.mi_evidence (
 project uuid not null references public.mi_projects(id) on delete cascade,
 slot text not null check(slot ~ '^[a-z]{2,32}$'),
 envelope text not null check(length(envelope) between 80 and 710000),
 created timestamptz not null default now(),
 primary key(project,slot)
);
alter table public.mi_evidence enable row level security;
revoke all on public.mi_evidence from public,anon,authenticated;
grant select,insert(project,slot,envelope),delete on public.mi_evidence to authenticated;
create policy project_files on public.mi_evidence for all to authenticated
 using(exists(select 1 from public.mi_projects p where p.id=project and p.owner_id=(select auth.uid())))
 with check(exists(select 1 from public.mi_projects p where p.id=project and p.owner_id=(select auth.uid())));

create function mi_lab.limit_files() returns trigger language plpgsql security definer set search_path='' as $$
begin
 if not exists(select from public.mi_projects p where p.id=new.project and p.owner_id=auth.uid()) then
   raise exception 'Invalid project';
 end if;
 perform pg_advisory_xact_lock(130013);
 if (select count(*) from public.mi_evidence)>=48 or
    (select count(*) from public.mi_evidence f join public.mi_projects p on p.id=f.project where p.owner_id=auth.uid())>=10 then
    raise exception 'Beta file capacity reached';
 end if;
 return new;
end $$;
revoke all on function mi_lab.limit_files() from public,anon,authenticated;
create trigger evidence_limit before insert on public.mi_evidence for each row execute function mi_lab.limit_files();

create table mi_lab.route_reviews(
 project uuid primary key references public.mi_projects(id) on delete cascade,
 digest bytea unique not null,
 snapshot jsonb not null,
 expires timestamptz not null default now()+interval '14 days',
 reviewer uuid references auth.users(id) on delete set null,
 verdict text check(verdict in ('revise','unclear','supported')),
 rationale text,
 decided timestamptz
);
alter table mi_lab.route_reviews enable row level security;
revoke all on mi_lab.route_reviews from public,anon,authenticated;
create function mi_lab.route_review(op text,pid uuid,code text,decision text,note text)
returns jsonb language plpgsql security definer set search_path='' as $$
declare
 who uuid:=auth.uid();
 token text;
 rec mi_lab.route_reviews;
 profile jsonb;
 snapshot jsonb;
 version text;
begin
 if who is null or (auth.jwt()->'app_metadata'->>'mi_lab') is distinct from 'researcher' then
   raise exception 'Workspace account required';
 end if;
 if op in ('invite','status','revoke') then
   select state#>'{manufacturing,profile}',state#>>'{manufacturing,version}' into profile,version
     from public.mi_projects where id=pid and owner_id=who;
   if not found then raise exception 'Invalid project'; end if;
   if op='revoke' then
     delete from mi_lab.route_reviews where project=pid;
     return '{}'::jsonb;
   end if;
   snapshot=jsonb_build_object('version',version,'profile',jsonb_build_object(
    'product',profile->>'product','site',profile->>'site','claims',profile->>'claims',
    'son',profile->>'son','radio',profile->>'radio','zone',profile->>'zone'));
   if op='status' then
     select * into rec from mi_lab.route_reviews where project=pid;
     if not found then return '{}'::jsonb; end if;
     return jsonb_build_object('current',rec.snapshot=snapshot,'expires',rec.expires,
       'verdict',rec.verdict,'note',rec.rationale,'decided',rec.decided);
   end if;
   if profile->>'product' is null or version is null or length(snapshot::text)>600 then raise exception 'Save profile first'; end if;
   token=encode(extensions.gen_random_bytes(32),'hex');
   insert into mi_lab.route_reviews(project,digest,snapshot) values(pid,extensions.digest(token,'sha256'),snapshot);
   return jsonb_build_object('code',token);
 end if;
 if code is null or length(code)<>64 then raise exception 'Invalid code'; end if;
 select r.* into rec from mi_lab.route_reviews r join public.mi_projects p on p.id=r.project
   where r.digest=extensions.digest(code,'sha256') and p.owner_id<>who and r.expires>now() and r.decided is null
   for update of r;
 if not found then raise exception 'Unavailable'; end if;
 if op='read' then return rec.snapshot; end if;
 if op='submit' and decision in ('revise','unclear','supported') and length(trim(note)) between 15 and 1500 then
    update mi_lab.route_reviews set reviewer=who,verdict=decision,rationale=trim(note),decided=now() where project=rec.project;
    return '{"recorded":true}'::jsonb;
 end if;
 raise exception 'Invalid response';
end $$;
revoke all on function mi_lab.route_review(text,uuid,text,text,text) from public,anon;
grant execute on function mi_lab.route_review(text,uuid,text,text,text) to authenticated;
create function public.mi_route_review(op text,pid uuid default null,code text default null,decision text default null,note text default null)
returns jsonb language sql security invoker set search_path='' as $$
 select mi_lab.route_review(op,pid,code,decision,note)
$$;
revoke all on function public.mi_route_review(text,uuid,text,text,text) from public,anon;
grant execute on function public.mi_route_review(text,uuid,text,text,text) to authenticated;
notify pgrst,'reload schema';
