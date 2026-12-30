import {sectorChecks,scanChecks,scanImage} from './industry.mjs';
import {version,plan,products,sources,report} from './routes.mjs';
import {documents,reminders,calendar,draftRows,letter,seal,unseal} from './factory-core.mjs';

const make=(tag,text='')=>{const n=document.createElement(tag);n.textContent=text;return n};
function field(root,name,value='',type='text'){
  const label=make('label',name),node=make('input');
  node.type=type;node.maxLength=180;node.value=value;node.autocomplete='off';
  label.append(node);root.append(label);return node;
}
function choice(root,label,values){
  const box=make('label',label),sel=make('select');
  for(const v of values)sel.add(new Option(v,v));
  box.append(sel);root.append(box);return sel;
}
function link(root,id){
  const a=make('a',sources[id][0]+' ↗');a.href=sources[id][1];a.target='_blank';a.rel='noopener noreferrer';root.append(a);
}
function file(name,bytes,type='text/plain;charset=utf-8'){
  const a=make('a');a.href=URL.createObjectURL(new Blob([bytes],{type}));a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),5000);
}
const today=()=>new Date(Date.now()+3600000).toISOString().slice(0,10);
export function factoryView(root,api){
  const {project,request,save,model,lock}=api;
  const company=structuredClone(project.state.factory||{});
  company.actions??=[];company.certificates??=[];
  const m=project.state.manufacturing;
  const current=m?.version===version&&m.profile?.site!=='import';
  const p=current?m.profile:null;
  const shell=make('section'),message=make('p'),metrics=make('div');
  shell.className='factory';metrics.className='factoryMetrics';
  root.replaceChildren(shell);root.dataset.dirty='';
  const banner=make('div');banner.className='factoryBanner';
  banner.append(make('small','NIGERIA   /   MANUFACTURER DASHBOARD'),make('h2',company.name||project.name),
    make('p',p?products[p.product]+' · '+m.tracking.stage:'Save a local product plan below to unlock documents and correspondence.'),metrics);
  message.setAttribute('role','status');
  shell.append(banner,message);
  const panel=(name,description)=>{
    const box=make('details');box.append(make('summary',name),make('p',description));shell.append(box);return box;
  };
  function button(parent,title,fn){
    const b=make('button',title);b.type='button';parent.append(b);
    b.onclick=async()=>{
      if(!lock(true))return;
      message.textContent='Working…';
      try{message.textContent=await fn()||'Done.'}
      catch(e){message.textContent=e.message||'Unable to complete this action.'}
      finally{lock(false)}
      (parent.isConnected?parent:shell).append(message);
    };return b;
  }
  const changed=()=>{root.dataset.dirty='yes'};
  const profile=panel('Company and product','One product per project. Use nonconfidential details only. Save before switching projects.');
  const inputs=make('div');inputs.className='makerInputs';profile.append(inputs);
  const fields={};
  for(const [key,label] of Object.entries({company:'Company',registration:'CAC reference',site:'Factory town and state',name:'Product or model',use:'Intended use',reference:'Application reference'})){
    const n=field(inputs,label,company[key]);fields[key]=n;n.oninput=changed;
  }
  const read=()=>({...company,...Object.fromEntries(Object.entries(fields).map(([k,n])=>[k,n.value.trim()]))});
  async function commit(){
    if(company.actions.some(r=>!r.issue?.trim()||!r.date||!r.action?.trim()||r.closed&&!r.evidence?.trim()))throw Error('Complete the finding, correction and due date. Closure needs an evidence reference.');
    if(company.certificates.some(r=>!r.name?.trim()||!r.date))throw Error('Enter a certificate and expiry date.');
    await save({factory:read()});root.dataset.dirty='';banner.querySelector('h2').textContent=fields.name.value||project.name;
    showDates();return 'Company, inspections and renewals saved.';
  }
  button(profile,'Save profile',commit);
  if(p){
    const [source,sector]=sectorChecks[p.product]||sectorChecks.unknown;
    const check=panel(sector+' · Check a document','Scan a label or paste text. English OCR runs on your device. Results are keyword hints for manual review.');
    link(check,source);
    const image=field(check,'PNG or JPEG','','file');image.accept='image/jpeg,image/png';
    const text=make('textarea');text.rows=6;text.placeholder='Paste text or review the scan here';text.setAttribute('aria-label','Document text');
    const results=make('div');
    function analyse(){
      const rows=scanChecks(p.product,text.value);
      results.replaceChildren(...rows.map(r=>make('p',(r.found?'Term found · ':'Check manually · ')+r.label)));
    }
    button(check,'Read image',async()=>{text.value=await scanImage(image.files[0]);analyse();return 'Check the text against the original.'});
    check.append(text);text.oninput=analyse;
    button(check,'Clear scan',()=>{text.value=image.value='';analyse()});
    check.append(results);analyse();
  }
  const visits=panel('Inspections and corrective actions','Record a finding, the corrective action and who will check closure. Use a role instead of a personal name.');
  const certificates=panel('Certificates and reminders','Enter the expiry printed on each certificate. The dashboard highlights items within 30 days. Import the calendar file for seven-day alerts in a compatible calendar.');
  const due=make('div');certificates.append(due);
  function showDates(){
    const rows=reminders(company,m?.tracking,today());
    due.replaceChildren(...rows.map(r=>make('p',r.label+' · '+r.date+' · '+r.title)));
    metrics.replaceChildren(...[[(m?.done||[]).length,'Plan ticks'],[company.actions.filter(r=>!r.closed).length,'Open actions'],[rows.filter(r=>r.days<=30).length,'Due or overdue']].map(([v,t])=>{
      const item=make('div');item.append(make('strong',v),make('span',t));return item;
    }));
  }
  function records(parent,items,isAction){
    const list=make('div');parent.append(list);
    function render(){
      list.replaceChildren();
      items.forEach((row,i)=>{
        const box=make('div');box.className='makerInputs';
        const labels=isAction?{inspected:'Inspection date',issue:'Finding',action:'Correction',role:'Responsible role',date:'Due date',evidence:'Closure evidence reference'}:{name:'Certificate or permit',number:'Reference',date:'Expiry date'};
        for(const [key,label] of Object.entries(labels)){
          const n=field(box,label,row[key],['inspected','date'].includes(key)?'date':'text');
          n.oninput=()=>{row[key]=n.value;changed();showDates()};
        }
        if(isAction){
          const close=field(box,'Closure checked','','checkbox');close.checked=!!row.closed;
          close.onchange=()=>{row.closed=close.checked;changed();showDates()};
        }
        button(box,'Remove row',()=>{items.splice(i,1);render();changed();showDates();return 'Save changes to confirm removal.'});
        list.append(box);
      });
    }
    render();
    button(parent,isAction?'Add finding':'Add certificate',()=>{
      if(items.length>=30)throw Error('Maximum 30 rows.');
      items.push({});render();changed();return 'Complete the new row and save.';
    });
    button(parent,'Save changes',commit);
  }
  records(visits,company.actions,true);records(certificates,company.certificates,false);
  button(certificates,'Export reminders',()=>{
    const rows=reminders(company,m?.tracking,today());
    if(!rows.length)throw Error('Add a date first.');
    file('medintel.ics',calendar(rows),'text/calendar');
  });
  showDates();
  const evidence=panel('Evidence vault','Encrypted PDF copies up to 512 KiB each. Use a separate passphrase and keep originals. Lost passphrases cannot be recovered. Beta storage is shared and limited to ten files per account. Avoid sensitive records.');
  const inventory=make('div');evidence.append(inventory);
  const path='/rest/v1/mi_evidence?project=eq.'+project.id;
  async function refresh(){
    const uploaded=await request(path+'&select=slot,created');
    const expected=p?documents(p):[];
    const missing=expected.filter(r=>!uploaded.some(f=>f.slot===r.id));
    inventory.replaceChildren(make('strong',p?missing.length+' suggested documents missing · Presence does not verify content':'Save a local product plan below.'));
    for(const row of [...expected,...uploaded.filter(f=>!expected.some(r=>r.id===f.slot)).map(f=>({id:f.slot,label:'Earlier route · '+f.slot}))]){
      const box=make('div');box.className='vaultRow';inventory.append(box);
      const exists=uploaded.find(f=>f.slot===row.id);
      box.append(make('strong',row.label+(exists?' · Stored '+exists.created.slice(0,10):' · Missing')));
      if(row.source)link(box,row.source);
      const scoped=path+'&slot=eq.'+encodeURIComponent(row.id),scope=project.id+'/'+row.id;
      const pass=field(box,'File passphrase','','password');pass.autocomplete='new-password';
      if(exists){
        button(box,'Decrypt and download',async()=>{
          const [entry]=await request(scoped+'&select=envelope');
          const secret=pass.value;pass.value='';
          let bytes;
          try{bytes=await unseal(entry.envelope,secret,scope)}catch{throw Error('Check the passphrase or file integrity.')}
          file(row.id+'.pdf',bytes,'application/pdf');
        });
        button(box,'Delete copy',async()=>{
          if(!confirm('Permanently delete this encrypted copy?'))return 'Cancelled.';
          await request(scoped,'DELETE');await refresh();return 'Copy removed.';
        });
      }else{
        const input=field(box,'Choose PDF','','file');input.accept='application/pdf';
        button(box,'Encrypt and store',async()=>{
          const doc=input.files[0];if(!doc||doc.size>524288)throw Error('Choose a PDF up to 512 KiB.');
          const secret=pass.value;pass.value='';
          const envelope=await seal(new Uint8Array(await doc.arrayBuffer()),secret,scope);
          await request('/rest/v1/mi_evidence','POST',{project:project.id,slot:row.id,envelope});
          await refresh();return 'Encrypted copy stored.';
        });
      }
    }
  }
  button(evidence,'Check documents',refresh);
  const draft=panel('Application preparation','Draft a request for guidance against the saved plan. Optional local AI prioritises questions using only public prompts. The first run downloads model files. Manual source checks and professional review remain necessary.');
  const watch=panel('Regulatory change watch','These are publication fingerprints from the last release. A change triggers operator review. The system cannot determine whether a law changed.');
  const status=async()=>{
    const r=await fetch('/agency-status.json');if(!r.ok)throw Error('Source snapshot unavailable.');return r.json();
  };
  button(watch,'View source checks',async()=>{
    const data=await status();const out=make('div');watch.querySelector('div')?.remove();watch.append(out);
    for(const id of Object.keys(sources)){
      const line=make('p',data.sources[id]?.sha256?'Fingerprint recorded · ':'Manual check needed · ');link(line,id);out.append(line);
    }
    return 'Release snapshot · '+data.checked;
  });
  if(p){
    const agencies=[...new Set(plan(p).map(r=>sources[r.source][0].split(' · ')[0]))];
    const agency=choice(draft,'Recipient',agencies);
    const output=make('textarea');output.rows=14;output.setAttribute('aria-label','Draft correspondence');
    function generate(ai){return async()=>{
      const rows=draftRows(p,agency.value,await status());
      if(!rows.length)throw Error('No monitored reference for this recipient. Check the official guidance.');
      const order=ai?await model('rank',JSON.stringify(rows.map(({id,task})=>({id,task})))):'';
      output.value=letter(read(),p,agency.value,rows,order||'');
      return (ai&&order?'Local model returned priorities. ':'Using the standard question order. ')+'Check all references. Unavailable sources are omitted.';
    }}
    button(draft,'Prepare letter',generate(false));button(draft,'Prioritise with local AI',generate(true));
    draft.append(output);agency.onchange=()=>{output.value=''};
    button(draft,'Export edited letter',()=>{if(!output.value)throw Error('Prepare the letter first.');file('guidance-request.txt',output.value)});
  }
  const review=panel('Independent regulatory review','Share a 14-day code privately with one qualified specialist. Any other signed-in workspace account with the code can read the route and submit one decision. Check credentials independently. Company fields, documents and project notes stay private.');
  const rpc=data=>request('/rest/v1/rpc/mi_route_review','POST',data);
  const result=make('p');review.append(result);
  if(p){
    button(review,'Create review code',async()=>{
      if(document.getElementById('projectPlan').dataset.dirty)throw Error('Save the product plan before inviting a specialist.');
      const r=await rpc({op:'invite',pid:project.id});result.textContent=r.code;
      return 'Copy now. To replace an existing request, revoke it first.';
    });
    button(review,'Check review',async()=>{
      const r=await rpc({op:'status',pid:project.id});
      result.textContent=!r.expires?'No active request.':(r.current?'Saved profile · ':'Earlier profile · ')+(r.verdict?r.verdict+' · '+r.note:'Code expires '+r.expires.slice(0,10));
      return 'A reviewer opinion does not confer regulatory approval.';
    });
    button(review,'Revoke and erase review',async()=>{
      if(!confirm('Revoke the code and permanently erase its decision?'))return 'Cancelled.';
      await rpc({op:'revoke',pid:project.id});result.textContent='Request erased.';
    });
  }
  const code=field(review,'Review a shared route','','password'),packet=make('div');review.append(packet);
  code.oninput=()=>packet.replaceChildren();
  button(review,'Open invitation',async()=>{
    packet.replaceChildren();
    const token=code.value.trim(),snapshot=await rpc({op:'read',code:token});
    if(snapshot.version!==version||!plan(snapshot.profile).length)throw Error('Ask the owner to refresh the route.');
    packet.append(make('pre',report(snapshot.profile,[])));
    const verdict=choice(packet,'Opinion',['unclear','revise','supported']);
    const note=make('textarea');note.setAttribute('aria-label','Reason and source section');note.placeholder='Reason, official source and section. No personal data.';note.maxLength=1500;packet.append(note);
    button(packet,'Submit final opinion',async()=>{
      if(note.value.trim().length<15)throw Error('Explain the assessment in at least 15 characters.');
      if(!confirm('Send this final opinion to the project owner?'))return 'Cancelled.';
      await rpc({op:'submit',code:token,decision:verdict.value,note:note.value.trim()});
      code.value='';packet.replaceChildren();return 'Opinion recorded.';
    });
    return 'Check the source editions before responding.';
  });
}
