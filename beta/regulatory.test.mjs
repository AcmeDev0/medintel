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
const software=run('AI chest X-ray app');
assert.equal(software.profile.focus,'samd');
assert.equal(software.steps[0].source,'nafdac_samd_2024');
assert.match(software.steps[0].link[1],/Software-as-a-Medical-Device/);
assert.equal(run('AI app for booking visits').profile.product,'unknown');
assert.deepEqual(run('AI app for booking visits').steps,[]);
assert.equal(run('chest X-ray app for Ghana').steps.some(r=>r.source==='nafdac_samd_2024'),false);
const tea=run('Herbal malaria tea');
assert.ok(tea.profile.herbal&&tea.profile.diseaseClaim);
assert.ok(tea.steps.every(step=>step.link[0].startsWith('NAFDAC')));
assert.ok(run('What comes next?',tea.profile).profile.diseaseClaim);
assert.ok(!run('Herbal tea').profile.diseaseClaim);
const pulse=run('How much to register a pulse oximeter?',software.profile);
assert.equal(pulse.profile.product,'device');
assert.equal(pulse.profile.focus,'oximeter');
assert.equal(pulse.tool,'cost');
assert.match(pulse.steps[0].task,/NAFDAC/);
assert.ok(!pulse.steps.some(r=>r.source==='nafdac_samd_2024'));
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
for(const market of ['Ghana','Kenya','South Africa','Tanzania']){
  const result=run('What about '+market+'?',second.profile);
  assert.ok(result.steps.length>0&&result.steps.every(r=>r.source===market||({'Ghana':['device-gh'],'South Africa':['device-za','class-za'],Tanzania:['device-tz'],Kenya:[]})[market].includes(r.source)));
}
assert.equal(run('What about Uganda?',case1.profile).steps.length,0);
assert.equal(run('I make a custom instrument',{}, {product:'device',site:'unknown'}).profile.site,undefined);
assert.ok(run('I make shampoo in my factory').selection.includes('dossier'));
assert.ok(run('clinical validation of a medicine').selection.includes('trial'));
const allowed=new Set(register.filter(r=>r.jurisdiction==='Nigeria'&&r.flag==='Unverified').map(r=>r.doc_id));
for(const id of ['device-za','device-gh','class-za','medicine-gh','small-gh','device-tz','medicine-tz']){
  allowed.add(id);
  assert.ok(pages.some(([key])=>key===id));
}
for(const country of ['Tanzania','Ghana']){
  const route=run('Medicine dossier and quality registration in '+country);
  assert.ok(route.steps.length>=3);
  assert.ok(route.steps.every(s=>s.source.endsWith(country==='Ghana'?'-gh':'-tz')));
  assert.ok(route.reading.every(s=>route.steps.some(t=>t.source===s.source)));
}
assert.ok(run('device for Ghana and Nigeria').question);
assert.ok(run('medicine made in my factory in Nigeria').steps.some(s=>s.source==='medicine-ng'));
assert.ok(pages.some(([id])=>id==='device-gh')&&pages.some(([id])=>id==='device-za'));
assert.ok(pages.every(([id,page])=>allowed.has(id)&&page>0));
assert.ok(run('SON test report for locally made shampoo').reading.some(r=>r.source==='son'&&r.note));
assert.ok(!run('SON test report for imported shampoo').reading.some(r=>r.source==='son'));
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
const latest=root.find(n=>n.className==='guideLog').lastChild;
const excerpt=latest.find(n=>n.placeholder?.includes('redacted'));
excerpt.value='SecretItem77 risk management and verification';
await latest.find(n=>n.textContent==='Check coverage').onclick();
assert.equal(excerpt.value,'');
assert.ok(root.find(n=>n.textContent==='Download gap report'));
assert.equal(sent.length,1);
box.value='What comes next?';
await press('Send');
assert.ok(!JSON.stringify(sent).includes('SecretItem77'));
await press('Clear');
assert.ok(root.find(n=>n.textContent==='Use Gemini'));
box.value='Herbal malaria tea';
await press('Send');
assert.ok(root.find(n=>n.textContent?.includes('High-risk disease claim')));
assert.ok(root.find(n=>n.textContent?.includes('Ask NAFDAC to classify')));
console.log('Local, opt-in and contextual regulatory chat rendering passed');
