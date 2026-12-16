import test from 'node:test';
import assert from 'node:assert/strict';

test('reviewed hidden equation access moves to its retained owner without mutating raw data',()=>{
 const ref={story_id:'story',step_id:'sum'};
 const card={id:'C',semantic_front:'Combined activity',front_terms:[],details:[{id:'G',label:'Steps',rows:[{id:'R',expression:'Sum',equation_refs:[ref]}],children:[]}],
  display_coverage:[{hidden_id:'G',target_id:'front',kind:'parent_statement'}]};
 const before=structuredClone(card),prepared=prepareCardDetails(card,new Map());
 assert.deepEqual(card,before);assert.deepEqual(prepared.equation_refs,[ref]);assert.deepEqual(prepared.details,[]);
});

test('equation-bearing object rows survive ordinary term deduplication',()=>{
 const ref={story_id:'story',step_id:'sum'};
 const card={id:'C',semantic_front:'Activity',front_terms:[{text:'Activity',ground_id:'G1'}],details:[{id:'objects',label:'Objects',rows:[{id:'R',expression:'Activity',ground_ids:['G1'],equation_refs:[ref]}]}]};
 const prepared=prepareCardDetails(card,new Map());
 assert.deepEqual(prepared.details[0].rows[0].equation_refs,[ref]);
});

test('top-level and nested equation-bearing object groups preserve their group controls',()=>{
 const ref={story_id:'s',step_id:'one'},object={id:'g',label:'Objects',equation_refs:[ref],rows:[{id:'r',expression:'Operand'}],children:[]};
 for(const details of [[object],[{id:'outer',label:'Method',rows:[],children:[object]}]]){
  const card={id:'c',semantic_front:'Method',details},prepared=prepareCardDetails(card,new Map());
  const group=prepared.details[0].id==='g'?prepared.details[0]:prepared.details[0].children[0];
  assert.equal(group.id,'g');assert.equal(group.label,'Details');assert.deepEqual(group.equation_refs,[ref]);
 }
});

test('equation-only group remains accessible when its last row is covered elsewhere',()=>{
 const ref={story_id:'s',step_id:'one'};
 const card={id:'c',semantic_front:'Same input',details:[{id:'g',label:'Calculation',equation_refs:[ref],rows:[{id:'r',expression:'Same input'}]}],display_coverage:[{hidden_id:'r',target_id:'front',kind:'same_fact'}]};
 const prepared=prepareCardDetails(card,new Map());assert.equal(prepared.details.length,1);assert.deepEqual(prepared.details[0].equation_refs,[ref]);
});
import {prepareCardDetails,indexDetailConnections,projectDetailConnections,selectDetailConnections,routeDetailConnections,nextDetailSelection,selectableDetailIds} from '../src/detail-presentation.js';
const make=(expression,objects)=>({details:[{id:'frame',label:expression,rows:[{id:'owner',expression,reading_groups:[{label:'Objects',arrangement:'independent',rows:objects}]}]}]});
test('inline bound references, preserve unique objects and immutable input',()=>{
 const raw=make('Alpha affects beta',[{id:'a',expression:'alpha',ground_ids:['g1','g2'],local_refs:[{target:'x',label:'Alpha'}]},{id:'b',expression:'unique referent',ground_ids:['g3']}]);
 const before=structuredClone(raw),out=prepareCardDetails(raw,new Map());assert.deepEqual(raw,before);
 assert.deepEqual(out.details[0].rows.map(r=>r.id),['owner']);
 assert.deepEqual(out.details[0].rows[0].terms[0].ground_ids,['g1','g2']);assert.equal(out.details[0].rows[0].terms[0].text,'Alpha');
 assert.equal(out.details[0].rows[0].terms[0].local_refs[0].target,'x');
});
test('statistics remain unless reviewed coverage explicitly suppresses them',()=>{
 const raw={details:[{label:'Sample n = 40',rows:[{id:'n',expression:'n=40'},{id:'power',expression:'power=40'},{id:'nested',expression:'condition',reading_groups:[{label:'Other condition',rows:[{id:'other',expression:'n=40'}]}]}]}]};
 const out=prepareCardDetails(raw,new Map());assert.deepEqual(out.details[0].rows.map(r=>r.id),['n','power','nested']);assert.equal(out.details[0].rows[2].reading_groups[0].rows.length,1);
});
test('arrangements, qualifiers and subgroups survive',()=>{
 const raw=make('Alpha',[{id:'a',expression:'Alpha',qualifier:'Only at rest',reading_groups:[{label:'Conditions',rows:[{expression:'awake'}]}]}]);
 raw.details[0].rows[0].reading_groups.push({label:'Objects',arrangement:'either',rows:[{expression:'X'},{expression:'Y'}]});
 const out=prepareCardDetails(raw,new Map());assert.equal(out.details[0].rows[0].reading_groups[0].rows[0].qualifier,'Only at rest');assert.equal(out.details[0].rows[0].reading_groups[0].rows[0].reading_groups[0].label,'Conditions');assert.equal(out.details[0].rows[0].reading_groups[0].label,'Details');assert.equal(out.details[0].rows[0].reading_groups[1].arrangement,'either');
});

test('top objects bind front and retain unique referent',()=>{
 const out=prepareCardDetails({semantic_front:'Alpha acts',details:[{label:'Objects',rows:[{id:'a',expression:'Alpha',ground_ids:['g']},{id:'b',expression:'Unique',ground_ids:['u']}]}]},new Map());
 assert.equal(out.front_terms[0].ground_id,'g');assert.equal(out.details.length,1);assert.equal(out.details[0].label,'Unique');assert.equal(out.details[0].rows[0].terms[0].ground_id,'u');
});
test('children Objects flatten; nested statistics remain without explicit coverage',()=>{
 const out=prepareCardDetails({details:[{label:'Experiment n = 40',rows:[],children:[{label:'Objects',rows:[{id:'x',expression:'sample',ground_ids:['g']}]},{label:'Statistics',rows:[{id:'n',expression:'n=40'},{id:'p',expression:'power=40'}]}]}]},new Map());
 assert.equal(out.details[0].rows[0].expression,'sample');assert.deepEqual(out.details[0].children[0].rows.map(r=>r.id),['n','p']);
});
test('authored terms retain their exact phrase',()=>{
 const out=prepareCardDetails(make('Protocol',[{id:'x',expression:'left cortex only',terms:[{text:'cortex',ground_id:'g'}],qualifier:'left'}]),new Map());
 assert.deepEqual(out.details[0].rows[0].reading_groups[0].rows[0].terms,[{text:'cortex',ground_id:'g'}]);
});

test('statistic matching checks the complete measure name and value',()=>{
 const out=prepareCardDetails({details:[{label:'mean = 40; n = 400',rows:[{id:'n',expression:'n = 40'}]}]},new Map());
 assert.equal(out.details[0].rows.length,1);
});

import {readFileSync} from 'node:fs';

const coverage=(hidden_id,target_id,kind='same_fact')=>({hidden_id,target_id,kind,basis:'Reviewed entire meaning',hidden_sha256:'verified upstream',target_sha256:'verified upstream'});
const splitCoverage=()=>({...coverage('duplicate','a'),card_id:'C',hidden_sha256:'a'.repeat(64),
 target_sha256:'b'.repeat(64),covered_by:[{id:'front',sha256:'c'.repeat(64)},{id:'b',sha256:'d'.repeat(64)}]});
const coveredCard=()=>({semantic_front:'Full statement',details:[{id:'root',label:'Root',order:[{row:'a'},{group:'wrapper'},{row:'b'}],rows:[{id:'a',expression:'Identical text',qualifier:'condition A',reading_groups:[{id:'nested',rows:[{id:'leaf',expression:'Nested fact'}]}]},{id:'b',expression:'Identical text',qualifier:'condition B'}],children:[{id:'wrapper',children:[{id:'duplicate',label:'Repeated fact',shared_settings:[{id:'setting',expression:'at rest'}]}]}],connections:[{source:'leaf',target:'b',relation:'supports',evidence:['F1']},{source:'setting',target:'b',relation:'supports',evidence:['F2']}]}]});
test('whole-unit coverage hides descendants and empty wrappers, preserves raw payload and distinct siblings',()=>{
 const raw=coveredCard();raw.display_coverage=[coverage('a','front','parent_statement'),coverage('duplicate','front')];
 const before=structuredClone(raw),out=prepareCardDetails(raw,new Map());
 assert.deepEqual(raw,before);assert.deepEqual(out.details[0].rows.map(r=>r.id),['b']);assert.equal(out.details[0].rows[0].qualifier,'condition B');
 assert.deepEqual(out.details[0].children,[]);assert.deepEqual(out.details[0].order,[{row:'b'}]);
 assert.equal(out.detail_projection.aliases.get('leaf'),'front');assert.equal(out.detail_projection.aliases.get('setting'),'front');
 assert.deepEqual(out.details[0].connections,raw.details[0].connections);
 assert.equal(prepareCardDetails({...raw,display_coverage:[]},new Map()).details[0].rows.length,2);
});
test('parent statement remains when its children and shared settings are covered',()=>{
 const raw={details:[{id:'parent',label:'Full scientific statement',rows:[{id:'r',expression:'Part'}],shared_settings:[{id:'s',expression:'Condition'}]}],display_coverage:[coverage('r','parent','parent_statement'),coverage('s','parent','parent_statement')]};
 const out=prepareCardDetails(raw,new Map());assert.equal(out.details[0].id,'parent');assert.equal(out.details[0].coverage_statement,true);assert.deepEqual(out.details[0].rows,[]);assert.deepEqual(out.details[0].shared_settings,[]);
});
test('connection aliases precede collapsed ancestry and combine routes retaining exact evidence',()=>{
 const raw=coveredCard(),index=indexDetailConnections(raw.details,[coverage('a','front'),coverage('duplicate','front')]);
 const routes=projectDetailConnections(index,new Set(['root','b','front']));
 assert.equal(routes.length,1);assert.equal(routes[0].source,'front');assert.equal(routes[0].target,'b');
 assert.deepEqual(routes[0].connections,raw.details[0].connections);assert.equal(routes[0].titles.length,2);
 assert.match(JSON.stringify(routes[0].connections),/F1.*F2/s);assert.ok(!routes[0].titles.join(' ').includes('"semantic_refs"'));
 const collapsed=projectDetailConnections(index,new Set(['root','front']));assert.equal(collapsed[0].target,'root');
});
test('row targets and hidden owner connections survive projection',()=>{
 const raw=coveredCard();raw.details[0].children[0].children[0].connections=[{source:'setting',target:'b',relation:'explains'}];raw.display_coverage=[coverage('duplicate','a')];
 const out=prepareCardDetails(raw,new Map());assert.equal(out.detail_projection.connections.length,3);assert.equal(out.detail_projection.aliases.get('setting'),'a');
 const routes=projectDetailConnections(out.detail_projection,new Set(['a','b','root']));assert.ok(routes.some(r=>r.source==='a'&&r.target==='b'));
});
test('split coverage keeps contributors and projects original links only onto the primary target',()=>{
 const raw={...coveredCard(),id:'C',display_coverage:[splitCoverage()]};
 const out=prepareCardDetails(raw,new Map());
 assert.deepEqual(out.details[0].rows.map(r=>r.id),['a','b']);
 assert.equal(out.detail_projection.aliases.get('setting'),'a');
 const routes=projectDetailConnections(out.detail_projection,new Set(['front','a','b']));
 assert.equal(routes.length,1);assert.equal(routes[0].source,'a');assert.equal(routes[0].target,'b');
 assert.deepEqual(routes[0].connections,raw.details[0].connections);
});
test('split imports preserve definitions and local identities across all surviving targets',()=>{
 const raw={...coveredCard(),id:'C',display_coverage:[splitCoverage()]};
 const ground={ground_id:'G1'},local={local_refs:[{id:'L1'}]};
 raw.details[0].children[0].children[0].shared_settings[0].terms=[ground,local];
 raw.v2={rows:[{terms:[ground]}]};
 const partial=prepareCardDetails(raw,new Map());
 assert.match(partial.detail_projection.coverage_error,/loses definition/);
 assert.deepEqual(partial.details,raw.details);
 raw.details[0].rows[1].terms=[local];
 const complete=prepareCardDetails(raw,new Map());
 assert.equal(complete.detail_projection.aliases.get('setting'),'a');
});
test('split coverage with invalid imports retains all details',()=>{
 const split=splitCoverage(),[first,second]=split.covered_by;
 const variants=[[],null,{},[first,first],[{...first,id:'a'}],[{...first,id:'missing'}],
  [{...first,id:'setting'}],[{...first,sha256:'bad'}],[{...first,extra:1}]];
 const cases=variants.map(parts=>[{...split,covered_by:parts}]);
 cases.push([{...split,kind:'parent_statement'}],[{...split,card_id:'other'}],
  [split,coverage('b','front')],[{...split,covered_by:[{...second,id:'leaf'}],target_id:'b'},coverage('a','front')]);
 for(const display_coverage of cases){
  const raw={...coveredCard(),id:'C',display_coverage};
  const out=prepareCardDetails(raw,new Map());
  assert.ok(out.detail_projection.coverage_error);
  assert.deepEqual(out.details,raw.details);
  assert.equal(out.detail_projection.aliases.size,0);
 }
});
test('direct imports with missing targets or alias cycles retain all facts',()=>{
 for(const display_coverage of [[coverage('a','missing')],[coverage('a','b'),coverage('b','a')],[coverage('root','leaf')]]){
  const raw=coveredCard();raw.display_coverage=display_coverage;
  const out=prepareCardDetails(raw,new Map());assert.deepEqual(out.details[0].rows.map(r=>r.id),['a','b']);assert.equal(out.detail_projection.aliases.size,0);assert.ok(out.detail_projection.coverage_error);
 }
});

test('duplicate display IDs cannot create cyclic ancestry or hide facts',()=>{
 const raw={details:[{id:'parent',rows:[{id:'parent',expression:'Repeated identity'}]}],display_coverage:[coverage('parent','front')]};
 const out=prepareCardDetails(raw,new Map());
 assert.equal(out.details[0].rows[0].expression,'Repeated identity');
 assert.equal(out.detail_projection.aliases.size,0);assert.ok(out.detail_projection.coverage_error);
});
test('synthetic preparation retains five actions and attached references',()=>{
 const card={id:'method',semantic_front:'Sample: prepare in five steps',details:[{
  id:'B_preprocess_steps',label:'Preparation',arrangement:'sequence',rows:Array.from({length:5},(_,i)=>({
   id:'step'+i,expression:'Step '+i,terms:[{text:'Step '+i,ground_ids:['g'+i],local_refs:[{id:'local'+i,target:'method'}]}]
  }))
 }]};
 const before=structuredClone(card),out=prepareCardDetails(card,new Map());
 const find=(groups)=>{for(const g of groups||[]){if(g.id==='B_preprocess_steps')return g;const found=find(g.children)||find((g.rows||[]).flatMap(r=>r.reading_groups||[]));if(found)return found;}};
 const original=find(card.details),prepared=find(out.details);
 assert.equal(prepared.rows.length,5);assert.deepEqual(prepared.rows.map(r=>r.id),original.rows.map(r=>r.id));
 assert.deepEqual(card,before);assert.equal(out.semantic_front,card.semantic_front);
 const refs=x=>{const found=[];function walk(v){if(!v||typeof v!=='object')return;for(const [k,a] of Object.entries(v)){if(['ground_ids','local_refs'].includes(k))found.push(...a.map(x=>JSON.stringify(x)));else if(k==='ground_id'||k==='local_ref')found.push(JSON.stringify(a));else walk(a);}}walk(x);return new Set(found);};
 for(const ref of refs(card))assert.ok(refs(out).has(ref),ref);
});

test('reference-only authored object aliases deduplicate by identities already bound on owner',()=>{
 const raw=make('Observed confidence',[{id:'noun',expression:'partner decision confidence',ground_ids:['g']}]);raw.details[0].rows[0].terms=[{text:'confidence',ground_id:'g'}];
 const out=prepareCardDetails(raw,new Map());assert.equal(out.details[0].rows[0].reading_groups.length,0);
});
test('same identity preserves attached qualifier and distinct local instance',()=>{
 const raw=make('confidence',[{id:'noun',expression:'partner confidence',ground_ids:['g'],qualifier:'only at rest'},{id:'local',expression:'another run',local_refs:[{id:'second',target:'m'}]}]);raw.details[0].rows[0].terms=[{text:'confidence',ground_id:'g'}];
 const out=prepareCardDetails(raw,new Map());const rows=out.details[0].rows[0].reading_groups[0].rows;assert.equal(rows.length,2);assert.equal(rows[0].qualifier,'only at rest');
});

test('selection shows only direct incoming and outgoing routes, retaining direction and evidence',()=>{
 const connections=[{source:'a',target:'b',relation:'supports',evidence:['F1']},{source:'b',target:'a',relation:'qualifies',evidence:['F2']},{source:'b',target:'c',relation:'precedes'},{source:'c',target:'d',relation:'explains'}];
 const index=indexDetailConnections([{id:'root',rows:['a','b','c','d'].map(id=>({id,expression:id})),connections}]);
 const routes=projectDetailConnections(index,new Set(['a','b','c','d']));
 assert.deepEqual(selectDetailConnections(routes,null),{connections:[],neighbors:new Set()});
 const selected=selectDetailConnections(routes,'a');
 assert.deepEqual(selected.neighbors,new Set(['b']));
 assert.deepEqual(selected.connections.map(r=>[r.source,r.target]),[['a','b'],['b','a']]);
 assert.deepEqual(selected.connections.flatMap(r=>r.connections),connections.slice(0,2));
 assert.equal(nextDetailSelection(null,'a'),'a');assert.equal(nextDetailSelection('a','a'),null);assert.equal(nextDetailSelection('a','b'),'b');
});

test('selected collapsed ancestors and co-located heading identities preserve exact endpoints',()=>{
 const connection={source:'nested-row',target:'b',relation:'explains',evidence:['F9']};
 const index=indexDetailConnections([{id:'root',children:[{id:'nested',rows:[{id:'nested-row',expression:'Hidden'}]}],rows:[{id:'b',expression:'Visible'}],connections:[connection]}]);
 const routes=projectDetailConnections(index,new Set(['nested','b']),new Map([['nested','heading']]));
 const selected=selectDetailConnections(routes,'heading');
 assert.equal(selected.connections[0].source,'heading');assert.deepEqual(selected.connections[0].connections,[connection]);assert.deepEqual(selected.neighbors,new Set(['b']));
});

test('all gutter routes have distinct lanes, direction-correct endpoints and no content coordinates',()=>{
 const routes=Array.from({length:9},(_,i)=>({source:i%2?'b':'a',target:i%2?'a':'b',titles:[`relation ${i}`]}));
 const points=new Map([['a',{x:180,y:20}],['b',{x:260,y:140}]]);
 const drawing=routeDetailConnections(routes,points);
 assert.equal(new Set(drawing.paths.map(p=>p.lane)).size,9);
 for(const [i,p] of drawing.paths.entries()){
  const [edge,sourceY,lane,targetY,targetEdge]=p.path.match(/-?\d+(?:\.\d+)?/g).map(Number);
  assert.ok(lane>=0&&lane<edge&&edge<drawing.width);assert.equal(targetEdge,edge);
  assert.equal(sourceY,i%2?140:20);assert.equal(targetY,i%2?20:140);
 }
 assert.equal(routeDetailConnections(routes,new Map()).paths.length,0);
});

test('portable cards without coverage receive a complete raw connection index',()=>{
 const raw=coveredCard(),out=prepareCardDetails(raw,new Map());
 assert.deepEqual(out.detail_projection.connections,raw.details[0].connections);
 assert.equal(out.detail_projection.parents.get('leaf'),'nested');
});

test('selection controls are limited to endpoints and their possible projected ancestors',()=>{
 const index=indexDetailConnections([{id:'root',rows:[{id:'a',reading_groups:[{id:'nested',rows:[{id:'leaf'}]}]},{id:'b'},{id:'unconnected'}],connections:[{source:'leaf',target:'b',relation:'supports'}]}]);
 assert.deepEqual(selectableDetailIds(index),new Set(['leaf','nested','a','root','b']));
 index.aliases.set('leaf','front');
 assert.deepEqual(selectableDetailIds(index),new Set(['front','b','root']));
});
