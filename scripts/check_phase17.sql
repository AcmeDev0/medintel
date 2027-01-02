-- Disposable PostgreSQL only.
\set ON_ERROR_STOP on
begin;
create role anon;
create role authenticated;
create role service_role;
create schema auth;
create schema mi_lab;
create table auth.users(id uuid primary key);
insert into auth.users values ('00000000-0000-0000-0000-000000000001'),('00000000-0000-0000-0000-000000000002');
create function auth.uid() returns uuid language sql as $$select current_setting('test.uid')::uuid$$;
create function auth.jwt() returns jsonb language sql as $$select '{"app_metadata":{"mi_lab":"researcher"},"email":"example@example.org"}'::jsonb$$;
grant usage on schema auth to authenticated;
\ir ../infra/lab_registration.sql
\ir ../infra/phase17.sql
do $$begin
 if has_table_privilege('anon','public.mi_source_opinions','select') or
    has_column_privilege('authenticated','public.mi_source_opinions','reviewer','insert')
 then raise exception 'grants'; end if;
 for i in 1..110 loop
   if not public.mi_register_slot(lpad(i::text,64,'0')) then raise exception 'global limit'; end if;
 end loop;
 for i in 1..10 loop perform public.mi_register_slot(repeat('a',64)); end loop;
 if public.mi_register_slot(repeat('a',64)) then raise exception 'per bucket limit'; end if;
end$$;
set local role authenticated;
set local test.uid='00000000-0000-0000-0000-000000000001';
insert into public.mi_source_opinions(source_id,digest,decision,specialty,anchor,rationale,independent,consent_version)
values ('nafdac_samd_2024','2624b4d73dc4bdeac022bf1d2cf39a4cb03295736715a9377e01cb7992f43e64','uncertain','other','p2','Synthetic assessment for isolation testing',true,'ng17-v1');
do $$begin
  insert into public.mi_source_opinions(source_id,digest,decision,specialty,anchor,rationale,independent,consent_version)
  select source_id,digest,decision,specialty,anchor,rationale,independent,consent_version from public.mi_source_opinions;
  raise exception 'duplicate accepted';
exception when unique_violation then null;
end$$;
set local test.uid='00000000-0000-0000-0000-000000000002';
do $$begin
 if exists(select from public.mi_source_opinions) then raise exception 'read isolation'; end if;
 delete from public.mi_source_opinions;
 if found then raise exception 'write isolation'; end if;
end$$;
set local test.uid='00000000-0000-0000-0000-000000000001';
do $$begin
 delete from public.mi_source_opinions;
 if not found then raise exception 'withdrawal'; end if;
end$$;
\ir check_phase18.sql
rollback;
