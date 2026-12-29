import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {plan,sources,products} from './routes.mjs';
import {documents,reminders,calendar,draftRows,letter,seal,unseal} from './factory-core.mjs';
const status=JSON.parse(readFileSync(new URL('agency-status.json',import.meta.url),'utf8'));
for(const [id,[,url]] of Object.entries(sources))assert.equal(status.sources[id].url,url);
const profile={product:'medicine',site:'contract',son:'pending',radio:'yes',zone:'yes',claims:'yes'};
const rows=plan(profile);
for(const id of ['pcn','nepza','ncc','nafdac'])assert.ok(rows.some(r=>r.source===id));
assert.deepEqual(documents({...profile,site:'import'}),[]);
for(const product of Object.keys(products)){
  for(const row of documents({...profile,product}))assert.match(row.id,/^[a-z]{2,32}$/);
}
const docs=documents(profile);
assert.ok(docs.every(r=>!documents({...profile,product:'food'}).some(o=>o.id===r.id)));
const due=reminders({actions:[{issue:'open',date:'2027-02-01'},{closed:true,date:'2026-01-01'}],
 certificates:[{name:'Permit',date:'2027-02-02'}]},{date:'2027-03-01'},'2027-02-02');
assert.deepEqual(due.map(r=>r.label),['Overdue','Due today','Within 30 days']);
assert.equal(calendar(due).split('BEGIN:VEVENT').length,4);
const draft=draftRows(profile,'PCN',status);
assert.equal(draft.length,1);
assert.equal(draftRows(profile,'PCN',{}).length,0);
const text=letter({},profile,'PCN',draft,'premises premises fabricated approval');
assert.ok(text.includes(sources.pcn[1])&&!text.includes('fabricated'));
const bytes=new TextEncoder().encode('%PDF-1.7 example only for tests with no personal content');
const password='sample fake passphrase only';
const envelope=await seal(bytes,password,'project/a');
assert.deepEqual(new Uint8Array(await unseal(envelope,password,'project/a')),bytes);
await assert.rejects(unseal(envelope,password,'project/b'));
await assert.rejects(unseal(envelope,'incorrect passphrase here','project/a'));
await assert.rejects(seal(bytes,'short','project/a'));
console.log('Manufacturer routes, draft citations, document separation, reminders and file encryption passed');
