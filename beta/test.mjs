import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {setTimeout as sleep} from 'node:timers/promises';
const proc=spawn(process.execPath,['beta/api.mjs'],{env:{PORT:'18467'},stdio:'inherit'});
const get=(path,options)=>fetch('http://127.0.0.1:18467'+path,options);
try{
  for(let i=0;i<60;i++){
    if(proc.exitCode!==null) throw Error('Startup failed');
    if(await get('/ready').catch(()=>false))break;
    await sleep(100);
  }
  const all=await (await get('/catalogue')).json();
  assert.equal(all.length,2500);
  assert.equal(new Set(all.map(p=>p.domain)).size,5);
  const supplement=JSON.parse(readFileSync('beta/supplement.json','utf8'));
  const combined=all.concat(supplement);
  assert.equal(supplement.length,250);
  assert.equal(new Set(combined.map(p=>p.id)).size,2750);
  for(const field of new Set(all.map(p=>p.domain)))assert.equal(combined.filter(p=>p.domain===field).length,550);
  assert.ok(supplement.every(p=>p.terms && p.year==='2026' && !('body' in p) && !('embedding' in p)));
  assert.equal(supplement.filter(p=>p.regional_query).length,149);
  assert.ok(supplement.some(p=>p.id==='PMC12758792'));
  console.log('Verified 2,750 combined discovery records across five fields');
  const results=await (await get('/search?q=nigeria+phototherapy')).json();
  assert.ok(results.total>0);
  assert.ok(results.items.every(p=>!('terms' in p)));
  assert.equal((await get('/api/projects')).status,404);
  assert.equal((await get('/search',{method:'POST'})).status,405);
  assert.equal((await get('/search?q='+'x'.repeat(101))).status,400);
  console.log('Verified 2500 sources and '+results.total+' Nigeria/phototherapy candidates');
}finally{proc.kill()}
