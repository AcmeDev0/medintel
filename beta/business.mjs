const el=(tag,text='')=>{const n=document.createElement(tag);n.textContent=text;return n};
const input=(root,title,type='text')=>{
  const label=el('label',title),n=el(type==='textarea'?'textarea':'input');if(type!=='textarea')n.type=type;
  n.autocomplete='off';label.append(n);root.append(label);return n;
};
const select=(root,title,values)=>{
  const label=el('label',title),n=el('select');
  for(const item of values)n.add(new Option(item,item));label.append(n);root.append(label);return n;
};
const value=n=>n.value.trim();
const sections={teams:'Teams',directory:'Specialists',bookings:'Consultations',pilot:'Manufacturer pilot',billing:'Plan'};
export async function businessView(root,request,initial='teams'){
  const rpc=(op,args={})=>request('/rest/v1/rpc/mi_business','POST',{op,args});
  const pay=data=>request('/functions/v1/lab-billing','POST',data);
  const heading=el('h2','Business workspace'),menu=el('div'),panel=el('section'),msg=el('p');
  root.replaceChildren(heading,menu,msg,panel);panel.className='panel';menu.className='businessNav';msg.setAttribute('role','status');
  let page=initial,data;
  async function run(fn){
    root.inert=true;msg.textContent='Working…';
    try{msg.textContent=(await fn())||''}
    catch(e){msg.textContent=e.message.includes('Cloud request')?'Unable to save. Check the details and refresh for updates.':e.message}
    finally{root.inert=false}
  }
  function button(parent,label,fn){
    const btn=el('button',label);btn.type='button';btn.onclick=()=>run(fn);parent.append(btn);return btn;
  }
  const buttons=Object.entries(sections).map(([id,label])=>button(menu,label,()=>show(id)));
  const card=title=>{const box=el('article');box.append(el('h3',title));panel.append(box);return box};
  async function change(op,args,success='Saved.'){
    await rpc(op,args);await show(page);return success;
  }
  async function show(id){
    data=await rpc('overview');page=Object.hasOwn(sections,id)?id:'teams';
    buttons.forEach((btn,i)=>btn.setAttribute('aria-pressed',String(Object.keys(sections)[i]===page)));
    panel.replaceChildren();
    if(page==='teams'){
      panel.append(el('p','Only the team board is shared. Your projects and files stay private.'));
      for(const t of data.teams){
        const box=card(t.name+' · '+t.role);
        const board=input(box,'Shared notes and assignments','textarea');board.value=t.board;board.maxLength=6000;board.rows=6;
        board.readOnly=t.role==='viewer';
        if(!board.readOnly)button(box,'Save board',()=>change('edit',{team:t.id,board:board.value,revision:t.revision}));
        if(t.role==='owner'){
          for(const member of t.members||[]){
            const row=el('p',member.alias+' · '+member.role+' ');box.append(row);
            button(row,'Remove',()=>confirm('Remove this member?')&&change('remove',{team:t.id,id:member.id}));
          }
          const role=select(box,'Invite as',['viewer','editor']);
          button(box,'Create invitation',async()=>{
            const r=await rpc('invite',{team:t.id,role:role.value});
            return 'Private one-use code · 48 hours · Replaces the previous code. '+r.code;
          });
          button(box,'Revoke code',()=>change('cancel_invite',{team:t.id}));
          button(box,'Delete team',()=>confirm('Permanently delete this board for everyone?')&&change('disband',{team:t.id}));
        }else button(box,'Leave team',()=>confirm('Leave this team?')&&change('leave',{team:t.id}));
      }
      if(!data.teams.some(t=>t.role==='owner')){
        const create=card('Start a team'),name=input(create,'Team name');
        button(create,'Create team',()=>change('create',{name:value(name)}));
      }
      const join=card('Join a team'),alias=input(join,'Display name'),code=input(join,'Private invitation code','password');
      button(join,'Join team',()=>change('join',{alias:value(alias),code:value(code)}));
    }
    if(page==='directory'){
      if(!data.directory.length)panel.append(el('p','No verified specialists available yet.'));
      for(const expert of data.directory){
        const box=card(expert.name);
        box.append(el('p',expert.specialty+' · Verification expires '+expert.until));
        const when=input(box,'30-minute consultation · West Africa Time','datetime-local');when.step='1800';
        const topic=input(box,'Nonconfidential topic');
        button(box,'Request time',async()=>{
          if(!when.value||!/:([03]0)$/.test(when.value))throw Error('Choose an hour or half-hour within 60 days.');
          if(!confirm('Share this topic and proposed time with '+expert.name+'?'))return;
          await rpc('book',{id:expert.id,topic:value(topic),slot:when.value+':00+01:00'});
          await show('bookings');return 'Requested. Check here for confirmation.';
        });
      }
      const box=card('Professional listing');
      if(data.application){
        box.append(el('p',data.application.until?'Verification valid through '+data.application.until:'Awaiting credential checks.'));
        button(box,'Withdraw listing',()=>confirm('Remove this listing and its consultation history?')&&change('withdraw_profile'));
      }else{
        const name=input(box,'Professional name'),specialty=input(box,'Regulatory specialty'),credential=input(box,'Issuing body and public credential reference');
        const consent=input(box,'Allow credential checks and show my name and specialty after approval.','checkbox');
        button(box,'Apply for listing',()=>{
          if(!consent.checked)throw Error('Confirm the listing permission first.');
          return change('apply',{name:value(name),specialty:value(specialty),credential:value(credential),consent:'yes'});
        });
      }
    }
    if(page==='bookings'){
      if(!data.appointments.length)panel.append(el('p','No consultations yet. Request one under Specialists.'));
      for(const item of data.appointments){
        const time=new Date(item.time).toLocaleString('en-GB',{timeZone:'Africa/Lagos'});
        const box=card(time+' WAT · '+item.state);
        box.append(el('p',(item.provider?'Incoming request':item.name)+' · '+item.topic));
        if(item.meeting)box.append(el('p',item.meeting));
        if(item.state==='requested'&&item.provider){
          const meeting=input(box,'Meeting instructions');
          button(box,'Confirm booking',()=>change('confirm',{id:item.id,meeting:value(meeting)}));
        }
        if(item.state!=='cancelled')button(box,'Cancel request',()=>confirm('Cancel this consultation for both parties?')&&change('cancel',{id:item.id}));
      }
      button(panel,'Refresh',()=>show('bookings'));
    }
    if(page==='pilot'){
      const box=card('Test a product registration');
      if(!data.pilot){
        box.append(el('p','Try a fictional product. Participation is optional. We store your account ID, sector and responses for internal evaluation until you withdraw.'));
        const sector=select(box,'Industry',['Food','Cosmetics','Pharmaceuticals','Medical devices','Electronics','Other']);
        const consent=input(box,'I agree to participate.','checkbox');
        button(box,'Join pilot',()=>{
          if(!consent.checked)throw Error('Confirm participation first.');
          return change('enrol',{sector:sector.value,consent:'yes'});
        });
      }else{
        box.append(el('p',data.pilot.sector+' · Create a sample project, check the manufacturer route and find a missing document. Return here to report your experience.'));
        if(data.pilot.reported)box.append(el('strong','Response received. A new response replaces it.'));
        const minutes=input(box,'Minutes spent','number'),outcome=select(box,'Task result',['completed','assisted','blocked']),rating=select(box,'Ease of use · 5 is easiest',['5','4','3','2','1']);
        button(box,'Save feedback',()=>change('report',{minutes:Number(minutes.value),outcome:outcome.value,rating:Number(rating.value)}));
        button(box,'Withdraw and erase response',()=>confirm('Erase your pilot response and leave?')&&change('withdraw'));
      }
    }
    if(page==='billing'){
      const box=card('Free beta');box.append(el('p','No charges. Paystack test mode only.'));
      if(data.test_until)box.append(el('p','Test access through '+new Date(data.test_until).toLocaleDateString()));
      const state=await pay({action:'status'});
      if(!state.configured){box.append(el('p','Test checkout is awaiting merchant setup.'));return}
      const ref=sessionStorage.getItem('medintel.test.order');
      if(ref)button(box,'Verify test payment',async()=>{
        const result=await pay({action:'verify',reference:ref});
        if(!result.ends)throw Error('Payment has not been verified.');
        sessionStorage.removeItem('medintel.test.order');await show('billing');return 'Test period recorded.';
      });
      button(box,'Simulate 30 days · ₦1,000 test',async()=>{
        const result=await pay({action:'start'});
        if(!result.url)throw Error('Test checkout unavailable.');
        sessionStorage.setItem('medintel.test.order',result.reference);location.assign(result.url);
      });
    }
  }
  await run(()=>show(page));
}
