// Decision support for preparation only. Never infer approval from a completed task.
export const version='NG-2026-12-29.2';
export const products={
  unknown:'Unsure or mixed use',food:'Packaged food',water:'Packaged water',
  cosmetic:'Cosmetic or personal care',medicine:'Human medicine',device:'Medical device',
  telecom:'Communications equipment',electrical:'Electrical appliance',building:'Building material',textile:'Textiles or footwear',
  household:'Household goods or chemicals'
};
const guidelines='https://www.nafdac.gov.ng/wp-content/uploads/Files/Resources/Guidelines/';
export const sources={
  pcn:['PCN · Pharmaceutical premises','https://pcn.gov.ng/wp-content/uploads/2025/05/Guidelines-for-Inspection-of-Pharmaceutical-Premises-January-2025.pdf'],
  ncc:['NCC · Equipment type approval','https://www.ncc.gov.ng/industry/numbering-type-approval/type-approval'],
  nepza:['NEPZA · Free zone licences','https://nepza.gov.ng/faq-2/'],
  cac:['CAC · Company registration','https://cac.gov.ng/services/company-registration'],
  imports:['SON · Import guidance','https://son.gov.ng/faqs/'],
  son:['SON · MANCAP guidance','https://son.gov.ng/mancap-faq/'],
  standard:['SON · Standards catalogue','https://nnsdp.son.gov.ng/'],
  nafdac:['NAFDAC · NAPAMS user guide','https://registration.nafdac.gov.ng/assets/NAPAMSHelpDocument.pdf'],
  portal:['NAFDAC · Registration portal','https://registration.nafdac.gov.ng/'],
  food:['NAFDAC · Local food and water guidance',guidelines+'FOOD_GUIDELINES/Guidelines-for-Registration-of-Food-Products-and-Packaged-Water-Made-in-Nigeria.pdf'],
  cosmetic:['NAFDAC · Cosmetics regulations','https://www.nafdac.gov.ng/wp-content/uploads/2024/02/Cosmetics-Products-Registration-Regulations-2023.pdf'],
  device:['NAFDAC · Medical devices',guidelines+'DR_And_R_Guidelines/Guidelines-for-Registration-of-Medical-Devices-in-Nigeria.pdf'],
  nesrea:['NESREA · Environmental permits','https://nesrea.gov.ng/permits/']
};
export function plan({product,site,claims,son,radio,zone}){
  if(!Object.hasOwn(products,product)||!['own','contract','import'].includes(site))return [];
  const rows=[];
  function add(id,stage,task,source){rows.push({id,stage,task,source})}
  const scope='Confirm jurisdiction',file='Prepare evidence',apply='Follow up with the authority';
  if(site==='import'){
    add('import',scope,'Imported finished products are outside this planner. Ask SON about import controls and the relevant regulator about product registration.','imports');
    return rows;
  }
  add('entity',scope,'Verify the legal entity, registered address and company documents. Check which business structure the product regulator accepts.','cac');
  if(site==='contract')add('contract',scope,'Identify the brand owner and actual factory. Ask who should apply and which manufacturing agreement and site records are needed.','son');
  const unclear=['unknown','household'].includes(product)||claims!=='no';
  const regulated=['food','water','cosmetic','medicine','device'].includes(product);
  add('standard',scope,'Describe the intended use, model, materials and claims. Ask SON which Nigerian Industrial Standard and edition, if any, cover this product.','standard');
  add('applicability',scope,'Get a written answer from SON on whether MANCAP applies to this locally made product. Keep the reference, especially where another agency is involved.','son');
  if(unclear||regulated)add('classification',scope,'Confirm the exact product class, claims and local registration path with NAFDAC. Resolve any overlap with SON before paying or filing.','nafdac');
  add('environment',scope,'List factory emissions, effluent and waste. Check applicable environmental permits with NESREA and ask about state and local requirements.','nesrea');
  if(product==='medicine')add('premises',scope,'Check the factory registration and premises inspection route with the Pharmacy Council of Nigeria. Confirm responsible pharmacist records.','pcn');
  if(product==='telecom'||radio==='yes')add('radio',scope,'Ask NCC whether the equipment or radio module needs type approval. Confirm model identification and accepted test reports.','ncc');
  if(zone==='yes')add('zone',scope,'Confirm the free zone operator and competent authority. Ask whether an enterprise licence and domestic market permissions are needed.','nepza');
  if(son==='yes'){
    add('factory',file,'Ask the SON state office for the current MANCAP form, official fees and inspection arrangements. Assemble company evidence and receipts.','son');
    add('test',file,'Compare test coverage with the applicable standard. Confirm whether on-site results suffice or an additional laboratory report is needed.','son');
    add('inspection',apply,'Coordinate quarterly factory inspections with SON. Its FAQ describes at least two. Track corrective actions and obtain written closure.','son');
    add('mark',apply,'Verify the certificate, approved mark, scope and surveillance arrangements with SON before using any mark.','son');
  }
  if(regulated){
    const [task,source]={
      food:['Check current food facility inspection evidence, ingredient list, label and pack sizes against the local checklist.','food'],
      water:['Confirm the packaged water facility inspection route, water quality evidence, label and packaging checklist.','food'],
      cosmetic:['Review cosmetic claims and labels. Request the current local manufacturing and ingredient documentation checklist.','cosmetic'],
      device:['Document intended purpose and proposed device class. Ask which technical, safety, performance and quality evidence applies.','device'],
      medicine:['Request the current local human medicine dossier and premises requirements from NAFDAC and a qualified pharmaceutical specialist.','nafdac']
    }[product];
    add('dossier',file,task,source);
    add('napams',file,'After classification, confirm the local source and category in NAPAMS. Check each product variant, supporting documents and current invoice before submission.','nafdac');
    add('queries',apply,'Use the official portal for filing. Retain the reference and track any inspection, sample request, correction, response deadline and written decision.','portal');
  }
  const order=[scope,file,apply];
  return rows.sort((a,b)=>order.indexOf(a.stage)-order.indexOf(b.stage));
}
export function report(profile,done,tracking={}){
  const tasks=plan(profile);
  return ['MedIntel | Nigeria manufacturing preparation', version,products[profile.product],
    'Site: '+profile.site+' | Health claims: '+profile.claims+' | MANCAP applicability reported by user: '+profile.son,
    'Planning only. Confirm current rules with each authority. A tick records a preparation task, never approval.',
    'Communications equipment: '+(profile.radio||'unsure')+' | Free zone: '+(profile.zone||'unsure'),
    'Follow-up stage: '+(tracking.stage||'Preparation')+' | Next check: '+(tracking.date||'Unscheduled'),
    ...tasks.map(r=>'\n'+r.stage+'\n['+(done.includes(r.id)?'x':' ')+'] '+r.task+'\n'+sources[r.source].join(' — ')+'\nOwner / due date / reference: ____________________')].join('\n');
}
