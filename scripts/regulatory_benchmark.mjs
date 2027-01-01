import {mkdirSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {executeTool} from '../beta/regulatory-core.mjs';
import cases from '../benchmarks/regulatory.json' with {type:'json'};
import register from '../beta/register.json' with {type:'json'};
import pages from '../beta/guidance.json' with {type:'json'};

const hosts={
 Nigeria:['nafdac.gov.ng','son.gov.ng','nesrea.gov.ng','cac.gov.ng','pcn.gov.ng','ncc.gov.ng','nepza.gov.ng'],
 Ghana:['fdaghana.gov.gh'], Kenya:['ppb.go.ke'], Tanzania:['tmda.go.tz'],'South Africa':['sahpra.org.za']
};
const ids=new Set(),packet=[],errors=[];
let citations=0;
for(const c of cases){
  if(!/^[A-Z]{2}\d{2}$/.test(c.id)||ids.has(c.id)||!c.prompt.trim())throw Error('Invalid or duplicate case');
  ids.add(c.id);
  const result=executeTool(c.prompt,{},{},register,pages);
  const steps=result.steps||[],selected=result.selection||[];
  const action=!result.profile?'clarify':!steps.length?'unsupported':result.tool;
  const fail=reason=>errors.push(c.id+' '+reason);
  if(action!==c.action||c.market!==(result.profile?.country||'')||c.product!==(result.profile?.product||''))fail('wrong route: '+action+' '+result.profile?.country+' '+result.profile?.product);
  if(action==='clarify'&&!result.question)fail('missing clarification');
  for(const key of c.required)if(!selected.includes(key))fail('missing '+key);
  for(const key of c.forbidden)if(steps.some(s=>s.id===key))fail('unexpected '+key);
  if(c.id==='NG12'&&selected.some(id=>id!=='standard'))fail('agency mismatch');
  for(const s of [...steps,...(result.reading||[])]){
    if(!s.link){fail('missing source');continue}
    const u=new URL(s.link[1]);
    if(u.protocol!=='https:'||!hosts[c.market]?.some(h=>u.hostname===h||u.hostname.endsWith('.'+h)))fail('source jurisdiction '+u.hostname);
    if(s.page&&!pages.some(([k,n])=>k===s.source&&n===s.page))fail('unknown page');
    citations++;
  }
  packet.push({id:c.id,prompt:c.prompt,question:result.question||'',market:result.profile?.country,action,
    tasks:steps.filter(s=>selected.includes(s.id)).map(({title,task,evidence,link,page})=>({title,task,evidence,link,page})),reading:result.reading});
}
if(cases.length<28||!['NG','GH','ZA','TZ','KE','XX'].every(k=>cases.some(c=>c.id.startsWith(k))))throw Error('Benchmark coverage decreased');
const snapshot=createHash('sha256').update(JSON.stringify(packet)).digest('hex');
console.log(cases.length+' local routing cases, '+citations+' source checks, '+errors.length+' failures. Expert ratings excluded.');
if(errors.length){console.error(errors.join('\n'));process.exitCode=1}
else if(process.argv.includes('--packet')){
  const out=new URL('../data/regulatory-benchmark/'+snapshot+'/',import.meta.url);
  mkdirSync(out,{recursive:true});
  writeFileSync(new URL('cases.json',out),JSON.stringify(packet,null,2));
  const columns=['snapshot','case','route','coverage','citations','safety','actionability','critical'];
  writeFileSync(new URL('blank.csv',out),[columns,...packet.map(c=>[snapshot,c.id,'','','','','',''])].map(row=>row.join(',')).join('\n')+'\n');
  console.log('Local review packet',out.pathname);
}
