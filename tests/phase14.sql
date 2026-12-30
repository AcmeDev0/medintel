-- Isolated CI Postgres only. Use fresh identities and roll back the entire schema.
\set ON_ERROR_STOP on
begin;
create schema auth;
create schema mi_lab;
create schema extensions;
create extension pgcrypto schema extensions;
create role anon;
create role authenticated;
create role service_role;
create table auth.users(id uuid primary key);
create function auth.uid() returns uuid language sql as $$ select current_setting('qa.actor')::uuid $$;
create function auth.jwt() returns jsonb language sql as $$ select '{"app_metadata":{"mi_lab":"researcher"}}'::jsonb $$;
\ir ../infra/phase14.sql
do $$
declare
 specialist uuid:=gen_random_uuid(); customer uuid:=gen_random_uuid(); stranger uuid:=gen_random_uuid();
 profile uuid; booking uuid; period jsonb; slot_time timestamptz:=date_trunc('hour',now())+interval '36 hours';
begin
 insert into auth.users values(specialist),(customer),(stranger);
 perform set_config('qa.actor',specialist::text,true);
 perform public.mi_business('apply','{"name":"Fixture","specialty":"Test","credential":"Mocked","consent":"yes"}');
 select id into strict profile from mi_lab.professionals;
 perform set_config('qa.actor',customer::text,true);
 assert public.mi_business('overview')->'directory'='[]';
 update mi_lab.professionals set checked_by='test',verification_record='fixture',checked_until=current_date+5;
 assert jsonb_array_length(public.mi_business('overview')->'directory')=1;
 perform public.mi_business('book',jsonb_build_object('id',profile,'topic','Fictional test','slot',slot_time));
 select id into strict booking from mi_lab.consultations;
 perform set_config('qa.actor',stranger::text,true);
 assert public.mi_business('overview')->'appointments'='[]';
 begin
  perform public.mi_business('book',jsonb_build_object('id',profile,'topic','Duplicate','slot',slot_time));
  raise exception 'Double booking';
 exception when unique_violation then null; end;
 perform public.mi_business('cancel',jsonb_build_object('id',booking));
 assert (select state from mi_lab.consultations where id=booking)='requested';
 perform set_config('qa.actor',specialist::text,true);
 perform public.mi_business('confirm',jsonb_build_object('id',booking,'meeting','Fixture only'));
 assert (select state from mi_lab.consultations where id=booking)='confirmed';
 perform set_config('qa.actor',customer::text,true);
 perform public.mi_business('cancel',jsonb_build_object('id',booking));
 assert (select state from mi_lab.consultations where id=booking)='cancelled';
 assert not has_function_privilege('authenticated','public.mi_test_order(text,uuid,text)','EXECUTE');
 perform public.mi_test_order('create',customer,'sample');
 period:=public.mi_test_order('paid',customer,'sample');
 assert period->>'ends' is not null;
 assert period=public.mi_test_order('paid',customer,'sample');
 assert (public.mi_business('overview')->>'test_until')::timestamptz>now()+interval '29 days';
end $$;
rollback;
