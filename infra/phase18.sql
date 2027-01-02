alter table public.mi_source_opinions alter column submitted_at set default clock_timestamp();
-- Restricted coordination for the source register. No write grants on private tables.
create table mi_lab.coordinators(account uuid primary key references auth.users on delete cascade);
create table mi_lab.reviewers(
 account uuid primary key references auth.users on delete cascade,
 display_name text not null check(length(trim(display_name)) between 2 and 80),
 specialty text not null check(length(trim(specialty)) between 2 and 100),
 reference text not null check(length(trim(reference)) between 5 and 180),
 verified_by uuid references auth.users on delete set null,
 valid_until date, person_key text unique, check(verified_by<>account));
create table mi_lab.review_sources(source_id text primary key, digest text not null, unique(source_id,digest));
insert into mi_lab.review_sources values
 ('nafdac_samd_2024','2624b4d73dc4bdeac022bf1d2cf39a4cb03295736715a9377e01cb7992f43e64'),
 ('nafdac_devices_regulations_2024','bfe79c4a3a7b28a74960916fdff98fc16d91054985ff720c4b6f52f226205cbd'),
 ('nafdac_registration_2025','ae42f8058a547b5673179cba1eabea42020f6de21c33c73e0a7eb6cd458b7a38'),
 ('ndpc_ndpa_2023','5bfb22cf7b344e92ecca9b80decf73db694a0d1000c4f42188f46e047d8df075'),
 ('ndpc_gaid_2025','e4359e90c9a11cd772f9605c797d6f36af000c58a27bfba251fa37a89824cc5a'),
 ('nafdac_imdrf_toc_transition','7e4ae96e7eddc9f2c46aa990d883a065929b113908cf8451e8e7115b6aa18d44'),
 ('nafdac_nonivd_conformity','1928895dafd14098c2a58d385e8bd8fc1573f9ba3a7ede5f32dc293bc068f3ae'),
 ('nafdac_recognized_standards','0e54eca5323e3dd0356112871c9dbcc2888d248df3ae75a2fdeb9f4c5a9c3bff'),
 ('nafdac_device_gmp_2024','b970ca801ed953555057f7d92e447ceba895589cfa67ff4cdde280e3b07100fb'),
 ('nafdac_device_surveillance','cdcd1d27a50b39ab577ed0ff4f4e0aadedd55b6b3c355c8a131d598f677188ac'),
 ('nafdac_grouping_2025','1770efb8e3326bdb1b9aeaed9c8599f179af056c3f75cb729944d0c4201bb981'),
 ('nafdac_reliance_2025','4f8a7ed4f526517504ca8ff640c150943b3bae9554e3082e76cb8249772aa6d0'),
 ('nafdac_renewal_2025','e967862564e6ba2e56757b6b9f869ecd109ae10a666f55fb1e22d5a0933f4c50'),
 ('nafdac_variations','51eccb9797627c2676f941bf9266b85322a224dde0d317525d453e6a9cf103ec'),
 ('ndpc_privacy_by_design_2025','d690a92d5617a130fea054d06fcc2aa03100ebbba8dcfda70ae1fb678eab9b5c'),
 ('pcn_devices_2026','5a64e76790cede68574aa97fb6970dd0c1d409f2dc4a116936bf0faeff8bd221'),
 ('class-za','639746848fa8da671fc612d62d241cc64add0846f77b9930f8199fb81de62f6e'),
 ('device-tz','0df544689c5e4e114a201c7d26da3ba9a110a1e85942910032a68e567e276e89'),
 ('medicine-tz','fda8286b3b64c86fea0314d4a5cab046e541c1ae91b01a6370721c938c2777ee'),
 ('medicine-gh','9905642c0d1e42d2ef83e25feee7c543d4c29be1640e48fa59e427efdee54455'),
 ('small-gh','f9b5fe60ee77e7c1008fd858fbebb653ef8315bb848d494851bc9cf5eeca5de3'),
 ('device-gh','68b4097ea595dc7b63526d9c7709a4466fe84c6b3d930dd11dc5a34021a45d1a'),
 ('device-za','4b3cdfc63c440227450bf6c6680418b7776b47331c7af7f98664dfa18c8882f8'),
 ('pcn','0b780a2ef81d02c0adaa69992ed00ec20d0227b366ea5eb7635fb2fc8a39c5c0'),
 ('pcn-licensing','356994e14a34a0216af628f116ff9be66362622481aa04d223eea01b8ea27224');
alter table public.mi_source_opinions add constraint reviewed_version
 foreign key(source_id,digest) references mi_lab.review_sources(source_id,digest);
alter table public.mi_source_opinions drop constraint frozen_packet;
create table mi_lab.panels(
 source_id text primary key references mi_lab.review_sources,
 first_id uuid not null references mi_lab.reviewers on delete cascade,
 second_id uuid not null references mi_lab.reviewers on delete cascade,
 third_id uuid not null references mi_lab.reviewers on delete cascade,
 check(first_id<>second_id and second_id<>third_id and first_id<>third_id),
 note text check(length(trim(note)) between 24 and 550),
 released_by uuid references auth.users on delete set null, released_at timestamptz);
alter table mi_lab.coordinators enable row level security;
alter table mi_lab.reviewers enable row level security;
alter table mi_lab.review_sources enable row level security;
alter table mi_lab.panels enable row level security;
revoke all on mi_lab.coordinators,mi_lab.reviewers,mi_lab.review_sources,mi_lab.panels from public,anon,authenticated;

create view mi_lab.panel_status as
 select p.*,s.digest,
 case when (select count(*) from mi_lab.reviewers r where r.account in(p.first_id,p.second_id,p.third_id)
 and r.valid_until>=current_date and r.verified_by is not null and r.person_key is not null
 and not exists(select from mi_lab.coordinators c where c.account=r.account))<>3 then 'credential hold'
 when a.decision is null or b.decision is null then 'awaiting pair'
 when a.decision=b.decision and a.decision<>'uncertain' then a.decision
 when c.decision is null or c.submitted_at<=greatest(a.submitted_at,b.submitted_at) then 'adjudication'
 else c.decision end as outcome
 from mi_lab.panels p join mi_lab.review_sources s using(source_id)
 left join public.mi_source_opinions a on a.source_id=p.source_id and a.reviewer=p.first_id
 left join public.mi_source_opinions b on b.source_id=p.source_id and b.reviewer=p.second_id
 left join public.mi_source_opinions c on c.source_id=p.source_id and c.reviewer=p.third_id;
revoke all on mi_lab.panel_status from public,anon,authenticated;

create function mi_lab.check_panel() returns trigger language plpgsql security definer set search_path='' as $$
begin
 if exists(select from mi_lab.coordinators where account=new.reviewer) then raise exception 'coordinator cannot vote'; end if;
 if exists(select from mi_lab.panel_status p where p.third_id=new.reviewer and p.source_id=new.source_id and p.outcome<>'adjudication')
   then raise exception 'adjudication not requested'; end if;
 return new;
end $$;
revoke all on function mi_lab.check_panel() from public,anon,authenticated;
create trigger protect_panel before insert on public.mi_source_opinions for each row execute function mi_lab.check_panel();

create function mi_lab.invalidate_note() returns trigger language plpgsql security definer set search_path='' as $$
begin
 update mi_lab.panels set note=null,released_at=null,released_by=null
 where source_id=old.source_id and old.reviewer in(first_id,second_id,third_id);
 return old;
end $$;
revoke all on function mi_lab.invalidate_note() from public,anon,authenticated;
create trigger withdraw_note before delete on public.mi_source_opinions
 for each row execute function mi_lab.invalidate_note();

create function public.mi_notes() returns jsonb language sql stable security definer set search_path='' as $$
 select coalesce(jsonb_agg(jsonb_build_object('source',source_id,'digest',digest,'note',note,'date',released_at)), '[]')
 from mi_lab.panel_status where outcome='current' and released_by is not null and note is not null
 and released_at>now()-interval '90 days'
$$;
revoke all on function public.mi_notes() from public;
grant execute on function public.mi_notes() to anon,authenticated;

create function public.mi_coordinate(op text,args jsonb default '{}') returns jsonb
language plpgsql security definer set search_path='' as $$
declare actor uuid:=auth.uid(); admin boolean; sid text:=args->>'source'; target uuid;
begin
 if actor is null then raise exception 'sign in'; end if;
 select exists(select from mi_lab.coordinators where account=actor) into admin;
 if op='join' and not admin then
  if (auth.jwt()->>'email') is null or lower(auth.jwt()->>'email') like '%@lab.medintel.dev' or (auth.jwt()->'app_metadata'->>'mi_lab') is distinct from 'researcher' then raise exception 'verified account required'; end if;
  if args->>'consent' is distinct from 'true' then raise exception 'consent required'; end if;
  insert into mi_lab.reviewers(account,display_name,specialty,reference)
    values(actor,args->>'name',args->>'specialty',args->>'reference');
 elsif op='leave' then
  delete from mi_lab.reviewers where account=actor;
 elsif op='mine' then
  return jsonb_build_object('admin',admin,'joined',exists(select from mi_lab.reviewers where account=actor),
    'tasks',coalesce((select jsonb_agg(source_id) from mi_lab.panel_status
     where (actor in(first_id,second_id) or (actor=third_id and outcome='adjudication'))
      and outcome<>'credential hold'), '[]'));
 elsif not admin then raise exception 'coordinator required';
 elsif op='dashboard' then
  return jsonb_build_object('reviewers',coalesce((select jsonb_agg(to_jsonb(r)) from mi_lab.reviewers r),'[]'),
   'panels',coalesce((select jsonb_agg(to_jsonb(p)) from mi_lab.panel_status p),'[]'),
   'opinions',coalesce((select jsonb_agg(case when o.reviewer in (p.first_id,p.second_id,p.third_id)
      and p.outcome not in ('credential hold','awaiting pair','adjudication') then to_jsonb(o)
      else jsonb_build_object('source_id',o.source_id,'decision','blinded','anchor','','rationale','') end)
      from public.mi_source_opinions o left join mi_lab.panel_status p on p.source_id=o.source_id),'[]'));
 elsif op in ('verify','revoke') then
  target:=(args->>'account')::uuid;
  if exists(select from mi_lab.coordinators where account=target) then raise exception 'conflict'; end if;
  if op='verify' and coalesce(length(trim(args->>'person')),0) not between 4 and 80 then raise exception 'person key required'; end if;
  update mi_lab.reviewers set verified_by=case when op='verify' then actor end,
    valid_until=case when op='verify' then current_date+180 end,
    person_key=case when op='verify' then lower(trim(args->>'person')) end where account=target;
  if not found then raise exception 'unknown reviewer'; end if;
  delete from mi_lab.panels where target in(first_id,second_id,third_id);
 elsif op='assign' then
  insert into mi_lab.panels(source_id,first_id,second_id,third_id)
   values(sid,(args->>'first')::uuid,(args->>'second')::uuid,(args->>'third')::uuid)
   on conflict(source_id) do update set first_id=excluded.first_id,second_id=excluded.second_id,
   third_id=excluded.third_id,note=null,released_by=null,released_at=null;
  if exists(select from mi_lab.panel_status where source_id=sid and outcome='credential hold')
    then raise exception 'unverified panel'; end if;
 elsif op='release' then
  perform 1 from mi_lab.panels where source_id=sid for update;
  if args->>'note' is null or not exists(select from mi_lab.panel_status where source_id=sid and outcome='current'
      and digest=args->>'digest') then raise exception 'hold'; end if;
  update mi_lab.panels set note=trim(args->>'note'),released_by=actor,released_at=now() where source_id=sid;
 elsif op='hold' then
  update mi_lab.panels set note=null,released_at=null,released_by=null where source_id=sid;
 else raise exception 'unsupported operation';
 end if;
 return 'true';
end $$;
revoke all on function public.mi_coordinate(text,jsonb) from public,anon;
grant execute on function public.mi_coordinate(text,jsonb) to authenticated;
notify pgrst,'reload schema';
