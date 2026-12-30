// Node 24. Simulate provider data and use no network or merchant secrets.
import assert from 'node:assert/strict';
let handler,secret='sk_live_disabled',order,domain='test',amount=100000,credits=0;
globalThis.Deno={serve:fn=>{handler=fn},env:{get:k=>k==='PAYSTACK_TEST_SECRET'?secret:'https://fixture.invalid'}};
const ok=x=>Response.json(x);
globalThis.fetch=async(url,options)=>{
  if(url.endsWith('/auth/v1/user'))return ok({id:'fixture',app_metadata:{mi_lab:'researcher'}});
  if(url.endsWith('/mi_test_order')){
    const data=JSON.parse(options.body);
    if(data.op==='paid')credits++;
    return ok({amount:100000,ends:credits?'fixture-expiry':null});
  }
  if(url.endsWith('/initialize')){
    order=JSON.parse(options.body);
    return ok({status:true,data:{authorization_url:'https://checkout.paystack.com/mock',reference:order.reference}});
  }
  if(url.includes('/verify/'))return ok({status:true,data:{...order,domain,amount,status:'success',customer:{email:order.email}}});
  throw Error('Unknown endpoint');
};
await import('../infra/billing/index.ts');
const send=action=>handler(new Request('https://fixture.invalid',{method:'POST',headers:{origin:'https://app.medintel.dev',authorization:'Bearer fixture','content-type':'application/json'},body:JSON.stringify({action,reference:order?.reference})}));
assert.deepEqual(await (await send('start')).json(),{configured:false});
secret='sk_test_fixture';
assert.equal((await send('start')).status,200);
domain='live';
assert.equal((await send('verify')).status,409);
domain='test';amount=1;
assert.equal((await send('verify')).status,409);
amount=100000;
for(let pass=0;pass<2;pass++)assert.equal((await (await send('verify')).json()).ends,'fixture-expiry');
assert.equal(credits,1);
console.log('Mock Paystack checkout, live-mode refusal, amount check and replay protection passed');
