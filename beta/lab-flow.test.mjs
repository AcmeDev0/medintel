// Exercise the actual event handlers with an in-memory REST adapter.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

class Element {
  dataset={};
  children=[];
  value='';
  hidden=false;
  textContent='';
  append(...nodes){this.children.push(...nodes)}
  replaceChildren(...nodes){this.children=nodes}
  get selectedOptions(){return this.children.filter(e=>this.value===e.value)}
  setAttribute(){}
  scrollIntoView(){}
  focus(){}
  setSelectionRange(start,end){this.selectionStart=start;this.selectionEnd=end}
  reset(){}
  querySelector(){return new Element()}
  add(item){if(!this.children.length||item.selected)this.value=item.value;this.append(item)}
}
const html=readFileSync(new URL('lab.html',import.meta.url),'utf8');
const elements=new Map([...html.matchAll(/ id="([^"]+)"/g)].map(([,id])=>[id,new Element()]));
const get=id=>elements.get(id);
const tabs=['home','chat','sources','map','plan','regulation'].map(tab=>Object.assign(new Element(),{dataset:{tab}}));
globalThis.document={getElementById:get,createElement:()=>new Element(),querySelectorAll:()=>tabs};
globalThis.window={addEventListener(){}};
let redirect,oauth,cleanUrl,exchanges=0;
globalThis.history={replaceState(_state,_title,url){cleanUrl=url}};
globalThis.sessionStorage={
  setItem(k,v){assert.equal(k,'mi.oauth');oauth=JSON.parse(v)},
  getItem(k){assert.equal(k,'mi.oauth');return JSON.stringify(oauth)},
  removeItem(k){assert.equal(k,'mi.oauth');oauth=null}
};
globalThis.location={hostname:'localhost',origin:'https://app.medintel.dev',assign(url){redirect=url},replace(){}};
globalThis.confirm=()=>true;
globalThis.Option=class extends Element{
  constructor(text,value,initial,selected){super();this.selected=selected;this.textContent=text;this.value=value}
};
const hit={paper:'PMC123',title:'Access to phototherapy in Nigeria',year:'2020',ordinal:1,
  body:'The authors assessed access to phototherapy in Nigeria.',rights:'CC BY',section:'Abstract'};
let project;
globalThis.fetch=async(url,opts={})=>{
  const body=opts.body&&JSON.parse(opts.body);
  if(url==='/health.json'||url==='/body-terms.json')return Response.json(JSON.parse(readFileSync(new URL('.'+url,import.meta.url),'utf8')));
  if(url==='/core.json')return Response.json([{id:hit.paper,title:hit.title,terms:'',year:'2020',domain:'neonatal'}]);
  if(url==='/regional.json')return Response.json(Array.from({length:50},(_,i)=>({id:'PMC'+(5000+i),domain:'devices',title:'Other',year:'2025',terms:''})));
  if(url==='/supplement.json')return Response.json(Array.from({length:2749},(_,i)=>({id:'PMC'+(1000+i),domain:'digital',title:'Unrelated',year:'2026',terms:''})));
  if(url.includes('/auth/v1/settings'))return Response.json({external:{google:true}});
  if(url.includes('/auth/v1/otp')||url.includes('/auth/v1/recover')){
    assert.equal(body.email,'example@example.test');
    return Response.json({});
  }
  if(url.includes('/auth/v1/verify')){
    if(body.token==='000000')return Response.json({},{status:403});
    assert.equal(body.token,'123456');
    assert.ok(['email','recovery'].includes(body.type));
    return Response.json({user:{email:body.email,email_confirmed_at:'today'},access_token:'verify'});
  }
  if(url.includes('/auth/v1/user')){
    assert.equal(opts.headers.Authorization,'Bearer verify');
    return Response.json({});
  }
  if(url.includes('/functions/v1/lab-account')){
    assert.equal(body.action,'activate');
    assert.equal(opts.headers.Authorization,'Bearer unassigned');
    return Response.json({});
  }
  if(url.includes('grant_type=pkce')){
    assert.equal(cleanUrl,'/workspace');
    assert.equal(oauth,null);
    assert.equal(body.auth_code,'sample');
    assert.equal(body.code_verifier.length,64);
    exchanges++;
    return Response.json({user:{email:'example@example.test',email_confirmed_at:'today',app_metadata:{provider:'google'}},access_token:'unassigned',refresh_token:'test-refresh'});
  }
  if(url.includes('grant_type=password'))return Response.json({user:{email:body.email,email_confirmed_at:'today',app_metadata:{}},access_token:'unassigned',refresh_token:'test-refresh'});
  if(url.includes('/auth/v1/token'))return Response.json({user:{app_metadata:{mi_lab:'researcher'}},access_token:'test',expires_in:60});
  if(url.includes('/logout'))return Response.json({});
  assert.equal(opts.headers.Authorization,'Bearer test');
  if(url.includes('mi_adoption'))return Response.json(false);
  if(url.includes('mi_search')){
    assert.equal(body.pid,project.id);
    assert.ok(body.keywords.includes('phototherapy'));
    if(body.keywords.includes('limitations'))assert.deepEqual(body.scope,[hit.paper]);
    return Response.json([hit]);
  }
  assert.ok(url.includes('mi_projects'));
  if(opts.method==='POST')project={id:'item',...body,revision:1,state:{}};
  if(opts.method==='PATCH'||opts.method==='DELETE'){
    assert.ok(url.endsWith('revision=eq.'+project.revision));
    if(opts.method==='DELETE'){
      const old=project;
      project=null;
      return Response.json([old]);
    }
    project={...project,...body,revision:project.revision+1};
  }
  return Response.json(project?[project]:[]);
};
const source=readFileSync(new URL('lab.js',import.meta.url),'utf8')
  .replace('MAIL_ENABLED','yes')
  .replace('./evidence-policy.mjs',new URL('evidence-policy.mjs',import.meta.url).href)
  .replace('./business.mjs',new URL('business.mjs',import.meta.url).href)
  .replace('./routes.mjs',new URL('routes.mjs',import.meta.url).href)
  .replace('./factory.mjs',new URL('factory.mjs',import.meta.url).href)
  .replace('./planner.mjs',new URL('planner.mjs',import.meta.url).href)
  .replace('./lab-core.mjs',new URL('lab-core.mjs',import.meta.url).href);
const {finishGoogleSignIn}=await import('data:text/javascript;base64,'+Buffer.from(source+'\nexport {finishGoogleSignIn};').toString('base64'));
try{
  assert.equal(get('emailReset').hidden,false);
  get('signup').onclick();
  assert.equal(get('emailReset').hidden,true);
  get('user').value='Example@example.test';
  get('password').value=get('confirmPassword').value='synthetic form value only';
  await get('auth').onsubmit();
  for(const flow of ['email','recovery']){
    if(flow==='recovery'){
      get('emailReset').onclick();
      await get('mailForm').onsubmit();
    }
    assert.equal(get('otp').required,true);
    get('otp').value='000000';get('resetSecret').value='synthetic form value only';
    await get('mailForm').onsubmit();
    assert.match(get('notice').textContent,/Invalid or expired/);
    assert.equal(get('otp').readOnly,false);
    get('otp').value='123456';get('resetSecret').value='synthetic form value only';
    await get('mailForm').onsubmit();
    assert.match(get('notice').textContent,/Password saved/);
  }
  await get('google').onclick();
  const query=new URL(redirect,'https://example.test').searchParams;
  assert.equal(query.get('provider'),'google');
  assert.equal(query.get('redirect_to'),'https://app.medintel.dev/workspace');
  assert.equal(query.get('code_challenge_method'),'s256');
  assert.ok(oauth.verifier.length>43&&!redirect.includes(oauth.verifier));
  const pending={...oauth};
  for(const [state,query] of [[pending,'?error=access_denied'],[null,'?code=sample'],
    [{...pending,until:0},'?code=sample'],[{},'?code=sample'],[pending,'?code=a&code=b']]){
    oauth=state;
    await finishGoogleSignIn(query);
    assert.equal(oauth,null);
    assert.equal(exchanges,0);
    assert.equal(get('notice').className,'warn');
  }
  oauth=pending;
  await finishGoogleSignIn('?code=sample');
  assert.equal(exchanges,1);
  assert.equal(get('gate').hidden,true);
  await finishGoogleSignIn('?code=sample');
  assert.equal(exchanges,1);
  get('out').onclick();
  console.log('Google callback, cancellation, expiry and replay checks passed with mocked provider');
  get('password').value='synthetic form value only';
  await get('auth').onsubmit();
  get('name').value='Test';
  await get('creation').onsubmit();
  assert.equal(get('projectName').textContent,'Test');
  assert.equal(get('stats').children.length,4);
  get('resume').onclick();
  assert.equal(get('chat').hidden,false);
  get('question').value='What is known about phototherapy in Nigeria?';
  await get('ask').onsubmit();
  assert.equal(project.state.history.length,1);
  const details=get('history').children[0].children.at(-1);
  await details.children.at(-1).onclick();
  get('scope').value='project';
  get('follow').checked=true;
  get('question').value='What limitations?';
  await get('ask').onsubmit();
  assert.equal(project.state.history.length,2);
  get('find').value='What limitations?';get('find').oninput();
  assert.equal(get('history').children.length,1);
  tabs[3].onclick();
  get('topic').value='phototherapy';
  get('setting').value='Nigeria';
  await get('gap').onsubmit();
  assert.deepEqual(project.state.map.ids,[hit.paper]);
  const table=get('matrix').children[2].children[0];
  const cell=table.children[1].children[2].children[0];
  assert.equal(cell.textContent,'1');
  cell.onclick();
  assert.ok(get('matrix').children.at(-1).children.length>=2);
  tabs[4].onclick();
  get('design').value='Scoping review';
  await get('draft').onclick();
  assert.ok(project.state.proposal.includes('PMC123'));
  get('previewToggle').onclick();
  assert.equal(get('preview').hidden,false);
  assert.ok(get('outline').children.length>2);
  get('citations').children[0].onclick();
  assert.ok(get('proposal').value.includes('[1]'));
  get('proposal').value+=' edits';
  await get('saveDraft').onclick();
  await get('reload').onclick();
  assert.ok(get('proposal').value.endsWith(' edits'));
  globalThis.registerView=()=>{};
  tabs[5].onclick();
  const find=(match,n=get('projectPlan'))=>match(n)?n:n.children.map(c=>find(match,c)).find(Boolean);
  const food=find(n=>n.textContent==='Product family').children[0];
  food.value='food';food.onchange();
  const check=find(n=>n.type==='checkbox');
  check.checked=true;check.onchange();
  find(n=>n.type==='date').value='2027-03-01';
  await find(n=>n.textContent==='Save plan to project').onclick();
  assert.equal(project.state.manufacturing.profile.product,'food');
  await get('reload').onclick();
  tabs[5].onclick();
  assert.equal(find(n=>n.type==='date').value,'2027-03-01');
  assert.equal(find(n=>n.type==='checkbox').checked,true);
  assert.ok(project.state.proposal.endsWith(' edits'));
  const dashboard=match=>find(match,get('factory'));
  const nameField=dashboard(n=>n.textContent==='Company').children[0];
  nameField.value='Sample factory';nameField.oninput();
  await dashboard(n=>n.textContent==='Save profile').onclick();
  assert.equal(project.state.factory.company,'Sample factory');
  assert.equal(project.state.manufacturing.profile.product,'food');
  await get('remove').onclick();
  get('industry').value='telecom';get('siteType').value='contract';get('purpose').value='manufacturer';get('name').value='Equipment';
  await get('creation').onsubmit();
  assert.equal(project.state.manufacturing.profile.product,'telecom');
  assert.equal(project.state.manufacturing.profile.site,'contract');
  assert.equal(get('regulation').hidden,false);
  await get('remove').onclick();
  assert.equal(project,null);
  console.log('Project, scoped follow-up, map, proposal, reload and delete passed');
}finally{get('out').onclick()}
