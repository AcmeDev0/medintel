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
  const results=await (await get('/search?q=nigeria+phototherapy')).json();
  assert.ok(results.total>0);
  assert.ok(results.items.every(p=>!('terms' in p)));
  assert.equal((await get('/api/projects')).status,404);
  assert.equal((await get('/search',{method:'POST'})).status,405);
  assert.equal((await get('/search?q='+'x'.repeat(101))).status,400);
  console.log('Verified 2500 sources and '+results.total+' Nigeria/phototherapy candidates');
}finally{proc.kill()}
