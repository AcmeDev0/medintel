// Account self-service. The caller never chooses an Auth UUID or a role.
const origin="https://app.medintel.dev";
const headers={"Access-Control-Allow-Origin":origin,"Access-Control-Allow-Headers":"apikey,content-type,authorization",
  "Access-Control-Allow-Methods":"POST, OPTIONS","Cache-Control":"no-store","Vary":"Origin"};
const root=Deno.env.get("SUPABASE_URL")!;
const key=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const send=(path:string,body:object,method="POST",auth=key)=>fetch(root+path,{
  method,headers:{apikey:key,Authorization:"Bearer "+auth,"Content-Type":"application/json"},
  body:method==="GET"||method==="DELETE"?undefined:JSON.stringify(body)});
const hex=(bytes:Uint8Array)=>Array.from(bytes,x=>x.toString(16).padStart(2,"0")).join("");
async function hash(code:string){
  return hex(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(code))));
}
Deno.serve(async req=>{
  const reply=(status:number,data:object={})=>Response.json(data,{status,headers});
  if(req.headers.get("origin")!==origin)return reply(403);
  if(req.method==="OPTIONS")return new Response(null,{headers});
  if(req.method!=="POST"||Number(req.headers.get("content-length"))>1024||
     !req.headers.get("content-type")?.startsWith("application/json"))return reply(400);
  try{
    const {action,code,password}=await req.json();
    if(action==="activate"){
      const jwt=req.headers.get("authorization")?.match(/^Bearer (.+)$/)?.[1];
      if(!jwt)return reply(403);
      const identity=await send("/auth/v1/user",{},"GET",jwt);
      if(!identity.ok)return reply(403);
      const user=await identity.json();
      if(!user.email_confirmed_at||!user.email||/@lab\.medintel\.dev$/i.test(user.email)||
         !["email","google"].includes(user.app_metadata?.provider)||user.is_anonymous)return reply(403);
      if(user.app_metadata.mi_lab)return reply(user.app_metadata.mi_lab==="researcher"?200:403);
      const updated=await send("/auth/v1/admin/users/"+user.id,{app_metadata:{mi_lab:"researcher"}},"PUT");
      return reply(updated.ok?200:503);
    }
    if(typeof password!=="string"||password.trim().length<14||new TextEncoder().encode(password).length>70)return reply(400);
    if(action==="recover"){
      if(typeof code!=="string"||!/^MIR-[0-9a-f]{64}$/.test(code))return reply(400);
      // Bucket by a server-keyed prefix of the random recovery credential.
      // Bound storage to 4096 buckets without trusting caller-controlled headers.
      const partition=(await hash(key+"|reset|"+code)).slice(0,3);
      const budget=await send("/rest/v1/rpc/mi_register_slot",{client_digest:await hash(key+"|budget|"+partition)});
      if(!budget.ok||await budget.json()!==true)return reply(429);
      const claim=await send("/rest/v1/rpc/mi_recovery",{account_id:null,secret_digest:await hash(code)});
      if(!claim.ok)return reply(503);
      const id=await claim.json();
      if(!id)return reply(403);
      const updated=await send("/auth/v1/admin/users/"+id,{password},"PUT");
      if(!updated.ok)return reply(409);
      const user=await updated.json();
      return reply(200,{handle:user.email.endsWith("@lab.medintel.dev")?user.email.split("@")[0].replace(/^r-/,""):""});
    }
    const token=req.headers.get("authorization")?.match(/^Bearer (.+)$/)?.[1];
    if(!token||!["issue","delete"].includes(action))return reply(403);
    const identity=await send("/auth/v1/user",{},"GET",token);
    if(!identity.ok)return reply(403);
    const user=await identity.json();
    if(user.app_metadata?.mi_lab!=="researcher"||!user.email_confirmed_at)return reply(403);
    const check=await send("/auth/v1/token?grant_type=password",{email:user.email,password});
    if(!check.ok)return reply(403);
    const confirmed=await check.json();
    if(confirmed.user.id!==user.id)return reply(403);
    await send("/auth/v1/logout?scope=local",{},"POST",confirmed.access_token);
    if(action==="delete"){
      const result=await send("/auth/v1/admin/users/"+user.id,{},"DELETE");
      return reply(result.ok?200:503);
    }
    const secret="MIR-"+hex(crypto.getRandomValues(new Uint8Array(32)));
    const saved=await send("/rest/v1/rpc/mi_recovery",{account_id:user.id,secret_digest:await hash(secret)});
    if(!saved.ok||await saved.json()!==user.id)return reply(503);
    return reply(200,{code:secret});
  }catch{return reply(400)}
});
