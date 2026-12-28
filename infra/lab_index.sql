create schema mi_lab;
revoke all on schema mi_lab from public, anon, authenticated;
create table mi_lab.papers (
  id text primary key, title text not null, rights text not null, digest text not null,
  domain text not null, year text not null
);
create table mi_lab.passages (
  paper text references mi_lab.papers, ordinal smallint, section text not null, body text not null,
  embedding extensions.halfvec(384) not null, primary key (paper,ordinal)
);
alter table mi_lab.papers enable row level security;
alter table mi_lab.passages enable row level security;
revoke all on all tables in schema mi_lab from public, anon, authenticated;
