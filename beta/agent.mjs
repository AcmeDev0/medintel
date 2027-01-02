import {restoreCases,updateCase,generate,templates,stages} from './cases.mjs';
import {products} from './routes.mjs';
import {readDossier,assess,assessmentReport} from './assessment.mjs';
import {executeTool,privateQuestion} from './regulatory-core.mjs';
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
const safe=profile=>Object.fromEntries(['country','product','site','focus','digital','clinical','radio','custom','herbal','diseaseClaim']
  .filter(k=>profile[k]!==undefined).map(k=>[k,profile[k]]));
const reference=r=>r.link?r.link[1].split('#')[0]+(r.page?'#page='+r.page:''):'';
const link=(root,text,url)=>{
  if(!/^https:\/\//.test(url))return;
  const a=node('a',text+' ↗');a.href=url;a.target='_blank';a.rel='noopener noreferrer';root.append(a);
};
const name=p=>p.herbal?'Herbal product':p.focus==='samd'?'Possible medical software':p.focus==='oximeter'?'Pulse oximeter':p.focus==='prosthesis'?(p.digital?'Smart prosthesis':'Prosthesis'):products[p.product];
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
  let items=restoreCases(saved),chosen=items.find(r=>r.id===saved.active)||items[0];
  let context={...(chosen?.profile||initial)},done=new Set(chosen?.done||[]),voice,busy=false,cloud=false,revision=0;
  const box=node('section'),log=node('div'),input=node('textarea'),tools=node('div'),status=node('p');
  box.className='guide';log.setAttribute('role','log');log.className='guideLog';
  input.rows=3;input.maxLength=750;input.placeholder='Ask about licensing, tests or documents…';
  input.setAttribute('aria-label','Ask about registration');status.setAttribute('role','status');
  const heading=node('h2','What are you making?');
  const intro=node('p','Describe your product and target country.');
  const selector=node('select'),picker=node('div');
  function options(){
    selector.replaceChildren();
    for(const r of items){
      const o=node('option',r.name+' · '+r.stage+(r.due?' · '+r.due:''));
      o.value=r.id;selector.append(o);
    }
    const fresh=node('option','New case');fresh.value='';selector.append(fresh);
    selector.value=chosen?.id||'';
  }
  if(persist){
    selector.setAttribute('aria-label','Saved cases');
    picker.className='casePicker';picker.append(selector);options();
    selector.onchange=()=>{
      if(busy||voice||(log.children.length&&!confirm('Switch cases and discard unsaved changes?'))){options();return}
      const target=items.find(r=>r.id===selector.value);
      reset();chosen=target;options();
      if(chosen){context={...chosen.profile};done=new Set(chosen.done);ask(true)}
    };
    button(picker,'New case',()=>{selector.value='';selector.onchange()});
  }
  function line(text,mine=false){
    const b=node('div',text);b.className=mine?'mine':'reply';log.append(b);
    while(log.children.length>14)log.firstChild.remove();
    log.scrollTop=log.scrollHeight;return b;
  }
  function show(result,q,restoring){
    const p=result.profile;
    if(!p){line(result.question);return}
    if(['product','country','site','digital','radio','focus','custom','herbal','diseaseClaim'].some(k=>context[k]!==p[k]))done=new Set();
    context=p;
    const rows=result.steps.filter(r=>result.selection.includes(r.id));
    const bubble=line(''),current=++revision;
    const say=text=>bubble.append(node('p',text));
    const track=label=>{const out=node('strong',label);bubble.append(out);return out};
    track(name(p)+' · '+p.country+(p.country==='Nigeria'&&!/\bnigeria\b/i.test(q)&&!restoring?' (default market)':''));
    if(typeof location!=='undefined'&&location.hostname.endsWith('medintel.dev')){
      const region=node('div');
      bubble.append(region);
      Promise.all([
        fetch('SUPABASE_URL/rest/v1/rpc/mi_notes',{method:'POST',headers:{apikey:'PUBLISHABLE_KEY','Content-Type':'application/json'},body:'{}',cache:'no-store',signal:AbortSignal.timeout(5000)}).then(r=>r.json()),
        load('/register.json'),load('/monitor.json')
      ]).then(([notes,registry,extra])=>{
        for(const item of notes){
          const record=[...registry,...extra].find(r=>r.doc_id===item.source&&r.sha256===item.digest);
          if(!record||record.jurisdiction!==p.country||!rows.some(r=>r.source===item.source))continue;
          region.append(node('strong','Reviewed clarification · '+item.date.slice(0,10)),node('p',item.note));
          link(region,record.title,record.url);
        }
      }).catch(()=>{});
    }
    if(p.herbal&&p.diseaseClaim)say('High-risk disease claim. Do not promote this product for treatment or prevention. Seek written review from the regulator.');
    if(p.product==='unknown'){say(result.question||'Please describe the intended use and market.');return}
    if(!result.steps.length){
      say('I don’t have a supported route for that market and product. Ask the national regulator for classification and current filing instructions.');return;
    }
    if(p.product!=='unknown')say('Preliminary guidance · Confirm with the authority before filing.');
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
      plan.open=result.tool==='documents'&&!/assess|dossier|audit/i.test(q);
      rows.forEach((r,i)=>{
        const stage=detail(plan,(i+1)+'. '+r.title);
        stage.append(node('p',r.task));
        const prompt=result.checks?.find(c=>c.step===r.id);
        if(prompt)stage.append(node('p','For review — '+prompt.question));
        const label=node('label'),tick=node('input');tick.type='checkbox';tick.checked=done.has(r.id);
        tick.onchange=()=>{if(current!==revision)return;if(tick.checked)done.add(r.id);else done.delete(r.id);update()};
        label.append(tick,node('span',r.evidence));stage.append(label);
        if(r.link)link(stage,r.link[0]+(r.page?' · related page '+r.page:''),reference(r));
        if(result.tool==='documents'&&i===0)stage.open=true;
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
      files.type='file';files.multiple=true;files.accept='.pdf,.txt,.md';
      files.setAttribute('aria-label','Dossier PDF or text files');
      excerpt.placeholder='Or paste a redacted excerpt…';
      excerpt.setAttribute('aria-label','Local evidence text');
      excerpt.spellcheck=false;excerpt.autocomplete='off';excerpt.maxLength=50000;excerpt.rows=3;
      scan.append(node('p','Private check · One PDF (30 pages, 12 MB) or six text files (750 KB). Redact personal details. Verify OCR against the original.'),files,excerpt);
      let attempt=0;
      const clear=()=>{attempt++;files.value='';excerpt.value='';output.replaceChildren()};
      const check=button(scan,'Check coverage',async()=>{
        if(current!==revision||busy)return;
        const token=++attempt;check.disabled=true;output.replaceChildren();
        try{
          const progress=node('p','Reading…');output.append(progress);
          const texts=await readDossier(files.files,excerpt.value,msg=>{progress.textContent=msg},()=>current!==revision||token!==attempt);
          progress.remove?.();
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
        }catch(e){if(token===attempt)output.replaceChildren(node('p',e.message))}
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
    const docs=detail(bubble,'Prepare documents');
    docs.open=/generate|prepare a document|create a document/i.test(q);
    const type=node('select'),draft=node('textarea');
    type.setAttribute('aria-label','Document type');
    for(const title of templates){const option=node('option',title);option.value=title;type.append(option)}
    draft.setAttribute('aria-label','Editable document');draft.rows=8;draft.hidden=true;draft.spellcheck=false;
    docs.append(type);
    let generated='';
    button(docs,'Generate draft',()=>{
      if(generated&&draft.value!==generated&&!confirm('Replace your edits?'))return;
      generated=generate(result,currentDone,type.value,chosen?.name?chosen.name+' · '+name(p):name(p));
      draft.value=generated;draft.hidden=false;exportDoc.hidden=false;
    });
    docs.append(draft);
    const exportDoc=button(docs,'Download draft',()=>download(draft.value,'MedIntel-draft.txt'));exportDoc.hidden=true;
    docs.append(node('small','Edits stay on this device. Download before leaving.'));
    if(persist){
      const manage=detail(bubble,'Case details & history');
      const title=node('input'),stage=node('select'),due=node('input');
      title.maxLength=70;title.value=chosen?.name||name(p);due.type='date';due.value=chosen?.due||'';
      for(const s of stages){const opt=node('option',s);opt.value=s;stage.append(opt)}
      stage.value=chosen?.stage||stages[0];
      for(const [caption,field] of [['Case name',title],['Stage',stage],['Next review',due]]){
        const label=node('label',caption);label.append(field);manage.append(label);
      }
      const timeline=node('div');manage.append(timeline);
      const redraw=()=>timeline.replaceChildren(...(chosen?.events||[]).map(event=>node('p',event.at.slice(0,10)+' · '+event.stage+' · '+event.count+' records marked')));
      redraw();
      button(manage,'Save as new case',()=>saveRecord(null));
      async function saveRecord(old){
        if(current!==revision||busy)return;
        busy=true;
        try{
          if(old&&(old.profile.product!==p.product||old.profile.country!==p.country)&&!confirm('Replace the saved product or market in this case? Choose Save as new case to keep both.'))return;
          const next=updateCase(items,old,safe(p),[...currentDone],{name:title.value,stage:stage.value,due:due.value},new Date().toISOString());
          await persist(next);items=next.items;chosen=items[0];options();redraw();status.textContent='Case saved.';
        }catch(e){status.textContent=e.message||'Unable to save. Download a copy before leaving.'}
        finally{busy=false}
      }
      button(actions,'Save case',()=>saveRecord(chosen));
    }
    button(actions,'Download plan',()=>download(dossier(result,currentDone)));
    if(p.country==='Nigeria'&&p.site&&p.product!=='unknown'){
      if(!p.herbal&&p.focus!=='samd')button(actions,'Open planner',()=>apply({site:p.site,product:p.product,radio:p.radio,claims:p.claims,son:p.son,zone:p.zone}));
    }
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
      if(cloud&&!restoring&&!privateQuestion(q)){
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
  function reset(){if(busy)return;chosen=null;options();discardPrivate();voice?.abort();revision++;context={};done=new Set();input.value='';log.replaceChildren();status.textContent='';cloud=false;ai.textContent='Use Gemini';ai.setAttribute('aria-pressed','false')}
  button(tools,'Clear',reset);
  box.append(node('small','REGULATORY ASSISTANT'),heading,intro,picker,log,input,tools,status);
  panel.append(box);
  if(chosen)ask(true);
}
