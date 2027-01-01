import {plan,products,sources} from './routes.mjs';

const agencies={
  Ghana:['Ghana FDA','https://fdaghana.gov.gh/services-2/product-registration/medical-devices-registration/'],
  Kenya:['Pharmacy and Poisons Board','https://ppb.go.ke/'],
  'South Africa':['SAHPRA','https://www.sahpra.org.za/medical-devices/']
};
const links={
  ...sources,
  trial:['NAFDAC · Clinical trial application','https://nafdac.gov.ng/wp-content/uploads/Files/Resources/Guidelines/Clinical_Guidelines_2024/Guidelines-for-Clinical-Trial-Application-in-Nigeria.pdf'],
  clinical:['NAFDAC · Clinical trial guidance','https://nafdac.gov.ng/drugs/clinical-trial-guidelines/'],
  'device-gh':['Ghana FDA · Device registration','https://fdaghana.gov.gh/wp-content/uploads/2024/02/GUIDELINES-FOR-THE-REGISTRATION-OF-MEDICAL-DEVICES.pdf'],
  'device-za':['SAHPRA · Establishment licensing','https://www.sahpra.org.za/wp-content/uploads/2023/02/SAHPGL-MD-07_v4-Guideline-on-Questions-and-Answers-Licensing-of-Medical-Device-Establishments.pdf'],
  ...agencies
};
const deviceTerms=/\b(prosthe(?:tic\w*|ses|sis)|orthos[ie]s|artificial (?:limb|hand|leg)|wheelchairs?|pacemakers?|implants?|ventilators?|infusion pumps?|medical (?:devices?|software)|diagnostic (?:kits?|software)|phototherapy|thermometers?|biosensors?|blood pressure monitors?|glucometers?)\b/i;
export function family(q){
  const entries={device:deviceTerms,medicine:/\b(pharmaceuticals?|medicines?|tablets?|medicinal|drug[s]?|capsules?|syrup|inhalers?)\b/i,
    food:/\b(food|biscuits?|bread|juice|cereal|snacks?|spices?|yoghurt|milk|flour|garri)\b/i,
    cosmetic:/\b(cosmetics?|shampoo|lotion|skin cream|perfume|body cream|moisturiser)\b/i,
    water:/\b(?:drinking|bottled|sachet|packaged|pure) water\b/i,telecom:/\b(telecom|routers?|modems?)\b/i,
    electrical:/\b(appliances?|electric fans?|kettles?|inverters?)\b/i,building:/\b(cement|bricks?|building materials?)\b/i,
    textile:/\b(textiles?|shoes|footwear|fabric|clothing)\b/i,household:/\b(detergents?|cleaners?|household goods|chemicals?)\b/i};
  return Object.keys(entries).filter(k=>entries[k].test(q));
}
export function intent(q){
  if(/\b(write|draft|letter|enquiry|correspondence|email)\b/i.test(q))return 'letter';
  if(/\b(cost|price|fees?|pay|duration|timeline|how long|how much)\b/i.test(q))return 'cost';
  if(/\b(studies|research papers?|papers?|literature|publications?)\b/i.test(q))return 'studies';
  if(/\b(clinical|validation|human testing|ethics|trial)\b/i.test(q))return 'clinical';
  if(/\b(document\w*|evidence|files?|records?|reports?|paperwork|checklist|gaps?|dossier)\b/i.test(q))return 'documents';
  if(/\b(submit|filing|send|approve|certify|upload)\b/i.test(q))return 'file';
  return 'route';
}
export function interpret(text,previous={},suggestion={}){
  const q=text.toLowerCase(),hits=family(q);
  if(hits.length>1)return {question:'Are these separate products or a combination? Describe the main intended use so the authority can confirm classification.'};
  const market=q.match(/\b(nigeria|ghana|south africa|kenya)\b/i)?.[1];
  const country=market?market.replace(/\b\w/g,s=>s.toUpperCase()):/\b(uganda|rwanda|egypt|tanzania|ethiopia|cameroon|zambia|senegal|benin|angola|botswana|morocco|usa|canada|india|uk)\b/.test(q)?'Other':suggestion.country||previous.country||'Nigeria';
  const product=hits[0]||(Object.hasOwn(products,suggestion.product)&&suggestion.product!=='unknown'?suggestion.product:previous.product)||'unknown';
  const reset=previous.product!==product||previous.country&&previous.country!==country;
  const p={claims:'unsure',son:'pending',radio:'unsure',zone:'unsure',...(reset?{}:previous),country,product};
  if(/\bimport(ed|ing|s)?\b/.test(q)&&!/\b(imported components|import parts|not import)/.test(q))p.site='import';
  else if(/\b(contract|outsourced|third.party)\b/.test(q))p.site='contract';
  else if(/\b(own factory|our factory|in.house|own site|my factory|our facility|own facility)\b/.test(q))p.site='own';
  else if(['own','contract','import'].includes(suggestion.site))p.site=suggestion.site;
  if(/\bno (health|medical|treatment) claims\b/.test(q))p.claims='no';
  else if(/\b(treats?|cures?|heals?|health claims|treatment claims)\b/.test(q))p.claims='yes';
  if(/\b(no bluetooth|without bluetooth|no wireless)\b/.test(q))p.radio='no';
  else if(/\b(bluetooth|wi.fi|radio module|wireless)\b/.test(q))p.radio='yes';
  if(/\bin a free zone\b/.test(q))p.zone='yes';
  if(suggestion.focus==='prosthesis'||/prosthe|artificial (hand|leg|limb)/.test(q))p.focus='prosthesis';
  if(suggestion.digital||/smart|software|myoelectric|sensor|powered|firmware/.test(q))p.digital=true;
  if(/custom.made|patient.specific/.test(q))p.custom=true;
  if(suggestion.clinical||/clinical|trial|human test/.test(q))p.clinical=true;
  let tool=intent(q);
  if(tool==='route'&&suggestion.tool)tool=suggestion.tool;
  const agency=q.match(/\b(nafdac|son|cac|nesrea|pcn|ncc|nepza)\b/)?.[0].toUpperCase();
  const question=product==='unknown'?'What is its intended use, who will use it and in which country?':
    !p.site?'Will you use your own factory, a contract manufacturer or import the finished product?':'';
  return {profile:p,tool,agency,question};
}

export function rankPages(text,pages,register,country='Nigeria'){
  const terms=new Set(text.toLowerCase().match(/[a-z]{4,}/g)||[]);
  const docs=new Map(register.filter(r=>r.flag==='Unverified'&&r.jurisdiction==='Nigeria').map(r=>[r.doc_id,r]));
  const match={'Ghana':'device-gh','South Africa':'device-za'}[country];
  return pages.filter(([key])=>country==='Nigeria'?docs.has(key):!!match&&key===match).map(([key,page,weights])=>({
    key,page,score:[...terms].reduce((sum,t)=>sum+(Object.hasOwn(weights,t)?weights[t]:0),0)
  })).filter(r=>r.score>0).sort((a,b)=>b.score-a.score);
}
export function workflow(p,register=[]){
  const steps=[];
  const add=(id,title,task,source,evidence)=>{
    const ref=register.find(r=>r.doc_id===source&&r.flag==='Unverified'&&r.jurisdiction==='Nigeria');
    const link=ref?[ref.authority+' · '+ref.title,ref.url]:links[source];
    steps.push({id,title,task,source,evidence,link});
  };
  if(p.country!=='Nigeria'){
    if(!Object.hasOwn(agencies,p.country)||p.product!=='device')return steps;
    add('scope','Confirm local classification','Send the intended use, model and manufacturer details to '+agencies[p.country][0]+'. Ask for the current device class, local representation and manufacturing or import pathway.',p.country,'Written classification and local checklist');
    if(p.country==='Ghana')add('ghana','Prepare a device file','Ask Ghana FDA how to present classification, manufacturer details, conformity evidence, labelling and any local representation. Confirm the current edition of the guidance.','device-gh','Ghana FDA dossier and checklist');
    if(p.country==='South Africa')add('establishment','Check establishment licensing','Describe manufacturing, distribution and import activities separately. Ask SAHPRA to confirm the establishment licence and device registration status for this activity.','device-za','SAHPRA establishment correspondence');
    add('local','Request an evidence review','Ask which safety and clinical evidence, site licences and ethics approvals apply before testing or marketing. Obtain the filing channel in writing.',p.country,'Local authority response');
    return steps;
  }
  if(p.product==='unknown'){
    add('scope','Establish jurisdiction','Describe the intended use, claims, materials and production site. Ask SON which standards and authorities apply before choosing a form.','standard','Product brief and written referral');
    return steps;
  }
  if(p.product==='device'){
    const prosthetic=p.focus==='prosthesis';
    add('classification','Confirm the device route',prosthetic?
      'Describe the limb, intended users, functional claims, power source and fitting method. Ask NAFDAC in writing about risk class, grouping and whether a custom-made pathway applies.':
      'Document intended use, target users, claims and variants. Ask NAFDAC for written classification, grouping and the current registration route.',
      'nafdac_registration_2025','Intended-use statement and written classification');
    add('safety','Build the safety file',prosthetic?
      'Map failure modes such as loss of grip, unexpected motion and skin injury to controls. Document mechanical load, durability, fit, skin-contact safety and safe failure testing.':
      'Map hazards to controls, acceptance criteria and bench results. Discuss the applicable electrical, mechanical, usability and material safety standards with a qualified assessor.',
      'nafdac_nonivd_conformity','Risk register and versioned verification reports');
    if(p.digital)add('software','Verify the smart functions','Trace sensor inputs, control logic, software versions, battery faults and update controls to tests. Document cybersecurity and safe fallback behaviour. Ask how embedded software is assessed.','nafdac_recognized_standards','Software traceability and fault-test results');
    add('clinical','Plan clinical validation',prosthetic?
      'Compare existing evidence with your exact claims. With a rehabilitation clinician, justify outcomes such as functional task success, comfort, device failures and adverse events. Ask whether new human evidence is necessary.':
      'Compare existing clinical evidence with each performance claim. Record evidence gaps, intended population, outcomes, comparator and safety monitoring with a qualified clinical lead.',
      'nafdac_nonivd_conformity','Clinical evaluation and evidence-gap report');
    add('ethics','Obtain clearance before human testing','Before recruiting or testing on people, confirm the investigation route with NAFDAC and the responsible ethics committee. Prepare the protocol, consent materials, site and investigator details, safety reporting and stopping rules. Wait for all required written approvals.','trial','Protocol and applicable ethics and regulator decisions');
    if(p.site!=='import')add('production','Prepare for production review','Document the manufacturing site, supplier controls, batch traceability, calibration, complaint process and release checks. Confirm facility licensing and inspection with NAFDAC and PCN.'+(p.site==='contract'?' Name both parties and document manufacturing responsibilities.':''),'nafdac_device_gmp_2024','Site quality file and inspection correspondence');
    if(p.site!=='import')add('standard','Check standards and certification','Ask SON which Nigerian standards and certification route, if any, apply alongside NAFDAC. Keep the written response.','son','SON applicability decision');
    if(p.radio==='yes')add('radio','Check the radio module','Ask NCC about type approval and accepted reports for the exact wireless module and final device.','ncc','NCC response');
    add('file','Request registration review','Check the current NAFDAC checklist for '+(p.site==='import'?'imported devices':'your manufacturing route')+'. Assemble the technical file, labels, instructions, evidence and site records. Confirm the submission channel, retain the reference and respond to queries. Wait for a written decision before marketing.','nafdac_registration_2025','Dossier index, submission reference and decision');
    add('monitor','Prepare follow-up','Assign responsibility for complaints, vigilance, corrective actions and renewal. Confirm reporting timelines with NAFDAC.','nafdac_device_surveillance','Surveillance and corrective action log');
    return steps;
  }
  if(p.product==='medicine'&&(p.clinical||p.site!=='import'))add('trial','Clarify the clinical evidence route','Ask NAFDAC which clinical evidence is applicable. Do not start any human study without the necessary ethics and regulatory approvals.','clinical','Clinical evidence assessment');
  for(const row of plan({...p,site:p.site||'own'})){
    if(!p.site&&['factory','inspection','mark','test','napams','queries'].includes(row.id))continue;
    add(row.id,row.stage,row.task,row.source,row.task.split('.')[0]);
  }
  return steps;
}
export function executeTool(text,previous,suggestion,register,pages){
  const result=interpret(text,previous,suggestion);
  if(!result.profile)return result;
  const p=result.profile,all=workflow(p,register);
  const term=text+' '+(p.product==='device'?'conformity performance safety registration ':'')+(p.digital?'software ':'')+(p.clinical?'clinical evaluation':'');
  const ranked=p.product==='device'?rankPages(term+' licensing',pages,register,p.country):[];
  for(const row of all){
    const match=ranked.find(r=>r.key===row.source);
    if(match&&row.link)row.page=match.page;
  }
  const focus=result.agency||suggestion.agency;
  const rows=focus&&p.country==='Nigeria'?all.filter(r=>r.link?.[0].split(' · ')[0]===focus):all;
  let selected=rows;
  if(p.country==='Nigeria'&&result.tool==='clinical'&&!/production|licens|regist/i.test(text))selected=rows.filter(r=>['clinical','ethics','trial','safety','software'].includes(r.id));
  else if(result.tool==='file')selected=rows.filter(r=>['file','queries','napams','classification','scope','local','import'].includes(r.id));
  else if(previous.product&&result.tool==='route'&&/software|battery|bluetooth|wireless|radio|inspection|factory|site|renewal|complaint/i.test(text)&&!/licens|steps|regist/i.test(text)){
    const matches=rows.filter(r=>text.toLowerCase().split(/\W+/).some(w=>w.length>4&&(r.task+' '+r.title).toLowerCase().includes(w)));
    if(matches.length)selected=matches;
  }
  if(result.tool==='letter'&&!focus&&p.country==='Nigeria')selected=all.filter(r=>r.link?.[0].startsWith(p.product==='device'||p.product==='medicine'?'NAFDAC':'SON'));
  return {...result,agency:focus,steps:all,selection:selected.map(r=>r.id)};
}
