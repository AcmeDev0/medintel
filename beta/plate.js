// Draw a reproducible botanical plate without a remote image or tracking request.
(() => {
  const slot=document.querySelector('.plate');
  if(!slot)return;
  const node=(parent,tag,attrs)=>{
    const item=document.createElementNS('http://www.w3.org/2000/svg',tag);
    for(const [key,value] of Object.entries(attrs))item.setAttribute(key,value);
    parent.append(item);
    return item;
  };
  const svg=node(slot,'svg',{viewBox:'0 0 490 350',fill:'none'});
  const lines=node(svg,'g',{stroke:'#33745b','stroke-width':.65,opacity:.38});
  for(const r of [100,151,162])node(lines,'circle',{cx:244,cy:180,r,'stroke-dasharray':r===162?'1 4':'none'});
  node(lines,'path',{d:'M21 180H453M244 5V354M87 66h14m-7-7v14M387 289h14m-7-7v14','stroke-dasharray':'3 5'});
  for(const [cx,cy] of [[93,180],[244,29],[395,180]])node(svg,'circle',{cx,cy,r:3,fill:'#ad7445'});
  function leaf(x,y,length,angle,span,fill,ink,split){
    const g=node(svg,'g',{transform:'translate('+x+' '+y+') rotate('+angle+')'});
    function point(t){
      const a=t*span;
      const notch=Math.exp(-Math.abs(t)*26)*split;
      const r=length*(1-.15*t*t+.022*Math.sin(t*24)+.009*Math.sin(71*t)+.005*Math.cos(t*137)-notch);
      return [r*Math.sin(a),-r*Math.cos(a)];
    }
    function ray(t,inward){
      const [u,v]=point(t), a=u*.13,b=-length*.34,c=u*.67,d=v*.7-length*.14;
      return inward?'C'+[c,d,a,b,0,0]:'M0 0C'+[a,b,c,d,u,v];
    }
    let shape=ray(-1);
    for(let i=1;i<=400;i++)shape+='L'+point(i/200-1);
    node(g,'path',{d:shape+ray(1,true)+'Z',fill,stroke:ink,'stroke-width':1});
    for(let i=1;i<185;i++){
      const t=i/93-1;
      node(g,'path',{d:ray(t,false),stroke:ink,'stroke-width':i%7===0?1.3:.62,opacity:.5+.32*Math.cos(i*.27)**2});
    }
  }
  for(const [d,w] of [['M180 375Q275 269 243 169',3],['M204 349Q242 279 315 224',2.5],['M206 348Q242 252 174 219',2.4]]){
    node(svg,'path',{d,stroke:'#17624e','stroke-width':w});
    node(svg,'path',{d,stroke:'#ace2a5','stroke-width':.8});
  }
  leaf(243,170,154,8,1.21,'#d6ff94','#1c8050',.27);
  leaf(174,219,126,-62,1.19,'#ffdf79','#93591b',.18);
  leaf(315,224,133,59,1.23,'#0b6941','#c1ff87',.3);
  node(svg,'path',{d:'M309 82H402l16-15h25',stroke:'#326c54','stroke-width':.8});
  node(svg,'circle',{cx:309,cy:82,r:3,fill:'#f8f8e9',stroke:'#326c54'});
  if(!slot.closest('.hero'))node(svg,'text',{x:312,y:318,fill:'#326550','font-family':'Newsreader, serif','font-style':'italic','font-size':15}).textContent='Fig. 01   Ginkgo biloba';
})();
