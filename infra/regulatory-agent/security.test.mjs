import assert from 'node:assert/strict';
import handler from './api/registration.mjs';
import {privateQuestion} from '../../beta/regulatory-core.mjs';
import config from '../../beta/vercel.json' with {type:'json'};

// Keep all negative-path tests offline, even on a developer machine.
delete process.env.GOOGLE_API_KEY;
const headers={origin:'https://medintel.dev','content-type':'application/json'};
const body={profile:{},consent:true,question:'Classify a prosthesis in Nigeria'};
async function check(overrides,expected){
  const response={};
  await handler({headers,body,method:'POST',...overrides},{
    setHeader(k,v){response[k]=v},status(code){response.code=code;return this},json(data){response.data=data}
  });
  assert.equal(response.code,expected);
  assert.equal(response['Cache-Control'],'private, no-store');
  assert.deepEqual(response.data,{offline:true});
}
await check({},503);
await check({method:'GET'},405);
for(const origin of ['https://example.org',undefined,'http://medintel.dev'])
  await check({headers:{...headers,origin}},403);
for(const bad of [{'content-length':'4501'},{'content-type':'text/plain'},{'content-type':'application/jsonx'}])
  await check({headers:{...headers,...bad}},400);
for(const question of ['Patient ID 123','Phone 0800 000 0000','sample@example.org','MRN: test','DOB: 2000','patient_name synthetic']){
  assert.ok(privateQuestion(question));
  await check({body:{...body,question}},400);
}
assert.equal(privateQuestion(body.question),false);
for(const values of [{consent:false},{consent:undefined},{profile:{patient:'synthetic'}},{question:'x'.repeat(751)},{attachments:[]}]){
  await check({body:{...body,...values}},400);
}
const global=new Map(config.headers[0].headers.map(h=>[h.key,h.value]));
assert.equal(global.get('Referrer-Policy'),'no-referrer');
assert.equal(global.get('X-Content-Type-Options'),'nosniff');
const csp=global.get('Content-Security-Policy');
for(const rule of ["default-src 'none'","frame-ancestors 'none'","object-src 'none'","form-action 'self'","base-uri 'none'"])
  assert.ok(csp.split(';').map(r=>r.trim()).includes(rule));
console.log('Offline consent, origin, type, size, privacy, response and browser-policy checks passed');
