'use strict';
const $=id=>document.getElementById(id);
const fields={neonatal:'Neonatal health',maternal:'Maternal health',devices:'Medical devices',imaging:'Medical imaging',digital:'Digital health'};
const el=(tag,text)=>{const n=document.createElement(tag);n.textContent=text;return n};
const link=(text,p)=>{const a=el('a',text);a.href='https://europepmc.org/articles/'+p.id;a.target='_blank';a.rel='noopener noreferrer';return a};
const endpoint=location.hostname==='medintel.dev'?'https://app.medintel.dev/':'';
if(location.hostname.endsWith('.medintel.dev')||endpoint)$('review').href='https://review.medintel.dev/';
for(let n=0;n<24;n++){
  const path=document.createElementNS('http://www.w3.org/2000/svg','path');
  path.setAttribute('d','M0 '+(95+n*3)+' Q70 '+(145-n*6)+' 145 '+(73+n*2)+' T300 '+(20+n*4));
  path.setAttribute('fill','none');path.setAttribute('stroke','#84d2ab');path.setAttribute('opacity',.12+n*.018);path.setAttribute('stroke-width','.8');$('wave').append(path);
}
let papers=[],onlySaved=false,limit=10,query='',saved=new Set();
const storage='medintel.public.reading.v1';
try{saved=new Set(JSON.parse(localStorage.getItem(storage)||'[]'))}catch{}
const show=(title,...items)=>{$('details').replaceChildren(el('h2',title),...items);$('info').showModal()};
$('about').onclick=()=>show('How to use this library',...[
  'This public beta covers 500 sources in each of five fields. Search titles, journal names, identifiers and selected keywords extracted from 116,508 full-text passages. Open a title to read the original article.',
  'All words must match. Title matches rank first. A word can appear in background material or references. Results do not establish a study location, clinical benefit or research gap. A missing result does not mean no research exists.',
  'The Africa filter reflects the search used to collect a paper. Expert review of the Nigerian phototherapy pilot is separate and ongoing.',
  'Search runs in your browser. Saved IDs stay on this device and site until removed or site data is cleared. Anyone using this browser profile may see the list. No account is needed for this library. Invited researchers can import saved IDs from app.medintel.dev in their cloud workspace. Do not enter patient information.',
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
  button.textContent=endpoint?'Open in workspace ↗':saved.has(p.id)?'✓ Saved':'+ Save';
  button.setAttribute('aria-pressed',saved.has(p.id));
}
function card(p){
  const article=el('article',''),top=el('div',''),title=el('h3',''),button=el('button','');
  mark(p,button);button.onclick=()=>save(p,button);
  top.append(el('b',fields[p.domain]),el('span',p.year),button);
  title.append(link(p.title+' ↗',p));
  article.append(top,title,el('p',[p.journal,p.id,p.doi].filter(Boolean).join(' · ')));
  return article;
}
function render(){
  update();
  const words=query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const rows=papers.filter(p=>(!onlySaved||saved.has(p.id))&&(!$('field').value||p.domain===$('field').value)&&
    (!$('year').value||Number(p.year)>=Number($('year').value))&&(!$('region').checked||p.regional_query)&&words.every(t=>p.index.includes(t)));
  const score=p=>words.filter(t=>p.title.toLowerCase().includes(t)).length;
  rows.sort((a,b)=>($('sort').value==='Relevance'?score(b)-score(a):0)||($('sort').value==='Oldest'?1:-1)*(Number(a.year)-Number(b.year))||a.id.localeCompare(b.id));
  $('count').textContent=rows.length.toLocaleString('en')+(rows.length===1?' paper':' papers');
  $('results').replaceChildren(...rows.slice(0,limit).map(card));
  if(!rows.length)$('results').append(el('p',onlySaved&&!saved.size?'Save papers from All papers to build a list in this browser.':'No matches in this collection. Try fewer terms or reset the filters.'));
  $('more').hidden=limit>=rows.length;
}
function reset(list=false){
  onlySaved=list;query=$('q').value='';limit=10;
  $('field').value=$('year').value='';$('region').checked=false;$('sort').selectedIndex=0;render();
}
function search(){
  query=$('q').value.trim();limit=10;
  render();
}
$('search').onsubmit=e=>{e.preventDefault();search()};
$('q').oninput=search;
for(const id of ['field','year','region','sort'])$(id).onchange=search;
$('more').onclick=()=>{limit+=10;render()};
$('reset').onclick=()=>reset(onlySaved);
$('all').onclick=()=>reset();
$('saved').onclick=()=>{if(endpoint)location.href=endpoint+'#list';else reset(true)};
document.querySelectorAll('.examples button').forEach(b=>b.onclick=()=>{reset();$('q').value=b.textContent;search()});
const selected=()=>papers.filter(p=>saved.has(p.id));
$('compare').onclick=()=>{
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
$('export').onclick=()=>{
  const data=selected().map(p=>[['TY','JOUR'],['TI',p.title],['JO',p.journal],['PY',p.year],['DO',p.doi],['AN',p.id],['UR',link('',p).href],['ER','']].filter(([k,v])=>v||k==='ER').map(([k,v])=>k+'  - '+String(v).replace(/[\r\n]/g,' ')).join('\r\n')).join('\r\n\r\n');
  const a=el('a','');a.href=URL.createObjectURL(new Blob([data+'\r\n'],{type:'application/x-research-info-systems'}));a.download='medintel.ris';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
async function load(){
  try{
    const response=await fetch('/catalogue',{signal:AbortSignal.timeout(60000)});
    const rows=await response.json();
    if(rows.length!==2500||!rows.every(p=>/^PMC\d+$/.test(p.id)&&fields[p.domain]))throw Error();
    papers=rows.map(p=>({...p,index:[p.title,p.id,p.doi,p.pmid,p.journal,p.terms].join(' ').toLowerCase()}));
    saved=new Set(selected().map(p=>p.id));
    for(const [id,name] of Object.entries(fields))$('field').add(new Option(name,id));
    for(const y of [...new Set(papers.map(p=>p.year))].filter(Boolean).sort().reverse())$('year').add(new Option(y,y));
    if(location.hash==='#list')reset(true);
    else{if(/^#paper=PMC\d+$/.test(location.hash))$('q').value=location.hash.slice(7);search()}
  }catch{
    $('count').textContent='The library could not load.';
    const retry=el('button','Retry');retry.onclick=()=>location.reload();$('results').replaceChildren(retry);
  }
}
load();
