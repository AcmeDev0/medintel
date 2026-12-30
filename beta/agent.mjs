import {products,plan,sources} from './routes.mjs';
import {documents,letter,draftRows} from './factory-core.mjs';

// Equal-prior multinomial Bayes. Only the choice of tool can be inferred.
const samples={
  route:'route process procedure steps registration register start begin plan guide next',
  documents:'documents document paperwork files evidence records checklist papers dossier certificates prepare gather',
  letter:'write draft compose letter email ask enquiry request correspondence message contact',
  cost:'fees fee charges costs cost price pay payment money much duration timeline days weeks long',
  file:'submit submission send file approve certify upload'
};
const words=text=>text.toLowerCase().match(/[a-z]+/g)||[];
const corpus=Object.entries(samples).map(([tool,text])=>[tool,words(text)]);
const vocabulary=new Set(corpus.flatMap(([,tokens])=>tokens));
export function intent(text){
  const query=words(text).filter(x=>vocabulary.has(x));
  return corpus.map(([name,tokens])=>[name,query.reduce((score,x)=>score+
    Math.log((1+tokens.filter(t=>t===x).length)/(tokens.length+vocabulary.size)),0)])
    .sort((a,b)=>b[1]-a[1])[0][0];
}
const families={
  water:/\b(?:drinking|bottled|sachet|packaged|pure) water\b/,
  food:/\b(food|biscuits?|bread|juice|cereal|snacks?|spices?|yoghurt|milk|flour|garri)\b/,
  cosmetic:/\b(cosmetics?|shampoo|lotion|skin cream|perfume|body cream|moisturiser)\b/,
  medicine:/\b(medicines?|drugs?|tablets?|pharmaceuticals?)\b/,
  device:/\b(medical devices?|phototherapy|thermometers?|diagnostic kits?)\b/,
  electrical:/\b(appliances?|electric fans?|kettles?|inverters?)\b/,
  telecom:/\b(telecom|routers?|modems?)\b/,
  building:/\b(cement|bricks?|building materials?)\b/,
  textile:/\b(textiles?|shoes|footwear|fabric|clothing)\b/,
  household:/\b(detergents?|cleaners?|household goods|chemicals?)\b/
};
export function interpret(text,previous={}){
  const q=text.toLowerCase();
  const hits=Object.keys(families).filter(k=>families[k].test(q));
  const p={claims:'unsure',son:'pending',radio:'unsure',zone:'unsure',...previous};
  if(hits.length>1)return {question:'Please describe one product at a time.'};
  if(hits.length&&hits[0]!==p.product){
    Object.assign(p,{product:hits[0],claims:'unsure',son:'pending',radio:'unsure'});
  }
  if(/\bimport(ed|ing|s)?\b/.test(q))p.site='import';
  else if(/\b(contract|outsourced|third.party)\b/.test(q))p.site='contract';
  else if(/\b(own factory|our factory|in.house|own site|my factory)\b/.test(q))p.site='own';
  if(/\bno (health|medical|treatment) claims\b/.test(q))p.claims='no';
  else if(/\b(treats?|cures?|heals?|health claims|treatment claims)\b/.test(q))p.claims='yes';
  if(/\b(bluetooth|wi.fi|radio module)\b/.test(q))p.radio='yes';
  if(/\bin a free zone\b/.test(q))p.zone='yes';
  const agency=q.match(/\b(nafdac|son|cac|nesrea|pcn|ncc|nepza)\b/)?.[0].toUpperCase();
  const tool=intent(q);
  const question=!p.product||p.product==='unknown'?'Which product do you make? For example, sachet water or shampoo.':
    !p.site?'Do you use your own factory in Nigeria, a Nigerian contract manufacturer, or import the finished product?':'';
  return {profile:p,tool,agency,question};
}
const node=(tag,text='')=>{const n=document.createElement(tag);n.textContent=text;return n};
export function assistant(panel,initial,apply,completed){
  let context={...initial},pending,agency,voice;
  const box=node('section'),log=node('div'),input=node('textarea'),tools=node('div'),status=node('p');
  box.className='guide';log.setAttribute('role','log');log.className='guideLog';
  input.rows=2;input.maxLength=750;input.placeholder='We make sachet water in our factory in Lagos. What documents do we need?';
  input.setAttribute('aria-label','Ask about registration in Nigeria');
  status.setAttribute('role','status');
  function button(parent,title,fn){
    const b=node('button',title);b.type='button';b.onclick=fn;parent.append(b);return b;
  }
  function line(text,mine=false){
    const b=node('div',text);b.className=mine?'mine':'reply';log.append(b);
    while(log.children.length>24)log.firstChild.remove();
    log.scrollTop=log.scrollHeight;return b;
  }
  function cite(parent,row){
    const [name,url]=sources[row.source],a=node('a',name+' ↗');
    a.href=url;a.target='_blank';a.rel='noopener noreferrer';parent.append(a);
  }
  async function ask(){
    const q=input.value.trim();if(!q||voice)return;
    input.value='';line(q,true);status.textContent='';
    const result=interpret(q,context);
    if(!result.profile){line(result.question);return}
    const p=context=result.profile;
    agency=result.agency||(pending||result.tool==='letter'?agency:undefined);
    const tool=result.tool==='route'&&pending?pending:result.tool;
    if(result.question){pending=tool;line(result.question);return}
    pending=null;
    const rows=plan(p),scope=agency?rows.filter(r=>sources[r.source][0].startsWith(agency+' ·')):rows;
    const bubble=line(products[p.product]+' · '+({own:'Own factory',contract:'Contract manufacturer',import:'Imported'})[p.site]);
    const say=t=>bubble.append(node('p',t));
    if(p.site==='import'){say(rows[0].task);cite(bubble,rows[0]);return}
    if(tool==='file'){say('I can prepare your file. A person must review and submit it through the agency.')}
    if(tool==='cost')say('I cannot verify current fees or timelines. Ask the relevant agency for a written quote and schedule.');
    if(!scope.length){say('I have no matching guidance for this profile. Check the classification with the agency.');return}
    if(tool==='letter'){
      if(!agency){say('Which agency? Try “Draft a letter to SON”.');return}
      try{
        const data=await fetch('/agency-status.json').then(r=>r.json());
        const checked=draftRows(p,agency,data);
        say(letter({},p,agency,checked));
        if(checked.length<scope.length)say('Some sources could not be checked and were omitted.');
      }catch{say('No checked references available for this letter. Verify the source with the agency.')}
    }else{
      const list=node('ol');bubble.append(list);
      const done=completed(p);
      const matches=tool==='documents'?documents(p).filter(d=>scope.some(r=>d.id===r.id+p.product+p.site)):scope.filter(r=>!done.has(r.id));
      if(!matches.length)say('No further matching items here. Ask a specialist to check your file.');
      for(const r of matches.slice(0,tool==='documents'?12:4)){
        const li=node('li',(r.label?r.label+' — ':'')+r.task+' ');cite(li,r);list.append(li);
      }
      if(matches.length>4&&tool!=='documents')say('Open the planner below for the remaining steps.');
    }
    if(p.claims==='unsure')say('Does the product make health claims? Confirm in the planner before relying on this route.');
    if(scope.length>1){
      const match=button(bubble,'Find closest guidance with AI',()=>{
        if(!confirm('Run MiniLM on this device? First use downloads model files. Your question stays on this device.'))return;
        const worker=new Worker('/lab-worker.js',{type:'module'});
        match.disabled=true;match.textContent='Comparing guidance…';
        const timer=setTimeout(()=>finish(null),180000);
        function finish(scores){
          clearTimeout(timer);worker.terminate();match.remove();
          if(!Array.isArray(scores)||scores.length!==scope.length||Math.max(...scores)<0.24){
            bubble.append(node('p','No reliable match. Review the full checklist.'));return;
          }
          const row=scope[scores.indexOf(Math.max(...scores))];
          bubble.append(node('p','Closest checklist item for your question — '+row.task));cite(bubble,row);
          log.scrollTop=log.scrollHeight;
        }
        worker.onmessage=e=>finish(e.data);worker.onerror=()=>finish(null);
        worker.postMessage({kind:'match',input:[q,...scope.map(r=>sources[r.source][0]+' '+r.task)]});
      });
    }
    const snapshot={...p};
    button(bubble,'Review in planner',()=>apply(snapshot));
    log.scrollTop=log.scrollHeight;
  }
  button(tools,'Send',ask);
  input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();ask()}};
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
  button(tools,'Clear chat',()=>{voice?.abort();context={};pending=agency=null;input.value='';log.replaceChildren();status.textContent=''});
  const chips=node('div');
  for(const prompt of ['What documents do I need?','Draft a letter to SON','What comes next?']){
    button(chips,prompt,()=>{input.value=prompt;ask()});
  }
  box.append(node('small','NIGERIA   /   REGULATORY ASSISTANT'),node('h2','What are you making?'),
    node('p','Describe your product and where it’s made. Check the linked guidance with the agency before filing.'),log,chips,input,tools,status);
  panel.append(box);
}
