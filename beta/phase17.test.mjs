import assert from 'node:assert/strict';
import {reviewPage,packet} from './source-review.mjs';
import rows from './register.json' with {type:'json'};

class Element {
  constructor(tag){this.tag=tag;this.children=[]}
  append(...children){this.children.push(...children)}
  replaceChildren(...children){this.children=children}
  setAttribute(k,v){this[k]=v}
  add(o){this.append(o)}
  all(tag){return [...(this.tag===tag?[this]:[]),...this.children.flatMap(c=>c.all(tag))]}
}
globalThis.document={createElement:t=>new Element(t)};
globalThis.Option=class extends Element {
  constructor(title,value){super('option');this.textContent=title;this.value=value}
};
globalThis.fetch=async()=>Response.json(rows);
const root=new Element('main');
assert.equal(packet(rows).length,16);
await reviewPage(root,null,()=>{});
assert.ok(root.all('button').some(b=>b.textContent==='Download review'));
const writes=[];
const api=async(path,method,data)=>{
  if(!method)return [];
  writes.push({path,method,data});
};
await reviewPage(root,api);
const [picker,specialty,decision]=root.all('select');
const [anchor,independent,consent]=root.all('input');
specialty.value='engineering';
decision.value='uncertain';
anchor.value='page 2';
independent.checked=consent.checked=true;
const form=root.all('form')[0];
root.all('textarea')[0].value='short';
await form.onsubmit({preventDefault(){}});
assert.equal(writes.length,0);
root.all('textarea')[0].value='Synthetic response for workflow testing only.';
await form.onsubmit({preventDefault(){}});
assert.equal(writes[0].data.source_id,picker.value);
assert.equal(writes[0].data.consent_version,'ng17-v1');
assert.equal(writes[0].data.reviewer,undefined);
globalThis.confirm=()=>true;
await root.all('button').find(b=>b.textContent==='Withdraw review').onclick();
assert.equal(writes[1].method,'DELETE');
assert.ok(root.all('button').some(b=>b.textContent==='Submit private review'));
console.log('Public packet, private review and withdrawal passed with a mock transport');
