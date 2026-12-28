-- Apply after bulk loading the complete corpus.
set local statement_timeout = '300s';
set local max_parallel_maintenance_workers = 0;
create index mi_lab_passages_cos on mi_lab.passages
 using ivfflat (embedding extensions.halfvec_cosine_ops) with (lists=160);
analyze mi_lab.passages;
alter function mi_lab.retrieve(uuid,text,text[],text[]) set ivfflat.probes = 6;
