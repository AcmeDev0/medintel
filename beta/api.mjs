import {createServer} from 'node:http';
import {gzipSync} from 'node:zlib';
import {readFileSync} from 'node:fs';

const terms = JSON.parse(readFileSync('beta/terms.json','utf8'));
const papers = ['phase8','phase9'].flatMap(name =>
  readFileSync('corpus/'+name+'.jsonl','utf8').trim().split('\n').map(line => {
    const {id,title,doi,journal,year,domain,regional_query,pmid,license} = JSON.parse(line);
    if (!/^PMC\d+$/.test(id) || !terms[id]) throw Error('Missing source');
    return {id,title,doi,journal,year,domain,regional_query,pmid,license,terms:terms[id]};
  }));
if (new Set(papers.map(p=>p.id)).size!==2500 || papers.length!==2500) throw Error('Incomplete catalogue');
const catalogue=Buffer.from(JSON.stringify(papers));
const compressed=gzipSync(catalogue);
const fields=papers.map(p=>[p.id,p.title,p.journal,p.doi,p.pmid,p.terms].join(' ').toLowerCase());
const server=createServer({headersTimeout:10000,requestTimeout:15000,maxHeaderSize:8192},(req,res)=>{
  const send=(status,data,cache='no-store')=>{
    res.writeHead(status,{'Content-Type':'application/json; charset=utf-8','Cache-Control':cache,
      'X-Content-Type-Options':'nosniff','Access-Control-Allow-Origin':'*','Content-Security-Policy':"default-src 'none'"});
    res.end(Buffer.isBuffer(data)?data:JSON.stringify(data));
  };
  if (!['GET','HEAD'].includes(req.method)) return send(405,{error:'Read only'});
  if (req.url.length>512 || !req.url.startsWith('/') || req.url.startsWith('//')) return send(400,{error:'Invalid URL'});
  const {pathname,searchParams}=new URL('http://localhost'+req.url);
  if(pathname==='/health'||pathname==='/ready') return send(200,{status:'ready',papers:papers.length});
  if(pathname==='/') return send(200,{service:'MedIntel public beta',routes:['/health','/catalogue','/search?q=phototherapy&domain=neonatal']});
  if(pathname==='/catalogue'){
    res.setHeader('Vary','Accept-Encoding');
    const gzip=/\bgzip\b/.test(req.headers['accept-encoding']||'');
    if(gzip)res.setHeader('Content-Encoding','gzip');
    return send(200,gzip?compressed:catalogue,'public, max-age=3600, s-maxage=86400');
  }
  if(pathname!=='/search')return send(404,{error:'No public route'});
  const q=(searchParams.get('q')||'').toLowerCase().trim().split(/\s+/);
  if(q.length>10||q.some(t=>t.length>100))return send(400,{error:'Shorten query'});
  const domain=searchParams.get('domain');
  const hits=papers.filter((p,i)=>(!domain||p.domain===domain)&&q.every(t=>fields[i].includes(t)));
  send(200,{total:hits.length,items:hits.slice(0,25).map(({terms,...p})=>p)});
});
server.listen(Number(process.env.PORT||8000),process.env.HOST||'127.0.0.1');
