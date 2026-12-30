// Preparation prompts for professional confirmation. Scope comes from the saved route.
export const sectorChecks={
  food:['food','Food and drink',['Product identity','Ingredient list','Allergen statement','Net quantity','Batch information']],
  water:['food','Packaged water',['Water source','Facility record','Quality report','Pack size','Batch information']],
  cosmetic:['cosmetic','Cosmetics',['Ingredient list','Product claims','Label artwork','Responsible manufacturer','Batch information']],
  medicine:['pcn','Pharmaceuticals',['Premises registration','Pharmacist record','Product dossier','GMP evidence','Batch information']],
  device:['device','Medical devices',['Intended use','Device classification','Model identifier','Safety evidence','Performance report']],
  electrical:['son','Electrical appliances',['Model identifier','Applicable standard','Test report','Factory record','Label artwork']],
  telecom:['ncc','Communications equipment',['Model identifier','Radio specification','Test report','Equipment approval','Label artwork']],
  textile:['son','Textiles',['Material specification','Applicable standard','Test report','Factory record']],
  building:['son','Building materials',['Material specification','Applicable standard','Test report','Factory record']],
  household:['son','Household goods',['Product identity','Material specification','Product claims','Applicable standard']],
  unknown:['standard','Unclassified product',['Product identity','Intended use','Product claims','Responsible manufacturer']]
};
const terms={
 'Product identity':/product name|name of product|trade name/,
 'Ingredient list':/ingredients?|composition/,'Allergen statement':/allergen|contains|may contain/,
 'Net quantity':/net (weight|content|quantity)|\d+\s?(g|kg|ml|litres?)\b/,
 'Batch information':/batch|lot (number|no)/,'Label artwork':/artwork|label/,
 'GMP evidence':/good manufacturing practice|\bgmp\b/,'Applicable standard':/\bnis\b|industrial standard/,
 'Model identifier':/model|catalogue number/,'Premises registration':/premises|pcn registration/,
 'Device classification':/device class|risk class|class (i|a|b|c|d)/,'Product claims':/claims?|indications?/,
 'Responsible manufacturer':/manufactured by|manufacturer/,'Pharmacist record':/pharmacist/,
 'Intended use':/intended (use|purpose)|indications for use/,'Water source':/water source|source of water/
};
export function scanChecks(product,text){
  const cleaned=text.toLowerCase().replace(/\s+/g,' ');
  return (sectorChecks[product]||sectorChecks.unknown)[2].map(label=>({
    label,found:terms[label]?.test(cleaned)??cleaned.includes(label.toLowerCase())
  }));
}
export async function scanImage(file){
  if(!file||!['image/jpeg','image/png'].includes(file.type)||file.size>5000000)throw Error('Choose a PNG or JPEG under 5 MB.');
  const w=new Worker('/scan-worker.js');
  let timer;
  try{
    return await new Promise((resolve,reject)=>{
      const fail=()=>reject(Error('Scan unavailable. Try pasting the text instead.'));
      timer=setTimeout(fail,100000);w.onerror=fail;
      let lang;
      function job(action,payload){w.postMessage({workerId:'scan',jobId:action,action,payload})}
      w.onmessage=async({data:r})=>{
        try{
          if(r.status==='reject')return fail();
          if(r.status==='ready'){lang=r.lang;job('load',{options:{lstmOnly:true}});return}
          if(r.status!=='resolve')return;
          if(r.action==='load')job('loadLanguage',{langs:[{code:'eng',data:lang}],options:{gzip:true,lstmOnly:true,cacheMethod:'none'}});
          if(r.action==='loadLanguage')job('initialize',{langs:'eng',oem:1,config:{}});
          if(r.action==='initialize')job('recognize',{image:new Uint8Array(await file.arrayBuffer()),options:{},output:{text:true}});
          if(r.action==='recognize')resolve(r.data.text);
        }catch{fail()}
      };
    });
  }finally{clearTimeout(timer);w.terminate()}
}
