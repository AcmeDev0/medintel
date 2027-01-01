-- Bind $1 to a base64 batch from scripts.cloud_batch. Execute as database owner only.
-- Each supplement paper contributes a single representative passage.
with items as materialized (
 select x,decode(x->>9,'base64') as bytes
 from jsonb_array_elements(convert_from(decode($1,'base64'),'UTF8')::jsonb) x
), inserted as (
 insert into mi_lab.papers(id,title,year,rights,domain,keywords,digest)
 select x->>0,x->>1,x->>2,x->>6,x->>7,x->>8,x->>10 from items
 where octet_length(bytes)=384
 on conflict do nothing returning id
), loaded as (
 insert into mi_lab.passages(paper,ordinal,section,body,embedding)
 select id,1,concat('Section ',x->>3,' · ',x->>4),x->>5,
 extensions.l2_normalize(array(select case when get_byte(bytes,n)>127 then get_byte(bytes,n)-256
      else get_byte(bytes,n) end from generate_series(0,383) n)::extensions.vector(384))::extensions.halfvec(384)
 from items join inserted on id=x->>0 returning paper
)
select count(*) as imported from loaded;
