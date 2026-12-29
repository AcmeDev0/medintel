import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {plan,report,products,sources} from './routes.mjs';
const read=name=>JSON.parse(readFileSync(new URL(name,import.meta.url),'utf8'));
const pairs=read('pairs.json'), extra=read('discovery.json');
assert.equal(Object.keys(pairs).length,2800);
for(const [id,links] of Object.entries(pairs)){
  assert.equal(new Set([id,...links]).size,4);
  assert.ok(links.every(p=>Object.hasOwn(pairs,p)));
}
assert.equal(new Set([...Object.keys(pairs),...extra.map(p=>p[0])]).size,5000);
for(const i of [5,6])assert.equal(new Set(extra.map(p=>p[i])).size,2200);
for(const field of ['informatics','pharmacy','discovery','delivery'])
  assert.equal(extra.filter(r=>r[1]===field).length,550);
for(const product of Object.keys(products)){
  for(const site of ['own','contract','import']){
    for(const son of ['pending','yes','no']){
      const profile={product,site,son,claims:'no'};
      const rows=plan(profile),keys=rows.map(r=>r.id);
      assert.equal(new Set(rows.map(r=>r.stage)).size,rows.filter((r,i)=>r.stage!==rows[i-1]?.stage).length);
      assert.equal(keys.length,new Set(keys).size);
      assert.ok(rows.every(r=>new URL(sources[r.source][1]).protocol==='https:'));
      assert.equal(keys.includes('inspection'),son==='yes'&&site!=='import');
      assert.equal(keys.includes('contract'),site==='contract');
      assert.equal(keys.includes('napams'),site!=='import'&&['food','water','medicine','device','cosmetic'].includes(product));
      assert.ok(report(profile,[keys[0]]).includes('[x]'));
    }
  }
}
assert.deepEqual(plan({product:'unrecognised',site:'own'}),[]);
console.log('Checked 5,000 unique IDs, reading pairs and manufacturer routes');
