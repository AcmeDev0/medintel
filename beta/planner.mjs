import {assistant} from './agent.mjs';
import {products,plan,report,sources,version} from './routes.mjs';
const make=(tag,text='')=>{const n=document.createElement(tag);n.textContent=text;return n};
export function planner(root,saved={},persist,record={},saveCase){
  root.dataset.dirty='';
  const panel=make('section');panel.className='maker';
  root.replaceChildren(panel);
  const title=make('h2','Plan a product registration');
  const inputs=make('div');inputs.className='makerInputs';
  const summary=make('div'),tasks=make('div'),notice=make('p'),actions=make('div');
  notice.setAttribute('role','status');actions.className='makerActions';
  const controls={};
  function select(key,title,options){
    const label=make('label',title),field=make('select');
    for(const [value,text] of Object.entries(options))field.add(new Option(text,value));
    if(Object.hasOwn(options,saved.profile?.[key]))field.value=saved.profile[key];
    controls[key]=field;label.append(field);inputs.append(label);
    field.onchange=()=>{done.clear();stage.selectedIndex=0;date.value='';draw();changed()};
  }
  select('product','Product family',products);
  select('site','Manufacturing site',{own:'Our factory in Nigeria',contract:'Nigerian contract manufacturer',import:'Imported finished product'});
  select('claims','Health or treatment claims',{unsure:'To confirm',yes:'Yes',no:'No'});
  select('son','SON has confirmed MANCAP…',{pending:'Awaiting confirmation',yes:'Applies',no:'Does not apply'});
  for(const [key,label] of [['radio','Radio or telecom functions'],['zone','Free zone operation']])
    select(key,label,{unsure:'To confirm',yes:'Yes',no:'No'});
  const profile=()=>Object.fromEntries(Object.entries(controls).map(([k,v])=>[k,v.value]));
  const done=new Set(saved.version===version&&Array.isArray(saved.done)?saved.done:[]);
  const follow=make('div'),stage=make('select'),date=make('input');
  follow.className='makerInputs';date.type='date';
  const stageLabel=make('label','Your follow-up stage'),dateLabel=make('label','Next check date');
  stageLabel.append(stage);dateLabel.append(date);follow.append(stageLabel,dateLabel);
  for(const item of ['Preparation','Awaiting agency clarification','Filed externally','Inspection scheduled','Correction requested','Awaiting written decision','Decision received']){
    stage.add(new Option(item,item,false,saved.tracking?.stage===item));
  }
  date.value=saved.tracking?.date||'';
  const tracking=()=>({stage:stage.value,date:date.value});
  stage.onchange=date.onchange=()=>changed();
  const download=make('button','Download preparation file ↓'),save=make('button','Save plan to project');
  const status=make('strong'),progress=make('progress');
  progress.setAttribute('aria-label','Preparation tasks completed');
  summary.className='makerSummary';summary.append(status,progress);
  const hint=persist?'Save changes before leaving this tab. One plan per project.':'This preview resets on reload. Sign in and open Manufacturer in a project to save your plan.';
  const alert=make('p');alert.className='makerAlert';
  const changed=()=>{root.dataset.dirty='yes';notice.textContent=persist?'Unsaved changes. '+hint:hint};
  function update(){
    const rows=plan(profile()),completed=rows.filter(r=>done.has(r.id)).length;
    progress.max=rows.length;progress.value=completed;
    const next=rows.find(r=>!done.has(r.id));
    status.textContent=completed+' / '+rows.length+' tasks checked · '+(next?'Next — '+next.stage:'Request professional review');
  }
  const pathway=make('strong');
  function draw(){
    const p=profile();tasks.replaceChildren();
    const route=plan(p);
    const agencies=[...new Set(route.map(t=>sources[t.source][0].split(' · ')[0]))];
    pathway.textContent='Agencies to consult · '+agencies.join(' / ');
    alert.textContent=p.site==='import'?'Outside the local manufacturing workflow.':
      p.product==='unknown'||p.claims!=='no'||p.product==='household'?'Classification needs specialist review. Confirm the intended use and claims before selecting a filing route.':
      'Check current requirements and agency scope before paying fees. Additional sector permits may apply.';
    let group;
    for(const row of plan(p)){
      if(group!==row.stage){group=row.stage;tasks.append(make('h3',group))}
      const line=make('div'),label=make('label'),box=make('input'),link=make('a',sources[row.source][0]+' ↗');
      line.className='makerTask';box.type='checkbox';box.checked=done.has(row.id);
      box.onchange=()=>{if(box.checked)done.add(row.id);else done.delete(row.id);update();changed()};
      link.href=sources[row.source][1];link.target='_blank';link.rel='noopener noreferrer';
      label.append(box,make('span',row.task));line.append(label,link);tasks.append(line);
    }
    update();
  }
  download.onclick=()=>{
    const a=make('a');a.download='MedIntel-'+profile().product+'-plan.txt';
    a.href=URL.createObjectURL(new Blob([report(profile(),[...done],tracking())],{type:'text/plain;charset=utf-8'}));
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
  };
  if(persist){
    actions.append(save);
    save.onclick=async()=>{
      panel.inert=true;
      try{await persist({version,profile:profile(),done:[...done],tracking:tracking()});root.dataset.dirty='';notice.textContent='Saved to this project.'}
      catch(e){notice.textContent=e.message+' Download a copy before reloading.'}
      finally{panel.inert=false}
    };
  }
  actions.append(download);
  const same=p=>Object.entries(profile()).every(([k,v])=>p[k]===v);
  const editor=make('details');editor.className='routeEditor';
  editor.append(make('summary','Product details and checklist'));
  assistant(panel,saved.profile,p=>{
    if(!same(p)){
      if(!confirm('Apply this profile? This clears checked tasks and follow-up dates in this view.'))return;
      for(const [key,field] of Object.entries(controls))field.value=p[key];
      done.clear();stage.selectedIndex=0;date.value='';draw();changed();
    }
    editor.open=true;
    title.scrollIntoView({block:'start'});
  },p=>same(p)?done:new Set(),record,saveCase);
  panel.append(editor);
  editor.append(make('small','NIGERIA   /   MANUFACTURER WORKSPACE'),title,
    make('p','Choose a profile to see agency questions and supporting evidence. Changing an answer clears the ticks. Save any dashboard edits before changing the route. Existing documents and inspection history stay with this project.'),inputs,pathway,alert,summary,tasks,follow,make('p','You update this stage yourself. The date is for your records. No automatic reminders or agency status checks.'),
    make('p','Preparation only · '+version+' · Pending independent review. Confirm current versions with the agencies. MedIntel cannot file, certify or guarantee registration.'),actions,notice);
  draw();notice.textContent=saved.version&&saved.version!==version?'The route changed. Recheck your plan.':hint;
}
const publicPanel=document.getElementById('publicPlan');
if(publicPanel?.id==="publicPlan")planner(publicPanel);
