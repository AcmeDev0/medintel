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
  const regional=JSON.parse(readFileSync('beta/regional.json','utf8'));
  assert.equal(regional.length,50);
  assert.ok(regional.every(r=>r.regional_query&&['devices','imaging'].includes(r.domain)&&r.terms));
  const combined=all.concat(supplement,regional);
  assert.equal(supplement.length,250);
  assert.equal(new Set(combined.map(p=>p.id)).size,2800);
  for(const field of new Set(all.map(p=>p.domain)))assert.equal(combined.filter(p=>p.domain===field).length,['devices','imaging'].includes(field)?575:550);
  assert.ok(supplement.every(p=>p.terms && p.year==='2026' && !('body' in p) && !('embedding' in p)));
  assert.equal(supplement.filter(p=>p.regional_query).length,149);
  assert.ok(supplement.some(p=>p.id==='PMC12758792'));
  console.log('Verified 2,800 combined discovery records across five fields');
  const register=JSON.parse(readFileSync('beta/register.json','utf8'));
  assert.equal(register.length,146);
  assert.equal(register.filter(r=>r.pilot).length,17);
  assert.ok(register.every(r=>r.url.startsWith('https://')&&['On hold','Unverified','Draft'].includes(r.flag)));
  const {story}=await import('./lab-core.mjs');
  const library=combined.map(p=>({...p,tokens:new Set((p.title+' '+p.terms).toLowerCase().match(/[a-z0-9]+/g))}));
  for(const id of ['PMC12193846','PMC11467854','PMC11902706','PMC12021854','PMC12758792']){
    const p=library.find(r=>r.id===id);
    const feature=story(p,library,new Map());
    assert.ok(feature.matches.includes(p)&&feature.title&&feature.fact);
  }
  const results=await (await get('/search?q=nigeria+phototherapy')).json();
  assert.ok(results.total>0);
  assert.ok(results.items.every(p=>!('terms' in p)));
  assert.equal((await get('/api/projects')).status,404);
  assert.equal((await get('/search',{method:'POST'})).status,405);
  assert.equal((await get('/search?q='+'x'.repeat(101))).status,400);
  console.log('Verified 2500 sources and '+results.total+' Nigeria/phototherapy candidates');
}finally{proc.kill()}
