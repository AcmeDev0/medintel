import {scanImage} from './industry.mjs';

export async function extractPages(doc,scan,progress=()=>{},cancelled=()=>false){
  if(!doc.numPages||doc.numPages>30)throw Error('Split the PDF into files of at most 30 pages.');
  const lines=[],refs=[];
  let characters=0;
  for(let n=1;n<=doc.numPages;n++){
    if(cancelled())throw Error('Discarded');
    progress('Reading page '+n+' of '+doc.numPages);
    const page=await doc.getPage(n);
    try{
      const {items}=await page.getTextContent();
      let text=items.map(i=>typeof i.str==='string'?i.str+(i.hasEOL?'\n':' '):'').join('').trim();
      let ocr=false;
      if(text.replace(/\s/g,'').length<20){
        progress('Checking scan on page '+n+'…');
        const scanned=(await scan(page)).trim();
        if(scanned){text=scanned;ocr=true}
      }
      if(!text)throw Error('No readable text on page '+n+'. Check the original or paste a redacted excerpt.');
      characters+=text.length;
      if(characters>400000)throw Error('Split this PDF into shorter documents.');
      for(const [i,line] of text.split(/\r?\n/).entries()){
        for(let j=0;j<line.length;j+=3500){
          lines.push(line.slice(j,j+3500));
          refs.push('page '+n+', line '+(i+1)+(ocr?' (OCR)':''));
        }
      }
    }finally{page.cleanup()}
  }
  return {text:lines.join('\n'),refs};
}

async function scan(page){
  if(!confirm('This page has little selectable text. Download the OCR engine and recognise it on this device? No file is uploaded.'))throw Error('Scan skipped. Paste a text export instead.');
  const base=page.getViewport({scale:1});
  const viewport=page.getViewport({scale:Math.min(2,1850/Math.max(base.width,base.height))});
  const canvas=document.createElement('canvas');
  canvas.width=Math.ceil(viewport.width);canvas.height=Math.ceil(viewport.height);
  try{
    await page.render({canvas,viewport}).promise;
    const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',.86));
    return await scanImage(blob);
  }finally{canvas.width=canvas.height=0}
}

export async function readPDF(file,progress,cancelled){
  if(!file.size||file.size>12000000)throw Error('PDF limit is 12 MB.');
  const data=new Uint8Array(await file.arrayBuffer());
  if(String.fromCharCode(...data.subarray(0,5))!=='%PDF-')throw Error('Invalid PDF header.');
  const pdf=await import('./pdf.min.mjs');
  pdf.GlobalWorkerOptions.workerSrc='/pdf.worker.min.mjs';
  const task=pdf.getDocument({data,isEvalSupported:false,useWasm:false,enableXfa:false,
    disableAutoFetch:true,disableStream:true,maxImageSize:16000000,disableFontFace:true,
    useWorkerFetch:false,verbosity:0});
  try{
    let doc;
    try{doc=await task.promise}
    catch{throw Error('Cannot open this PDF. Use an unlocked, readable copy.')}
    return await extractPages(doc,scan,progress,cancelled);
  }finally{await task.destroy()}
}
