// Standalone and project views share the same deliberately read-only source catalogue.
async function registerView(root,saved=[],persist){
  const make=(tag,text='')=>{const n=document.createElement(tag);n.textContent=text;return n};
  const controls=make('div');controls.className='toolbar panel';
  function control(text,options){
    const label=make('label',text),input=make(options?'select':'input');
    if(options)for(const name of options)input.add(new Option(name,name));
    else input.type='search';
    label.append(input);controls.append(label);return input;
  }
  const query=control('Find a document'),area=control('Jurisdiction',['All areas','Nigeria','United States','International']);
  const filter=control('Scope',['All records','17 pilot sources','Drafts and holds','Selected']);
  const output=make('div'),count=make('p','Loading register…'),download=make('button','Export selection ↓');
  count.setAttribute('role','status');
  controls.append(download);root.replaceChildren(controls,count,output);
  let rows;
  try{
    const r=await fetch('/register.json');
    rows=await r.json();
    if(!r.ok||rows.length!==146)throw Error();
  }catch{count.textContent='Register unavailable. Reload to retry.';return}
  const choices=new Set(saved);
  function render(){
    const search=query.value.trim().toLowerCase();
    const matches=rows.filter(r=>
      (area.value==='All areas'||r.jurisdiction===area.value)&&
      [r.title,r.authority,r.topics,r.pilot?.name,r.doc_id].join(' ').toLowerCase().includes(search)&&
      (filter.value==='All records'||(filter.value==='17 pilot sources'&&r.pilot)||
       (filter.value==='Drafts and holds'&&r.flag!=='Unverified')||(filter.value==='Selected'&&choices.has(r.doc_id))));
    count.textContent=matches.length+' records · '+choices.size+' selected · '+(persist?'Saved to this project':'Selections last until reload')+' · No verified answers';
    download.disabled=!choices.size;
    output.replaceChildren();
    for(const r of matches){
      const item=make('article'),head=make('div'),btn=make('button',choices.has(r.doc_id)?'Remove':'Select');
      btn.onclick=async()=>{
        const old=choices.has(r.doc_id);
        if(old)choices.delete(r.doc_id);else choices.add(r.doc_id);
        if(persist){
          controls.inert=output.inert=true;
          try{await persist([...choices])}
          catch{
            if(old)choices.add(r.doc_id);else choices.delete(r.doc_id);
            count.textContent='Save failed. Reload and retry.';return;
          }finally{controls.inert=output.inert=false}
        }
        const y=btn.getBoundingClientRect().top;
        render();
        const replacement=output.querySelector('[data-key="'+CSS.escape(r.doc_id)+'"]');
        if(replacement){window.scrollBy(0,replacement.getBoundingClientRect().top-y);replacement.focus({preventScroll:true})}
      };
      btn.dataset.key=r.doc_id;
      head.append(make('b',r.authority+' · '+r.jurisdiction),make('span',r.flag),btn);
      const title=make('h3'),link=make('a',r.title+' ↗');
      link.href=r.url;link.target='_blank';link.rel='noopener noreferrer';
      title.append(link);
      item.append(head,title,make('p',new URL(r.url).hostname+' · Retrieved '+r.retrieved_at.slice(0,10)));
      if(r.pilot){
        const p=r.pilot;
        if(p.hold)item.append(make('strong','On hold. '+p.hold));
        item.append(make('p','Review prompt '+p.number+' · PDF pages '+p.pages+' · '+p.lead+' / '+p.second),make('p',p.question));
      }
      const info=make('details');info.append(make('summary','Version fingerprint'),make('p','SHA-256 · '+r.sha256));
      item.append(info);output.append(item);
    }
  }
  download.onclick=()=>{
    const data=rows.filter(r=>choices.has(r.doc_id)).map(r=>({...r,verification:'Pending independent review'}));
    const a=make('a');a.download='medintel-source-register.json';
    a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
  };
  query.oninput=area.onchange=filter.onchange=render;render();
}
if(document.getElementById('registry'))registerView(document.getElementById('registry'));
