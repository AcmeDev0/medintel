-- Private collaboration spaces never grant access to research or manufacturer projects.
create table mi_lab.teams(
 id uuid primary key default gen_random_uuid(),
 owner uuid unique not null references auth.users on delete cascade,
 name text not null check(length(trim(name)) between 2 and 80),
 board text not null default '' check(length(board)<=6000),
 revision integer not null default 1,
 invite bytea unique, invite_role text check(invite_role in ('editor','viewer')), expires timestamptz
);
create table mi_lab.seats(
 team uuid references mi_lab.teams on delete cascade,
 member uuid references auth.users on delete cascade,
 role text not null check(role in ('editor','viewer')),
 alias text not null check(length(trim(alias)) between 2 and 50),
 sid uuid unique not null default gen_random_uuid(),
 primary key(team,member)
);
create table mi_lab.professionals(
 id uuid primary key default gen_random_uuid(),
 account uuid unique not null references auth.users on delete cascade,
 display_name text not null check(length(trim(display_name)) between 2 and 80),
 specialty text not null check(length(trim(specialty)) between 2 and 100),
 credential text not null check(length(trim(credential)) between 5 and 180),
 checked_by text, checked_until date, verification_record text,
 submitted timestamptz default now()
);
create table mi_lab.consultations(
 id uuid primary key default gen_random_uuid(),
 expert uuid not null references mi_lab.professionals on delete cascade,
 client uuid not null references auth.users on delete cascade,
 slot timestamptz not null, topic text not null check(length(trim(topic)) between 5 and 200),
 state text default 'requested' not null check(state in ('requested','confirmed','cancelled')),
 meeting text check(length(meeting)<=200)
);
create unique index mi_expert_slot on mi_lab.consultations(expert,slot) where state<>'cancelled';
create unique index mi_client_slot on mi_lab.consultations(client,slot) where state<>'cancelled';
create table mi_lab.maker_pilot(
 account uuid primary key references auth.users on delete cascade,
 sector text not null check(length(trim(sector)) between 2 and 80),
 enrolled timestamptz default now(), consent_version text not null default '14.1',
 minutes integer check(minutes between 1 and 600), rating integer check(rating between 1 and 5),
 outcome text check(outcome in ('completed','assisted','blocked')), reported timestamptz
);
create table mi_lab.test_orders(
 ref text primary key, account uuid not null references auth.users on delete cascade,
 amount integer not null check(amount=100000), created timestamptz default now(), paid timestamptz, ends timestamptz
);
create index mi_test_owner on mi_lab.test_orders(account);
alter table mi_lab.teams enable row level security;
alter table mi_lab.seats enable row level security;
alter table mi_lab.professionals enable row level security;
alter table mi_lab.consultations enable row level security;
alter table mi_lab.maker_pilot enable row level security;
alter table mi_lab.test_orders enable row level security;
revoke all on mi_lab.teams,mi_lab.seats,mi_lab.professionals,mi_lab.consultations,mi_lab.maker_pilot,mi_lab.test_orders from public,anon,authenticated;

create function mi_lab.business(op text, args jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare
 who uuid:=auth.uid();
 tid uuid:=(args->>'team')::uuid;
 invitation text;
 t mi_lab.teams;
 eid uuid;
 moment timestamptz;
begin
 if who is null or (auth.jwt()->'app_metadata'->>'mi_lab') is distinct from 'researcher' or octet_length(args::text)>32000 then raise exception 'Unavailable'; end if;
 if op='overview' then
   return jsonb_build_object(
    'teams',coalesce((select jsonb_agg(jsonb_build_object('id',g.id,'name',g.name,'board',g.board,'revision',g.revision,
      'role',case when g.owner=who then 'owner' else s.role end,
      'members',case when g.owner=who then (select jsonb_agg(jsonb_build_object('id',x.sid,'alias',x.alias,'role',x.role)) from mi_lab.seats x where x.team=g.id) end))
     from mi_lab.teams g left join mi_lab.seats s on s.team=g.id and s.member=who where g.owner=who or s.member=who),'[]'),
    'directory',coalesce((select jsonb_agg(jsonb_build_object('id',id,'name',display_name,'specialty',specialty,'until',checked_until))
     from mi_lab.professionals where checked_until>=current_date and checked_by is not null and verification_record is not null and account<>who),'[]'),
    'application',(select jsonb_build_object('name',display_name,'id',id,'until',checked_until) from mi_lab.professionals where account=who),
    'appointments',coalesce((select jsonb_agg(jsonb_build_object('id',b.id,'time',b.slot,'topic',b.topic,'state',b.state,
       'provider',p.account=who,'name',p.display_name,'meeting',b.meeting) order by b.slot)
       from mi_lab.consultations b join mi_lab.professionals p on b.expert=p.id where (p.account=who or b.client=who) and b.slot>now()-interval '30 days'),'[]'),
    'pilot',(select jsonb_build_object('sector',sector,'reported',reported) from mi_lab.maker_pilot where account=who),
    'test_until',(select max(ends) from mi_lab.test_orders where account=who));
 elsif op='create' then
   insert into mi_lab.teams(owner,name) values(who,args->>'name');
 elsif op='invite' then
   invitation=encode(extensions.gen_random_bytes(24),'hex');
   update mi_lab.teams set invite=extensions.digest(invitation,'sha256'),invite_role=args->>'role',expires=now()+interval '48 hours' where owner=who and id=tid;
   if not found then raise exception 'Owner required'; end if;
   return jsonb_build_object('code',invitation);
 elsif op='cancel_invite' then
   update mi_lab.teams set invite=null where owner=who and id=tid;
 elsif op='join' then
   select * into t from mi_lab.teams where invite=extensions.digest(args->>'code','sha256') and expires>now() and owner<>who for update;
   if not found or (select count(*) from mi_lab.seats where team=t.id)>=10 then raise exception 'Unavailable'; end if;
   insert into mi_lab.seats(team,member,role,alias) values(t.id,who,t.invite_role,args->>'alias');
   update mi_lab.teams set invite=null where id=t.id;
 elsif op='remove' then
   delete from mi_lab.seats where team=tid and sid=(args->>'id')::uuid and exists(select from mi_lab.teams where id=tid and owner=who);
 elsif op='leave' then
   delete from mi_lab.seats where team=tid and member=who;
 elsif op='disband' then
   delete from mi_lab.teams where id=tid and owner=who;
 elsif op='edit' then
   update mi_lab.teams set board=args->>'board',revision=revision+1 where id=tid and revision=(args->>'revision')::int and
     (owner=who or exists(select from mi_lab.seats s where s.team=tid and s.member=who and s.role='editor'));
   if not found then raise exception 'Refresh or check role'; end if;
 elsif op='apply' and args->>'consent'='yes' then
   insert into mi_lab.professionals(account,display_name,specialty,credential) values(who,args->>'name',args->>'specialty',args->>'credential');
 elsif op='withdraw_profile' then
   delete from mi_lab.professionals where account=who;
 elsif op='book' then
   moment=(args->>'slot')::timestamptz;
   if moment<=now() or moment>now()+interval '60 days' or mod(extract(epoch from moment),1800)<>0 then raise exception 'Invalid time'; end if;
   select id into eid from mi_lab.professionals where id=(args->>'id')::uuid and account<>who and checked_until>=moment::date
     and checked_by is not null and verification_record is not null;
   perform pg_advisory_xact_lock(hashtext(who::text));
   if eid is null or (select count(*) from mi_lab.consultations where client=who and slot>now() and state<>'cancelled')>=3 then raise exception 'Unavailable'; end if;
   insert into mi_lab.consultations(expert,client,slot,topic) values(eid,who,moment,args->>'topic');
 elsif op='confirm' then
   update mi_lab.consultations b set state='confirmed',meeting=args->>'meeting' where b.id=(args->>'id')::uuid and state='requested'
    and slot>now() and length(trim(args->>'meeting'))>=3 and exists(select from mi_lab.professionals where id=b.expert and account=who
      and checked_by is not null and verification_record is not null and checked_until>=b.slot::date);
   if not found then raise exception 'Unavailable'; end if;
 elsif op='cancel' then
   update mi_lab.consultations b set state='cancelled',meeting=null where b.id=(args->>'id')::uuid and
    (client=who or exists(select from mi_lab.professionals where id=b.expert and account=who));
 elsif op='enrol' and args->>'consent'='yes' then
   insert into mi_lab.maker_pilot(account,sector) values(who,args->>'sector');
 elsif op='report' then
   update mi_lab.maker_pilot set minutes=(args->>'minutes')::int,rating=(args->>'rating')::int,outcome=args->>'outcome',reported=now()
    where account=who and args->>'minutes' is not null and args->>'rating' is not null and args->>'outcome' is not null;
   if not found then raise exception 'Enrol first'; end if;
 elsif op='withdraw' then
   delete from mi_lab.maker_pilot where account=who;
 else raise exception 'Invalid action';
 end if;
 return '{"ok":true}'::jsonb;
end $$;
revoke all on function mi_lab.business(text,jsonb) from public,anon;
grant execute on function mi_lab.business(text,jsonb) to authenticated;
create function public.mi_business(op text,args jsonb default '{}') returns jsonb language sql security invoker set search_path='' as $$
 select mi_lab.business(op,args)
$$;
revoke all on function public.mi_business(text,jsonb) from public,anon;
grant execute on function public.mi_business(text,jsonb) to authenticated;

-- Only the test checkout function may record a successful Paystack verification.
create function public.mi_test_order(op text,account_id uuid,reference text) returns jsonb
language plpgsql security definer set search_path='' as $$
declare entry mi_lab.test_orders;
begin
 perform pg_advisory_xact_lock(hashtext(account_id::text));
 if op='create' then
   if (select count(*) from mi_lab.test_orders where account=account_id and created>now()-interval '1 hour')>=5 then raise exception 'Limit'; end if;
   insert into mi_lab.test_orders(ref,account,amount) values(reference,account_id,100000);
 elsif op='paid' then
   update mi_lab.test_orders set paid=now(),ends=greatest(now(),(select max(ends) from mi_lab.test_orders where account=account_id))+interval '30 days'
    where account=account_id and ref=reference and paid is null and created>now()-interval '24 hours';
 elsif op<>'lookup' then raise exception 'Unknown operation';
 end if;
 select * into entry from mi_lab.test_orders where account=account_id and ref=reference;
 if not found then raise exception 'Unknown reference'; end if;
 return jsonb_build_object('amount',entry.amount,'ends',entry.ends);
end $$;
revoke all on function public.mi_test_order(text,uuid,text) from public,anon,authenticated;
grant execute on function public.mi_test_order(text,uuid,text) to service_role;
notify pgrst,'reload schema';
