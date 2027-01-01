import assert from 'node:assert/strict';
import {executeTool} from './regulatory-core.mjs';
import {dossier,assistant} from './agent.mjs';
import pages from './guidance.json' with {type:'json'};
import register from './register.json' with {type:'json'};
import health from './health.json' with {type:'json'};
import old from './discovery.json' with {type:'json'};
import pairs from './pairs.json' with {type:'json'};

const run=(q,p={},hint={})=>executeTool(q,p,hint,register,pages);
const question='i want to build a smart prosthetics, what are the steps for clinical validation for production and licensing';
const case1=run(question);
assert.equal(case1.profile.product,'device');
assert.equal(case1.profile.focus,'prosthesis');
assert.equal(case1.profile.site,undefined);
assert.equal(case1.tool,'clinical');
for(const key of ['classification','software','clinical','ethics','production','file','monitor'])assert.ok(case1.selection.includes(key));
assert.ok(case1.steps.every(r=>r.link?.[1].startsWith('https://')));
assert.ok(case1.steps.some(r=>r.page>0));
assert.ok(!case1.steps.some(r=>r.source.includes('draft')));
const second=run('We use a contract manufacturer in Lagos and Bluetooth',case1.profile);
assert.equal(second.profile.site,'contract');
assert.equal(second.profile.focus,'prosthesis');
assert.ok(second.steps.some(r=>r.id==='radio'));
assert.match(dossier(second,new Set(['clinical'])),/\[reported\] Clinical evaluation/);
const third=run('draft a letter to NAFDAC',second.profile);
assert.equal(third.tool,'letter');
assert.ok(third.selection.length>0&&!third.selection.includes('radio'));
for(const market of ['Ghana','Kenya','South Africa']){
  const result=run('What about '+market+'?',second.profile);
  assert.ok(result.steps.length>0&&result.steps.every(r=>r.source===market||r.source===({'Ghana':'device-gh','South Africa':'device-za'})[market]));
}
assert.equal(run('What about Uganda?',case1.profile).steps.length,0);
assert.equal(run('I make a custom instrument',{}, {product:'device',site:'unknown'}).profile.site,undefined);
assert.ok(run('I make shampoo in my factory').selection.includes('dossier'));
assert.ok(run('clinical validation of a medicine').selection.includes('trial'));
const allowed=new Set(register.filter(r=>r.jurisdiction==='Nigeria'&&r.flag==='Unverified').map(r=>r.doc_id));
allowed.add('device-za');allowed.add('device-gh');
assert.ok(pages.some(([id])=>id==='device-gh')&&pages.some(([id])=>id==='device-za'));
assert.ok(pages.every(([id,page])=>allowed.has(id)&&page>0));
const ids=new Set([...Object.keys(pairs),...old.map(r=>r[0])]);
for(const [id,domain,title,,year,doi,pmid] of health){
  assert.ok(!ids.has(id)&&/^PMC\d+$/.test(id)&&domain&&title&&Number(year)>=2020&&doi.startsWith('10.')&&/^\d+$/.test(pmid));
  ids.add(id);
}
console.log('Regulatory case, sources, markets and '+ids.size+' unique research identifiers passed');

// Exercise the actual submit handler, including a missing market and a second turn.
class Element {
  constructor(tag){this.tag=tag;this.children=[];this.value=''}
  setAttribute(){}
  focus(){}
  get lastChild(){return this.children.at(-1)}
  append(...nodes){this.children.push(...nodes)}
  replaceChildren(...nodes){this.children=nodes}
  find(test){return test(this)?this:this.children.map(c=>c.find(test)).find(Boolean)}
}
globalThis.document={createElement:tag=>new Element(tag)};
globalThis.window={};
globalThis.confirm=()=>true;
const sent=[];
globalThis.fetch=async(url,opts)=>{
  if(url==='/register.json')return Response.json(register);
  if(url==='/guidance.json')return Response.json(pages);
  assert.equal(url,'/api/registration');
  const data=JSON.parse(opts.body);
  sent.push(data);
  return Response.json({...run(data.question,data.profile),action:'documents'});
};
const root=new Element('main');
assistant(root,{},()=>{},()=>new Set());
const box=root.find(n=>n.tag==='textarea'),press=label=>root.find(n=>n.textContent===label).onclick();
box.value=question;
await press('Send');
assert.ok(root.find(n=>n.textContent==='Review the 9 steps'));
assert.equal(sent.length,0);
await press('Use Gemini');
box.value='What evidence do I need?';
await press('Send');
assert.equal(sent[0].profile.focus,'prosthesis');
assert.equal(sent[0].consent,true);
assert.ok(root.find(n=>n.textContent==='Evidence checklist'));
assert.ok(root.find(n=>n.textContent==='Gemini · ADK · documents'));
await press('Clear');
assert.ok(root.find(n=>n.textContent==='Use Gemini'));
console.log('Local, opt-in and contextual regulatory chat rendering passed');
