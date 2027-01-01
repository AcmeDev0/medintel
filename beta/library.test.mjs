import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const read=name=>JSON.parse(readFileSync(new URL(name,import.meta.url),'utf8'));
const core=['phase8','phase9'].flatMap(phase=>readFileSync(new URL('../corpus/'+phase+'.jsonl',import.meta.url),'utf8').trim().split('\n').map(line=>({...JSON.parse(line),terms:''})));
const elements=new Map();
class Element {
  value='';checked=false;dataset={};
  before(){}
  append(){}
  replaceChildren(){}
  setAttribute(){}
  add(){}
}
const get=id=>{
  if(!elements.has(id))elements.set(id,new Element());
  return elements.get(id);
};
globalThis.document={getElementById:get,querySelectorAll:()=>[],createElement:()=>new Element()};
globalThis.Option=Element;
globalThis.location={hostname:'medintel.dev',hash:''};
globalThis.fetch=async url=>Response.json(url==='/core.json'?core:read('.'+url));
const ready=Promise.withResolvers();
globalThis.window={dispatchEvent:event=>ready.resolve(event.detail)};
await import('./library.js');
const {papers}=await Promise.race([ready.promise,new Promise((_,reject)=>setTimeout(()=>reject(Error('Library unavailable')),15000).unref())]);
assert.equal(papers.length,25000);
for(const [access,total] of [['workspace','10,000 papers'],['metadata','15,000 papers']]){
  get('access').value=access;
  get('access').onchange();
  assert.equal(get('count').textContent,total);
}
get('reset').onclick();
assert.equal(get('count').textContent,'25,000 papers');
const paper=papers.find(p=>p.representative);
assert.ok(paper.index.includes(paper.terms));
get('q').value=paper.id;
get('q').oninput();
assert.equal(get('count').textContent,'1 paper');
const partial=Promise.withResolvers();
window.dispatchEvent=event=>partial.resolve(event.detail);
globalThis.fetch=async url=>url==='/core.json'?new Response(null,{status:503}):Response.json(read('.'+url));
const {createRequire}=await import('node:module');
const require=createRequire(import.meta.url);
delete require.cache[require.resolve('./library.js')];
await import('./library.js?partial');
assert.equal((await partial.promise).papers.length,22200);
console.log('Library access filters, reset and exact ID lookup passed');
