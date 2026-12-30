// Public researcher registration. No project, role, email or reviewer permissions from input.
const origin = "https://app.medintel.dev";
const headers = {
  "Access-Control-Allow-Origin": origin,
  "Access-Control-Allow-Headers": "apikey,content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Cache-Control": "no-store",
  "Vary": "Origin"
};
Deno.serve(async request => {
  const reply = (status:number, body:object={})=>Response.json(body,{status,headers});
  if(request.headers.get("origin")!==origin) return reply(403);
  if(request.method==="OPTIONS") return new Response(null,{headers});
  if(request.method!=="POST" || !request.headers.get("content-type")?.startsWith("application/json") ||
     Number(request.headers.get("content-length"))>1024) return reply(400);
  try {
    const {handle,password}=await request.json();
    if(typeof handle!=="string" || !/^(?:[a-z][a-z0-9_]{4,27}|e-[a-f0-9]{48})$/.test(handle) ||
       typeof password!=="string" || password.trim().length<14 ||
       new TextEncoder().encode(password).length>70) return reply(400);
    const key=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
    const root=Deno.env.get("SUPABASE_URL")!;
    // Authenticate the application's publishable key at the project gateway.
    const publicKey=request.headers.get("apikey")||"";
    if(!publicKey.startsWith("sb_publishable_") ||
       !(await fetch(root+"/auth/v1/settings",{headers:{apikey:publicKey}})).ok)return reply(403);
    const ip=request.headers.get("x-forwarded-for")?.split(",")[0].trim()||"unknown";
    const digest=await crypto.subtle.digest("SHA-256",new TextEncoder().encode(key+"|registration|"+ip));
    const client_digest=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,"0")).join("");
    const post=(path:string,body:object)=>fetch(root+path,{
      method:"POST",headers:{apikey:key,Authorization:"Bearer "+key,"Content-Type":"application/json"},
      body:JSON.stringify(body)});
    const slot=await post("/rest/v1/rpc/mi_register_slot",{client_digest});
    if(!slot.ok)return reply(503);
    if(await slot.json()!==true)return reply(429);
    const result=await post("/auth/v1/admin/users",{
      email:"r-"+handle+"@lab.medintel.dev",password,email_confirm:true,
      app_metadata:{mi_lab:"researcher"}
    });
    if(!result.ok)return reply(result.status===422?409:503);
    return reply(201,{handle});
  }catch{return reply(400)}
});
