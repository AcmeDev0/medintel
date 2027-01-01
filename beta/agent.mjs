import {products} from './routes.mjs';
import {readDossier,assess,assessmentReport} from './assessment.mjs';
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
function download(text,filename='MedIntel-review-plan.txt'){
  const a=node('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));
  a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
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
        const prompt=result.checks?.find(c=>c.step===r.id);
        if(prompt)stage.append(node('p','For review — '+prompt.question));
        const label=node('label'),tick=node('input');tick.type='checkbox';tick.checked=done.has(r.id);
        tick.onchange=()=>{if(current!==revision)return;if(tick.checked)done.add(r.id);else done.delete(r.id);update()};
        label.append(tick,node('span',r.evidence));stage.append(label);
        if(r.link)link(stage,r.link[0]+(r.page?' · related page '+r.page:''),reference(r));
        if(result.tool==='documents')stage.open=true;
      });
      update();
    }
    if(result.reading?.length){
      const sources=detail(bubble,'Related guidance');
      sources.append(node('small','Search matches only. Check the edition and applicability.'));
      for(const r of result.reading){
        if(r.note)sources.append(node('p',r.note));
        link(sources,r.link[0]+(r.page?' · p. '+r.page:''),reference(r));
      }
    }
    if(result.stages?.length){
      const trace=detail(bubble,'How this plan was built');
      trace.append(node('p',result.stages.join(' → ')));
      if(!result.checks?.length)trace.append(node('small','No second-pass evidence questions available.'));
    }
    if(rows.length&&p.product!=='unknown'){
      const scan=detail(bubble,'Assess dossier privately');
      scan.className='dossierCheck';
      const files=node('input'),excerpt=node('textarea'),output=node('div');
      files.type='file';files.multiple=true;files.accept='.txt,.md';
      files.setAttribute('aria-label','Dossier text files');
      excerpt.placeholder='Or paste a redacted excerpt…';
      excerpt.setAttribute('aria-label','Local evidence text');
      excerpt.spellcheck=false;excerpt.autocomplete='off';excerpt.maxLength=50000;excerpt.rows=3;
      scan.append(node('p','On this device only. Use up to six TXT or Markdown exports (750 KB total). Remove personal data. No files or findings are saved.'),files,excerpt);
      let attempt=0;
      const clear=()=>{attempt++;files.value='';excerpt.value='';output.replaceChildren()};
      const check=button(scan,'Check coverage',async()=>{
        if(current!==revision||busy)return;
        const token=++attempt;check.disabled=true;output.replaceChildren();
        try{
          const texts=await readDossier(files.files,excerpt.value);
          if(current!==revision||token!==attempt)return;
          const review=assess(result,texts);
          const next=result.steps.find(s=>s.id===review.next);
          output.append(node('p',next?'Review first — '+next.evidence:'Review all potential matches with a specialist.'));
          output.append(node('small','Text clues only. No evidence is verified or marked complete. Record order starts with pasted text, then files.'));
          if(review.topics.length)output.append(node('p','Terms not detected — '+review.topics.join(', ')));
          for(const f of review.findings){
            const item=detail(output,f.status+' · '+f.evidence);
            if(f.refs.length)item.append(node('p',f.refs.join(' · ')));
            const step=result.steps.find(s=>s.id===f.id);
            item.append(node('p',f.question||step.task));
            if(step.link)link(item,step.link[0],reference(step));
            item.open=f.id===review.next;
          }
          button(output,'Download gap report',()=>download(assessmentReport(result,review),'MedIntel-gaps.txt'));
        }catch(e){if(token===attempt)output.append(node('p',e.message))}
        finally{files.value='';excerpt.value='';check.disabled=current!==revision}
      });
      button(scan,'Discard assessment',clear);
      scan.append(output);
      scan.discardPrivate=clear;
      scan.open=result.tool==='documents'&&/assess|review|dossier|audit/i.test(q);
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
  function discardPrivate(){
    for(const d of log.querySelectorAll?.('details')||[])d.discardPrivate?.();
  }
  window.addEventListener?.('pagehide',discardPrivate,{once:true});
  async function ask(restoring=false){
    const q=restoring?'What comes next?':input.value.trim();if(!q||voice||busy)return;
    discardPrivate();busy=true;send.disabled=true;status.textContent='Checking guidance…';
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
      for(const old of log.querySelectorAll?.('.reply')||[])old.querySelectorAll('input,button,textarea').forEach(b=>b.disabled=true);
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
    if(!cloud&&!confirm('Send each question and basic product profile for up to two AI passes to Google Gemini via MedIntel? Free-tier inputs may be used to improve Google products. Do not include patient, personal or confidential information. Files stay local.'))return;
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
  button(tools,'Clear',()=>{if(busy)return;discardPrivate();voice?.abort();revision++;context={};done=new Set();input.value='';log.replaceChildren();status.textContent='';cloud=false;ai.textContent='Use Gemini';ai.setAttribute('aria-pressed','false')});
  box.append(node('small','REGULATORY ASSISTANT'),heading,intro,log,input,tools,status);
  panel.append(box);
  if(saved.profile)ask(true);
}
