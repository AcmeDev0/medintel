const stop = new Set('the a an and or as it in on of to by for is are can how do does has have had did they about these those this that was were be studies study paper papers compare what which when where from with their its there any research evidence tell me more'.split(' '));
export function terms(...parts) {
  return [...new Set(parts.join(' ').toLowerCase().match(/[a-z0-9]+/g))]
    .filter(w => w.length >= 2 && w.length <= 48 && !stop.has(w)).slice(0,12);
}

export function relevant(rows, words) {
  const seen = new Set();
  const anchors=words.filter(w=>w.length>3&&!['known','study','effects','effect','results','findings','reported','limitations','about','show','data','found','research'].includes(w));
  return rows.filter(row => {
    const text = (row.title+' '+row.body).toLowerCase();
    const tokens=new Set(text.match(/[a-z0-9]+/g));
    if(!anchors.length||anchors.filter(w=>tokens.has(w)).length<Math.min(2,anchors.length)
       ||!anchors.some(w=>row.body.toLowerCase().split(/[^a-z0-9]+/).includes(w))
       ||!/^PMC\d+$/.test(row.paper)||!row.rights||seen.has(row.paper))return false;
    seen.add(row.paper);
    return true;
  }).slice(0,6);
}

export function excerpt(hit, words) {
  const pieces = hit.body.split(/(?<=[.!?])\s+/).filter(x=>x.length>=32);
  const score = x => words.filter(w=>x.toLowerCase().includes(w)).length;
  return (pieces.sort((a,b)=>score(b)-score(a))[0] || hit.body).trim();
}

export function answer(rows, words) {
  if (!rows.length) return 'No supporting passages matched. Try more specific terms or expand your search scope.';
  const quotes = rows.map((r,i)=>'“'+excerpt(r,words)+'” ['+(i+1)+']');
  const limits = rows.flatMap((r,i)=>/\blimitation(s)?\b|small sample|underpowered/i.test(r.body)?['['+(i+1)+']']:[]);
  return ['Extracted evidence from '+rows.length+(rows.length===1?' article':' distinct articles'),...quotes,
    limits.length?'Check possible limitations in '+limits.join(', '):'Check the methods and limitations in the original articles.'].join('\n\n');
}

export function validSynthesis(str, rows) {
  const lines = str.trim().split('\n').filter(x=>x.trim());
  if (!lines.length || lines.some(line=>{
    const match = /^(.{15,500}?)\s*\[(\d+)\]\s*$/.exec(line.trim());
    if (!match) return true;
    const source = rows[Number(match[2])-1];
    if(!source || /[\[\]]/.test(match[1]))return true;
    const statement=match[1].trim();
    return !source.body.split(/(?<=[.!?])\s+/).some(sentence=>sentence.trim()===statement);
  })) return '';
  return lines.join('\n');
}

export function coverage(papers, topic, setting) {
  const t=terms(topic), s=terms(setting);
  if (!t.length || !s.length) throw Error('Use specific topic and setting terms.');
  const result={topic,setting,total:papers.length,topicCount:0,settingCount:0,ids:[],topics:[]};
  for(const p of papers){
    const index = new Set((p.title+' '+p.terms).toLowerCase().match(/[a-z0-9]+/g));
    const a=t.every(w=>index.has(w)), b=s.every(w=>index.has(w));
    if(a){result.topicCount++;result.topics.push(p.id)}
    if(b)result.settingCount++;
    if(a&&b)result.ids.push(p.id);
  }
  result.priority = !result.topicCount?'Expand topic search before prioritising':
    !result.settingCount?'Verify setting vocabulary and regional coverage first':
    result.ids.length<3?'Prioritise checking sparse coverage in other libraries':
    'Compare designs, populations and reported outcomes before proposing new work';
  return result;
}

export const url = id=>'https://pmc.ncbi.nlm.nih.gov/articles/'+encodeURIComponent(id)+'/';
const methods = {
  'Scoping review':'Define population, concept and context. Register eligibility criteria and search strings. Search PubMed, Europe PMC and regional indexes, deduplicate and use two independent screeners with adjudication. Chart designs, outcomes and settings. Report exclusions, a flow diagram and a descriptive evidence map.',
  'Cohort study':'Specify eligibility, index date, exposure, comparator and follow-up window. Estimate sample size from local event rates, precision and expected attrition. Specify confounders before modelling. Estimate adjusted associations with confidence intervals and assess loss to follow-up.',
  'Cross-sectional study':'Define the sampling frame, measurement window and outcome. Estimate sample size from expected prevalence, target precision, design effect and nonresponse. Pilot measures, use probability sampling and report weighted estimates with confidence intervals. Avoid causal interpretation.',
  'Qualitative study':'Identify stakeholder groups and recruit purposively across sites. Justify sample adequacy by information power. Pilot a semi-structured interview guide, transcribe with consent and de-identify transcripts. Use reflexive thematic analysis and document discrepant cases.'
};
export function screened(map) {
  return map.hits.filter(h=>map.screening?.[h.paper]!=='background');
}
export function draft(map,design) {
  if(!map?.hits?.length || !Object.hasOwn(methods,design)) throw Error('Map a topic with supporting passages first.');
  const {topic,setting,topicCount,total,ids,priority}=map;
  const hits=screened(map);
  if(!hits.length)throw Error('All passages were excluded. Review the gap map before drafting.');
  const checked=hits.filter(h=>map.screening?.[h.paper]==='direct').length;
  return [
    '# '+topic+' in '+setting+' — '+design,
    'Working draft for independent review. The proposed gap is unvalidated.',
    '## Rationale and preliminary evidence',
    'Of '+total+' indexed articles, '+topicCount+' matched the topic and '+ids.length+' also matched the setting in titles or keywords. Mentions do not establish study location or a global evidence gap. '+priority+'.',
    'The researcher marked '+checked+' of '+hits.length+' cited articles as directly relevant to the setting. Treat unconfirmed sources as background until verified. This screening has not undergone expert adjudication.',
    ...hits.map((h,i)=>'> '+excerpt(h,terms(topic,setting)).replace(/\s+/g,' ')+' ['+(i+1)+']'),
    '## Question and objectives',
    'What evidence on '+topic+' applies to '+setting+'? Characterise the target population, document how outcomes are measured and identify barriers to interpreting or transferring findings. Confirm the primary question and outcome with local stakeholders.',
    '## Proposed methods',
    methods[design],
    'Specify sites, dates, eligibility, quality checks, missing data handling and sensitivity analyses with a methods reviewer before registration.',
    '## Ethics, resources and milestones',
    'Obtain an ethics determination, permissions and consent where applicable. Restrict data access and define retention. Budget staff time, database access, local engagement and dissemination using local quotations. Complete protocol review before data collection, then analysis, independent verification and reporting.',
    '## Sources to verify',
    ...hits.map((h,i)=>'['+(i+1)+'] '+h.title+' ('+h.year+'). '+(map.screening?.[h.paper]==='direct'?'Researcher marked direct. ':'Unconfirmed setting. ')+h.section+', passage '+h.ordinal+'. '+url(h.paper)+' '+h.rights)
  ].join('\n\n');
}

export const fields={neonatal:'Neonatal health',maternal:'Maternal health',devices:'Medical devices',imaging:'Medical imaging',digital:'Digital health',materials:'Biomaterials',prosthetics:'Prosthetics',development:'Device development',care:'Healthcare',publichealth:'Public health',pharmacy:'Pharmaceutical care',delivery:'Drug delivery',discovery:'Drug discovery'};
export const periods=['Before 2020','2020–22','2023–25','2026+'];
export function matrix(papers,ids){
  const include=new Set(ids);
  const cells=Object.fromEntries(Object.keys(fields).map(key=>[key,periods.map(()=>[])]));
  for(const p of papers){
    if(!include.has(p.id)||!Object.hasOwn(cells,p.domain))continue;
    const year=Number(p.year);
    cells[p.domain][year<2020?0:year<2023?1:year<2026?2:3].push(p);
  }
  return cells;
}

export function citation(text,source,position){
  const ref=url(source.id);
  const previous=text.split('\n').find(line=>/^\[\d+\]/.test(line)&&line.includes(ref));
  const n=previous?Number(previous.match(/\d+/)[0]):1+Math.max(0,...Array.from(text.matchAll(/\[(\d{1,5})\]/g),m=>Number(m[1])));
  const marker=' ['+n+']';
  const appendix=previous?'':(text.includes('## Sources to verify')?'':'\n\n## Sources to verify')+
    '\n\n['+n+'] '+source.title.replace(/\s+/g,' ')+' '+ref;
  return {value:text.slice(0,position)+marker+text.slice(position)+appendix,end:position+marker.length};
}

export function transcript(history){
  return history.map(turn=>['## '+turn.question,turn.text,...turn.hits.map((h,i)=>
    '['+(i+1)+'] '+h.title+' · '+h.section+' · '+h.ordinal+' · '+url(h.paper)+' '+h.rights)].join('\n\n')).join('\n\n---\n\n');
}

export async function catalogueRows(){
  const parts=await Promise.all(['/core.json','/supplement.json','/regional.json'].map(async path=>{
    const res=await fetch(path,{signal:AbortSignal.timeout(60000)});
    if(!res.ok)throw Error('Library unavailable. Retry shortly.');
    return res.json();
  }));
  const rows=parts.flat();
  if(rows.length!==2800 || new Set(rows.map(p=>p.id)).size!==rows.length ||
     rows.some(p=>!/^PMC\d+$/.test(p.id)||!Object.hasOwn(fields,p.domain)))throw Error('Incomplete collection. Reload the library.');
  return rows;
}

export async function workspaceRows(){
  const [core,health,body]=await Promise.all([catalogueRows(),...['/health.json','/body-terms.json'].map(async path=>{
    const response=await fetch(path);
    if(!response.ok)throw Error('Supplement unavailable.');
    return response.json();
  })]);
  const rows=core.concat(health.filter(r=>Object.hasOwn(body,r[0])).map(([id,domain,title,journal,year,doi,pmid,regional_query])=>({
    id,domain,title,journal,year,doi,pmid,regional_query,terms:body[id][1]
  })));
  if(rows.length!==10000||new Set(rows.map(r=>r.id)).size!==10000)throw Error('Incomplete workspace collection.');
  return rows;
}

// Editorial descriptions come from the abstracts of these specific records.
// Other features use catalogue overlap, never inferred clinical outcomes.
const briefs={
  PMC12193846:['Are newborn units ready?', 'Across 65 newborn units in Kenya, Malawi, Nigeria and Tanzania, the median standards-based readiness score rose from 51% at baseline to 60% in 2023.','newborn'],
  PMC11467854:['A second look at chest X-rays.', 'In a childhood TB study, reviewers read 278 of 309 selected X-rays again. Transferring the images and finding time for a second reading were two obstacles.','chest'],
  PMC11902706:['Can a watch measure oxygen?', 'Researchers tested blood oxygen readings from a phone and a watch. They called for further testing in people with darker skin tones.','oximetry'],
  PMC12021854:['Keeping newborns warm.', 'A study in three hospitals in western Kenya identified keeping newborns warm during transfers as an ongoing challenge.','newborn'],
  PMC12758792:['Digital care, local questions.', 'What does it take to support primary care with digital tools? This paper looks at health systems in sub-Saharan Africa.','digital']
};
const excluded=new Set('among about through against using study findings evidence analysis studies research review health results based effect factors evaluation systematic clinical patients impact cross sectional retrospective experience assessment associated african Africa hospital treatment randomized trial methods outcomes diseases approach survey africa prospective qualitative national global population'.toLowerCase().split(' '));
export function story(p,collection,counts){
  const lead=briefs[p.id];
  const candidates=(p.title.toLowerCase().match(/[a-z]{5,}/g)||[]).filter(t=>!excluded.has(t)&&counts.get(t)>=4);
  const word=lead?.[2]||candidates.sort((a,b)=>counts.get(a)-counts.get(b))[0];
  const useTerm=word&&p.tokens.has(word);
  const matches=collection.filter(row=>useTerm?row.tokens.has(word):row.domain===p.domain);
  const topic=useTerm?word[0].toUpperCase()+word.slice(1):(fields[p.domain]||({materials:'Biomaterials',prosthetics:'Prosthetics',development:'Device development',care:'Healthcare',publichealth:'Public health',informatics:'Bioinformatics',pharmacy:'Pharmaceutical care',delivery:'Drug delivery',discovery:'Drug discovery'})[p.domain]);
  const title=lead?.[0]||(p.title.length<=64?p.title:topic+' in focus.');
  const fact=lead?.[1]||(p.title.length<=64?
    (useTerm?matches.length+' papers mention “'+word+'” in their titles or indexed terms.':matches.length+' papers are indexed in this field.')+' Explore how the studies differ across years.':
    (p.title.length>185?p.title.slice(0,182).replace(/\s+\S*$/,'')+'…':p.title));
  return {title,fact,topic,matches};
}
