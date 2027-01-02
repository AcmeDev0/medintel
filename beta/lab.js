import {remember,rerank,topicKey} from './evidence-policy.mjs';
import {businessView} from './business.mjs';
import {factoryView} from './factory.mjs';
import {planner} from './planner.mjs';
import {terms,relevant,answer,validSynthesis,coverage,draft,url,screened,fields,periods,matrix,citation,transcript,workspaceRows} from './lab-core.mjs';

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
let token,active,projects=[],catalogue,activate=false,register=false,accountEmail,renaming=false,busy=false,worker,expiry;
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
async function request(route,method='GET',data,bearer=token){
  const headers={apikey:key};
  if(data)headers['Content-Type']='application/json';
  if(bearer)headers.Authorization='Bearer '+bearer;
  if((route.startsWith(path)||route.startsWith('/rest/v1/mi_source_opinions'))&&method!=='GET')headers.Prefer='return=representation';
  const r=await fetch(base+route,{method,headers,body:JSON.stringify(data),cache:'no-store',signal:AbortSignal.timeout(45000)});
  if(!r.ok){
    if(route.includes('mi_business'))throw Error('This action could not be saved. Check the fields, access or availability.');
    if(route.includes('lab-account')&&r.status!==429)throw Error('Account request failed. Check your password or recovery code.');
    if(r.status===429)throw Error('Too many attempts. Please try again later.');
    if(route.includes('register'))throw Error(r.status===409?'Unable to register. Try signing in.':'Registration unavailable. Check the details or try again later.');
    if(route.includes('enroll'))throw Error('Invitation unavailable or password rejected. Check the code or contact the organiser.');
    if(route.includes('/verify'))throw Error('Invalid or expired code. Request another one.');
    if(route.includes('/recover')||route.includes('/otp'))throw Error('Unable to send a code. Please try again later.');
    if(route==='/auth/v1/user'&&method==='PUT')throw Error('Unable to update the password. Choose a different password or request a fresh code.');
    if(route.includes('grant_type=pkce'))throw Error('Google sign-in expired. Please start again.');
    if(!token)throw Error('Check your email or username and password.');
    if(r.status===401)throw Error('Session expired. Export unsaved edits and sign in again.');
    throw Error('Cloud request failed ('+r.status+'). Check your connection and project limits.');
  }
  return r.status===204||(route.startsWith('/rest/v1/mi_evidence')&&method!=='GET')?null:r.json();
}
const mailReady='MAIL_ENABLED'==='yes';
let googleReady=false,mailStep='',mailSession;
function emailAddress(value){
  const email=value.trim().toLowerCase();
  if(!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)||email.endsWith('@lab.medintel.dev'))throw Error('Enter a valid email address.');
  return email;
}
function mailForm(step,email=''){
  mailStep=step;mailSession=null;
  $('auth').hidden=true;$('mailForm').hidden=false;
  $('mailAddress').value=email;
  $('mailAddress').readOnly=step!=='request';
  $('mailTitle').textContent=step==='request'?'Reset password':'Verify your email';
  $('otpWrap').hidden=$('resetWrap').hidden=step==='request';
  $('otp').readOnly=false;
  $('otp').required=$('resetSecret').required=step!=='request';
  $('otp').value=$('resetSecret').value='';
  $('mailSubmit').textContent=step==='request'?'Send code':'Verify and save password';
  notice(step==='request'?'':'Check your inbox for a one-time code.');
}
async function sendCode(email,recovery){
  if(!mailReady)throw Error('Email delivery is being set up. Please try again later.');
  await request('/auth/v1/'+(recovery?'recover':'otp'),'POST',recovery?{email}:{email,create_user:true});
  mailForm(recovery?'recovery':'email',email);
}
$('emailReset').onclick=()=>mailForm('request',$('user').value.includes('@')?$('user').value:'');
$('cancelMail').onclick=()=>{
  mailSession=null;$('mailForm').reset();$('mailForm').hidden=true;$('auth').hidden=false;mode(false);notice();
};
$('mailForm').onsubmit=task(async()=>{
  const email=emailAddress($('mailAddress').value);
  if(mailStep==='request')return sendCode(email,true);
  const password=$('resetSecret').value;
  if(password.trim().length<14||new TextEncoder().encode(password).length>70)throw Error('Choose a different password of at least 14 characters.');
  mailSession??=await request('/auth/v1/verify','POST',{email,token:$('otp').value.trim(),type:mailStep});
  if(!mailSession.access_token||mailSession.user.email.toLowerCase()!==email||!mailSession.user.email_confirmed_at)throw Error('Verification failed.');
  $('otp').readOnly=true;
  await request('/auth/v1/user','PUT',{password},mailSession.access_token);
  await request('/auth/v1/logout?scope=global','POST',undefined,mailSession.access_token).catch(()=>{});
  $('cancelMail').onclick();$('user').value=email;notice('Password saved. Sign in to continue.');
});
$('google').onclick=task(async()=>{
  if(!googleReady)return;
  const encode=bytes=>btoa(String.fromCharCode(...bytes)).replaceAll('+','-').replaceAll('/','_').replaceAll('=','');
  const verifier=encode(crypto.getRandomValues(new Uint8Array(48)));
  const challenge=encode(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(verifier))));
  sessionStorage.setItem('mi.oauth',JSON.stringify({verifier,review:reviewMode,until:Date.now()+600000}));
  location.assign(base+'/auth/v1/authorize?'+new URLSearchParams({provider:'google',redirect_to:location.origin+'/workspace',code_challenge:challenge,code_challenge_method:'s256'}));
});
function mode(next,signup=false){
  register=signup;
  $('signup').setAttribute('aria-pressed',String(signup));
  $('signin').setAttribute('aria-pressed',String(!signup&&!next));
  $('confirmWrap').hidden=!signup||mailReady;
  $('google').hidden=next||!googleReady;
  $('emailReset').hidden=next||signup||!mailReady;
  $('passwordWrap').hidden=signup&&mailReady;
  $('password').required=!signup||!mailReady;
  $('confirmPassword').required=signup&&!mailReady;
  $('confirmPassword').value='';
  activate=next;
  $('user').value=$('password').value='';
  $('loginLabel').textContent=next?'Single-use invitation':signup?(mailReady?'Email':'Username'):'Email or username';
  $('user').type=next?'password':signup&&mailReady?'email':'text';
  $('switch').hidden=$('forgot').hidden=signup;
  $('user').autocomplete=next?'off':'username';
  $('password').autocomplete=next||signup?'new-password':'current-password';
  $('authTitle').textContent=next?'Create researcher ID':signup?'Create account':'Sign in';
  $('login').textContent=next?'Activate and sign in':signup?(mailReady?'Send verification code':'Create account'):'Sign in';
  $('switch').textContent=next?'Back to sign-in':'Activate an invitation';
  $('hint').textContent=signup&&!mailReady?'Use 5–28 letters, numbers or underscores. Start with a letter.':next?'Use at least 14 characters.':'';

}
$('signup').hidden=!mailReady;
$('signup').onclick=()=>{notice();mode(false,true)};
$('signin').onclick=()=>{notice();mode(false)};
mode(false,location.hash==='#signup');
$('switch').onclick=()=>{notice();mode(!activate)};
$('auth').onsubmit=task(async()=>{
  let handle=$('user').value.trim();
  const password=$('password').value;
  $('password').value='';
  const emailLogin=!activate&&handle.includes('@');
  if(register)return sendCode(emailAddress(handle),false);
  if(activate){
    if(password.trim().length<14 || new TextEncoder().encode(password).length>70)throw Error('Choose a different password with at least 14 characters.');
    const created=await request('/functions/v1/lab-enroll','POST',{invite:handle,password});
    handle=created.handle;
    mode(false);
    $('user').value=handle;
    alert('Save your researcher ID now. There is no email recovery.\n\n'+handle);
  }
  handle=handle.toLowerCase();
  const invited=/^mi-[a-f0-9]{20}$/.test(handle);
  if(!emailLogin&&!invited&&!/^[a-z][a-z0-9_]{4,27}$/.test(handle))throw Error('Enter your email or username.');
  accountEmail=emailLogin?emailAddress(handle):(invited?handle:'r-'+handle)+'@lab.medintel.dev';
  const auth=await request('/auth/v1/token?grant_type=password','POST',{email:accountEmail,password});
  await enter(auth);
});
async function enter(auth){
  accountEmail=auth.user.email||accountEmail;
  if(!auth.user.app_metadata.mi_lab&&auth.user.email_confirmed_at){
    await request('/functions/v1/lab-account','POST',{action:'activate'},auth.access_token);
    auth=await request('/auth/v1/token?grant_type=refresh_token','POST',{refresh_token:auth.refresh_token});
  }
  if(auth.user.app_metadata.mi_lab!=='researcher')throw Error('Researcher access required.');
  token=auth.access_token;
  $('account').textContent='Signed in as '+accountEmail.replace('@lab.medintel.dev','');
  $('gate').hidden=true;
  $('lab').hidden=$('out').hidden=false;
  expiry=setTimeout(signOut,auth.expires_in*1000);
  if(reviewMode){
    $('lab').hidden=true;
    await openSources();
    return;
  }
  await load();
  await participation('visit');
  if(['#pilot','#business','#specialists'].includes(location.hash))openBusiness(location.hash==='#pilot'?'pilot':location.hash==='#business'?'teams':'directory');
}
function signOut(){
  clearTimeout(expiry);
  worker?.terminate();
  $('business').remove?.();
  $('sourceReview').replaceChildren();
  $('lab').replaceChildren();
  $('auth').reset();
  if(token)fetch(base+'/auth/v1/logout?scope=local',{method:'POST',keepalive:true,headers:{apikey:key,Authorization:'Bearer '+token}}).catch(()=>{});
  token=null;
  location.replace('/workspace');
}
$('out').onclick=()=>{if(clean())signOut()};
$('changePass').onclick=()=>{$('security').hidden=false;$('currentPass').focus()};
$('cancelPass').onclick=()=>{$('security').reset();$('security').hidden=true};
$('security').onsubmit=task(async()=>{
  const current=$('currentPass').value, password=$('nextPass').value;
  $('security').reset();
  if(password.trim().length<14||new TextEncoder().encode(password).length>70)throw Error('Try a different password with at least 14 characters.');
  const auth=await request('/auth/v1/token?grant_type=password','POST',{email:accountEmail,password:current});
  const previousToken=token;
  token=auth.access_token;
  try{
    await request('/auth/v1/user','PUT',{password});
    $('security').hidden=true;
    notice('Password updated.');
  }finally{
    await request('/auth/v1/logout?scope=local','POST').catch(()=>{});
    token=previousToken;
  }
});
window.addEventListener('pageshow',event=>{if(event.persisted)location.reload()});

let replyTo=null, mapView='both', selectedCell=null;
function openBusiness(page='teams'){
  $('business').showModal();
  businessView($('businessBody'),request,page);
}
$('openBusiness').onclick=()=>openBusiness();
$('closeBusiness').onclick=()=>$('business').close();
$('business').onclose=()=>$('businessBody').replaceChildren();
function manufacturer(project){
  factoryView($('factory'),{project,save,request,model,lock(value){
    if(value&&(busy||project!==active))return false;
    busy=value;$('lab').inert=value;
    if(!value)notice();
    return true;
  }});
}
function tab(id){
  if(id==='regulation'&&!$('factory').children.length){
    const project=active;
    manufacturer(project);
    planner($('projectPlan'),project.state.manufacturing||{},async manufacturing=>{
      if(project!==active||busy)throw Error('Project changed');
      busy=true;$('lab').inert=true;
      try{
        if($('factory').dataset.dirty)throw Error('Save company changes first.');
        await save({manufacturing});manufacturer(project);record('regulatory')
      }
      finally{busy=false;$('lab').inert=false}
    },project.state.regulatoryCase||{},async regulatoryCase=>{
      if(project!==active||busy)throw Error('Project changed');
      busy=true;
      try{await save({regulatoryCase})}finally{busy=false}
    });
    registerView($('regRecords'),project.state.regulatory||[],async regulatory=>{
      if(project!==active||busy)throw Error('Project changed');
      busy=true;$('lab').inert=true;
      try{await save({regulatory});record('regulatory')}
      finally{busy=false;$('lab').inert=false}
    });
  }
  if(id==='map'&&active.state.map&&!catalogue)task(async()=>{
    await library();
    renderMatrix(active.state.map);
  })();

  for(const button of document.querySelectorAll('[data-tab]')){
    const selected=button.dataset.tab===id;
    button.setAttribute('aria-pressed',String(selected));
    $(button.dataset.tab).hidden=!selected;
  }
  if(id==='chat')scrollLatest();
}
$('makerLink').onclick=()=>tab('regulation');
for(const button of document.querySelectorAll('[data-tab]'))button.onclick=()=>tab(button.dataset.tab);

const clean=()=>!active||((!$('factory').dataset.dirty&&!$('projectPlan').dataset.dirty)||confirm('Discard unsaved manufacturer changes?'))&&draftClean();
const draftClean=()=>!active||$('proposal').value===(active.state.proposal||'')||confirm('Discard unsaved proposal edits?');
function select(id){
  $('factory').replaceChildren();$('factory').dataset.dirty=$('projectPlan').dataset.dirty='';
  $('projectPlan').replaceChildren();$('regRecords').replaceChildren();
  active=projects.find(p=>p.id===id)||projects[0];
  $('security').reset();$('security').hidden=true;closeSettings();
  $('projects').replaceChildren(...projects.map(p=>new Option(p.name,p.id)));
  $('creation').hidden=!!active;
  $('projects').disabled=!active;
  renaming=false;
  $('name').value='';
  for(const id of ['desk','rename','download','remove'])$(id).hidden=!active;
  for(const id of ['ask','gap'])$(id).reset();
  replyTo=null;
  mapView='both';selectedCell=null;
  $('find').value='';
  $('switcher').hidden=!active;
  $('cancel').hidden=!active;
  $('createTitle').textContent='Start a project';
  tab('home');
  if(!active)return;
  $('projects').value=active.id;
  $('proposal').value=active.state.proposal||'';preview(false);
  $('design').selectedIndex=0;
  if(active.state.design)$('design').value=active.state.design;
  $('topic').value=active.state.map?.topic||'';
  $('setting').value=active.state.map?.setting||'';
  render();
  if(location.hash==='#manufacturer'||active.state.manufacturing)tab('regulation');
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
  if('proposal' in changes)record('proposal');
  $('projects').selectedOptions[0].textContent=name;
  render();
  notice('Saved to cloud.');
}
$('projects').onchange=()=>{if(clean())select($('projects').value);else $('projects').value=active.id};
$('reload').onclick=task(async()=>{if(clean())await load(active?.id)});
$('purpose').onchange=()=>{$('siteWrap').hidden=$('industryWrap').hidden=$('purpose').value!=='manufacturer'};
$('purpose').value=['#manufacturer','#pilot'].includes(location.hash)?'manufacturer':'research';
$('purpose').onchange();
function form(rename){
  $('purposeWrap').hidden=rename;
  $('siteWrap').hidden=$('industryWrap').hidden=rename||$('purpose').value!=='manufacturer';
  renaming=rename;
  $('createTitle').textContent=rename?'Rename project':'Start a project';
  $('creation').hidden=false;
  $('name').value=rename?active.name:'';
  $('creation').scrollIntoView({block:'nearest'});$('name').focus();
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
    projects.unshift(p);record('project');
    select(p.id);
    if($('purpose').value==='manufacturer'){
      const {version}=await import('./routes.mjs');
      await save({manufacturing:{version,profile:{product:$('industry').value,site:$('siteType').value||'own',claims:'unsure',radio:'unsure',zone:'unsure',son:'pending'},tracking:{stage:'Preparation',date:''},done:[]}});
      $('factory').replaceChildren();
      tab('regulation');
    }else tab('home');
  }
  $('creation').hidden=true;
});
$('remove').onclick=task(async()=>{
  if(!confirm('Permanently delete '+active.name+' including its conversation, proposal, manufacturer records, encrypted copies and route review?'))return;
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
  const scoped=scope.length?rows.filter(r=>scope.includes(r.paper)):rows;
  return relevant(rerank(scoped,words,active.state.signals),words);
}
$('ask').onsubmit=task(async()=>{
  const question=$('question').value.trim(), history=active.state.history||[];
  const prior=$('follow').checked?(replyTo??history.at(-1)):null;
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
    text+=extract?'\n\nModel-selected sentences · exact source matches\n'+extract:'\n\nLocal model unavailable or citation checks failed. Showing extractive results only.';
  }
  const method=vector?'MiniLM query':direct?'Local model unavailable, using article vectors':'Article vectors';
  const turn={question,words,text,hits,method,scope,previous:prior?.question};
  await save({history:[...history,turn].slice(-10)});
  record('question');replyTo=null;$('find').value='';renderChat();
  $('question').value='';
  scrollLatest();
});

async function library(){
  if(catalogue)return catalogue;
  catalogue=await workspaceRows();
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
  if(!rows.length)throw Error('Save full-text indexed papers at app.medintel.dev first. Discovery-only titles cannot be imported.');
  await add(rows);
  if(rows.length<ids.size)notice("Imported indexed papers. Discovery-only records remain in the public reading list.");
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
  mapView='both';selectedCell=null;await save({map});record('map');
});
$('draft').onclick=task(async()=>{
  const design=$('design').value;
  const proposal=draft(active.state.map,design);
  if($('proposal').value&&!confirm('Replace the existing proposal using the latest map?'))return;
  await save({proposal,design});
  $('proposal').value=proposal;preview(false);editor();
});
function link(id,title){
  const a=el('a',title);
  a.href=url(id);a.onclick=()=>record('citation');a.target='_blank';a.rel='noopener';
  return a;
}
function evidence(parent,hits,words){
  hits.forEach((h,i)=>{
    const details=el('details');
    details.append(el('summary','['+(i+1)+'] '+h.title),el('blockquote',h.body),
      el('p',[h.section,'Passage '+h.ordinal,h.year,h.rights].join(' · ')),link(h.paper,h.paper+' ↗ '));
    if(h.pilot)details.append(el('p','Nigeria phototherapy review · '+h.pilot));
    if(words){
      const signal=active.state.signals?.find(s=>s.paper===h.paper&&s.topic===topicKey(words));
      const tools=el('div');tools.className='sourceRating';
      tools.append(el('small','For this topic in this project'));
      for(const [rating,title] of [['useful','Useful'],['unrelated','Less relevant'],['unsupported','Exclude']]){
        const selected=signal?.rating===rating;
        const control=action(title,task(async()=>{
          const signals=remember(active.state.signals,h.paper,words,selected?'clear':rating);
          await save({signals});
          notice('Preference saved for matching searches. Earlier answers are unchanged.');
        }));
        control.setAttribute('aria-pressed',String(selected));tools.append(control);
      }
      details.append(tools);
    }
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
  $('resetSignals').hidden=!active.state.signals?.length;
  dashboard(history,map);
  renderChat();
  renderMatrix(map);
  editor();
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

function action(text,handler){
  const node=el('button',text);
  node.type='button';node.onclick=handler;
  return node;
}
function dashboard(history,map){
  $('projectName').textContent=active.name;
  $('lastEdit').textContent=active.updated_at?'Last saved '+new Date(active.updated_at).toLocaleString():'';
  $('resume').textContent=history.length?'Continue conversation →':'Ask the literature →';
  $('resume').onclick=()=>tab('chat');
  const metrics=[
    ['chat',history.length,'Exchanges'],
    ['sources',sources().length,'Saved papers'],
    ['map',map?map.ids.length:'—','Joint matches'],
    ['plan',active.state.proposal?'Draft':'Start','Proposal']
  ];
  $('stats').replaceChildren(...metrics.map(([id,value,label])=>{
    const card=action('',()=>tab(id));
    card.append(el('strong',value),el('span',label+' ↗'));
    return card;
  }));
  const recent=history.slice(-4).reverse().map(t=>action(t.question,()=>{
    $('find').value=t.question;renderChat();tab('chat');
  }));
  $('recent').replaceChildren(...(recent.length?recent:[el('p','Your questions will appear here. Try a topic and a population to narrow the search.')]));
  $('portfolio').replaceChildren(...projects.map(p=>{
    const card=action(p.name,()=>{if(p!==active&&clean())select(p.id)});
    card.append(el('span',(p.state.sources?.length||0)+' papers · '+(p.state.proposal?'Draft saved':'No draft')));
    card.setAttribute('aria-current',String(p===active));
    return card;
  }));
}
function scrollLatest(){
  const log=$('history');
  log.scrollTop=log.scrollHeight;
}
function context(){
  const previous=replyTo||active.state.history?.at(-1);
  $('context').textContent=previous&&$('follow').checked?'Following up on “'+previous.question+'”':'New question · No prior context';
}
$('follow').onchange=context;
$('find').oninput=renderChat;
$('resetSignals').onclick=task(async()=>{
  if(confirm('Clear all search preferences for this project?'))await save({signals:[]});
});
$('transcript').onclick=()=>download('conversation.md',transcript(active.state.history||[]));
function renderChat(){
  const history=active.state.history||[];
  const filter=$('find').value.trim().toLowerCase();
  const log=$('history');
  log.replaceChildren();
  $('transcript').disabled=!history.length;
  for(const turn of history){
    if(filter&&!(turn.question+' '+turn.text).toLowerCase().includes(filter))continue;
    const row=el('article');
    row.append(el('h3',turn.question),el('p','MedIntel  ·  '+turn.method+'  /  '+(turn.scope.length?'Project sources':'Full index')));
    if(turn.previous)row.append(el('p','In reply to “'+turn.previous+'”'));
    const reply=el('p',turn.text);
    reply.className='reply';
    row.append(reply,action('Follow up ↩',()=>{
      replyTo=turn;$('follow').checked=true;context();$('question').focus();
    }));
    if(turn.hits.length)row.append(el('h4','Check the passages'));
    evidence(row,turn.hits,turn.words);
    log.append(row);
  }
  if(!log.children.length)log.append(el('p',filter?'No matching exchanges. Clear the filter to see all questions.':'Search the collection or limit your question to saved papers. Open each citation to check the original passage.'));
  const prompts=history.length?
    ['Which limitations are reported?','How do the methods differ?']:
    ['Neonatal phototherapy in Nigeria','Digital health in Ghana','Maternal care in Kenya'];
  $('prompts').replaceChildren(...prompts.map(q=>action(q,()=>{
    $('question').value=q;$('question').focus();
  })));
  context();
}

function renderMatrix(map){
  const box=$('matrix');
  box.replaceChildren();
  if(!map)return;
  if(!catalogue){
    box.append(action('Load interactive map',task(async()=>{await library();renderMatrix(map)})));
    return;
  }
  const current=coverage(catalogue,map.topic,map.setting);
  if(current.total!==map.total){
    box.append(el('p','This saved map predates the current collection. Select Map coverage to refresh it. Existing drafts are preserved.'));
    return;
  }
  const intro=el('div');
  intro.append(el('h3','Coverage by publication year'));
  for(const [id,title] of [['both','Topic + setting'],['topic','Topic only'],['all','Entire collection']]){
    const toggle=action(title,()=>{mapView=id;selectedCell=null;renderMatrix(map)});
    toggle.setAttribute('aria-pressed',String(mapView===id));intro.append(toggle);
  }
  const joint=new Set(map.ids);
  const ids=mapView==='both'?map.ids:mapView==='topic'?current.topics.filter(id=>!joint.has(id)):catalogue.map(p=>p.id);
  const cells=matrix(catalogue,ids), table=el('table');
  const max=Math.max(1,...Object.values(cells).flat().map(items=>items.length));
  const head=el('tr');
  for(const title of ['Field',...periods])head.append(el('th',title));
  table.append(head);
  for(const [domain,name] of Object.entries(fields)){
    const tr=el('tr');tr.append(el('th',name));
    cells[domain].forEach((papers,i)=>{
      const td=el('td');
      const cell=action(String(papers.length),()=>{
        selectedCell={domain,i};
        renderMatrix(map).scrollIntoView({block:'nearest'});
      });
      cell.className='level'+Math.ceil(4*papers.length/max);
      cell.disabled=!papers.length;
      cell.setAttribute('aria-label',name+' · '+periods[i]+' · '+papers.length+' papers');
      cell.setAttribute('aria-pressed',String(domain===selectedCell?.domain&&i===selectedCell.i));
      td.append(cell);tr.append(td);
    });
    table.append(tr);
  }
  const scroller=el('div');scroller.className='gridScroll';scroller.append(table);
  box.append(intro,el('p',ids.length+(ids.length===1?' article':' articles')+' · Darker cells contain more papers in this view. Select a count to inspect sources.'),scroller);
  if(!selectedCell)return;
  const {domain,i}=selectedCell, rows=cells[domain][i];
  const list=el('div');list.id='cellResults';
  list.append(el('h4',fields[domain]+' · '+periods[i]+' · '+rows.length+' papers'));
  function page(offset){
    for(const paper of rows.slice(offset,offset+8)){
      const item=el('div');
      item.append(link(paper.id,paper.title),el('p',paper.year+' · '+paper.journal));
      if(!sources().some(p=>p.id===paper.id))item.append(action('+ Save source',task(()=>add([paper]))));
      else item.append(el('span','Saved'));
      if(mapView==='both'&&!map.hits.some(h=>h.paper===paper.id)){
        item.append(action('Inspect for proposal',task(async()=>{
          const hits=await search(terms(map.topic,map.setting),[paper.id]);
          if(!hits.length)throw Error('No matching passage was retrieved. Check the original article.');
          if(map.hits.length>=16)throw Error('Limit of 16 passages for each map.');
          await save({map:{...map,hits:[...map.hits,hits[0]]}});
          $('coverage').scrollIntoView({block:'start'});
        })));
      }
      list.append(item);
    }
    if(offset+8<rows.length){
      const more=action('Show more',()=>{more.remove();page(offset+8)});
      list.append(more);
    }
  }
  page(0);box.append(list);return list;
}

function preview(on){
  $('writing').hidden=on;$('preview').hidden=!on;
  $('previewToggle').textContent=on?'Edit draft':'Preview draft';
  $('previewToggle').setAttribute('aria-pressed',String(on));
  if(on)editor();
}
function editor(){
  const text=$('proposal').value;
  const dirty=text!==(active.state.proposal||'');
  $('counter').textContent=(dirty?'Unsaved edits':text?'Saved':'No draft')+' · '+(text.trim()?text.trim().split(/\s+/).length:0)+' words · '+text.length.toLocaleString()+'/30,000 characters';
  $('outline').replaceChildren();
  $('preview').replaceChildren();
  $('exportDraft').disabled=!text.trim();
  $('revert').disabled=!dirty;
  for(const match of text.matchAll(/^(.+)$/gm)){
    const line=match[1], title=line.match(/^(#{1,3}) (.+)$/);
    if(title){
      const node=el(title[1].length===1?'h2':'h3',title[2]);
      $('preview').append(node);
      $('outline').append(action(title[2],()=>{
        if(!$('preview').hidden)node.scrollIntoView({block:'center'});
        else{
          const input=$('proposal');
          input.focus();input.setSelectionRange(match.index,match.index+line.length);
          input.scrollTop=input.scrollHeight*match.index/text.length;
        }
      }));
    }else $('preview').append(el(line.startsWith('> ')?'blockquote':'p',line.replace(/^> /,'')));
  }
  $('citations').replaceChildren(...sources().map(source=>action(source.title,()=>{
    const input=$('proposal');
    const edit=citation(input.value,source,input.selectionStart??input.value.length);
    applyEdit(edit.value,edit.end);
  })));
  if(!sources().length)$('citations').append(el('p','Save a paper in Conversation or Evidence map to cite it here.'));
}
function applyEdit(value,end){
  if(value.length>30000){notice('Draft would exceed 30,000 characters.',true);return}
  preview(false);
  const input=$('proposal');input.value=value;input.focus();input.setSelectionRange(end,end);editor();
}
function format(prefix){
  const input=$('proposal'), start=input.selectionStart,end=input.selectionEnd;
  const insert='\n\n'+prefix+(input.value.slice(start,end)||'');
  applyEdit(input.value.slice(0,start)+insert+input.value.slice(end),start+insert.length);
}
$('heading').onclick=()=>format('## ');
$('quote').onclick=()=>format('> ');
$('proposal').oninput=editor;
$('previewToggle').onclick=()=>preview($('preview').hidden);
$('revert').onclick=()=>{
  if(confirm('Revert to the last saved draft?'))applyEdit(active.state.proposal||'',0);
};
window.addEventListener('beforeunload',event=>{
  if(token&&active&&$('proposal').value!==(active.state.proposal||'')){
    event.preventDefault();event.returnValue=true;
  }
});

let participating=false;
async function participation(action){
  try{
    participating=await request('/rest/v1/rpc/mi_adoption','POST',{action});
    $('consent').textContent=participating?'Withdraw and erase usage records':'Opt in to usage measurement';
    $('consent').disabled=false;
  }catch{
    participating=false;
    $('consent').textContent='Measurement unavailable. Reopen settings to retry.';
    $('consent').disabled=true;
  }
}
function record(action){
  if(participating)request('/rest/v1/rpc/mi_adoption','POST',{action}).catch(()=>{});
}
function closeSettings(){
  $('secret').textContent='';
  $('preferences').hidden=$('secretPanel').hidden=true;
  $('verifyPass').value=$('deletion').value='';
}
$('consent').onclick=task(()=>participation(participating?'withdraw':'join'));
$('settings').onclick=task(async()=>{
  closeSettings();$('preferences').hidden=false;
  $('preferences').scrollIntoView({block:'start'});
  await participation('status');
});
$('closePrefs').onclick=closeSettings;
$('hideCode').onclick=()=>{$('secretPanel').hidden=true;$('secret').textContent=''};
const accountService='/functions/v1/lab-account';
$('issue').onclick=task(async()=>{
  const password=$('verifyPass').value;$('verifyPass').value='';
  if(!password)throw Error('Confirm your current password to generate a code.');
  if(!confirm('Generate a new single-use code and cancel the previous one?'))return;
  const {code}=await request(accountService,'POST',{action:'issue',password});
  $('secret').textContent=code;$('secretPanel').hidden=false;
  $('secretPanel').scrollIntoView({block:'center'});
});
$('deleteAccount').onclick=task(async()=>{
  const password=$('verifyPass').value;$('verifyPass').value='';
  if(!password||$('deletion').value!=='DELETE')throw Error('Confirm your password and type DELETE.');
  if(!confirm('Permanently delete your researcher account, projects, drafts and usage records?'))return;
  await request(accountService,'POST',{action:'delete',password});
  signOut();
});
$('forgot').onclick=()=>{
  $('auth').hidden=true;$('recoverForm').hidden=false;notice();
};
$('backLogin').onclick=()=>{
  $('recoverForm').reset();$('recoverForm').hidden=true;$('auth').hidden=false;mode(false);
};
$('recoverForm').onsubmit=task(async()=>{
  const code=$('recoveryCode').value.trim(), password=$('recovered').value;
  if(password!==$('recoveredAgain').value||password.trim().length<14||new TextEncoder().encode(password).length>70)
    throw Error('Choose matching passwords of at least 14 characters.');
  const {handle}=await request(accountService,'POST',{action:'recover',code,password});
  $('backLogin').onclick();$('user').value=handle.startsWith('e-')?'':handle;
  notice('Password reset. Sign in and create another recovery code.');
});
request('/auth/v1/settings').then(settings=>{
  googleReady=settings.external?.google===true;
  $('google').hidden=!googleReady||activate;
}).catch(()=>{});
async function finishGoogleSignIn(search){
  const params=new URLSearchParams(search);
  if(!params.has('code')&&!params.has('error'))return;
  history.replaceState(null,'','/workspace');
  await task(async()=>{
    const saved=sessionStorage.getItem('mi.oauth');
    sessionStorage.removeItem('mi.oauth');
    if(params.has('error'))throw Error('Google sign-in was cancelled or declined. Please try again.');
    let state;
    try{state=JSON.parse(saved)}catch{state=null}
    const codes=params.getAll('code');
    if(!Number.isFinite(state?.until)||state.until<=Date.now()||
       typeof state.verifier!=='string'||!/^[A-Za-z0-9_-]{64}$/.test(state.verifier)||
       codes.length!==1||!codes[0])throw Error('Restart Google sign-in from this browser.');
    if(state.review===true){
      reviewMode=true;
      history.replaceState(null,'','/review');
    }
    await enter(await request('/auth/v1/token?grant_type=pkce','POST',{auth_code:codes[0],code_verifier:state.verifier}));
  })();
}
let reviewMode=location.pathname==='/review';
async function openSources(){
  const root=$('sourceReview');
  root.hidden=false;
  $('gate').hidden=true;
  if(!token&&location.search==='?coordinator'){
    root.textContent='Study coordination · Sign in with your designated account.';
    $('gate').hidden=false;
    return;
  }
  $('review').href='/workspace';
  $('review').textContent='Workspace';
  try{
    const {reviewPage}=await import('./source-review.mjs');
    await reviewPage(root,token?request:null,()=>{
      $('gate').hidden=false;
      $('auth').scrollIntoView({block:'start'});
    });
  }catch{
    root.textContent='Could not load the review queue. Refresh to retry.';
  }
}
if(reviewMode)openSources();
finishGoogleSignIn(location.search);
