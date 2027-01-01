import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {answer,coverage,draft,relevant,terms,validSynthesis} from './lab-core.mjs';

const hit={title:'Study in Nigeria',body:'The authors assessed access to phototherapy. A small sample was a limitation.',
  section:'Results',year:'2020',paper:'PMC123',ordinal:3,rights:'CC BY'};
const words=terms('What limitations?', 'Phototherapy in Nigeria');
assert.deepEqual(words,['limitations','phototherapy','nigeria']);
assert.deepEqual(relevant([hit,hit],words),[hit]);
assert.deepEqual(relevant([hit],['diabetes']),[]);
assert.match(answer([],words),/No supporting/);
assert.match(answer([hit],words),/phototherapy\.” \[1\]/);
const quote='The authors assessed access to phototherapy. [1]';
assert.equal(validSynthesis(quote,[hit]),quote);
for(const bad of [quote.replace('1','2'),quote.replace('access','91% access'),quote.replace('assessed access','claimed nationwide outcomes'),quote+'\nUnsupported'])assert.equal(validSynthesis(bad,[hit]),'');
assert.equal(validSynthesis('Access to phototherapy was assessed by the authors. [1]',[hit]),'');
assert.equal(validSynthesis('The authors assessed access to phototherapy. [1]',[{...hit,body:'Not true: '+hit.body}]),'');
const entries=[{id:'PMC123',title:hit.title,terms:'phototherapy newborn'},{id:'PMC456',title:'Phototherapy in Niger',terms:'health'}];
const map=coverage(entries,'phototherapy','Nigeria');
assert.equal(map.topicCount,2);
assert.deepEqual(map.ids,['PMC123']);
assert.throws(()=>draft(map,'Cohort study'));
map.hits=[hit];
for(const design of ['Cohort study','Cross-sectional study','Qualitative study','Scoping review']){
  const text=draft(map,design);
  assert.ok(text.includes(design)&&text.includes('PMC123/')&&text.includes('unvalidated'));
}
map.screening={PMC123:'background'};
assert.throws(()=>draft(map,'Scoping review'));
map.screening.PMC123='direct';
assert.match(draft(map,'Scoping review'),/Researcher marked direct/);
const html=readFileSync(new URL('lab.html',import.meta.url),'utf8');
const js=readFileSync(new URL('lab.js',import.meta.url),'utf8');
for(const [,id] of js.matchAll(/\$\('([^']+)'\)/g))assert.ok(html.includes('id="'+id+'"'),id);
assert.ok(!js.includes('innerHTML'));
console.log('Workspace analysis, grounding, draft and UI binding tests passed');

import {citation,matrix,transcript} from './lab-core.mjs';
const paper={id:'PMC778',title:'Regional care',domain:'maternal',year:'2026'};
const first=citation('Hello',paper,5);
assert.equal(first.end,9);
assert.equal(citation(first.value,paper,0).value.split('PMC778').length,2);
assert.equal(matrix([paper],['PMC778']).maternal[3].length,1);
assert.equal(matrix([paper],[]).maternal[3].length,0);
assert.ok(transcript([{question:'Question',text:'Extract',hits:[hit]}]).includes('PMC123'));
