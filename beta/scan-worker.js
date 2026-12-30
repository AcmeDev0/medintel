// Load pinned OCR assets before any document is sent to this isolated worker.
(async()=>{
  const get=async(path,expected)=>{
    const response=await fetch('https://cdn.jsdelivr.net/npm/'+path,{credentials:'omit',referrerPolicy:'no-referrer'});
    if(!response.ok)throw Error();
    const bytes=await response.arrayBuffer();
    const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('');
    if(digest!==expected)throw Error();
    return new Uint8Array(bytes);
  };
  const [adapter,engine,lang]=await Promise.all([
    get('tesseract.js@6.0.1/dist/worker.min.js','38645599043239c0eb6db08a6504a92dcdc292200535f3e9339cd77c4443b842'),
    get('tesseract.js-core@6.0.0/tesseract-core-lstm.wasm.js','775a35df6f2ae100e02609443e6bd5cafcd07983dd6175454ca4a432a7730687'),
    get('@tesseract.js-data/eng@1.0.0/4.0.0_best_int/eng.traineddata.gz','45b4cb346724ac1774f1c36f42f182b887bcdb28ebe63e6fff90ac41f3fcff91')
  ]);
  for(const part of [engine,adapter]){
    const url=URL.createObjectURL(new Blob([part],{type:'text/javascript'}));
    try{importScripts(url)}finally{URL.revokeObjectURL(url)}
  }
  postMessage({status:'ready',lang},[lang.buffer]);
})().catch(()=>postMessage({status:'reject'}));
