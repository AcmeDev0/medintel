import {plan,products,sources} from './routes.mjs';

// A basic warning filter, not a de-identification service.
export function privateQuestion(value){
  return /@|https?:\/\/|(?:\d[ .()-]?){7,}|patient[\s_-]*(?:name|id|number)|medical record|date of birth|phone number|\b(?:dob|mrn|nin|bvn)\s*[:#-]/i.test(value);
}
const agencies={
  Tanzania:['TMDA','https://www.tmda.go.tz/pages/procedures-for-market-authorization-1'],
  Ghana:['Ghana FDA','https://fdaghana.gov.gh/services-2/product-registration/medical-devices-registration/'],
  Kenya:['Pharmacy and Poisons Board','https://ppb.go.ke/'],
  'South Africa':['SAHPRA','https://www.sahpra.org.za/medical-devices/']
};
const links={
  ...sources,
  herbalRegistration:['NAFDAC · Herbal medicines registration','https://www.nafdac.gov.ng/wp-content/uploads/Files/Resources/Regulations/All_Regulations/Herbal-Medicines-and-Related-Products-Registration-2019.pdf'],
  herbalLabel:['NAFDAC · Herbal product labelling','https://www.nafdac.gov.ng/wp-content/uploads/Files/Resources/Regulations/HERBAL_REGULATIONS/Herbal-Medicine-and-Related-Products-Labelling-Regulations-2019.pdf'],
  "class-za":["SAHPRA · Device classification (2025)", "https://www.sahpra.org.za/wp-content/uploads/2025/03/SAHPGL-MD-04_v5-Guideline-for-Classification-of-MD-and-IVDs.pdf"],
  "device-tz":["TMDA · Device marketing authorisation (2024)", "https://www.tmda.go.tz/uploads/publications/en-1797585184-COMPENDIUM%20OF%20GUIDELINES%20FOR%20MARKETING%20AUTHORIZATION%20OF%20MEDICAL%20DEVICES%2C.pdf"],
  "medicine-tz":["TMDA · Regulatory reliance for human medicines (2025)", "https://www.tmda.go.tz/uploads/publications/en-1797577578-22_The%20Guidelines%20on%20Regulatory%20Reliance%20for%20Marketing%20Authorisation%20of%20Human%20Medicinal%20Products%20July%2C%202025.pdf"],
  "medicine-gh":["Ghana FDA · Allopathic drug registration (2024)", "https://fdaghana.gov.gh/wp-content/uploads/2024/09/GUIDELINES-ON-REGISTRATION-OF-ALLOPATHIC-DRUGS.pdf"],
  "small-gh":["Ghana FDA · Small-scale manufacture (2024)", "https://fdaghana.gov.gh/wp-content/uploads/2024/09/GUIDELINES-ON-REGISTRATION-OF-ALLOPATHIC-MEDICINES-CONSIDERED-FOR-SMALL-SCALE-MANUFACTURE-I.pdf"],
  "medicine-ng":["NAFDAC · Locally manufactured medicines", "https://nafdac.gov.ng/wp-content/uploads/Files/Resources/Guidelines/DR_And_R_Guidelines/Guidelines-for-Registration-of-Drug-Products-Made-in-Nigeria-Human-and-Veterinary.pdf"],
  "mancap":["SON · Local product certification", "https://son.gov.ng/mancapservice/"],
  trial:['NAFDAC · Clinical trial application','https://nafdac.gov.ng/wp-content/uploads/Files/Resources/Guidelines/Clinical_Guidelines_2024/Guidelines-for-Clinical-Trial-Application-in-Nigeria.pdf'],
  clinical:['NAFDAC · Clinical trial guidance','https://nafdac.gov.ng/drugs/clinical-trial-guidelines/'],
  'device-gh':['Ghana FDA · Device registration','https://fdaghana.gov.gh/wp-content/uploads/2024/02/GUIDELINES-FOR-THE-REGISTRATION-OF-MEDICAL-DEVICES.pdf'],
  'device-za':['SAHPRA · Establishment licensing','https://www.sahpra.org.za/wp-content/uploads/2023/02/SAHPGL-MD-07_v4-Guideline-on-Questions-and-Answers-Licensing-of-Medical-Device-Establishments.pdf'],
  ...agencies
};
const oximetry=/\b(?:pulse[ -]?)?oximeters?\b|\bpulse[ -]oximetry\b/i;
const herbal=/\b(?:herbal|herb-based|botanical)\b/i;
const disease=/\b(?:malaria|antimalarial|anti-malaria|diabetes|cancer|hypertension|tuberculosis)\b/i;
function medicalApp(q){
  return /\bsamd\b/i.test(q)||(
    /\b(ai|app|application|software|algorithm|model)\b/i.test(q)&&
    /\b(x[ ‑–-]?rays?|cxr|radiographs?|mri|medical imag(?:e|ing)|diagnos(?:is|es|e|tic|ing)|detect(?:s|ing)? (?:pneumonia|cancer|tuberculosis))\b/i.test(q));
}
const deviceTerms=/\b(prosthe(?:tic\w*|ses|sis)|orthos[ie]s|artificial (?:limb|hand|leg)|wheelchairs?|pacemakers?|implants?|ventilators?|infusion pumps?|medical (?:devices?|software)|diagnostic (?:kits?|software)|phototherapy|thermometers?|biosensors?|blood pressure monitors?|glucometers?)\b/i;
export function family(q){
  const entries={device:deviceTerms,medicine:/\b(pharmaceuticals?|medicines?|tablets?|medicinal|drug[s]?|capsules?|syrup|inhalers?)\b/i,
    food:/\b(food|biscuits?|bread|juice|cereal|snacks?|spices?|yoghurt|milk|flour|garri)\b/i,
    cosmetic:/\b(cosmetics?|shampoo|lotion|skin cream|perfume|body cream|moisturiser)\b/i,
    water:/\b(?:drinking|bottled|sachet|packaged|pure) water\b/i,telecom:/\b(telecom|routers?|modems?)\b/i,
    electrical:/\b(appliances?|electric fans?|kettles?|inverters?)\b/i,building:/\b(cement|bricks?|building materials?)\b/i,
    textile:/\b(textiles?|shoes|footwear|fabric|clothing)\b/i,household:/\b(detergents?|cleaners?|household goods|chemicals?)\b/i};
  const hits=new Set(Object.keys(entries).filter(k=>entries[k].test(q)));
  if(medicalApp(q)||oximetry.test(q))hits.add('device');
  if(herbal.test(q)&&(/\b(teas?|remedies|remedy|supplements?|preparations?)\b/i.test(q)||disease.test(q)))hits.add('medicine');
  return [...hits];
}
export function intent(q){
  if(/\b(write|draft|letter|enquiry|correspondence|email)\b/i.test(q))return 'letter';
  if(/\b(cost|price|fees?|pay|duration|timeline|how long|how much)\b/i.test(q))return 'cost';
  if(/\b(studies|research papers?|papers?|literature|publications?)\b/i.test(q))return 'studies';
  if(/\b(dossier|assess my evidence|review my documents)\b/i.test(q))return 'documents';
  if(/\b(clinical|validation|human testing|ethics|trial)\b/i.test(q))return 'clinical';
  if(/^(please )?file (my|our|this|a|the)\b/i.test(q.trim()))return 'file';
  if(/\b(document\w*|evidence|files?|records?|reports?|paperwork|checklist|gaps?|dossier)\b/i.test(q))return 'documents';
  if(/\b(submit|filing|send|approve|certify|upload)\b/i.test(q))return 'file';
  return 'route';
}
// Match named countries before falling back to the default market.
const marketsByName=new Map();
const names=new Intl.DisplayNames(['en'],{type:'region',fallback:'none'});
for(const code of 'AD AE AF AG AI AL AM AO AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BM BN BO BQ BR BS BT BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GT GU GW GY HK HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW'.split(' ')){
  const name=names.of(code);
  if(name)marketsByName.set(name.toLowerCase(),name);
}
for(const alias of ['uk','usa','united states of america','ivory coast','cape verde','congo','swaziland','turkey','drc','uae'])marketsByName.set(alias,'Other');
const marketPattern=new RegExp('\\b(?:'+[...marketsByName.keys()].sort((a,b)=>b.length-a.length).map(n=>n.replace(/[^a-z0-9 ]/g,'\\$&')).join('|')+')\\b','g');
export function interpret(text,previous={},suggestion={}){
  const q=text.toLowerCase(),hits=family(q);
  if(hits.length>1)return {question:'Are these separate products or a combination? Describe the main intended use so the authority can confirm classification.'};
  const markets=new Set(q.match(marketPattern));
  if(markets.size>1)return {question:'Which single market should we prepare first? Each country needs its own review.'};
  const market=[...markets][0];
  const named=marketsByName.get(market);
  const country=market?(named==='Nigeria'||Object.hasOwn(agencies,named)?named:'Other'):suggestion.country||previous.country||'Nigeria';
  const product=hits[0]||(Object.hasOwn(products,suggestion.product)&&suggestion.product!=='unknown'?suggestion.product:previous.product)||'unknown';
  const focus=oximetry.test(q)?'oximeter':medicalApp(q)?'samd':/prosthe|artificial (hand|leg|limb)/.test(q)?'prosthesis':undefined;
  const reset=(focus&&focus!==previous.focus)||previous.product!==product||previous.country&&previous.country!==country;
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
  if(product==='device'&&focus)p.focus=focus;
  else if(product==='device'&&!p.focus&&suggestion.focus==='prosthesis')p.focus='prosthesis';
  if(p.focus==='samd')p.digital=true;
  if(product==='medicine'&&herbal.test(q))p.herbal=true;
  if(p.herbal&&disease.test(q))p.diseaseClaim=true;
  if(suggestion.digital||/smart|software|myoelectric|sensor|powered|firmware/.test(q))p.digital=true;
  if(/custom.made|patient.specific/.test(q))p.custom=true;
  if(suggestion.clinical||/clinical|trial|human test/.test(q))p.clinical=true;
  let tool=intent(q);
  if(tool==='route'&&suggestion.tool)tool=suggestion.tool;
  const agency=q.match(/\b(nafdac|son|cac|nesrea|pcn|ncc|nepza)\b/)?.[0].toUpperCase();
  const question=product==='unknown'?'What is its intended use, who will use it and in which country?':
    p.focus==='samd'?'What clinical decision would the software inform, and who uses the output?':
    p.herbal?'What ingredients, intended use and exact wording appear on the label?':
    !p.site?'Will you use your own factory, a contract manufacturer or import the finished product?':'';
  return {profile:p,tool,agency,question};
}

export function rankPages(text,pages,register,country='Nigeria'){
  const terms=new Set(text.toLowerCase().match(/[a-z]{4,}/g)||[]);
  const docs=new Map(register.filter(r=>r.flag==='Unverified'&&r.jurisdiction==='Nigeria').map(r=>[r.doc_id,r]));
  const match={'Ghana':['device-gh','medicine-gh','small-gh'],'South Africa':['device-za','class-za'],Tanzania:['device-tz','medicine-tz']}[country];
  return pages.filter(([key])=>country==='Nigeria'?docs.has(key):Array.isArray(match)&&match.includes(key)).map(([key,page,weights])=>({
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
  if(p.country!=='Nigeria'&&p.herbal)return steps;
  if(p.country!=='Nigeria'){
    if(p.product==='medicine'&&['Ghana','Tanzania'].includes(p.country)){
      const gh=p.country==='Ghana',src=gh?'medicine-gh':'medicine-tz';
      add('scope','Confirm eligibility',gh?'Ask Ghana FDA whether the allopathic drug route applies and who can apply.':'Ask TMDA which authorisation route applies. This reference covers reliance only. Confirm eligibility and territorial scope before using it.',src,'Written route and applicant confirmation');
      if(gh&&p.site!=='import')add('scale','Check manufacturing scale','Ask Ghana FDA whether your manufacturing scale and dosage form are eligible for the small-scale route.','small-gh','Written manufacturing scope');
      add('dossier','Map the evidence','Ask for the current dossier checklist. Map quality, safety and efficacy records to the requested format and flag missing material for a pharmacist.',src,'Dossier index and quality review');
      add('local','Confirm filing instructions','Request the current submission channel and a written decision before marketing.',src,'Authority correspondence');
      return steps;
    }
    if(!Object.hasOwn(agencies,p.country)||p.product!=='device')return steps;
    if(p.country==='Tanzania')add('device','Prepare a device brief','Ask TMDA to confirm the applicable territory, device category and evidence checklist. Include the model, intended purpose, labelling and performance reports.','device-tz','Device description and performance evidence');
    if(p.country==='South Africa')add('classification','Review device classification','Check the intended use, duration of contact and device function against the SAHPRA classification rules. Seek written confirmation.','class-za','Classification rationale');
    add('scope','Confirm local classification','Send the intended use, model and manufacturer details to '+agencies[p.country][0]+'. Ask for the current device class, local representation and manufacturing or import pathway.',p.country,'Written classification and local checklist');
    if(p.country==='Ghana')add('ghana','Prepare a device file','Ask Ghana FDA how to present classification, manufacturer details, conformity evidence, labelling and any local representation. Confirm the current edition of the guidance.','device-gh','Ghana FDA dossier and checklist');
    if(p.country==='South Africa')add('establishment','Check establishment licensing','Describe manufacturing, distribution and import activities separately. Ask SAHPRA to confirm the establishment licence and device registration status for this activity.','device-za','SAHPRA establishment correspondence');
    add('local','Request an evidence review','Ask which safety and clinical evidence, site licences and ethics approvals apply before testing or marketing. Obtain the filing channel in writing.',p.country,'Local authority response');
    return steps;
  }
  if(p.herbal){
    add('classification','Confirm the herbal product route','Ask NAFDAC to classify the formulation and intended use before choosing a food or herbal medicine pathway. Request the current checklist for your supply route.','herbalRegistration','Ingredient list, intended use and written classification');
    add('claims','Review label claims','Send the proposed label, promotional claims and supporting evidence to NAFDAC for review. Withhold disease claims pending written confirmation.','herbalLabel','Label draft and claim evidence');
    return steps;
  }
  if(p.focus==='samd'){
    add('classification','Check software scope','Ask NAFDAC whether the intended clinical use falls under Software as a Medical Device (SaMD). Describe the input, output, users and effect on clinical decisions. Distinguish image storage from diagnostic interpretation.','nafdac_samd_2024','Intended use and written scope decision');
    add('software','Identify the release','Record the model and software version, data provenance, known limitations, cybersecurity and change controls.','nafdac_samd_2024','Versioned software and risk file');
    add('clinical','Review performance','Prepare independent validation results for the intended population and setting. Document false positives, missed cases and clinician oversight. Ask NAFDAC what further evidence is needed.','nafdac_samd_2024','Clinical performance evaluation');
    add('file','Confirm the submission route','Obtain the current checklist and submission channel from NAFDAC before filing.','nafdac_samd_2024','Checklist and correspondence');
    return steps;
  }
  if(p.product==='unknown')return steps;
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
    if(row.id==='dossier'&&p.product==='medicine')row.source='medicine-ng';
    if(row.id==='applicability')row.source='mancap';
    if(!p.site&&['factory','inspection','mark','test','napams','queries'].includes(row.id))continue;
    add(row.id,row.stage,row.task,row.source,row.task.split('.')[0]);
  }
  return steps;
}
// Hand-curated reading leads for web pages. No PDF page or verification status implied.
const nigeriaBriefs=[
  ['son',/mancap|inspections?|laborator|factory|tests?|certification/i,
    'Ask the SON state office whether an on-site test is enough, which laboratory reports it accepts and how to schedule inspections.'],
  ['mancap',/standards?|mancap|certification|local production/i,
    'Identify the Nigerian Industrial Standard for this locally manufactured product. Confirm its edition and the scope of certification with SON.'],
  ['nesrea',/permit|environment|waste|emission|effluent/i,
    'Describe the facility and its operations. Ask NESREA which permits apply, how fees are assessed and when renewal is due.']
];
export function executeTool(text,previous,suggestion,register,pages){
  const result=interpret(text,previous,suggestion);
  if(!result.profile)return result;
  const p=result.profile,all=workflow(p,register);
  const term=text+' '+(p.product==='device'?'conformity performance safety registration ':'')+(p.digital?'software ':'')+(p.clinical?'clinical evaluation':'');
  const ranked=all.length?rankPages(term+' licensing',pages,register,p.country):[];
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
  const reading=[];
  if(p.country==='Nigeria'&&p.site!=='import'&&p.product!=='unknown'&&!p.herbal&&p.focus!=='samd'){
    for(const [source,pattern,note] of nigeriaBriefs){
      if(pattern.test(text)&&(!focus||links[source][0].startsWith(focus+' · ')))
        reading.push({source,note,link:links[source]});
    }
  }
  const eligible=new Set(all.map(r=>r.source));
  if(p.product==='device'&&p.country==='Nigeria'&&p.focus!=='samd'){
    for(const id of ['nafdac_grouping_2025','nafdac_renewal_2025','nafdac_variations','nafdac_reliance_2025','nafdac_imdrf_toc_transition'])eligible.add(id);
    if(p.digital)eligible.add('nafdac_samd_2024');
  }
  for(const {key,page} of rankPages(text,pages,register,p.country)){
    if(reading.length>=3)break;
    if(!eligible.has(key)||reading.some(r=>r.source===key))continue;
    const rec=register.find(r=>r.doc_id===key);
    const link=rec?[rec.authority+' · '+rec.title,rec.url]:links[key];
    if(link&&(!focus||link[0].startsWith(focus+' · ')))reading.push({source:key,page,link});
    if(reading.length===3)break;
  }
  if(p.herbal&&p.country==='Nigeria'&&!selected.length&&!focus)selected=all;
  return {...result,agency:focus,steps:all,selection:selected.map(r=>r.id),reading};
}
