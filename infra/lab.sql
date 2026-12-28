-- Researcher enrollment is separate from the blinded reviewer pilot.
create table mi_lab.invites (
  digest text primary key check (length(digest)=64),
  expires timestamptz not null default now()+interval '90 days',
  claimed timestamptz
);
alter table mi_lab.invites enable row level security;
revoke all on mi_lab.invites from anon, authenticated, public;

create function public.mi_claim(d text) returns boolean
language plpgsql security invoker set search_path='' as $$
begin
  update mi_lab.invites set claimed=now() where digest=d and claimed is null and expires>now();
  return found;
end $$;
revoke all on function public.mi_claim(text) from public, anon, authenticated;
grant usage on schema mi_lab to service_role;
grant select,update on mi_lab.invites to service_role;
grant execute on function public.mi_claim(text) to service_role;

create table public.mi_projects (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  name text not null check (length(trim(name)) between 1 and 120),
  state jsonb not null default '{}' check (jsonb_typeof(state)='object' and octet_length(state::text)<=524288),
  revision int not null default 1,
  updated_at timestamptz not null default now()
);
create index mi_project_owner on public.mi_projects(owner_id,updated_at desc);
alter table public.mi_projects enable row level security;
revoke all on public.mi_projects from public, anon, authenticated;
grant select,delete,insert(name),update(name,state) on public.mi_projects to authenticated;
create policy own_research on public.mi_projects for all to authenticated
 using (owner_id=(select auth.uid()) and (select auth.jwt()->'app_metadata'->>'mi_lab')='researcher')
 with check (owner_id=(select auth.uid()) and (select auth.jwt()->'app_metadata'->>'mi_lab')='researcher');

create function mi_lab.revise() returns trigger language plpgsql set search_path='' as $$
begin
 if tg_op='INSERT' then
    perform pg_advisory_xact_lock(hashtext(new.owner_id::text));
    if (select count(*) from public.mi_projects where owner_id=new.owner_id)>=12 then
      raise exception 'Project limit reached';
    end if;
 else
    new.revision=old.revision+1;
 end if;
 new.updated_at=clock_timestamp();
 return new;
end $$;
create trigger revise before insert or update on public.mi_projects for each row execute function mi_lab.revise();

-- The index is shared, but scoped retrieval always starts with project ownership.
-- Add keywords to papers before loading beta/terms.json keyed by PMCID.
alter table mi_lab.papers add column if not exists keywords text not null default '';

create or replace function mi_lab.retrieve(pid uuid, embedding text, keywords text[], scope text[])
returns jsonb language plpgsql stable security definer set search_path='' as $$
declare q extensions.halfvec(384); answer jsonb; seeds text[];
begin
 if (auth.jwt()->'app_metadata'->>'mi_lab') is distinct from 'researcher' or not exists(
   select 1 from public.mi_projects where id=pid and owner_id=auth.uid()
 ) then raise exception 'Project unavailable' using errcode='42501'; end if;
 if scope is null or cardinality(scope)>100 or keywords is null or cardinality(keywords)>12 or
    octet_length(embedding)>16000 or octet_length(keywords::text)>600 or
    exists(select 1 from unnest($3) k where k is null or k !~ '^[[:alnum:]]{2,48}$') then
   raise exception 'Invalid search';
 end if;
 select array_agg(id) into seeds from (
   select p.id,count(*) as matches, sum((strpos(lower(p.title),w)>0)::int) as in_title
   from mi_lab.papers p cross join unnest($3) w
   where (cardinality(scope)=0 or p.id=any(scope))
     and strpos(lower(p.title||' '||p.keywords||' '||p.id),w)>0
   group by p.id order by matches desc,in_title desc,p.id limit 16
 ) t;
 if embedding is null then
   -- Pseudo-relevance feedback for browsers without local model support.
   select extensions.avg(v.embedding::extensions.vector)::extensions.halfvec(384) into q
   from mi_lab.passages v where paper=any(seeds[1:5]) and ordinal<=3;
   if q is null then return '[]'::jsonb; end if;
 else
   q:=embedding::extensions.halfvec(384);
   if extensions.vector_norm(q::extensions.vector)=0 then raise exception 'Missing vector'; end if;
 end if;
 with nearest as materialized (
  select v.paper,v.ordinal
  from mi_lab.passages v where cardinality(scope)=0 or v.paper=any(scope)
  order by v.embedding operator(extensions.<=>) q limit 100
 ), pool as (
  select paper,ordinal from nearest union
  select paper,ordinal from mi_lab.passages where paper=any(seeds)
 ), scored as materialized (
  select v.paper,v.ordinal,v.section,v.body,p.title,p.rights,p.year,p.domain,
    1-(v.embedding operator(extensions.<=>) q) as similarity,
    (select count(*) from unnest($3) w where strpos(lower(v.body),w)>0) as hits,
    (select count(*) from unnest($3) w where strpos(lower(p.title),w)>0) as title_hits
  from pool join mi_lab.passages v using(paper,ordinal) join mi_lab.papers p on p.id=v.paper
 ), ranked as (
  select s.*,row_number() over(partition by paper order by similarity+hits*.13 desc,ordinal) pos
  from scored s
 )
 select coalesce(jsonb_agg(to_jsonb(t)),'[]'::jsonb) into answer from
 (select paper,ordinal,section,body,title,rights,year,domain,similarity,hits,title_hits
 from ranked where pos<=2 order by similarity+hits*.13+title_hits*.07 desc,paper,ordinal limit 12) t;
 return answer;
end $$;
revoke all on function mi_lab.retrieve(uuid,text,text[],text[]) from public,anon;
grant usage on schema mi_lab to authenticated;
grant execute on function mi_lab.retrieve(uuid,text,text[],text[]) to authenticated;
create function public.mi_search(pid uuid, embedding text, keywords text[], scope text[])
returns jsonb language sql stable security invoker set search_path='' as $$
 select mi_lab.retrieve(pid,embedding,keywords,scope);
$$;
revoke all on function public.mi_search(uuid,text,text[],text[]) from public,anon;
grant execute on function public.mi_search(uuid,text,text[],text[]) to authenticated;
notify pgrst,'reload schema';
