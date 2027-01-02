-- Voluntary submissions only. No approval, credential or reviewer role can be set here.
create table public.mi_source_opinions (
  reviewer uuid not null default auth.uid() references auth.users(id) on delete cascade,
  source_id text not null,
  digest text not null,
  decision text not null check(decision in ('current','revise','uncertain','exclude')),
  specialty text not null check(specialty in ('regulatory','clinical','engineering','privacy','other')),
  anchor text not null check(length(trim(anchor)) between 2 and 120),
  rationale text not null check(length(trim(rationale)) between 24 and 1400),
  independent boolean not null check(independent),
  consent_version text not null check(consent_version='ng17-v1'),
  submitted_at timestamptz not null default now(),
  primary key(reviewer,source_id),
  constraint frozen_packet check ((source_id,digest) in (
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
    ('pcn_devices_2026','5a64e76790cede68574aa97fb6970dd0c1d409f2dc4a116936bf0faeff8bd221')
  ))
);
alter table public.mi_source_opinions enable row level security;
revoke all on public.mi_source_opinions from public, anon, authenticated;
grant select,delete on public.mi_source_opinions to authenticated;
grant insert(source_id,digest,decision,specialty,anchor,rationale,independent,consent_version)
  on public.mi_source_opinions to authenticated;
create policy personal_read on public.mi_source_opinions for select to authenticated
  using (reviewer=(select auth.uid()));
create policy personal_withdrawal on public.mi_source_opinions for delete to authenticated
  using (reviewer=(select auth.uid()));
create policy personal_submission on public.mi_source_opinions for insert to authenticated
  with check (reviewer=(select auth.uid()) and
    (select auth.jwt()->'app_metadata'->>'mi_lab')='researcher'
    and (select auth.jwt()->>'email') like '%@%'
    and (select lower(auth.jwt()->>'email')) not like '%@lab.medintel.dev'
    and (select auth.jwt()->>'is_anonymous') is distinct from 'true');

-- Recovery is separate from verified email and Google signup.
create or replace function public.mi_register_slot(client_digest text) returns boolean
language plpgsql security invoker set search_path='' as $$
declare n integer;
begin
  if client_digest is null or client_digest !~ '^[0-9a-f]{64}$' then return false; end if;
  delete from mi_lab.signup_budget where started<now()-interval '1 hour';
  insert into mi_lab.signup_budget(bucket) values(client_digest)
    on conflict(bucket) do update set attempts=mi_lab.signup_budget.attempts+1
    returning attempts into n;
  return n<=10;
end $$;
revoke all on function public.mi_register_slot(text) from public,anon,authenticated;
grant execute on function public.mi_register_slot(text) to service_role;
notify pgrst,'reload schema';
