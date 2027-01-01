// Empty until a consented, adjudicated public release passes maintainer review.
// Never read live decisions, participant identifiers or project state from another user.
export const released=Object.freeze({});
export function topicKey(words){
  return [...new Set(words)].sort().slice(0,12).join(' ');
}
export function remember(current,paper,words,rating){
  if(!/^PMC\d+$/.test(paper)||!['useful','unrelated','unsupported','clear'].includes(rating))
    throw Error('Invalid feedback');
  const topic=topicKey(words);
  const entries=(current||[]).filter(r=>r.paper!==paper||r.topic!==topic);
  if(rating!=='clear')entries.push({paper,topic,rating});
  return entries.slice(-100);
}
export function rerank(rows,words,ratings=[],signals=released){
  const topic=topicKey(words);
  const pilot=words.includes('phototherapy')&&words.some(w=>w==='nigeria'||w==='nigerian');
  const scores=new Map(ratings.filter(r=>r.topic===topic).map(r=>[r.paper,r.rating]));
  return rows.flatMap((hit,i)=>{
    const verdict=pilot?signals[hit.paper]:undefined;
    const personal=scores.get(hit.paper);
    if(personal==='unsupported'||verdict==='caution')return [];
    const delta=(verdict==='direct'?3:verdict==='context'?-3:0)+(personal==='useful'?1.5:personal==='unrelated'?-3:0);
    return [{hit:verdict?{...hit,pilot:verdict}:hit,rank:i-delta}];
  }).sort((a,b)=>a.rank-b.rank).map(r=>r.hit);
}
