// Test mode only. No payment card data or account email enters MedIntel checkout.
const origin='https://app.medintel.dev';
const root=Deno.env.get('SUPABASE_URL')!;
const service=Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!;
const headers={'Access-Control-Allow-Origin':origin,'Access-Control-Allow-Headers':'authorization,apikey,content-type',
  'Access-Control-Allow-Methods':'POST, OPTIONS','Cache-Control':'no-store','Vary':'Origin'};
Deno.serve(async req=>{
  const reply=(status:number,body:object={})=>Response.json(body,{status,headers});
  if(req.headers.get('origin')!==origin)return reply(403);
  if(req.method==='OPTIONS')return reply(200);
  if(req.method!=='POST'||!req.headers.get('content-type')?.startsWith('application/json')||Number(req.headers.get('content-length'))>1024)return reply(400);
  try{
    const auth=req.headers.get('authorization');
    if(!auth?.startsWith('Bearer '))return reply(401);
    const check=await fetch(root+'/auth/v1/user',{headers:{apikey:service,Authorization:auth}});
    if(!check.ok)return reply(401);
    const user=await check.json();
    if(user.app_metadata?.mi_lab!=='researcher')return reply(403);
    const secret=Deno.env.get('PAYSTACK_TEST_SECRET');
    const {action,reference}=await req.json();
    if(!secret?.startsWith('sk_test_'))return reply(200,{configured:false});
    if(action==='status')return reply(200,{configured:true});
    if(!['start','verify'].includes(action))return reply(400);
    const ref=action==='start'?'MI-'+crypto.randomUUID():reference;
    if(typeof ref!=='string'||!/^MI-[0-9a-f-]{36}$/.test(ref))return reply(400);
    const order=async(op:string)=>{
      const response=await fetch(root+'/rest/v1/rpc/mi_test_order',{method:'POST',
        headers:{apikey:service,Authorization:'Bearer '+service,'Content-Type':'application/json'},
        body:JSON.stringify({op,account_id:user.id,reference:ref})});
      if(!response.ok)throw Error();
      return response.json();
    };
    const {amount,ends}=await order(action==='start'?'create':'lookup');
    if(ends)return reply(200,{ends});
    const email=ref.toLowerCase()+'@example.com';
    const base='https://api.paystack.co/transaction/';
    const response=await fetch(base+(action==='start'?'initialize':'verify/'+ref),{
      method:action==='start'?'POST':'GET',redirect:'error',
      headers:{Authorization:'Bearer '+secret,'Content-Type':'application/json'},
      body:action==='start'?JSON.stringify({amount,currency:'NGN',email,reference:ref,callback_url:origin+'/workspace#business'}):undefined});
    if(!response.ok)return reply(502);
    const {data,status}=await response.json();
    if(!status||data.reference!==ref)return reply(502);
    if(action==='start'){
      const url=new URL(data.authorization_url);
      if(url.origin!=='https://checkout.paystack.com')return reply(502);
      return reply(200,{url:url.href,reference:ref});
    }
    if(data.domain!=='test'||data.status!=='success'||data.amount!==amount||data.currency!=='NGN'||data.customer?.email!==email)return reply(409);
    return reply(200,await order('paid'));
  }catch{return reply(400)}
});
