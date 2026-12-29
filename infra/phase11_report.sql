-- Operator-only aggregate checks. Keep small cells private.
with votes as (
 select a.verdict av,b.verdict bv,c.verdict cv
 from mi_review.articles p
 left join mi_review.decisions a on a.paper=p.id and a.seat='A'
 left join mi_review.decisions b on b.paper=p.id and b.seat='B'
 left join mi_review.decisions c on c.paper=p.id and c.seat='C'
), statuses as (
 select case when av is null or bv is null then 'pending'
 when not mi_review.conflict(av,bv) then 'agreed'
 when cv is null then 'disputed'
 when mi_review.conflict(cv,cv) then 'unresolved'
 else 'adjudicated' end as status,av,bv from votes
)
select count(*) papers,2*count(*)-count(av)-count(bv) primary_votes_missing,
 count(*) filter(where status='agreed') agreed,
 count(*) filter(where status='disputed') awaiting_adjudication,
 count(*) filter(where status='unresolved') unresolved,
 count(*) filter(where status='adjudicated') adjudicated,
 count(*) filter(where status='agreed')::numeric /
 nullif(count(*) filter(where status<>'pending'),0) initial_agreement
from statuses;

with cohort as (
 select p.researcher,p.joined+7<current_date eligible,
 bool_or(m.feature='visit' and m.event_day=p.joined+7) returned,
 bool_or(m.feature='question') asked,bool_or(m.feature='citation') cited
 from mi_lab.participants p left join mi_lab.milestones m using(researcher)
 group by p.researcher,p.joined
)
select count(*) opted_in,count(*) filter(where eligible) eligible,
 count(*) filter(where eligible and returned) returned_day_seven,
 count(*) filter(where asked) used_questions,count(*) filter(where cited) used_citations
from cohort;
