-- Pre-auth signup budgets. Only the registration service can reserve a slot.
create table mi_lab.signup_budget (
  bucket text primary key,
  started timestamptz not null default now(),
  attempts integer not null default 1
);
alter table mi_lab.signup_budget enable row level security;
revoke all on mi_lab.signup_budget from public,anon,authenticated;
grant select,insert,update,delete on mi_lab.signup_budget to service_role;

create function public.mi_register_slot(client_digest text) returns boolean
language plpgsql security invoker set search_path='' as $$
declare n integer;
begin
  if client_digest is null or client_digest !~ '^[0-9a-f]{64}$' then return false; end if;
  delete from mi_lab.signup_budget where started<now()-interval '1 hour';
  insert into mi_lab.signup_budget(bucket) values(client_digest)
    on conflict(bucket) do update set attempts=mi_lab.signup_budget.attempts+1
    returning attempts into n;
  if n>10 then return false; end if;
  insert into mi_lab.signup_budget(bucket) values('total')
    on conflict(bucket) do update set attempts=mi_lab.signup_budget.attempts+1
    returning attempts into n;
  return n<=100;
end $$;
revoke all on function public.mi_register_slot(text) from public,anon,authenticated;
grant execute on function public.mi_register_slot(text) to service_role;
notify pgrst,'reload schema';
