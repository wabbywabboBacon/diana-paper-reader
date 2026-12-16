import test from 'node:test';
import assert from 'node:assert/strict';
import {detailReading,projectCardDetails} from '../src/detail-reading.js';
import {prepareCardDetails,selectableDetailIds} from '../src/detail-presentation.js';
import {validateStatements} from '../src/statements.js';
import {omitHeading} from '../src/reading-ownership.js';

function example(){
 const refs=['a','b','c'].map(id=>['P',id]);
 const rows=refs.map((ref,i)=>({type:'finding',a:'condition '+i,op:'equals',b:'30',refs:[ref]}));
 const children=rows.map(({refs,...v2},i)=>({id:'unit'+i,label:v2.a,rows:[{
  id:'row'+i,expression:v2.a,semantic_refs:refs,v2,assertion:'prior_evidence'
 }]}));
 const connections=[1,2].map(i=>({source:'unit'+i,target:'unit0',relation:'supports'}));
 return {id:'C',details:[{id:'G',label:'Observations',semantic_group:{id:'G'},children,connections}],
   semantic_refs:refs,detail_semantic_refs:refs,v2:{condition:'',type:'finding',rows:[rows[0]]},
   detail_plan:{onFront:[],groups:[{title:'Earlier evidence',rows,supported:true,parallel:true}]}};
}
const raw=card=>({cards:[card],statement_grammar:2,diana_version:2});
test('support nesting consumes only the displayed arrows and preserves raw edges',()=>{
 const c=example();validateStatements(raw(c));
 const out=detailReading(prepareCardDetails(c,new Map()));
 assert.equal(out.detail_projection.connections.length,0);
 assert.equal(c.details[0].connections.length,2);
 assert.equal(out.details[0].rows.length,3);
 assert.equal(out.detail_projection.aliases.get('unit2'),'purpose:0:2');
 delete c.detail_plan.groups[0].supported;
 const flat=detailReading(prepareCardDetails(c,new Map()));
 assert(selectableDetailIds(flat.detail_projection).has('purpose:0:2'));
});
test('incomplete plans and unequal parallel observations fail validation',()=>{
 const c=example();
 c.detail_plan.groups[0].rows[2].qual='other condition';
 assert.throws(()=>validateStatements(raw(c)),/different parallel/);
 c.detail_plan.groups[0].rows.pop();
 delete c.detail_plan.groups[0].parallel;
 assert.throws(()=>validateStatements(raw(c)),/incomplete/);
});

test('parallel shared wording needs identical actual Ground bindings',()=>{
 const c=example(),group=c.detail_plan.groups[0];
 const map={...raw(c),grounds:[{ground_id:'G1'},{ground_id:'G2'}]};
 group.rows[1].links={'30':'G1'};
 group.rows[2].links={'30':'G2'};
 validateStatements(map);
 const show=()=>projectCardDetails(c,new Map()).details[0];
 assert.equal(show().parallel,false);
 assert.deepEqual(show().rows.slice(1).map(r=>r.terms[0].ground_id),['G1','G2']);
 group.rows[2].links={'30':'G1'};
 assert.equal(show().parallel,true);
 // Inherited links also participate when the authored row has no override.
 delete group.rows[2].links;
 c.details[0].children[2].rows[0].terms=[{text:'30',ground_ids:['G2']}];
 assert.equal(show().parallel,false);
 assert.equal(group.parallel,true);
});

test('reader and compiler reject whitespace-only heading even on one row',()=>{
 const c=example();
 c.detail_plan.groups=c.detail_plan.groups[0].rows.map(row=>({title:' ',rows:[row]}));
 assert.throws(()=>validateStatements(raw(c)),/invalid group/);
 for(const group of c.detail_plan.groups)group.title='';
 validateStatements(raw(c));
});

test('automatic front ownership preserves the attached equation and statistics',()=>{
 const c=example(),eq={story_id:'formula',step_id:'one'};
 delete c.detail_plan;
 const item=c.details[0].children[0].rows[0];
 item.semantic_expression={predicate:'observed'};
 item.equation_refs=[eq];
 item.reading_groups=[{id:'values',label:'Value or extent',rows:[{id:'p',expression:'p = 0.02'}]}];
 c.retained_front_refs=item.semantic_refs;
 c.detail_headings={values:'Statistics'};
 const projected=projectCardDetails(c,new Map()).details[0].children[0];
 assert.equal(projected.frontOnly,true);
 assert.deepEqual(projected.rows[0].equation_refs,[eq]);
 assert.equal(projected.rows[0].reading_groups[0].label,'Statistics');
 assert.equal(item.reading_groups[0].label,'Value or extent');
});
test('heading uses earlier evidence only for a uniform group and honors an explicit purpose',()=>{
 const c=example();delete c.detail_plan;
 const show=()=>detailReading(prepareCardDetails(c,new Map())).details[0].label;
 assert.equal(show(),'Earlier work · Observations');
 c.details[0].children[0].rows[0].assertion='observed';
 assert.equal(show(),'Observations');
 c.detail_headings={G:'Comparison with earlier work'};
 assert.equal(show(),'Comparison with earlier work');
});

test('a shared scope stays separate from the purpose and row-local conditions',()=>{
 const c=example(),g=c.detail_plan.groups[0];
 delete g.parallel;delete g.supported;
 g.title='Method';g.scope='At each temperature';g.arrangement='sequence';
 g.rows[1].condition='After initialization';
 validateStatements(raw(c));
 const [out]=detailReading(prepareCardDetails(c,new Map())).details;
 assert.equal(out.label,'Method');assert.equal(out.scope,g.scope);
 assert.equal(out.rows[1].v2.condition,g.rows[1].condition);
 assert.equal(out.arrangement,'sequence');
 g.scope='';assert.throws(()=>validateStatements(raw(c)),/scope/);
 delete g.scope;g.arrangement='unranked';assert.throws(()=>validateStatements(raw(c)),/arrangement/);
});

test('explicitly retained shared heading survives paragraph splitting',()=>{
 const c=example();delete c.detail_plan;
 const g=c.details[0];g.semantic_group.label=g.label;g.semantic_refs=[['P','G']];
 delete g.connections;g.children[0].rows[0].assertion='observed';
 const model={cards:new Map([['C',c],['D',{...c,id:'D'}]])};
 const project=()=>detailReading(prepareCardDetails(c,new Map()));
 assert(omitHeading(project().details[0],model,c));
 c.detail_headings={G:g.label};
 assert(!omitHeading(project().details[0],model,c));
});
