import {plan,products,sources} from './routes.mjs';

export function documents(profile){
  const slots={entity:'Business registration record',contract:'Manufacturing agreement',standard:'Applicable standard reference',
    applicability:'SON applicability response',classification:'Classification response',environment:'Environmental permit assessment',
    premises:'Premises inspection record',radio:'Equipment type approval evidence',zone:'Zone authorisation',
    factory:'Factory inspection file',test:'Test report',dossier:'Product dossier index',napams:'Local application record'};
  return plan(profile).filter(row=>slots[row.id]).map(row=>({...row,id:row.id+profile.product+profile.site,label:slots[row.id]}));
}
export function reminders(factory,tracking,today){
  const rows=[['Follow-up',tracking?.date],...(factory.actions||[]).filter(r=>!r.closed).map(r=>[r.issue,r.date]),
    ...(factory.certificates||[]).map(r=>[r.name+' · expiry',r.date])];
  return rows.filter(([,date])=>date).map(([title,date])=>{
    const days=Math.round((Date.parse(date)-Date.parse(today))/86400000);
    return {title,date,days,label:days<0?'Overdue':days===0?'Due today':days<=30?'Within 30 days':'Upcoming'};
  }).sort((a,b)=>a.days-b.days);
}
export function calendar(rows){
  const lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//MedIntel//NG//EN'];
  for(const [i,row] of rows.entries()){
    const date=row.date.replaceAll('-','');
    if(!/^\d{8}$/.test(date))continue;
    lines.push('BEGIN:VEVENT','UID:'+crypto.randomUUID()+'@medintel.dev',
      'DTSTAMP:'+new Date().toISOString().replace(/[-:]/g,'').split('.')[0]+'Z',
      'DTSTART;VALUE=DATE:'+date,'SUMMARY:MedIntel follow-up '+(i+1),
      'BEGIN:VALARM','TRIGGER:-P7D','ACTION:DISPLAY','DESCRIPTION:Check your manufacturer workspace','END:VALARM','END:VEVENT');
  }
  return [...lines,'END:VCALENDAR',''].join('\r\n');
}
// Model output may change order only. All questions and URLs come from local rules.
export function draftRows(profile,agency,status){
  return plan(profile).filter(r=>sources[r.source][0].split(' · ')[0]===agency&&
    status?.sources?.[r.source]?.sha256&&status.sources[r.source].url===sources[r.source][1]);
}
export function letter(factory,profile,agency,rows,order=''){
  if(!rows.length)throw Error('No monitored source available. Verify the guidance manually.');
  const ids=new Set(order.toLowerCase().match(/[a-z]+/g)||[]);
  const items=[...new Set([...Array.from(ids,k=>rows.find(r=>r.id===k)).filter(Boolean),...rows])];
  return ['DRAFT FOR PROFESSIONAL REVIEW','To the reviewing officer, '+agency,
    'Subject — Request for guidance on '+products[profile.product],
    'On behalf of '+(factory.company||'[company]')+', we seek guidance for '+(factory.name||'[product]')+
      ' at '+(factory.site||'[location]')+'. Our proposed use is '+(factory.use||'[describe intended use]')+'.',
    'Please confirm which requirements apply, the current forms and the acceptable evidence for each item below.',
    ...items.map((r,i)=>(i+1)+'. '+r.task+' ['+(i+1)+']'),
    'Please advise us of any additional steps before we file.','Yours faithfully,\n[authorised representative]',
    'Preparation references — check current editions before use',
    ...items.map((r,i)=>'['+(i+1)+'] '+sources[r.source].join(' — '))].join('\n\n');
}
const utf=new TextEncoder();
async function keyFor(pass,salt){
  if(pass.trim().length<16)throw Error('Use a separate file passphrase of at least 16 characters.');
  const base=await crypto.subtle.importKey('raw',utf.encode(pass),'PBKDF2',false,['deriveKey']);
  return crypto.subtle.deriveKey({name:'PBKDF2',salt,iterations:600000,hash:'SHA-256'},base,
    {name:'AES-GCM',length:256},false,['encrypt','decrypt']);
}
export async function seal(bytes,pass,scope){
  if(bytes.length>524288||new TextDecoder().decode(bytes.slice(0,5))!=='%PDF-')throw Error('Choose a PDF up to 512 KiB.');
  const salt=crypto.getRandomValues(new Uint8Array(16)),iv=crypto.getRandomValues(new Uint8Array(12));
  const data=new Uint8Array(await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:utf.encode(scope)},await keyFor(pass,salt),bytes));
  const result=new Uint8Array(data.length+28);
  result.set(salt);result.set(iv,16);result.set(data,28);
  let s='';
  for(let i=0;i<result.length;i+=16384)s+=String.fromCharCode(...result.subarray(i,i+16384));
  return btoa(s);
}
export async function unseal(envelope,pass,scope){
  const raw=Uint8Array.from(atob(envelope),c=>c.charCodeAt(0));
  return crypto.subtle.decrypt({name:'AES-GCM',iv:raw.slice(16,28),additionalData:utf.encode(scope)},
    await keyFor(pass,raw.slice(0,16)),raw.slice(28));
}
