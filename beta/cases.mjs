export const stages=['Preparing','Awaiting expert review','Revisions','Submitted externally','Awaiting decision','Closed'];
export function restoreCases(saved={}){
  if(Array.isArray(saved.items))return saved.items.filter(r=>r?.profile&&r.id&&typeof r.name==='string').slice(0,12);
  return saved.profile?[{...saved,id:'legacy',name:'Existing case',stage:stages[0],events:[]}]:[];
}

export function updateCase(items,previous,profile,done,meta,now){
  const name=meta.name.trim().slice(0,70);
  if(!name||!stages.includes(meta.stage))throw Error('Enter a case name and stage.');
  if(!previous&&items.length>=12)throw Error('Limit of 12 cases per project.');
  if(items.some(r=>r.id!==previous?.id&&r.name.toLowerCase()===name.toLowerCase()))throw Error('Use a distinct case name.');
  const id=previous?.id||crypto.randomUUID();
  const event={at:now,stage:meta.stage,count:done.length};
  const record={id,name,profile,done,stage:meta.stage,due:meta.due,updated:now,
    events:[event,...(previous?.events||[])].slice(0,15)};
  return {active:id,items:[record,...items.filter(r=>r.id!==id)]};
}

export const templates=['Evidence index','Agency enquiry','Corrective action plan'];
export function generate(result,done,type,title,notes=''){
  const {profile:p,steps}=result;
  const rows=type==='Corrective action plan'?steps.filter(s=>!done.has(s.id)):steps;
  const header=['DRAFT · For independent review',title,'Market — '+p.country,
    'Site — '+({own:'Own facility',contract:'Contract facility',import:'Imported product'}[p.site]||'To confirm'),
    'Prepared by __________________  Date __________________'];
  if(type==='Agency enquiry')return [...header,'Dear [reviewing authority],',
    'Please confirm the product classification, current checklist and how to submit evidence for your review. Intended use — [complete before sending].',
    ...steps.map(r=>'• Please confirm whether you require '+r.evidence.toLowerCase()+'.'),
    ...(result.questions||[]),'[Authorised contact]','Check the recipient and remove questions outside its remit.'].join('\n\n');
  return [...header,type,'Self-reported preparation only. Check the current requirements before filing.',
    ...(notes?['Project reviewer follow-up — '+notes]:[]),
    ...rows.map((s,i)=>[(i+1)+'. '+s.title,s.evidence,
      type==='Evidence index'?(done.has(s.id)?'Reported available':'Open')+'\nDocument ID / revision / owner __________________':
        s.task+'\nAction / owner / target date / closure evidence __________________',
      s.link?.[1]&&(s.link[1]+(s.page?'#page='+s.page:''))].filter(Boolean).join('\n')),
    ...(rows.length?[]:['No unchecked tasks. An independent assessment is still required.'])].join('\n\n');
}
