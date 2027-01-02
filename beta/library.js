'use strict';
const $=id=>document.getElementById(id);
const fields={materials:'Biomaterials',prosthetics:'Prosthetics and rehabilitation',development:'Medical device development',care:'Healthcare',publichealth:'Public health',informatics:'Bioinformatics',pharmacy:'Pharmaceutical care',delivery:'Drug delivery',discovery:'Drug discovery',neonatal:'Neonatal health',maternal:'Maternal health',devices:'Medical devices',imaging:'Medical imaging',digital:'Digital health'};
const el=(tag,text)=>{const n=document.createElement(tag);n.textContent=text;return n};
const link=(text,p)=>{const a=el('a',text);a.href='https://europepmc.org/articles/'+p.id;a.target='_blank';a.rel='noopener noreferrer';return a};
const endpoint=location.hostname==='medintel.dev'?'https://app.medintel.dev/library':'';
let paged=document.body?.dataset?.paged==='yes'&&location.search!=='?local',controller,timer,started=false,loaded;
function local(){
  if(!paged)return loaded;
  paged=false;controller?.abort();clearTimeout(timer);
  return loaded=load();
}
async function remote(next=false){
  clearTimeout(timer);
  controller?.abort();
  const current=controller=new AbortController();
  const body={q:query,field:$('field').value,access:$('access').value,year:$('year').value,
    region:$('region').checked,sort:$('sort').value,offset:next?papers.length:0,init:!started};
  $('more').disabled=true;
  try{
    const r=await fetch('/api/library',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify(body),signal:AbortSignal.any([current.signal,AbortSignal.timeout(12000)])});
    if(!r.ok)throw Error();
    const data=await r.json();
    if(current.signal.aborted)return;
    if(!started){
      for(const [id,name] of Object.entries(fields))$('field').add(new Option(name,id));
      for(const y of data.years)$('year').add(new Option(y,y));
      started=true;
      window.dispatchEvent(new CustomEvent('libraryready',{detail:{papers:data.sample,fields,sample:true}}));
    }
    papers=next?[...papers,...data.rows]:data.rows;
    update();
    $('count').textContent=data.total.toLocaleString('en')+(data.total===1?' paper':' papers');
    if(!next)$('results').replaceChildren();
    $('results').append(...data.rows.map(card));
    if(!data.total)$('results').append(el('p','No matches. Try fewer terms.'));
    $('more').hidden=papers.length>=data.total;
  }catch{
    if(!current.signal.aborted)await local();
  }finally{if(controller===current)$('more').disabled=false}
}
let papers=[],onlySaved=false,limit=10,query='',saved=new Set();
const storage='medintel.public.reading.v1';
try{saved=new Set(JSON.parse(localStorage.getItem(storage)||'[]'))}catch{}
const show=(title,...items)=>{$('details').replaceChildren(el('h2',title),...items);$('info').showModal()};
$('about').onclick=()=>show('How to use this library',...[
  'Research spotlights combine selected abstract summaries and catalogue titles with counts from this collection. The animated ginkgo is decorative. Open the study before interpreting results.',
  'Workspace search covers full passage indexes and selected passages. A selected passage represents one section only. Discovery-only records provide metadata. AI reading pairs use similarity between average MiniLM passage vectors. Always check original study designs and findings. Search titles, journal names, identifiers and selected keywords extracted from indexed full-text passages. Open a title to read the original article.',
  'All words must match. Title matches rank first. A word can appear in background material or references. Results do not establish a study location, clinical benefit or research gap. A missing result does not mean no research exists.',
  'The Africa filter reflects the search used to collect a paper. Expert review of the Nigerian phototherapy pilot is separate and ongoing.',
  'Search is paginated on MedIntel. Reading lists use a local copy of the catalogue. Saved IDs stay on this device and site until removed or site data is cleared. Anyone using this browser profile may see the list. No account is needed for this library. Researchers can import saved IDs from app.medintel.dev in their cloud workspace. Do not enter patient information.',
  'Select two to five saved papers to compare bibliographic details. Export your list as RIS for Zotero. Check author information and citation details against the originals.'
].map(t=>el('p',t)));
function update(){
  $('saved').textContent='Reading list ('+saved.size+')';
  $('compare').disabled=saved.size<2;
  $('export').disabled=!saved.size;
  $('all').setAttribute('aria-pressed',!onlySaved);
  $('saved').setAttribute('aria-pressed',onlySaved);
}
function save(p,button){
  if(endpoint){location.href=endpoint+'#paper='+p.id;return}
  if(saved.has(p.id))saved.delete(p.id);else saved.add(p.id);
  try{localStorage.setItem(storage,JSON.stringify([...saved]))}catch{show('Temporary list',el('p','Storage is unavailable. Export your list before leaving.'))}
  if(onlySaved)render();else{update();mark(p,button)}
}
function mark(p,button){
  button.textContent=endpoint?'Save in app ↗':saved.has(p.id)?'Saved':'Save';
  button.setAttribute('aria-pressed',saved.has(p.id));
}
function card(p){
  const article=el('article',''),top=el('div',''),title=el('h3',''),button=el('button','');
  mark(p,button);button.onclick=()=>save(p,button);
  article.dataset.domain=p.domain;
  top.append(el('b',fields[p.domain]+' · '+(p.representative?'Selected passage':p.discovery?'Discovery only':'Passage index')),el('span',p.year),button);
  title.append(link(p.title+' ↗',p));
  article.append(top,title,el('p',[p.journal,p.id,p.doi].filter(Boolean).join(' · ')));
  return article;
}
function render(){
  if(paged&&!onlySaved)return remote(limit>10);
  if(paged&&onlySaved)return local();
  update();
  const words=query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const rows=papers.filter(p=>(!onlySaved||saved.has(p.id))&&(!$('field').value||p.domain===$('field').value)&&
    (!$('access').value||p.access===$('access').value)&&(!$('year').value||Number(p.year)>=Number($('year').value))&&(!$('region').checked||p.regional_query)&&words.every(t=>p.index.includes(t)));
  const scores=new Map();
  if(words.length&&$('sort').value==='Relevance')for(const p of rows){const title=p.title.toLowerCase();scores.set(p,words.filter(t=>title.includes(t)).length)}
  rows.sort((a,b)=>(scores.size?scores.get(b)-scores.get(a):0)||($('sort').value==='Oldest'?1:-1)*(Number(a.year)-Number(b.year))||a.id.localeCompare(b.id));
  $('count').textContent=rows.length.toLocaleString('en')+(rows.length===1?' paper':' papers');
  $('results').replaceChildren(...rows.slice(0,limit).map(card));
  if(!rows.length)$('results').append(el('p',onlySaved&&!saved.size?'Save papers from All papers to build a list in this browser.':'No matches in this collection. Try fewer terms or reset the filters.'));
  $('more').hidden=limit>=rows.length;
}
function reset(list=false){
  onlySaved=list;query=$('q').value='';limit=10;
  $('field').value=$('year').value=$('access').value='';$('region').checked=false;$('sort').selectedIndex=0;render();
}
function search(){
  query=$('q').value.trim();limit=10;
  render();
}
$('search').onsubmit=e=>{e.preventDefault();search()};
$('q').oninput=()=>{
  if(!paged)return search();
  controller?.abort();clearTimeout(timer);
  $('more').disabled=true;
  timer=setTimeout(search,350);
};
for(const id of ['field','year','region','sort','access'])$(id).onchange=search;
$('more').onclick=()=>{limit+=10;render()};
$('reset').onclick=()=>reset(onlySaved);
$('all').onclick=()=>reset();
$('saved').onclick=()=>{if(endpoint)location.href=endpoint+'#list';else reset(true)};
document.querySelectorAll('.examples button').forEach(b=>b.onclick=()=>{reset();$('q').value=b.textContent;search()});
const selected=()=>papers.filter(p=>saved.has(p.id));
$('compare').onclick=async()=>{
  await local();
  const choices=selected().map(p=>{
    const label=el('label',''),input=el('input','');input.type='checkbox';input.value=p.id;input.checked=saved.size<=5;
    label.append(input,document.createTextNode(p.title));return label;
  });
  const run=el('button','Compare selected');run.className='primary';
  const msg=el('p','Choose 2–5 papers.');
  run.onclick=()=>{
    const chosen=selected().filter((p,i)=>choices[i].firstChild.checked);
    if(chosen.length<2||chosen.length>5){msg.textContent='Select at least two and at most five papers.';return}
    const shared=chosen[0].terms.split(' ').filter(t=>chosen.every(p=>p.terms.split(' ').includes(t)));
    $('details').replaceChildren(el('h2','Source comparison'),el('p','Shared indexed keywords · '+(shared.join(', ')||'None')),
      ...chosen.map(p=>{const row=card(p);row.querySelector('button').remove();row.append(el('p','Indexed terms · '+p.terms.split(' ').slice(0,14).join(', ')),el('p','Licence · '+p.license));return row}),
      el('p','Open the papers to verify methods, populations and outcomes. Keyword overlap alone cannot establish a research gap.'));
  };
  show('Compare sources',...choices,msg,run);
};
$('export').onclick=async()=>{
  await local();
  const data=selected().map(p=>[['TY','JOUR'],['TI',p.title],['JO',p.journal],['PY',p.year],['DO',p.doi],['AN',p.id],['UR',link('',p).href],['ER','']].filter(([k,v])=>v||k==='ER').map(([k,v])=>k+'  - '+String(v).replace(/[\r\n]/g,' ')).join('\r\n')).join('\r\n\r\n');
  const a=el('a','');a.href=URL.createObjectURL(new Blob([data+'\r\n'],{type:'application/x-research-info-systems'}));a.download='medintel.ris';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
async function load(){
  try{
    const {catalogueRows}=await import('./lab-core.mjs');
    const get=async path=>{
      const res=await fetch(path,{signal:AbortSignal.timeout(30000)});
      if(!res.ok)throw Error();
      return res.json();
    };
    const [rows,extra,health,body]=await Promise.all([catalogueRows().catch(()=>[]),get('/discovery.json').catch(()=>[]),
      get('/health.json').catch(()=>[]),get('/body-terms.json').catch(()=>({}))]);
    try{
      if(rows.length!==2800||extra.length!==2200||health.length!==20000||Object.keys(body).length!==7200)
        $('results').before(el('p','Some collection data could not be loaded. Refresh to retry.'));
      const known=new Set(rows.map(p=>p.id));
      rows.push(...[...extra,...health].filter(p=>!known.has(p[0])).map(([id,domain,title,journal,year,doi,pmid,regional_query=false])=>({
        regional_query,access:body[id]?'workspace':'metadata',
        id,domain,title,journal,year,doi,pmid,representative:!!body[id],discovery:!body[id],license:'Check original article',
        terms:body[id]?.[1]||[...new Set(title.toLowerCase().match(/[a-z]{5,}/g)||[])].join(' ')
      })));
    }catch{
      $('results').before(el('p','Additional discovery collections are unavailable. Showing full-text indexed papers only.'));
    }
    if(!rows.length)throw Error("No collections available");
    papers=rows.map(p=>({access:'workspace',...p,index:[p.title,p.id,p.doi,p.pmid,p.journal,p.terms].join(' ').toLowerCase()}));
    window.dispatchEvent(new CustomEvent('libraryready',{detail:{papers,fields}}));
    if(started){render();return}
    for(const [id,name] of Object.entries(fields).filter(([id])=>rows.some(p=>p.domain===id)))$('field').add(new Option(name,id));
    for(const y of [...new Set(papers.map(p=>p.year))].filter(Boolean).sort().reverse())$('year').add(new Option(y,y));
    if(onlySaved||location.hash==='#list')reset(true);
    else{if(/^#paper=PMC\d+$/.test(location.hash))$('q').value=location.hash.slice(7);search()}
  }catch{
    $('count').textContent='The library could not load.';
    const retry=el('button','Retry');retry.onclick=()=>location.reload();$('results').replaceChildren(retry);
  }
}
if(document.body?.dataset?.paged==='yes'&&!paged){
  $('publicSearch').textContent='Local search · Full catalogue and AI reading pairs';
}
if(paged){
  if(/^#paper=PMC\d+$/.test(location.hash))$('q').value=location.hash.slice(7);
  if(location.hash==='#list')reset(true);else search();
}else loaded=load();
