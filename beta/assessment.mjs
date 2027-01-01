import {scanChecks} from './industry.mjs';

// No network, file names, dynamic markup, model calls or durable storage.
const rules={
  classification:[/intended (use|purpose)|indication for use/,/classification|risk class|device class|product class/],
  safety:[/risk (analysis|register|management)|hazard/,/verification|test results?|bench test/],
  software:[/firmware|software/,/fault|traceability|fallback|software verification/],
  clinical:[/clinical (evaluation|evidence|data)/,/outcome|comparator|evidence gap/],
  ethics:[/protocol/,/ethics|ethical review/,/consent/],
  production:[/quality system|quality management|gmp/,/inspection|calibration|traceability/],
  monitor:[/complaint|vigilance/,/corrective action|surveillance/],
  dossier:[/dossier|technical file/,/quality|labelling|labeling|safety|formulation/],
  standard:[/industrial standard|applicable standard|standards organisation|mancap/],
  radio:[/radio|wireless|bluetooth/,/type approval|equipment approval/],
  premises:[/premises|facility/,/pharmacist|pharmacy council/],
  trial:[/clinical evidence|clinical assessment|clinical evaluation/],
  file:[/submission reference|dossier index/,/authority decision|written decision/]
};
const unresolved=/\b(no|not|without|absent|missing|pending|draft|expired|incomplete|tbd|awaiting|placeholder|unavailable)\b/i;
const words=value=>value.toLowerCase().match(/[a-z]{5,}/g)||[];
export async function readDossier(files,excerpt,progress=()=>{},cancelled=()=>false){
  const inputs=Array.from(files||[]);
  if(inputs.some(f=>/\.pdf$/i.test(f.name))){
    if(inputs.length!==1||excerpt.trim())throw Error('Assess one PDF at a time, without a pasted excerpt.');
    const {readPDF}=await import('./pdf-dossier.mjs');
    return [await readPDF(inputs[0],progress,cancelled)];
  }
  if(inputs.length>6||excerpt.length>50000||inputs.reduce((s,f)=>s+f.size,0)>750000)
    throw Error('Use up to six text files totalling 750 KB or less.');
  const texts=excerpt.trim()?[excerpt]:[];
  for(const file of inputs){
    if(!/\.(txt|md)$/i.test(file.name)||!file.size)throw Error('Choose non-empty TXT or Markdown files.');
    let value;
    try{value=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer())}
    catch{throw Error('Use UTF-8 plain text exports.')}
    if(!value.trim()||/[\x00-\x08\x0b\x0c\x0e-\x1f]|^%PDF-|^PK\x03/.test(value))throw Error('Only plain text is supported.');
    texts.push(value);
  }
  if(!texts.length)throw Error('Choose a file or paste an excerpt.');
  return texts;
}
export function assess(result,texts){
  const lines=[];
  const values=texts.map(t=>typeof t==='string'?t:t.text);
  values.forEach((text,i)=>{
    text.split(/\r?\n/).forEach((line,j)=>{
      if(!line.trim())return;
      if(lines.length>=8000||line.length>4000)throw Error('Split long exports into shorter sections.');
      lines.push({value:line.toLowerCase(),ref:texts[i].refs?.[j]||'Record '+(i+1)+', line '+(j+1)});
    });
  });
  const topics=scanChecks(result.profile.product,values.join('\n')).filter(c=>!c.found).map(c=>c.label);
  const findings=result.steps.map(step=>{
    const patterns=rules[step.id]||[...new Set(words(step.evidence).filter(w=>!['confirm','which','current','check','record','written','request','before','whether','applicable'].includes(w)))].slice(0,3).map(w=>new RegExp('\\b'+w+'\\b'));
    const refs=new Set();
    let uncertain=false,count=0;
    for(const pattern of patterns){
      const matches=lines.filter(line=>pattern.test(line.value));
      if(!matches.length)continue;
      count++;
      const flagged=matches.find(line=>unresolved.test(line.value));
      if(flagged)uncertain=true;
      refs.add((flagged||matches[0]).ref);
    }
    const status=!count?'Not found':uncertain?'Check wording':count<patterns.length?'Partial match':'Possible match';
    const question=result.checks?.find(c=>c.step===step.id)?.question;
    return {id:step.id,status,evidence:step.evidence,refs:[...refs],question};
  });
  const next=findings.find(f=>f.status!=='Possible match');
  return {topics,findings,next:next?.id};
}
export function assessmentReport(result,review){
  return ['PRIVATE PREPARATION NOTES · '+result.profile.country,
    'Local text matches only. Check the original records with a qualified reviewer. No clearance inferred.',
    'Record order: pasted excerpt first if supplied, then selected files.',
    ...(review.topics.length?['Other terms not detected — '+review.topics.join(', ')]:[]),
    ...review.findings.map((f,i)=>{
      const row=result.steps[i];
      return [f.status+' — '+f.evidence,f.refs.join(' · '),f.question||row.task,row.link?.[1]].filter(Boolean).join('\n');
    })].join('\n\n');
}
