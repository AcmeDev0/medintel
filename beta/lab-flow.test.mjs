// Exercise the actual event handlers with an in-memory REST adapter.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

class Element {
  children=[];
  value='';
  hidden=false;
  textContent='';
  append(...nodes){this.children.push(...nodes)}
  replaceChildren(...nodes){this.children=nodes}
  get selectedOptions(){return this.children.filter(e=>this.value===e.value)}
  setAttribute(){}
  scrollIntoView(){}
  reset(){}
}
const html=readFileSync(new URL('lab.html',import.meta.url),'utf8');
const elements=new Map([...html.matchAll(/ id="([^"]+)"/g)].map(([,id])=>[id,new Element()]));
const get=id=>elements.get(id);
globalThis.document={getElementById:get,createElement:()=>new Element(),querySelectorAll:()=>[]};
globalThis.window={addEventListener(){}};
globalThis.location={hostname:'localhost',replace(){}};
globalThis.confirm=()=>true;
globalThis.Option=class extends Element{
  constructor(text,value){super();this.textContent=text;this.value=value}
};
const hit={paper:'PMC123',title:'Access to phototherapy in Nigeria',year:'2020',ordinal:1,
  body:'The authors assessed access to phototherapy in Nigeria.',rights:'CC BY',section:'Abstract'};
let project;
globalThis.fetch=async(url,opts={})=>{
  const body=opts.body&&JSON.parse(opts.body);
  if(url==='/catalogue')return Response.json([{id:hit.paper,title:hit.title,terms:''}]);
  if(url.includes('/auth/v1/token'))return Response.json({user:{app_metadata:{mi_lab:'researcher'}},access_token:'test',expires_in:60});
  if(url.includes('/logout'))return Response.json({});
  assert.equal(opts.headers.Authorization,'Bearer test');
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
  .replace('./lab-core.mjs',new URL('lab-core.mjs',import.meta.url).href);
await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
try{
  get('user').value='mi-'+'a'.repeat(20);
  await get('auth').onsubmit();
  get('name').value='Test';
  await get('creation').onsubmit();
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
  get('topic').value='phototherapy';
  get('setting').value='Nigeria';
  await get('gap').onsubmit();
  assert.deepEqual(project.state.map.ids,[hit.paper]);
  get('design').value='Scoping review';
  await get('draft').onclick();
  assert.ok(project.state.proposal.includes('PMC123'));
  get('proposal').value+=' edits';
  await get('saveDraft').onclick();
  await get('reload').onclick();
  assert.ok(get('proposal').value.endsWith(' edits'));
  await get('remove').onclick();
  assert.equal(project,null);
  console.log('Project, scoped follow-up, map, proposal, reload and delete passed');
}finally{get('out').onclick()}
