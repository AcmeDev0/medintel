-- One closed Nigeria cohort. No access to the workbench or account tables.
create schema mi_review;
revoke all on schema mi_review from public, anon, authenticated;
create table mi_review.invites (
 name text primary key, digest text unique not null, seat text unique,
 expires timestamptz not null default (now()+interval '60 days'), criteria jsonb,
 check (seat in ('A','B','C','owner','test'))
);
create table mi_review.articles (
 id text primary key, payload jsonb not null
);
create table mi_review.decisions (
 paper text references mi_review.articles(id), seat text check(seat in ('A','B','C')),
 reviewer text references mi_review.invites(name), verdict jsonb not null,
 submitted timestamptz not null default now(), primary key(paper,seat),unique(paper,reviewer)
);
alter table mi_review.invites enable row level security;
alter table mi_review.articles enable row level security;
alter table mi_review.decisions enable row level security;
revoke all on all tables in schema mi_review from public,anon,authenticated;

create function mi_review.conflict(a jsonb,b jsonb) returns boolean
language sql immutable strict set search_path='' as $$
 select exists(select 1 from unnest(array['location','scope','support']) as k
               where a->>k is distinct from b->>k or a->>k='uncertain')
$$;

create function mi_review.process(code text, action text, form jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare
 who mi_review.invites;
 doc jsonb; a jsonb; b jsonb; c jsonb;
 key text := form->>'paper';
 task_list jsonb;
begin
 if length(code) is distinct from 43 or octet_length(form::text)>9000 then
   raise exception 'Invalid request';
 end if;
 select * into who from mi_review.invites
 where digest=encode(sha256(convert_to(code,'UTF8')),'hex') and expires>now() and seat is not null for update;
 if not found then raise exception 'Invalid, inactive or expired code'; end if;
 if who.seat='owner' then
   if action='replace' then
     if coalesce(form->>'seat','') not in ('A','B','C') then raise exception 'Invalid seat'; end if;
     update mi_review.invites set seat=null,expires=now() where seat=form->>'seat';
     if not found then raise exception 'No active seat'; end if;
     update mi_review.invites set seat=form->>'seat'
      where name=form->>'reserve' and name like 'Reserve-%' and seat is null and expires>now();
     if not found then raise exception 'Reserve unavailable'; end if;
   elsif action!='open' then raise exception 'Coordinator access only'; end if;
   return jsonb_build_object('role','owner','expires',who.expires,
     'seats',(select jsonb_agg(jsonb_build_object('name',name,'seat',seat,'active',expires>now(),
       'registered',criteria is not null) order by name) from mi_review.invites where name<>'Coordinator' and seat is distinct from 'test'),
     'papers',(select jsonb_agg(jsonb_build_object('id',p.id,'title',p.payload->>'title',
       'first',x.paper is not null,'second',y.paper is not null,
       'state',case when z.paper is not null then case when mi_review.conflict(z.verdict,z.verdict) then 'Unresolved' else 'Adjudicated' end
                    when x.paper is null or y.paper is null then 'Pending'
                    when mi_review.conflict(x.verdict,y.verdict) then 'Disputed' else 'Agreed' end,
       'decisions',case when x.paper is not null and y.paper is not null then
        (select jsonb_agg(to_jsonb(r) order by r.seat) from mi_review.decisions r where r.paper=p.id) end) order by p.id)
       from mi_review.articles p left join mi_review.decisions x on x.paper=p.id and x.seat='A'
       left join mi_review.decisions y on y.paper=p.id and y.seat='B'
       left join mi_review.decisions z on z.paper=p.id and z.seat='C'));
 end if;
 if action='register' then
   if who.criteria is not null or who.seat='test' or exists(
       select 1 from unnest(array['population','intervention','location','outcomes']) k
       where coalesce(length(trim(form->>k)),0) not between 5 and 500 or jsonb_typeof(form->k)<>'string')
       then raise exception 'Check criteria or reload'; end if;
   update mi_review.invites set criteria=form where name=who.name;
   who.criteria:=form;
 end if;
 if who.criteria is null then return jsonb_build_object('role',who.seat,'register',true); end if;
 if action in ('read','submit') then
   select payload into doc from mi_review.articles where id=key for update;
   if not found then raise exception 'Paper unavailable'; end if;
   select verdict into a from mi_review.decisions where paper=key and seat='A';
   select verdict into b from mi_review.decisions where paper=key and seat='B';
   select verdict into c from mi_review.decisions where paper=key and seat='C';
   if who.seat='C' and not coalesce(mi_review.conflict(a,b),false) then raise exception 'Not assigned'; end if;
   if action='read' then
     return jsonb_build_object('role',who.seat,'article',doc,'previous',
       case when who.seat='C' then jsonb_build_array(a,b) end,
       'done',case who.seat when 'A' then a is not null when 'B' then b is not null when 'C' then c is not null else true end);
   end if;
   if who.seat='test' or (who.seat='A' and a is not null) or (who.seat='B' and b is not null)
      or (who.seat='C' and c is not null) then raise exception 'Read only or already submitted'; end if;
   if coalesce(form->>'location','') not in ('site','background','affiliation','review','external_dataset','uncertain')
      or coalesce(form->>'scope','') not in ('evaluated','availability','incidental','uncertain')
      or coalesce(form->>'support','') not in ('supported','partial','contradicted','unsupported','uncertain')
      or exists(select 1 from unnest(array['reason','claimReason']) k where
              coalesce(length(trim(form->>k)),0) not between 20 and 1500 or jsonb_typeof(form->k)<>'string')
      or coalesce(length(trim(form->>'quote')),0) not between 10 and 300
      or not exists(select 1 from jsonb_array_elements(doc->'passages') x
         where x->>'chunk'=form->>'chunk' and strpos(x->>'text',form->>'quote')>0)
      then raise exception 'Check decisions, reasons and exact quote'; end if;
   insert into mi_review.decisions(paper,seat,reviewer,verdict)
    values(key,who.seat,who.name,jsonb_build_object('location',form->>'location','scope',form->>'scope',
     'support',form->>'support','reason',form->>'reason','claimReason',form->>'claimReason',
     'chunk',form->>'chunk','quote',form->>'quote'));
 end if;
 select jsonb_agg(jsonb_build_object('id',p.id,'title',p.payload->>'title','done',d.paper is not null) order by p.id)
 into task_list from mi_review.articles p
 left join mi_review.decisions d on d.paper=p.id and d.seat=who.seat
 left join mi_review.decisions x on x.paper=p.id and x.seat='A'
 left join mi_review.decisions y on y.paper=p.id and y.seat='B'
 where who.seat!='C' or mi_review.conflict(x.verdict,y.verdict);
 return jsonb_build_object('role',who.seat,'papers',coalesce(task_list,'[]'::jsonb));
end $$;
revoke all on all functions in schema mi_review from public,anon,authenticated;
grant usage on schema mi_review to anon;
grant execute on function mi_review.process(text,text,jsonb) to anon;
create function public.medintel_review(code text,action text,form jsonb) returns jsonb
language sql security invoker set search_path='' as $$
 select mi_review.process(code,action,form)
$$;
revoke all on function public.medintel_review(text,text,jsonb) from public,authenticated;
grant execute on function public.medintel_review(text,text,jsonb) to anon;
