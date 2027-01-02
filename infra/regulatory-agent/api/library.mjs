// Anonymous read-only catalogue. This module never contacts an external service.
import {readFileSync} from 'node:fs';
let cache;
export function catalogue(read){
  const rows=[...read('core'),...read('supplement'),...read('regional')];
  const body=read('body-terms');
  for(const [id,domain,title,journal,year,doi,pmid,regional_query=false] of [...read('discovery'),...read('health')]){
    rows.push({id,domain,title,journal,year,doi,pmid,regional_query,representative:!!body[id],
      discovery:!body[id],terms:body[id]?.[1]||[...new Set(title.toLowerCase().match(/[a-z]{5,}/g)||[])].join(' ')});
  }
  if(rows.length!==25000||new Set(rows.map(p=>p.id)).size!==25000)throw Error('Incomplete index');
  const years=new Set(),counts=new Map(),sample=[];
  const papers=rows.map(p=>{
    const title=p.title.toLowerCase();
    if(p.year)years.add(Number(p.year));
    const count=counts.get(p.domain)||0;
    counts.set(p.domain,count+1);
    if(count<6||['PMC12193846','PMC11467854','PMC11902706','PMC12021854','PMC12758792'].includes(p.id))sample.push(p);
    return {p,title,index:[title,p.id,p.doi,p.pmid,p.journal,p.terms].join(' ').toLowerCase()};
  });
  return {papers,sample,years:[...years].sort((a,b)=>b-a)};
}
export function page(data,{q='',field='',access='',year='',region=false,sort='Relevance',offset=0,init=false}){
  if(typeof q!=='string'||q.length>140||!Number.isInteger(offset)||offset<0||offset>25000||
    ![field,access,year,sort].every(s=>typeof s==='string'&&s.length<=40)||typeof region!=='boolean')return null;
  const words=q.toLowerCase().split(/\s+/).filter(Boolean);
  const matches=[];
  for(const {p,index,title} of data.papers){
    if((field&&p.domain!==field)||(access&&access!==(p.discovery?'metadata':'workspace'))||
       (year&&!(Number(p.year)>=Number(year)))||(region&&!p.regional_query)||!words.every(t=>index.includes(t)))continue;
    matches.push({p,score:sort==='Relevance'?words.filter(t=>title.includes(t)).length:0});
  }
  matches.sort((a,b)=>b.score-a.score||(sort==='Oldest'?1:-1)*(a.p.year-b.p.year)||a.p.id.localeCompare(b.p.id));
  return {total:matches.length,rows:matches.slice(offset,offset+10).map(({p})=>p),
    ...(init?{sample:data.sample,years:data.years}:{})};
}
export default function handler(req,res){
  res.setHeader('Cache-Control','private, no-store');
  if(req.method!=='POST')return res.status(405).end();
  if(!req.body||typeof req.body!=='object'||Array.isArray(req.body)||JSON.stringify(req.body).length>1400)return res.status(400).end();
  cache??=catalogue(name=>JSON.parse(readFileSync(process.cwd()+'/public/'+name+'.json','utf8')));
  const result=page(cache,req.body);
  return result?res.status(200).json(result):res.status(400).end();
}
