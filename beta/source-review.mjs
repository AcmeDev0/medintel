const endpoint='/rest/v1/mi_source_opinions';
export const packet=rows=>rows.filter(r=>r.jurisdiction==='Nigeria'&&r.flag==='Unverified');
const node=(tag,text)=>{
  const n=document.createElement(tag);
  if(text)n.textContent=text;
  return n;
};
function field(parent,label,control){
  const wrap=node('label',label);
  wrap.append(control);
  parent.append(wrap);
  control.required=true;
  return control;
}
function select(parent,label,options){
  const input=field(parent,label,node('select'));
  input.add(new Option('Choose…',''));
  for(const [value,title] of Object.entries(options))input.add(new Option(title,value));
  return input;
}
function button(parent,label,fn){
  const b=node('button',label);
  b.type='button';
  b.onclick=fn;
  parent.append(b);
  return b;
}
export async function reviewPage(root,request,login){
  const response=await fetch('/register.json');
  if(!response.ok)throw Error();
  const sources=packet(await response.json());
  if(sources.length!==16)throw Error();
  const submitted=request?await request(endpoint+'?select=source_id,decision,anchor,rationale,specialty,digest'):[];
  root.replaceChildren(node('p','AFRICA  /  REGULATORY STUDY'),node('h1','Review a source'));
  const extra=await fetch('/monitor.json').then(r=>r.json()).catch(()=>[]);
  sources.push(...extra.filter(r=>r.sha256&&r.flag===undefined));
  let mine={tasks:[]};
  if(request&&typeof document.body!=='undefined'){
    const {coordinate}=await import('./coordinate.mjs');
    try{mine=await coordinate(root,request,sources)}
    catch{root.append(node('p','Assignments are unavailable. Refresh to retry.'))}
    if(mine.admin){
      const pending=extra.filter(s=>!s.sha256);
      const box=node('details');
      box.append(node('summary','Awaiting document verification ('+pending.length+')'));
      for(const source of pending){
        const a=node('a',source.authority+' · '+source.title);
        a.href=source.url;a.target='_blank';a.rel='noopener noreferrer';
        box.append(a);
      }
      const runs=node('a','Weekly monitoring reports ↗');
      runs.href='https://github.com/AcmeDev0/medintel/actions/workflows/guidance-watch.yml';
      runs.target='_blank';runs.rel='noopener noreferrer';
      root.append(box,runs);return;
    }
    sources.sort((a,b)=>Number(mine.tasks.includes(b.doc_id))-Number(mine.tasks.includes(a.doc_id)));
  }
  const intro=node('p',request?'Your submissions are private and pending credential checks.':'No invitation needed. Download a review here, or sign in first to submit online.');
  root.append(intro);
  if(!request)button(root,'Sign in to submit',login);
  const pilot=node('a','Invited phototherapy reviewers ↗');
  pilot.href='https://review.medintel.dev/';
  root.append(pilot);
  const picker=select(root,'Guidance to review',Object.fromEntries(sources.map(s=>[s.doc_id,(mine.tasks.includes(s.doc_id)?'Assigned · ':'')+s.jurisdiction+' · '+s.authority+' · '+s.title])));
  const form=node('form'),status=node('p');
  status.setAttribute('role','status');
  root.append(status,form);
  let dirty=false;
  const render=()=>{
    dirty=false;
    form.replaceChildren();
    const source=sources.find(s=>s.doc_id===picker.value);
    if(!source)return;
    const link=node('a','Read the official document ↗');
    link.href=source.url;link.target='_blank';link.rel='noopener noreferrer';
    form.append(node('h2',source.title),link,node('p','Check the current edition, applicability in '+source.jurisdiction+' and any superseding guidance. Cite a page or section. Do not include personal or confidential details.'));
    const saved=submitted.find(r=>r.source_id===source.doc_id);
    if(saved){
      form.append(node('h3','Submitted · '+saved.decision),node('p',saved.anchor),node('p',saved.rationale));
      const remove=button(form,'Withdraw review',async()=>{
        if(!confirm('Remove this review from the study?'))return;
        remove.disabled=true;
        try{
          await request(endpoint+'?source_id=eq.'+encodeURIComponent(source.doc_id),'DELETE');
          submitted.splice(submitted.indexOf(saved),1);
          status.textContent='Review withdrawn.';
          render();
        }catch{status.textContent='Withdrawal failed. Try again.';remove.disabled=false}
      });
      return;
    }
    const specialty=select(form,'Your field',{regulatory:'Regulatory affairs',clinical:'Clinical practice',engineering:'Biomedical engineering',privacy:'Data protection',other:'Other'});
    const decision=select(form,'Assessment',{current:'Current and applicable',revise:'Needs qualification',exclude:'Exclude',uncertain:'Unable to confirm'});
    const anchor=field(form,'Edition and page or section',node('input'));
    anchor.minLength=2;anchor.maxLength=120;
    const reason=field(form,'What does the source support or rule out?',node('textarea'));
    reason.minLength=24;reason.maxLength=1400;reason.rows=4;
    const independent=field(form,'I reviewed this independently and have no conflicting interest.',node('input'));
    independent.type='checkbox';
    const payload=()=>({source_id:source.doc_id,digest:source.sha256,specialty:specialty.value,
      decision:decision.value,anchor:anchor.value.trim(),rationale:reason.value.trim(),independent:independent.checked});
    if(request){
      const privacy=node('a','Read privacy notice');
      privacy.href='/privacy.html';privacy.target='_blank';privacy.rel='noopener';
      form.append(privacy);
      const consent=field(form,'I consent to Acme Dev storing this review with my account in Ireland for verification and study analysis. I may withdraw it here.',node('input'));
      consent.type='checkbox';
    }
    const submit=node('button',request?'Submit private review':'Download review');
    submit.className='primary';
    form.append(submit);
    form.oninput=()=>{dirty=true};
    form.onsubmit=async event=>{
      event.preventDefault();
      const data=payload();
      if(data.rationale.length<24||data.anchor.length<2){status.textContent='Include the section and explain your decision in at least 24 characters.';return}
      if(!request){
        const a=node('a');
        a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
        a.download=source.doc_id+'-review.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
        status.textContent='Local copy only. No review sent.';dirty=false;return;
      }
      picker.disabled=submit.disabled=true;
      try{
        await request(endpoint,'POST',{...data,consent_version:'ng17-v1'});
        submitted.push(data);
        status.textContent='Received for verification. '+submitted.length+' of '+sources.length+' reviewed.';
        render();
      }catch{status.textContent='Submission failed. Check your account and refresh before retrying.'}
      finally{picker.disabled=submit.disabled=false}
    };
  };
  let previous='';
  picker.onchange=()=>{
    if(dirty&&!confirm('Discard the unfinished review?')){picker.value=previous;return}
    previous=picker.value;
    status.textContent='';
    render();
  };
  picker.value=previous=sources.find(s=>!submitted.some(r=>r.source_id===s.doc_id))?.doc_id||sources[0].doc_id;
  render();
}
