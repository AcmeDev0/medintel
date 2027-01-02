// Retired unverified registration. Existing accounts continue via Auth.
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
  return reply(410,{error:"Use verified email or Google at app.medintel.dev."});
});
