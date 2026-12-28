// One-time invitation exchange. No email, project contents or credentials are logged.
const origins = new Set(["https://app.medintel.dev","https://medintel-ebon.vercel.app"]);
Deno.serve(async req => {
  const origin = req.headers.get("Origin") || "";
  const headers = {"Access-Control-Allow-Origin": origins.has(origin) ? origin : "null",
    "Access-Control-Allow-Methods":"POST, OPTIONS","Access-Control-Allow-Headers":"content-type,apikey",
    "Cache-Control":"no-store","Vary":"Origin"};
  const reply = (status:number, data:object={}) => Response.json(data,{status,headers});
  if(origin && !origins.has(origin)) return reply(403);
  if(req.method==="OPTIONS") return new Response(null,{headers});
  if(req.method!=="POST" || Number(req.headers.get("content-length"))>1024) return reply(400);
  try {
    const {invite,password}=await req.json();
    if(typeof invite!=="string" || !/^MIH-[a-f0-9]{48}$/.test(invite) ||
       typeof password!=="string" || password.trim().length<14 || new TextEncoder().encode(password).length>70)
      return reply(400);
    const hash = await crypto.subtle.digest("SHA-256",new TextEncoder().encode(invite));
    const digest = Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,"0")).join("");
    const key=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
    const post=(path:string,body:object)=>fetch(Deno.env.get("SUPABASE_URL")+path,{
      method:"POST",headers:{apikey:key,Authorization:"Bearer "+key,"Content-Type":"application/json"},
      body:JSON.stringify(body)});
    const claim=await post("/rest/v1/rpc/mi_claim",{d:digest});
    if(!claim.ok) return reply(503);
    if(await claim.json()!==true) return reply(403);
    const handle="mi-"+crypto.randomUUID().replaceAll("-","").slice(0,20);
    const user=await post("/auth/v1/admin/users",{email:handle+"@lab.medintel.dev",password,
      email_confirm:true,app_metadata:{mi_lab:"researcher"}});
    if(!user.ok) return reply(409);
    return reply(201,{handle});
  }catch{return reply(400)}
});
