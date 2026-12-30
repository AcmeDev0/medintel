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
globalThis.location={hostname:'localhost',replace(){}};
globalThis.confirm=()=>true;
globalThis.Option=class extends Element{
  constructor(text,value,initial,selected){super();this.selected=selected;this.textContent=text;this.value=value}
};
const hit={paper:'PMC123',title:'Access to phototherapy in Nigeria',year:'2020',ordinal:1,
  body:'The authors assessed access to phototherapy in Nigeria.',rights:'CC BY',section:'Abstract'};
let project;
globalThis.fetch=async(url,opts={})=>{
  const body=opts.body&&JSON.parse(opts.body);
  if(url==='/catalogue')return Response.json([{id:hit.paper,title:hit.title,terms:'',year:'2020',domain:'neonatal'}]);
  if(url==='/regional.json')return Response.json(Array.from({length:50},(_,i)=>({id:'PMC'+(5000+i),domain:'devices',title:'Other',year:'2025',terms:''})));
  if(url==='/supplement.json')return Response.json(Array.from({length:2749},(_,i)=>({id:'PMC'+(1000+i),domain:'digital',title:'Unrelated',year:'2026',terms:''})));
  if(url.includes('/functions/v1/lab-register')){
    assert.match(body.handle,/^e-[a-f0-9]{48}$/);
    return Response.json({handle:body.handle},{status:201});
  }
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
  .replace('./business.mjs',new URL('business.mjs',import.meta.url).href)
  .replace('./routes.mjs',new URL('routes.mjs',import.meta.url).href)
  .replace('./factory.mjs',new URL('factory.mjs',import.meta.url).href)
  .replace('./planner.mjs',new URL('planner.mjs',import.meta.url).href)
  .replace('./lab-core.mjs',new URL('lab-core.mjs',import.meta.url).href);
await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
try{
  get('signup').onclick();
  get('user').value='Example@example.test';
  get('password').value=get('confirmPassword').value='synthetic form value only';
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
