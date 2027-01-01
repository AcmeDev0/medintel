import assert from 'node:assert/strict';
import handler,{orchestrate} from './api/registration.mjs';
import {assess,assessmentReport,readDossier} from '../../beta/assessment.mjs';
const input={question:'Assess my smart prosthesis dossier in Nigeria',profile:{},consent:true};
const calls=[];
const fake=async(agent,payload,finished)=>{
  calls.push(agent.name);
  const tool=agent.tools.find(t=>t.name==='prepare_documents'||t.name==='review_evidence');
  const args=tool.name==='prepare_documents'?{
    product:'device',country:'Nigeria',site:'unknown',agency:'any',focus:'prosthesis',digital:true,clinical:true,
    search:'prosthetics',reviewQuestions:['Which clinical endpoints should be assessed?']
  }:{checks:[
    {step:'safety',question:'Which grip tests cover a sensor fault?'},
    {step:'invalid',question:'Which irrelevant records are needed?'},
    {step:'clinical',question:'What about https://example.org?'}
  ]};
  await tool.runAsync({args,toolContext:{}});
  assert.ok(finished());
};
const result=await orchestrate(input,fake);
assert.deepEqual(calls,['medintel_regulatory','medintel_evidence_reviewer']);
assert.deepEqual(result.checks.map(c=>c.step),['safety']);
const partial=await orchestrate(input,async(...args)=>{
  if(args[0].name==='medintel_evidence_reviewer')throw Error('quota');
  await fake(...args);
});
assert.deepEqual(partial.selection,result.selection);
assert.equal(partial.checks,undefined);
await assert.rejects(orchestrate({...input,document:'private'},fake));
const text='Secret-77\nRisk management file\nVerification pending\nFirmware version and fault test';
const file=new File([text],'private.txt');
const report=assess(result,await readDossier([file],''));
const safety=report.findings.find(f=>f.id==='safety');
assert.equal(safety.status,'Check wording');
assert.deepEqual(safety.refs,['Record 1, line 2','Record 1, line 3']);
assert.equal(report.findings.find(f=>f.id==='software').status,'Possible match');
assert.equal(report.findings.find(f=>f.id==='ethics').status,'Not found');
assert.ok(!/Secret-77|private.txt/.test(assessmentReport(result,report)));
for(const files of [[new File(['%PDF-test'],'fake.txt')],[new File(['\x00'],'test.md')],[new File(['x'],'foo.html')],Array(7).fill(file),[new File(['x'.repeat(750001)],'big.txt')]])
  await assert.rejects(readDossier(files,''));
for(const body of [{...input,consent:false},{...input,profile:{dossier:text}},{...input,files:[file]}]){
  let code;
  await handler({body,method:'POST',headers:{origin:'https://medintel.dev','content-type':'application/json'}},
    {setHeader(){},status(n){code=n;return this},json(){}});
  assert.equal(code,400);
}
console.log('Two-stage routing, reviewer constraints, fallback and dossier isolation passed');
