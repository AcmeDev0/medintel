import {terms,relevant,answer,validSynthesis,coverage,draft,url,screened} from './lab-core.mjs';

if(location.hostname!=='app.medintel.dev' && !['localhost','127.0.0.1'].includes(location.hostname)){
  location.replace('https://app.medintel.dev/workspace');
  throw Error('Use the workspace domain.');
}
const base='SUPABASE_URL', key='PUBLISHABLE_KEY', path='/rest/v1/mi_projects';
const $=id=>document.getElementById(id);
function el(tag,text){
  const node=document.createElement(tag);
  if(text!=null)node.textContent=text;
  return node;
}
let token,active,projects=[],catalogue,activate=false,renaming=false,busy=false,worker,expiry;
function notice(message='',warn=false){
  $('notice').textContent=message;
  $('notice').className=warn?'warn':'';
}
function task(fn){
  return async event=>{
    event?.preventDefault();
    if(busy)return;
    busy=true;
    $('lab').inert=$('gate').inert=true;
    notice('Working…');
    try{
      await fn();
      if($('notice').textContent==='Working…')notice();
    }catch(e){
      notice(e.message,true);
      $('notice').scrollIntoView({block:'nearest'});
    }finally{
      busy=false;
      $('lab').inert=$('gate').inert=false;
    }
  };
}
async function request(route,method='GET',data){
  const headers={apikey:key};
  if(data)headers['Content-Type']='application/json';
  if(token)headers.Authorization='Bearer '+token;
  if(route.startsWith(path)&&method!=='GET')headers.Prefer='return=representation';
  const r=await fetch(base+route,{method,headers,body:JSON.stringify(data),cache:'no-store',signal:AbortSignal.timeout(45000)});
  if(!r.ok){
    if(route.includes('enroll'))throw Error('Invitation unavailable or password rejected. Check the code or contact the organiser.');
    if(!token)throw Error('Sign-in failed. Check your researcher ID and password.');
    if(r.status===401)throw Error('Session expired. Export unsaved edits and sign in again.');
    throw Error('Cloud request failed ('+r.status+'). Check your connection and project limits.');
  }
  return r.status===204?null:r.json();
}
function mode(next){
  activate=next;
  $('user').value=$('password').value='';
  $('loginLabel').textContent=next?'Single-use invitation':'Researcher ID';
  $('user').type=next?'password':'text';
  $('user').autocomplete=next?'off':'username';
  $('password').autocomplete=next?'new-password':'current-password';
  $('authTitle').textContent=next?'Create researcher ID':'Researcher sign-in';
  $('login').textContent=next?'Activate and sign in':'Sign in';
  $('switch').textContent=next?'Back to sign-in':'Activate an invitation';
  $('hint').textContent=next?'Choose a password of at least 14 characters, up to 70 bytes. Save your new ID and password. There is no email recovery.':'Sign in again after reloading or session expiry.';
}
$('switch').onclick=()=>{notice();mode(!activate)};
$('auth').onsubmit=task(async()=>{
  let handle=$('user').value.trim();
  const password=$('password').value;
  $('password').value='';
  if(activate){
    if(password.trim().length<14 || new TextEncoder().encode(password).length>70)throw Error('Choose a password of 14–70 bytes with at least 14 characters.');
    const created=await request('/functions/v1/lab-enroll','POST',{invite:handle,password});
    handle=created.handle;
    mode(false);
    $('user').value=handle;
    alert('Save your researcher ID now. There is no email recovery.\n\n'+handle);
  }
  if(!/^mi-[a-f0-9]{20}$/.test(handle))throw Error('Enter the researcher ID issued at activation.');
  const auth=await request('/auth/v1/token?grant_type=password','POST',{email:handle+'@lab.medintel.dev',password});
  if(auth.user.app_metadata.mi_lab!=='researcher')throw Error('Researcher access required.');
  token=auth.access_token;
  $('account').textContent='Researcher ID '+handle+' · 12 projects maximum · Last 10 exchanges per project · Download drafts before session expiry at '+new Date(Date.now()+auth.expires_in*1000).toLocaleTimeString();
  $('gate').hidden=true;
  $('lab').hidden=$('out').hidden=false;
  expiry=setTimeout(signOut,auth.expires_in*1000);
  await load();
});
function signOut(){
  clearTimeout(expiry);
  worker?.terminate();
  $('lab').replaceChildren();
  $('auth').reset();
  if(token)fetch(base+'/auth/v1/logout?scope=local',{method:'POST',keepalive:true,headers:{apikey:key,Authorization:'Bearer '+token}}).catch(()=>{});
  token=null;
  location.replace('/workspace');
}
$('out').onclick=signOut;
window.addEventListener('pageshow',event=>{if(event.persisted)location.reload()});

function tab(id){
  for(const button of document.querySelectorAll('[data-tab]')){
    const selected=button.dataset.tab===id;
    button.setAttribute('aria-pressed',String(selected));
    $(button.dataset.tab).hidden=!selected;
  }
}
for(const button of document.querySelectorAll('[data-tab]'))button.onclick=()=>tab(button.dataset.tab);

const clean=()=>!active||$('proposal').value===(active.state.proposal||'')||confirm('Discard unsaved proposal edits?');
function select(id){
  active=projects.find(p=>p.id===id)||projects[0];
  $('projects').replaceChildren(...projects.map(p=>new Option(p.name,p.id)));
  $('creation').hidden=!!active;
  renaming=false;
  $('name').value='';
  for(const id of ['desk','rename','download','remove'])$(id).hidden=!active;
  for(const id of ['ask','gap'])$(id).reset();
  tab('chat');
  if(!active)return;
  $('projects').value=active.id;
  $('proposal').value=active.state.proposal||'';
  $('design').selectedIndex=0;
  if(active.state.design)$('design').value=active.state.design;
  $('topic').value=active.state.map?.topic||'';
  $('setting').value=active.state.map?.setting||'';
  render();
}
async function load(id){
  projects=await request(path+'?order=updated_at.desc');
  select(id);
}
const target=()=>path+'?id=eq.'+active.id+'&revision=eq.'+active.revision;
async function save(changes,name=active.name){
  const state={...active.state,...changes};
  if(new Blob([JSON.stringify(state)]).size>480000)throw Error('Project full. Export it and start another.');
  const [saved]=await request(target(),'PATCH',{name,state});
  if(!saved)throw Error('Project changed elsewhere. Export any edits and reload.');
  Object.assign(active,saved);
  $('projects').selectedOptions[0].textContent=name;
  render();
  notice('Saved to cloud.');
}
$('projects').onchange=()=>{if(clean())select($('projects').value);else $('projects').value=active.id};
$('reload').onclick=task(async()=>{if(clean())await load(active?.id)});
function form(rename){
  renaming=rename;
  $('creation').hidden=false;
  $('name').value=rename?active.name:'';
  $('name').focus();
}
$('new').onclick=()=>form(false);
$('rename').onclick=()=>form(true);
$('cancel').onclick=()=>{$('creation').hidden=true};
$('creation').onsubmit=task(async()=>{
  const name=$('name').value.trim();
  if(!name)throw Error('Enter a project name.');
  if(renaming)await save({},name);
  else{
    if(!clean())return;
    const [p]=await request(path,'POST',{name});
    projects.unshift(p);
    select(p.id);
  }
  $('creation').hidden=true;
});
$('remove').onclick=task(async()=>{
  if(!confirm('Permanently delete '+active.name+' including its conversation and proposal?'))return;
  if(!(await request(target(),'DELETE')).length)throw Error('Reload the project before deleting it.');
  await load();
});
function download(name,content){
  const link=el('a');
  link.download=name;
  link.href=URL.createObjectURL(new Blob([content],{type:'text/plain;charset=utf-8'}));
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),10000);
}
$('download').onclick=()=>download('medintel.json',JSON.stringify({...active,state:{...active.state,proposal:$('proposal').value}},null,2));
$('exportDraft').onclick=()=>download('proposal.md',$('proposal').value);
$('saveDraft').onclick=task(()=>save({proposal:$('proposal').value,design:$('design').value}));

function model(kind,input){
  return new Promise(resolve=>{
    notice('Running local model… First use downloads model files. This may take several minutes.');
    worker??=new Worker('/lab-worker.js',{type:'module'});
    function done(output){
      clearTimeout(timer);
      if(!output){worker.terminate();worker=null}
      notice('Working…');
      resolve(output);
    }
    const timer=setTimeout(()=>done(null),240000);
    worker.onerror=()=>done(null);
    worker.onmessage=e=>done(e.data);
    worker.postMessage({kind,input});
  }).catch(()=>null);
}
async function search(words,scope=[],embedding=null){
  if(!words.length)throw Error('Enter a specific topic with at least one searchable term.');
  const rows=await request('/rest/v1/rpc/mi_search','POST',{pid:active.id,keywords:words,scope,embedding:embedding?JSON.stringify(embedding):null});
  return relevant(rows,words);
}
$('ask').onsubmit=task(async()=>{
  const question=$('question').value.trim(), history=active.state.history||[];
  const prior=$('follow').checked?history.at(-1):null;
  const context=prior?[prior.question,...prior.words].join(' '):'';
  const words=terms(question,context);
  const scoped=$('scope').value==='project';
  const scope=scoped?sources().map(p=>p.id):[];
  if(scoped&&!scope.length)throw Error('Save sources before using project scope.');
  const direct=$('engine').value==='model';
  const vector=direct?await model('embed',question+' '+context):null;
  const hits=await search(words,scope,vector);
  let text=answer(hits,words);
  if(hits.length && $('generate').checked){
    const prompt='Previous question '+(prior?.question||'none')+'\nLatest question '+question+'\n'+hits.map((h,i)=>'['+(i+1)+'] '+h.body).join('\n');
    const extract=validSynthesis(await model('generate',prompt)||'',hits);
    text+=extract?'\n\nAI interpretation · Citation and term overlap checked. Verify each claim against the source.\n'+extract:'\n\nLocal model unavailable or citation checks failed. Showing extractive results only.';
  }
  const method=vector?'MiniLM query':direct?'Local model unavailable, using article vectors':'Article vectors';
  const turn={question,words,text,hits,method,scope,previous:prior?.question};
  await save({history:[...history,turn].slice(-10)});
  $('question').value='';
  $('history').scrollIntoView({block:'start'});
});

async function library(){
  if(catalogue)return catalogue;
  const response=await fetch('/catalogue',{signal:AbortSignal.timeout(60000)});
  if(!response.ok)throw Error('Library unavailable. Retry shortly.');
  catalogue=await response.json();
  return catalogue;
}
function sources(){return active.state.sources||[]}
function add(rows){
  const items=new Map(sources().map(p=>[p.id,p]));
  for(const {id,title} of rows)items.set(id,{id,title});
  if(items.size>100)throw Error('Limit of 100 sources. Remove some before importing.');
  return save({sources:[...items.values()]});
}
$('import').onclick=task(async()=>{
  const ids=new Set(JSON.parse(localStorage.getItem('medintel.public.reading.v1')||'[]'));
  const rows=(await library()).filter(p=>ids.has(p.id));
  if(!rows.length)throw Error('Save papers in the library at app.medintel.dev first.');
  await add(rows);
});
$('gap').onsubmit=task(async()=>{
  const topic=$('topic').value.trim(),setting=$('setting').value.trim();
  const map=coverage(await library(),topic,setting);
  const ids=map.ids.length?map.ids:map.topics;
  const words=terms(topic,setting);
  map.hits=ids.length?await search(words,ids.length<=100?ids:[]):[];
  map.hits=map.hits.filter(h=>ids.includes(h.paper));
  const previous=active.state.map;
  if(previous?.topic===topic && previous.setting===setting)map.screening=previous.screening;
  else if(previous?.screening && !confirm('Replace the previous map and its screening decisions?'))return;
  delete map.topics;
  await save({map});
});
$('draft').onclick=task(async()=>{
  const design=$('design').value;
  const proposal=draft(active.state.map,design);
  if($('proposal').value&&!confirm('Replace the existing proposal using the latest map?'))return;
  await save({proposal,design});
  $('proposal').value=proposal;
});
function link(id,title){
  const a=el('a',title);
  a.href=url(id);a.target='_blank';a.rel='noopener';
  return a;
}
function evidence(parent,hits){
  hits.forEach((h,i)=>{
    const details=el('details');
    details.append(el('summary','['+(i+1)+'] '+h.title),el('blockquote',h.body),
      el('p',[h.section,'Passage '+h.ordinal,h.year,h.rights].join(' · ')),link(h.paper,h.paper+' ↗ '));
    if(!sources().some(p=>p.id===h.paper)){
      const button=el('button','+ Save source');
      button.onclick=task(()=>add([{id:h.paper,title:h.title}]));
      details.append(button);
    }else details.append(' · Saved');
    parent.append(details);
  });
}
function render(){
  const {history=[],map}=active.state;
  $('history').replaceChildren();
  for(const turn of [...history].reverse()){
    const row=el('article');
    row.append(el('h3',turn.question),el('p',turn.method+' · '+(turn.scope.length?'Project sources':'Full index')+' · '+turn.words.join(', ')));
    if(turn.previous)row.append(el('p','Following up on “'+turn.previous+'”'));
    row.append(el('p',turn.text));
    evidence(row,turn.hits);
    $('history').append(row);
  }
  $('papers').replaceChildren();
  for(const p of sources()){
    const row=el('article'), button=el('button','Remove');
    button.onclick=task(()=>save({sources:sources().filter(x=>x.id!==p.id)}));
    row.append(link(p.id,p.title),' · ',button);
    $('papers').append(row);
  }
  $('coverage').replaceChildren();
  if(!map)return;
  const row=el('article'), metrics=el('div');
  metrics.className='metrics';
  for(const label of [map.total+' papers',map.topicCount+' topic',map.settingCount+' setting',map.ids.length+' both'])metrics.append(el('b',label));
  row.append(el('h3',map.topic+' · '+map.setting),metrics,el('p',map.priority),
    el('p','Exact terms in titles and indexed keywords only. A mention does not establish study location. No count proves a research gap.'),
    el('p',map.hits.length?(map.ids.length?'Matching articles':'Topic only — setting evidence missing'):'No supporting passages. Try different terms.'));
  if(map.hits.length){
    const direct=map.hits.filter(h=>map.screening?.[h.paper]==='direct').length;
    row.append(el('h3','Check study setting'),el('p',direct+' marked direct · '+(map.hits.length-screened(map).length)+' excluded from new drafts. Review methods in each original article before marking direct. These decisions are yours and do not update the expert pilot.'));
    for(const hit of map.hits){
      const label=el('label'), input=el('select');
      label.append(link(hit.paper,hit.paper+' ↗ '),hit.title);
      for(const [text,value] of [['Unconfirmed','unknown'],['Direct evidence for this setting','direct'],['Exclude from draft','background']]){
        input.append(new Option(text,value));
      }
      input.value=map.screening?.[hit.paper]||'unknown';
      input.onchange=task(async()=>{
        const screening={...map.screening,[hit.paper]:input.value};
        try{await save({map:{...map,screening}})}catch(e){render();throw e}
      });
      label.append(input);
      row.append(label);
    }
    row.append(el('h3','Retrieved passages'));
  }
  evidence(row,map.hits);
  $('coverage').append(row);
}
