import {products} from './routes.mjs';
import {scanChecks} from './industry.mjs';
import {executeTool} from './regulatory-core.mjs';
export {intent,interpret} from './regulatory-core.mjs';

const node=(tag,text='')=>{const n=document.createElement(tag);n.textContent=text;return n};
const button=(parent,title,fn)=>{
  const b=node('button',title);b.type='button';b.onclick=fn;parent.append(b);return b;
};
const detail=(parent,title)=>{
  const d=node('details');d.append(node('summary',title));parent.append(d);return d;
};
const load=async url=>{
  const r=await fetch(url,{signal:AbortSignal.timeout(14000)});
  if(!r.ok)throw Error('Unavailable');
  return r.json();
};
const safe=profile=>Object.fromEntries(['country','product','site','focus','digital','clinical','radio','custom']
  .filter(k=>profile[k]!==undefined).map(k=>[k,profile[k]]));
const reference=r=>r.link?r.link[1].split('#')[0]+(r.page?'#page='+r.page:''):'';
const link=(root,text,url)=>{
  if(!/^https:\/\//.test(url))return;
  const a=node('a',text+' ↗');a.href=url;a.target='_blank';a.rel='noopener noreferrer';root.append(a);
};
const name=p=>p.focus==='prosthesis'?(p.digital?'Smart prosthesis':'Prosthesis'):products[p.product];
function download(text){
  const a=node('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));
  a.download='MedIntel-review-plan.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
}
export function dossier(result,done){
  const p=result.profile;
  return ['DRAFT FOR PROFESSIONAL REVIEW',name(p)+' / '+p.country,'Manufacturing: '+(p.site||'Confirm site'),
    'Self-reported evidence only. Verify the current route with the competent authority.',
    ...result.steps.map((s,i)=>[i+1+'. '+s.title,s.task,(done.has(s.id)?'[reported] ':'[open] ')+s.evidence,
      'Owner / reference / date: __________',reference(s)].join('\n')),
    ...(result.questions||[])].join('\n\n');
}
async function studies(parent,q,p){
  const terms=new Set(((p.focus==='prosthesis'?'prosthe myoelectric ':'')+q).toLowerCase().match(/[a-z]{5,}/g)||[]);
  const rows=await load('/health.json');
  const matches=rows.map(r=>({r,n:[...terms].filter(w=>r[2].toLowerCase().includes(w)).length}))
    .filter(m=>m.n>0).sort((a,b)=>b.n-a.n).slice(0,4);
  if(!matches.length)parent.append(node('p','No title matches. Try a more specific research term.'));
  for(const {r} of matches)link(parent,r[2]+' ('+r[4]+')','https://europepmc.org/articles/'+r[0]);
}
export function assistant(panel,initial,apply,completed,saved={},persist){
  let context={...(saved.profile||initial)},done=new Set(Array.isArray(saved.done)?saved.done:[]),voice,busy=false,cloud=false,revision=0;
  const box=node('section'),log=node('div'),input=node('textarea'),tools=node('div'),status=node('p');
  box.className='guide';log.setAttribute('role','log');log.className='guideLog';
  input.rows=3;input.maxLength=750;input.placeholder='Describe your product, target market and question…';
  input.setAttribute('aria-label','Ask about registration');status.setAttribute('role','status');
  const heading=node('h2','What are you making?');
  const intro=node('p','Get a plan for testing, licensing and agency review.');
  function line(text,mine=false){
    const b=node('div',text);b.className=mine?'mine':'reply';log.append(b);
    while(log.children.length>14)log.firstChild.remove();
    log.scrollTop=log.scrollHeight;return b;
  }
  function show(result,q,restoring){
    const p=result.profile;
    if(!p){line(result.question);return}
    if(['product','country','site','digital','radio','focus','custom'].some(k=>context[k]!==p[k]))done=new Set();
    context=p;
    const rows=result.steps.filter(r=>result.selection.includes(r.id));
    const bubble=line(''),current=++revision;
    const say=text=>bubble.append(node('p',text));
    const track=label=>{const out=node('strong',label);bubble.append(out);return out};
    track(name(p)+' · '+p.country+(p.country==='Nigeria'&&!/\bnigeria\b/i.test(q)&&!restoring?' (default market)':''));
    if(!result.steps.length){
      say('I don’t have a supported route for that market and product. Ask the national regulator for classification and current filing instructions.');return;
    }
    if(!rows.length&&result.tool!=='studies'){
      say('I have no matching steps for that agency or request. Confirm jurisdiction before using the full plan.');
    }
    if(result.tool==='cost')say('I cannot verify fees or processing times. Request a written quote and schedule from the relevant authority.');
    if(result.tool==='file')say('Use the authority’s official channel. I can prepare records here, but only an authorised person can file.');
    if(result.tool==='studies'){
      say('Related titles for review. These do not establish regulatory acceptance.');
      studies(bubble,result.search||q,p).catch(()=>say('Research search unavailable.'));
    }else if(result.tool==='letter'&&rows.length){
      const agency=result.agency||rows[0].link?.[0].split(' · ')[0]||'reviewing authority';
      const draft=['Draft for '+agency,'We are preparing '+name(p).toLowerCase()+' for '+p.country+'. Intended use: [describe]. Manufacturing site: [location].',
        'Please confirm the applicable classification, facility requirements and how we can request a review of the following evidence.',
        ...rows.map(r=>'• '+r.evidence),...(result.questions||[]),'Please advise on the current forms and submission channel.','[Name and organisation]'].join('\n\n');
      const letter=node('textarea');letter.value=draft;letter.rows=7;letter.setAttribute('aria-label','Editable agency enquiry');bubble.append(letter);
      button(bubble,'Download enquiry',()=>download(letter.value));if(rows[0].link)link(bubble,agency,reference(rows[0]));
    }else if(rows.length){
      const next=rows.find(r=>!done.has(r.id));
      if(p.focus==='prosthesis'&&result.tool==='clinical')say('Start with a device classification request. Plan bench and clinical evidence separately from production approval. Do not begin human testing without the required written clearances.');
      if(next&&result.tool!=='documents'){
        const action=rows.find(r=>r.id==='clinical'&&result.tool==='clinical'&&!done.has(r.id))||next;
        say(action.task);
        if(action.link)link(bubble,action.link[0].split(' · ')[0]+(action.page?' · related page '+action.page:' · guidance'),reference(action));
      }
      if(result.tool==='documents')say('Tick the records you already have. This tracks availability, not adequacy.');
      const meter=node('p');bubble.append(meter);
      const update=()=>{
        const missing=rows.filter(r=>!done.has(r.id));
        meter.textContent=missing.length?missing.length+' open · Next record — '+missing[0].evidence:'Ready for an independent evidence review. No approval inferred.';
      };
      const plan=detail(bubble,result.tool==='documents'?'Evidence checklist':'Review the '+rows.length+' steps');
      plan.open=result.tool==='documents'||log.children.length<=2;
      rows.forEach((r,i)=>{
        const stage=detail(plan,(i+1)+'. '+r.title);
        stage.append(node('p',r.task));
        const label=node('label'),tick=node('input');tick.type='checkbox';tick.checked=done.has(r.id);
        tick.onchange=()=>{if(current!==revision)return;if(tick.checked)done.add(r.id);else done.delete(r.id);update()};
        label.append(tick,node('span',r.evidence));stage.append(label);
        if(r.link)link(stage,r.link[0]+(r.page?' · related page '+r.page:''),reference(r));
        if(result.tool==='documents')stage.open=true;
      });
      update();
    }
    if(p.country==='Nigeria'&&result.tool==='documents'){
      const scan=detail(bubble,'Check evidence text privately');
      const documentText=node('textarea'),findings=node('p');
      documentText.placeholder='Paste a non-sensitive document excerpt. This check stays on your device.';
      documentText.setAttribute('aria-label','Local evidence text');
      documentText.maxLength=18000;documentText.rows=4;scan.append(documentText);
      button(scan,'Check coverage',()=>{
        const checks=scanChecks(p.product,documentText.value);
        const missing=checks.filter(c=>!c.found).map(c=>c.label);
        findings.textContent=(missing.length?'Not detected — '+missing.join(', '):'All expected terms detected.')+' Keyword check only. A reviewer must verify the evidence.';
        documentText.value='';
      });
      scan.append(findings);
    }
    if(result.questions?.length){
      const review=detail(bubble,'Questions for the reviewer');
      for(const question of result.questions)review.append(node('p',question));
    }
    if(result.question)say(result.question);
    const actions=node('div');bubble.append(actions);
    const currentDone=done;
    button(actions,'Download plan',()=>download(dossier(result,currentDone)));
    if(p.country==='Nigeria'&&p.site&&p.product!=='unknown'){
      button(actions,'Open planner',()=>apply({site:p.site,product:p.product,radio:p.radio,claims:p.claims,son:p.son,zone:p.zone}));
    }
    if(persist)button(actions,'Save progress',async()=>{
      if(current!==revision)return;
      try{await persist({profile:safe(p),done:[...currentDone]});status.textContent='Progress saved.'}
      catch{status.textContent='Unable to save. Download a copy before leaving.'}
    });
    bubble.append(node('small','Preparation only. Confirm current guidance with the authority.'));
  }
  async function ask(restoring=false){
    const q=restoring?'What comes next?':input.value.trim();if(!q||voice||busy)return;
    busy=true;send.disabled=true;status.textContent='Checking guidance…';
    if(!restoring){input.value='';line(q,true)}
    let result;
    try{
      if(cloud&&!restoring&&!/@|https?:\/\/|\d{7,}|patient (?:name|id)|medical record|date of birth|phone number/i.test(q)){
        try{
          const r=await fetch('/api/registration',{method:'POST',headers:{'Content-Type':'application/json'},
            body:JSON.stringify({question:q,profile:safe(context),consent:true}),signal:AbortSignal.timeout(30000)});
          if(r.ok)result=await r.json();
        }catch{ /* local route below */ }
      }
      const remote=!!result;
      if(!result){
        const [register,pages]=await Promise.all([load('/register.json'),load('/guidance.json')]);
        result=executeTool(q,context,{},register,pages);
      }
      for(const old of log.querySelectorAll?.('.reply')||[])old.querySelectorAll('input,button').forEach(b=>b.disabled=true);
      show(result,q,restoring);
      status.textContent=remote?'Gemini · ADK · '+result.action:cloud?'Using local guidance for this turn.':'Local guidance';
      log.scrollTop=log.lastChild.offsetTop;
    }catch{status.textContent='Could not load guidance. Please retry.';input.value=q}
    finally{busy=false;send.disabled=false;if(!restoring)input.focus({preventScroll:true})}
  }
  const send=button(tools,'Send',()=>ask());
  input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();ask()}};
  const ai=button(tools,'Use Gemini',()=>{
    if(busy)return;
    if(!cloud&&!confirm('Send each question and basic product category to Google Gemini via MedIntel? Free-tier inputs may be used to improve Google products. Do not include patient, personal or confidential information. Files stay local.'))return;
    cloud=!cloud;ai.textContent=cloud?'Gemini on':'Use Gemini';ai.setAttribute('aria-pressed',String(cloud));
    status.textContent=cloud?'Only send non-confidential questions.':'Local guidance';
  });
  const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(Speech){
    const mic=button(tools,'Dictate',()=>{
      if(voice){voice.stop();return}
      if(!confirm('Your browser may send speech to its transcription service. Avoid private details. Start dictation?'))return;
      const speech=voice=new Speech();speech.lang='en-NG';speech.continuous=false;
      mic.textContent='Stop';status.textContent='Listening…';
      speech.onresult=e=>{
        input.value=(input.value+' '+e.results[0][0].transcript).trim().slice(0,750);
        status.textContent='Review the transcript before sending.';input.focus();
      };
      speech.onerror=()=>status.textContent='Speech unavailable. Please type your question.';
      speech.onend=()=>{voice=null;mic.textContent='Dictate';if(status.textContent==='Listening…')status.textContent=''};
      try{speech.start()}catch{speech.onerror();speech.onend()}
    });
    window.addEventListener('pagehide',()=>voice?.abort(),{once:true});
  }else status.textContent='Voice dictation is unavailable in this browser.';
  button(tools,'Clear',()=>{if(busy)return;voice?.abort();revision++;context={};done=new Set();input.value='';log.replaceChildren();status.textContent='';cloud=false;ai.textContent='Use Gemini';ai.setAttribute('aria-pressed','false')});
  box.append(node('small','REGULATORY ASSISTANT'),heading,intro,log,input,tools,status);
  panel.append(box);
  if(saved.profile)ask(true);
}
