-- Included before rollback by check_phase17.sql.
reset role;
\ir ../infra/phase18.sql
insert into auth.users values ('00000000-0000-0000-0000-000000000003'),('00000000-0000-0000-0000-000000000004');
insert into mi_lab.coordinators values ('00000000-0000-0000-0000-000000000004');
set local role authenticated;
set local test.uid='00000000-0000-0000-0000-000000000001';
select public.mi_coordinate('join','{"name":"Tester 1","reference":"synthetic","specialty":"engineering","consent":true}');
set local test.uid='00000000-0000-0000-0000-000000000002';
select public.mi_coordinate('join','{"name":"Tester 2","reference":"synthetic","specialty":"engineering","consent":true}');
set local test.uid='00000000-0000-0000-0000-000000000003';
select public.mi_coordinate('join','{"name":"Tester 3","reference":"synthetic","specialty":"engineering","consent":true}');
do $$begin
 begin
   perform public.mi_coordinate('dashboard');
   raise exception 'leak';
 exception when others then if sqlerrm<>'coordinator required' then raise; end if; end;
end$$;
set local test.uid='00000000-0000-0000-0000-000000000004';
select public.mi_coordinate('verify','{"account":"00000000-0000-0000-0000-000000000001","person":"unique-1"}');
select public.mi_coordinate('verify','{"account":"00000000-0000-0000-0000-000000000002","person":"unique-2"}');
select public.mi_coordinate('verify','{"account":"00000000-0000-0000-0000-000000000003","person":"unique-3"}');
select public.mi_coordinate('assign','{"source":"nafdac_samd_2024","first":"00000000-0000-0000-0000-000000000001","second":"00000000-0000-0000-0000-000000000002","third":"00000000-0000-0000-0000-000000000003"}');
set local test.uid='00000000-0000-0000-0000-000000000001';
insert into public.mi_source_opinions(source_id,digest,decision,specialty,anchor,rationale,independent,consent_version) values
('nafdac_samd_2024','2624b4d73dc4bdeac022bf1d2cf39a4cb03295736715a9377e01cb7992f43e64','current','clinical','p2','Synthetic panel assessment, test only.',true,'ng17-v1');
set local test.uid='00000000-0000-0000-0000-000000000002';
insert into public.mi_source_opinions(source_id,digest,decision,specialty,anchor,rationale,independent,consent_version) values
('nafdac_samd_2024','2624b4d73dc4bdeac022bf1d2cf39a4cb03295736715a9377e01cb7992f43e64','exclude','clinical','p2','Synthetic panel assessment, test only.',true,'ng17-v1');
set local test.uid='00000000-0000-0000-0000-000000000004';
do $$begin
 if public.mi_coordinate('dashboard')->'panels'->0->>'outcome' is distinct from 'adjudication' then raise exception 'failed dispute'; end if;
 if public.mi_coordinate('dashboard')->'opinions'->0->>'decision'<>'blinded' then raise exception 'unblinded'; end if;
end$$;
select pg_sleep(0.01);
set local test.uid='00000000-0000-0000-0000-000000000003';
insert into public.mi_source_opinions(source_id,digest,decision,specialty,anchor,rationale,independent,consent_version) values
('nafdac_samd_2024','2624b4d73dc4bdeac022bf1d2cf39a4cb03295736715a9377e01cb7992f43e64','current','clinical','p2','Synthetic panel assessment, test only.',true,'ng17-v1');
set local test.uid='00000000-0000-0000-0000-000000000004';
select public.mi_coordinate('release','{"source":"nafdac_samd_2024","digest":"2624b4d73dc4bdeac022bf1d2cf39a4cb03295736715a9377e01cb7992f43e64","note":"Synthetic public clarification for testing only."}');
do $$begin
 if jsonb_array_length(public.mi_notes())<>1 or public.mi_notes()::text like '%reviewer%' then raise exception 'release'; end if;
end $$;
set local test.uid='00000000-0000-0000-0000-000000000001';
delete from public.mi_source_opinions;
do $$begin
 if public.mi_notes()<>'[]'::jsonb then raise exception 'withdrawal'; end if;
end $$;
