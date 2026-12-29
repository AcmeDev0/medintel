// Original explanatory drawings. Only the publication slide describes a particular study.
(() => {
  const plate=document.querySelector('.hero .plate');
  const botanical=plate.firstElementChild;
  const get=id=>document.getElementById(id);
  const svg=(type,attrs={},parent=plate)=>{
    const element=document.createElementNS('http://www.w3.org/2000/svg',type);
    for(const [key,value] of Object.entries(attrs))element.setAttribute(key,value);
    parent.append(element);return element;
  };
  const ink='#075944',leaf='#3b926d',gold='#b37232',mint='#c3e4b8';
  function draw(kind){
    const root=svg('svg',{viewBox:'0 0 490 350',fill:'none'});
    const line=(x1,y1,x2,y2,stroke=leaf,width=2)=>svg('line',{x1,y1,x2,y2,stroke,'stroke-width':width,'stroke-linecap':'round'},root);
    const dot=(cx,cy,r,fill=ink)=>svg('circle',{cx,cy,r,fill},root);
    const label=(x,y,text)=>{svg('text',{x,y,fill:ink,'font-size':16,'font-family':'DM Sans, sans-serif','text-anchor':'middle'},root).textContent=text};
    const ring=(cx,cy,r,stroke=leaf)=>svg('circle',{cx,cy,r,stroke,'stroke-width':1.5},root);
    for(const r of [116,150])svg('circle',{cx:245,cy:163,r,stroke:leaf,opacity:.33,'stroke-dasharray':'2 5'},root);
    if(kind===1){
      const pos=(i,sign)=>[245+sign*77*Math.sin(i*.31+.5),32+i*6.5];
      for(let i=0;i<=40;i++){
        const a=pos(i,1), b=pos(i,-1);
        if(i%2===0){
          line(...a,245,a[1],i%4?gold:leaf,4);
          line(245,a[1],...b,i%4?leaf:gold,4);
        }
        for(const side of [1,-1]){
          if(i)line(...pos(i-1,side),...pos(i,side),side===1?ink:'#65ab85',8);
          dot(...pos(i,side),3,i%2?'#95d899':ink);
        }
      }
      label(245,330,'DNA  /  Two linked strands');
    }else if(kind===2){
      for(let row=0;row<6;row++)for(let col=0;col<12;col++){
        const accent=(col+3*row)%7===0;
        svg('rect',{x:79+col*28,y:78+row*30,width:24,height:26,rx:4,fill:accent?gold:[mint,leaf,ink,'#a9cfaa'][col%4]},root);
      }
      label(245,49,'Comparing sequences');
      label(245,301,'Illustrative differences in amber');
    }else if(kind===3){
      for(let i=0;i<72;i++){
        const angle=i*Math.PI/36;
        const pos=r=>[235+r*Math.cos(angle),158+r*Math.sin(angle)];
        line(...pos(90),...pos(116),leaf,2);
        dot(...pos(90),3.8,leaf);dot(...pos(116),4.5,ink);
      }
      for(let i=0;i<24;i++)dot(235+58*Math.cos(2.4*i)*Math.sqrt(i/24),158+58*Math.sin(2.4*i)*Math.sqrt(i/24),5,gold);
      line(276,135,373,68);label(406,64,'Cargo');
      line(298,250,370,265);label(399,284,'Lipid layers');
      label(235,318,'Liposome  /  Cross section');
    }else if(kind===4){
      for(let i=0;i<3;i++){
        const x=102+142*i;
        if(i)line(x-92,153,x-50,153);
        ring(x,153,50);
        const count=[12,5,1][i];
        for(let j=0;j<count;j++)dot(x+29*Math.cos(j*2.4)*Math.sqrt(j/count),153+29*Math.sin(j*2.4)*Math.sqrt(j/count),i===2?12:6,i===2?gold:ink);
        label(x,235,['Explore','Evaluate','Prioritise'][i]);
      }
      label(245,305,'Concept only  /  No measured rates');
    }else{
      const points=[[245,148],[155,84],[330,85],[117,205],[190,254],[297,249],[370,193]];
      for(const point of points.slice(1)){line(...points[0],...point);ring(...point,22);dot(...point,8,leaf)}
      dot(...points[0],40,ink);
      line(227,148,263,148,mint,7);line(245,130,245,166,mint,7);
      label(245,315,'Digital primary care  /  Concept diagram');
    }
  }
  const slides=[
    ['Health research','Explore the evidence.','Search 2,750 open-access papers across five fields of health research.','',''],
    ['Genetics','The shape of DNA.','Two strands wind into a double helix. Their bases pair in a specific pattern, A with T and C with G.','NHGRI','https://www.genome.gov/genetics-glossary/Deoxyribonucleic-Acid-DNA'],
    ['Bioinformatics','Patterns in data.','Bioinformatics brings biology and computing together to organise and interpret information such as DNA sequences.','NHGRI','https://www.genome.gov/genetics-glossary/Bioinformatics'],
    ['Drug delivery','Inside a liposome.','A liposome is a small bubble made of fat-like material. It can carry a medicine inside it.','NCI','https://www.cancer.gov/publications/dictionaries/cancer-terms/def/liposome'],
    ['Drug discovery','Finding candidates.','Researchers investigate disease processes and evaluate potential compounds before deciding which ones warrant more study.','FDA','https://www.fda.gov/patients/drug-development-process/step-1-discovery-and-development'],
    ['Featured paper · 2026','Digital health in Africa.','Explore a study of digital health interventions in primary healthcare systems in sub-Saharan Africa.','Read the paper','https://europepmc.org/articles/PMC12758792']
  ];
  let index=0, timer;
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  let paused=reduced.matches;
  function show(next){
    index=(next+slides.length)%slides.length;
    const [topic,title,body,source,href]=slides[index];
    const heading=get('feature');
    const split=title.lastIndexOf(' ');
    const em=document.createElement('em');em.textContent=title.slice(split+1);
    heading.replaceChildren(title.slice(0,split+1),em);
    get('subject').textContent=index?topic:'Open access · '+topic;
    get('fact').textContent=body+' ';
    const a=get('source');
    a.hidden=!href;a.href=href;a.textContent=source+' ↗';
    get('position').textContent='0'+(index+1)+' / 06';
    plate.replaceChildren();
    if(index)draw(index);else plate.append(botanical);
  }
  function play(stop){
    paused=stop;
    clearInterval(timer);
    get('pause').textContent=paused?'Play':'Pause';
    if(!paused)timer=setInterval(()=>{
      if(!document.hidden&&!document.querySelector('.hero').contains(document.activeElement))show(index+1);
    },11000);
  }
  get('nextSlide').onclick=()=>{play(true);show(index+1)};
  get('prevSlide').onclick=()=>{play(true);show(index-1)};
  get('pause').onclick=()=>{play(!paused);get('pause').blur()};
  reduced.onchange=()=>{if(reduced.matches)play(true)};
  show(0);play(paused);
})();
