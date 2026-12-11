import {test} from 'node:test';
import assert from 'node:assert/strict';
import {expressionParts,sameWording} from '../src/expression-parts.js';
const grounds=new Map([['G_auc',{name:'mentalizing residual AUC'}],['G_ot',{name:'oxytocin'}],['G_t',{name:'t tests'}]]);
test('whole-statement connections never absorb distinct word meanings',()=>{
 const text='This study tests both methods on healthy data';
 const relation={id:'link',label:'Earlier method',target:'M1',semantic_connection:{source_card:'M1',target_card:'R1',relation:'supports'}};
 const study={id:'study',label:'This study'},dataset={id:'data',label:'Healthy data',target:'M_data'};
 const row={expression:text,terms:[{text:'This study',local_refs:[study]},{text:'both methods',ground_ids:['G_auc','G_t']},{text:'healthy data',local_refs:[dataset]},{text,binding_role:'components',local_refs:[relation]}]};
 const before=structuredClone(row),result=expressionParts(row,grounds);
 assert.deepEqual(row,before);assert.equal(result.parts.map(p=>p.text).join(''),text);
 assert.deepEqual(result.statementRefs,[relation]);
 assert(!result.parts.some(p=>p.local_refs?.includes(study)));
 assert.deepEqual(result.parts.find(p=>p.text==='healthy data').local_refs,[dataset]);
 assert.deepEqual(result.parts.find(p=>p.text==='both methods').ground_ids,['G_auc','G_t']);
 assert(!result.parts.some(p=>p.local_refs?.includes(relation)));
});
test('mixed local and statement references retain local identity and deduplicate only the statement control',()=>{
 const local={id:'local',label:'the method',target:'M1'},link={id:'link',label:'the method',target:'M1',semantic_connection:{relation:'supports'}};
 const result=expressionParts({expression:'the method',terms:[{text:'the method',local_refs:[local,link]}],local_refs:[link,link]},grounds);
 assert.deepEqual(result.statementRefs,[link]);assert.deepEqual(result.parts[0].local_refs,[local]);assert.deepEqual(result.localRefs,[]);
 const singleton=expressionParts({expression:'the method',terms:[{text:'the method',local_ref:link}]},grounds);
 assert.deepEqual(singleton.statementRefs,[link]);assert.equal(singleton.parts[0].local_ref,undefined);
});
test('legacy whole-statement fallback stays internal and does not swallow precise links',()=>{
 const ref={id:'L1',label:'experiment',target:'M1'};
 const text='oxytocin experiment';
 const result=expressionParts({expression:text,terms:[{text,ground_id:'G_auc',binding_role:'components'},{text:'oxytocin',ground_id:'G_ot'},{text:'experiment',local_ref:ref}]},grounds);
 assert.equal(result.parts.map(p=>p.text).join(''),text);
 assert.deepEqual(new Set(result.parts.flatMap(p=>p.ground_ids||[p.ground_id]).filter(Boolean)),new Set(['G_ot']));
 assert(result.parts.some(p=>p.local_ref?.id==='L1'));
 assert(!result.parts.some(p=>p.binding_role==='components'));
 assert.equal(result.groundIds.length+result.localRefs.length,0);
});

test('exact mixed-popup regression shows only each Ground and keeps generic locals internal',()=>{
 const text='Earlier work fitted the pairwise model to fMRI';
 const authors={id:'authors',label:'Investigators'},model={id:'model',label:'Pairwise model'},fmri={id:'fmri',label:'fMRI measurements'};
 const row={expression:text,terms:[{text:'pairwise model',ground_ids:['G_auc'],local_refs:[model]},{text:'fMRI',ground_ids:['G_t'],local_refs:[fmri]},{text,binding_role:'components',local_refs:[authors]}]};
 const original=structuredClone(row),r=expressionParts(row,grounds);
 assert.deepEqual(row,original);assert.equal(r.parts.map(p=>p.text).join(''),text);
 assert.deepEqual(r.parts.filter(p=>p.ground_ids?.length).map(p=>[p.text,p.ground_ids,p.local_refs]),[['pairwise model',['G_auc'],[]],['fMRI',['G_t'],[]]]);
});

test('internal references cannot reappear via row-level fallback and notes are explicit',()=>{
 const ref={id:'L1',label:'oxytocin',target:'M1'};
 const row={expression:'oxytocin',terms:[{visibility:'internal',text:'',ground_ids:['G_ot'],local_refs:[ref]}],ground_ids:['G_ot'],local_refs:[ref]};
 const r=expressionParts(row,grounds);assert.deepEqual(r.parts,[{text:'oxytocin'}]);
 const note='Here the treatment was delivered before the task.';
 const n=expressionParts({expression:'oxytocin',terms:[{text:'oxytocin',ground_ids:['G_ot'],local_refs:[{id:'generic'}],local_note:note}]},grounds);
 assert.equal(n.parts[0].local_note,note);assert.deepEqual(n.parts[0].local_refs,[]);
});

test('partially overlapping aliases never become a multi-definition collection',()=>{
 const row={expression:'oxytocin experiment',terms:[{text:'oxytocin experiment',ground_id:'G_auc'},{text:'oxytocin',ground_id:'G_ot'}]};
 const r=expressionParts(row,grounds);
 assert.equal(r.parts.map(p=>p.text).join(''),row.expression);
 assert.deepEqual(r.parts.filter(p=>p.ground_id).map(p=>p.ground_id),['G_ot']);
 assert(!r.parts.some(p=>p.ground_ids?.length>1));
});
test('existing bound name becomes one inline link instead of duplicated text',()=>{
 const result=expressionParts({expression:'Mentalizing residual AUC',ground_ids:['G_auc','G_auc']},grounds);
 assert.deepEqual(result.parts,[{text:'Mentalizing residual AUC',ground_id:'G_auc',local_ref:undefined}]);assert.deepEqual(result.groundIds,[]);
});
test('local references link their existing wording and preserve unmatched definitions',()=>{
 const ref={id:'L1',label:'Experiment 1',target:'M1'};
 const result=expressionParts({expression:'Experiment · Experiment 1',local_refs:[ref,ref],ground_ids:['G_t']},grounds);
 assert.equal(result.parts[1].local_ref,ref);assert.deepEqual(result.localRefs,[]);assert.deepEqual(result.groundIds,['G_t']);
});
test('explicit aliases remain bound without inferring new aliases or word fragments',()=>{
 const a=expressionParts({expression:'this ability and oxytocin',terms:[{text:'this ability',ground_id:'G_auc'}],ground_ids:['G_auc','G_ot','G_t']},grounds);
 assert.deepEqual(a.parts.filter(p=>p.ground_id).map(p=>p.ground_id),['G_auc','G_ot']);assert.deepEqual(a.groundIds,['G_t']);
 const b=expressionParts({expression:'oxytocinergic',ground_ids:['G_ot']},grounds);assert.deepEqual(b.groundIds,['G_ot']);assert(!b.parts[0].ground_id);
});
test('heading deduplication accepts only the same wording',()=>{
 assert(sameWording('  Shared finding  ','shared finding'));assert(!sameWording('A increases B','B increases A'));
});

test('collection occurrence has one clickable phrase retaining every referent',()=>{
 const ref={id:'L1',label:'Experiment 1',target:'M1'};
 const r=expressionParts({expression:'both conditions',terms:[{text:'both conditions',ground_ids:['G_auc','G_ot'],local_refs:[ref]}],ground_ids:['G_auc','G_ot'],local_refs:[ref]},grounds);
 assert.equal(r.parts.length,1);assert.deepEqual(r.parts[0].ground_ids,['G_auc','G_ot']);assert.deepEqual(r.parts[0].local_refs,[ref]);assert.deepEqual(r.groundIds,[]);assert.deepEqual(r.localRefs,[]);
});
