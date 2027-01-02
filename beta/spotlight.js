// Research stories are tied to article IDs. Generated counts describe only this catalogue.
window.addEventListener('libraryready',async ({detail:{papers,fields,sample}})=>{
  const {story}=await import('./lab-core.mjs');
  const $=id=>document.getElementById(id);
  const make=(tag,text)=>{const n=document.createElement(tag);n.textContent=text;return n};
  const hero=document.querySelector('.hero'), figure=$('figure');
  const reduce=matchMedia('(prefers-reduced-motion: reduce)');
  let paused=reduce.matches, plot=false, timer, current, order=[], cursor=0;
  const library=papers.map(p=>({...p,tokens:new Set((p.title+' '+p.terms).toLowerCase().match(/[a-z0-9]+/g))}));
  const index=new Map(library.map(p=>[p.id,p]));
  let pairs={};
  if(!sample)fetch('/pairs.json').then(r=>r.json()).then(data=>{pairs=data;if(current)pairButton(index.get(current.id))}).catch(()=>{});
  function pairButton(p){
    const peers=(pairs[p.id]||[]).map(id=>index.get(id)).filter(Boolean);
    $('pairs').hidden=!peers.length;
    $('pairs').onclick=()=>browse([p,...peers],'AI reading pairs','First is the featured paper. The other three are its nearest neighbours by average MiniLM passage vector. Compare populations, methods and outcomes. Similarity does not establish agreement.');
  }
  const frequency=new Map();
  for(const p of library)for(const w of p.tokens)frequency.set(w,(frequency.get(w)||0)+1);
  function cycle(first=false){
    const rows=library.filter(p=>!$('channel').value||p.domain===$('channel').value);
    for(let i=rows.length-1;i>0;i--){
      const j=Math.floor(Math.random()*(i+1));[rows[i],rows[j]]=[rows[j],rows[i]];
    }
    if(first){
      const leads=['PMC12193846','PMC11467854','PMC11902706','PMC12021854','PMC12758792'];
      const lead=leads.map(key=>rows.find(p=>p.id===key)).filter(Boolean);
      const rest=rows.filter(p=>!leads.includes(p.id));
      return [...lead,...rest];
    }
    if(rows.length>1&&rows[0]===order.at(-1))rows.push(rows.shift());
    return rows;
  }
  function pause(value){
    clearTimeout(timer);paused=value;
    hero.classList.toggle('paused',paused);
    $('pause').textContent=paused?'Play':'Pause';
    if(!paused)timer=setTimeout(tick,13000);
  }
  function tick(){
    if(paused)return;
    if(figure.contains(document.activeElement)||$('graphic').matches(':hover')||document.hidden||$('info').open||document.activeElement===$('source')||document.activeElement===$('channel')||$('q').value){
      timer=setTimeout(tick,2000);return;
    }
    step(1,false);
  }
  function step(delta,manual=true){
    cursor+=delta;
    if(cursor>=order.length){order=cycle();cursor=0}
    if(cursor<0)cursor=order.length-1;
    if(manual)pause(true);
    plot=cursor%2===1;
    show(order[cursor]);
  }
  function browse(rows,title,explanation){
    pause(true);
    const details=$('details');details.replaceChildren(make('h2',title),make('p',explanation||'Shared title or indexed terms. Open a paper to check the evidence and setting.'));
    function batch(start){
      rows.slice(start,start+8).forEach(p=>{
        const article=make('article',''),a=make('a',p.title+' ↗');
        a.href='https://europepmc.org/articles/'+p.id;a.target='_blank';a.rel='noopener noreferrer';
        const feature=make('button','Feature this paper');
        feature.onclick=()=>{
          $('info').close();cursor=order.indexOf(p);
          if(cursor<0){$('channel').value='';order=cycle();cursor=order.indexOf(p)}
          show(p);
        };
        article.append(a,make('p',p.journal+' · '+p.year+' · '+p.id),feature);
        details.append(article);
      });
      if(start+8<rows.length){
        const more=make('button','Show more papers');more.onclick=()=>{more.remove();batch(start+8)};details.append(more);
      }
    }
    batch(0);$('info').showModal();
  }
  function graph(){
    // An illustrated study figure remains separate from the catalogue histogram.
    const pairs=current.id==='PMC11902706'&&!plot;
    if(pairs){
      figure.classList.add('charting');
      $('plotToggle').textContent='Explore by year ↗';
      $('plotToggle').setAttribute('aria-pressed','false');
      const stage=$('graphic');
      stage.hidden=false;
      stage.replaceChildren(make('h3','Blood oxygen measurements'));
      for(const [device,n] of [['Phone',257],['Watch',247]]){
        const track=make('div','');
        track.className='pairTrack';
        const fill=make('div','');
        fill.className='pairFill '+device;
        track.append(fill);
        stage.append(make('strong',device+' · '+n+' pairs'),track);
      }
      stage.append(make('p','Counts of paired readings in this study. Bar length shows sample size, not accuracy.'));
      return;
    }
    figure.classList.toggle('charting',plot);
    $('plotToggle').textContent=plot?'Show illustration':'Explore by year ↗';
    $('plotToggle').setAttribute('aria-pressed',String(plot));
    const stage=$('graphic');
    stage.hidden=!plot;
    if(!plot)return;
    stage.replaceChildren(make('h3',current.topic+' · '+current.matches.length+' papers'));
    const chart=make('div','');chart.className='bars';
    const buckets=[['≤2018',0,2018],['19–20',2019,2020],['21–22',2021,2022],['23–24',2023,2024],['2025+',2025,9999]].map(([label,a,b])=>[label,current.matches.filter(p=>Number(p.year)>=a&&Number(p.year)<=b)]);
    const max=Math.max(...buckets.map(([,rows])=>rows.length),1);
    for(const [label,rows] of buckets){
      const button=make('button','');
      const bar=document.createElementNS('http://www.w3.org/2000/svg','svg');
      bar.setAttribute('viewBox','0 0 40 105');
      const rect=document.createElementNS(bar.namespaceURI,'rect'),h=Math.max(1,100*rows.length/max);
      for(const [k,v] of Object.entries({x:1,y:105-h,width:38,height:h,rx:4,fill:'#ffce60'}))rect.setAttribute(k,v);
      bar.append(rect);button.append(make('b',rows.length),bar,make('span',label));button.disabled=!rows.length;
      button.onclick=()=>browse(rows,current.topic+' · '+label);
      chart.append(button);
    }
    stage.append(chart,make('p','Select a bar to inspect indexed papers by publication year.'));
  }
  function show(p){
    current=story(p,library,frequency);current.id=p.id;
    pairButton(p);
    $('subject').textContent=(sample?'Spotlight sample · ':'')+fields[p.domain]+(p.representative?' · Selected passage':p.discovery?' · Discovery only':'')+'  /  '+p.year;
    const title=current.title,split=title.lastIndexOf(' ');
    $('feature').replaceChildren(title.slice(0,split+1),make('em',title.slice(split+1)));
    $('fact').textContent=sample&&current.fact.includes('papers')?p.title:current.fact;
    $('source').href='https://europepmc.org/articles/'+p.id;
    $('source').title=p.title;
    $('journal').textContent=p.journal+' · '+p.id;
    $('source').textContent='Read the study ↗';
    $('byline').hidden=false;
    $('explore').textContent=(sample?'Related in sample (':'Related papers (')+current.matches.length+')';
    $('explore').onclick=()=>browse([p,...current.matches.filter(r=>r.id!==p.id)],current.topic);
    $('story').className=title.length>54?'compact':'';
    figure.dataset.field=p.domain;
    graph();
    if(!reduce.matches){
      $('story').animate([{opacity:.2,transform:'translateY(12px)'},{opacity:1,transform:'none'}],{duration:570,easing:'ease-out'});
      figure.animate([{opacity:.35},{opacity:1}],{duration:650});
    }
    if(!paused)pause(false);
  }
  for(const [id,name] of Object.entries(fields).filter(([id])=>library.some(p=>p.domain===id)))$('channel').add(new Option(name,id));
  $('channel').onchange=()=>{order=cycle();cursor=0;show(order[0])};
  $('prevSlide').onclick=()=>step(-1);$('nextSlide').onclick=()=>step(1);
  $('pause').onclick=()=>pause(!paused);
  $('plotToggle').onclick=()=>{pause(true);plot=!plot;graph()};
  $('plotToggle').hidden=false;
  reduce.onchange=()=>{if(reduce.matches)pause(true)};
  hero.querySelector('.slideBar').hidden=false;
  order=cycle(true);show(order[0]);pause(paused);
},{once:true});