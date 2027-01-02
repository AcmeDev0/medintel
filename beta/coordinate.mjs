const el=(tag,text)=>{const n=document.createElement(tag);if(text)n.textContent=text;return n};
function action(root,label,run){
  const button=el('button',label);
  button.type='button';
  button.onclick=async()=>{
    button.disabled=true;
    try{await run()}catch{alert('Unable to save. Check access, eligibility and required fields.')}
    finally{button.disabled=false}
  };
  root.append(button);
}
function field(root,title,kind='input'){
  const label=el('label',title),control=el(kind);
  label.append(control);root.append(label);return control;
}
export async function coordinate(root,request,sources){
  const api=(op,args={})=>request('/rest/v1/rpc/mi_coordinate','POST',{op,args});
  const mine=await api('mine');
  const box=el('details'),heading=el('summary',mine.admin?'Study coordination':'Reviewer assignments');
  box.append(heading);root.append(box);
  if(!mine.admin){
    if(!mine.joined){
      box.append(el('p','Optional. Share professional details with the study coordinator for credential checks and assignments. Use a public register reference. No identity documents.'));
      const name=field(box,'Professional name'),specialty=field(box,'Area of expertise'),reference=field(box,'Public credential reference');
      action(box,'Consent and request verification',async()=>{
        await api('join',{name:name.value,specialty:specialty.value,reference:reference.value,consent:true});
        box.replaceChildren(heading,el('p','Application received. Sign in again later for assignments.'));
      });
    }else{
      box.append(el('p',mine.tasks.length?'Your assigned sources appear first.':'No active assignment yet.'));
      action(box,'Leave reviewer pool',async()=>{
        if(!confirm('Remove your profile and assignments? Withdraw opinions separately.'))return;
        await api('leave');box.replaceChildren(heading,el('p','Profile removed.'));
      });
    }
    return mine;
  }
  root.replaceChildren(el('p','MEDINTEL  /  PRIVATE'),el('h1','Study coordination'),box);
  heading.textContent='Panel assignments and decisions';
  box.open=true;
  const view=el('div');
  box.append(view);
  let current=sources[0].doc_id;
  async function refresh(){
    const {reviewers,opinions,panels}=await api('dashboard');
    view.replaceChildren(el('h2','Review progress'),el('p',opinions.length+' opinions · '+panels.length+' panels · '+sources.length+' sources'));
    action(view,'Refresh',refresh);
    const profiles=el('details');
    profiles.append(el('summary','Credential checks ('+reviewers.length+')'));
    for(const r of reviewers){
      const row=el('article');
      row.append(el('h3',r.display_name),el('p',r.specialty+' · '+r.reference),el('small',r.valid_until?'Verified until '+r.valid_until:'Pending verification'));
      if(!r.valid_until||r.valid_until<new Date().toISOString().slice(0,10)){
        const person=field(row,'Unique internal person reference');
        action(row,'Confirm credentials',async()=>{
          if(!confirm('Verified identity, credentials, independence and conflicts externally?'))return;
          await api('verify',{account:r.account,person:person.value});await refresh();
        });
      }else action(row,'Revoke verification',async()=>{
        if(!confirm('This removes affected panels and public notes. Continue?'))return;
        await api('revoke',{account:r.account});await refresh();
      });
      profiles.append(row);
    }
    view.append(profiles);
    const picker=field(view,'Source and status','select'),section=el('article');
    view.append(section);
    for(const s of sources){
      const outcome=panels.find(p=>p.source_id===s.doc_id)?.outcome||'unassigned';
      picker.add(new Option(outcome+' · '+s.authority+' · '+s.title,s.doc_id));
    }
    picker.value=current;
    function select(){
      const source=current=picker.value,record=sources.find(s=>s.doc_id===source);
      const panel=panels.find(p=>p.source_id===source);
      const link=el('a','Open original ↗');
      link.href=record.url;link.target='_blank';link.rel='noopener';
      section.replaceChildren(el('h3',record.title),link,el('p',panel?.outcome||'Assign two independent reviewers and a third adjudicator.'));
      const selectors=['First reviewer','Second reviewer','Adjudicator'].map((label,i)=>{
        const menu=field(section,label,'select');
        menu.add(new Option('Choose verified reviewer',''));
        for(const r of reviewers.filter(r=>r.valid_until>=new Date().toISOString().slice(0,10)))
          menu.add(new Option(r.display_name+' · '+r.specialty+' · '+r.person_key,r.account));
        menu.value=panel?.[['first_id','second_id','third_id'][i]]||'';
        return menu;
      });
      action(section,'Assign panel',async()=>{
        const [first,second,third]=selectors.map(n=>n.value);
        if(!first||!second||!third||new Set([first,second,third]).size!==3)throw Error();
        if(panel&&!confirm('Replacing the panel withdraws its public note. Continue?'))return;
        await api('assign',{source,first,second,third});await refresh();
      });
      const received=opinions.filter(o=>o.source_id===source);
      section.append(el('p',received.length+' received · Individual decisions stay hidden until the panel resolves the source.'));
      for(const o of received.filter(o=>o.decision!=='blinded')){
        section.append(el('h3',(reviewers.find(r=>r.account===o.reviewer)?.display_name||'Volunteer')+' · '+o.decision),
          el('p',o.anchor),el('p',o.rationale));
      }
      if(panel?.outcome==='current'){
        const note=field(section,'Public clarification with edition and page. No names or private notes.','textarea');
        note.value=panel.note||'';
        action(section,'Publish clarification',async()=>{
          if(!confirm('Checked the current original and authorised this text for public display?'))return;
          await api('release',{source,digest:record.sha256,note:note.value});await refresh();
        });
      }
      if(panel?.note)action(section,'Withdraw clarification',async()=>{await api('hold',{source});await refresh()});
    }
    picker.onchange=select;select();
  }
  await refresh();return mine;
}
