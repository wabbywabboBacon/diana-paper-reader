import {test} from 'node:test';
import assert from 'node:assert/strict';
import {prepareData,scopeFor} from '../src/map-model.js';
import {blocksFor,projectBlockEdges} from '../src/block-model.js';
import {compressRankedEdges} from '../src/ranked-display.js';
import {arrangeRankedBlocks} from '../src/ranked-layout.js';
import {displayLinks,endpointPreview,linkStyle,separateAnswers,visibleRoutes} from '../src/scientific-links.js';

export function fixture(){
 const cards=[
  ['question','background'],['methods','methods',['m1','m2','unrelated']],['m1','methods'],['m2','methods'],['unrelated','methods'],
  ['result','results'],['reason','discussion']
 ].map(([id,part,children=[]])=>({id,part,children,source_refs:[],title:id,natural:id,semantic_front:id,
    semantic_refs:[[id,'F1'],[id,'F2']],v2:{type:part==='methods'?'method':part==='background'?'question':'finding',condition:'',
    rows:[{a:id,op:'gt',b:'2',refs:[[id,'F1']]},{a:id,op:'lt',b:'9',refs:[[id,'F2']]}]}}));
 const parts=['background','methods','results','discussion'];
 const roots={background:['question'],methods:['methods'],results:['result'],discussion:['reason']};
 const links=[['question','m1','Motivates'],['m1','m2','Process','next'],['m2','result','Process','output'],
  ['result','reason','Supports'],['result','question','Reference','answer']].map(([source,target,type,role='fact'],i)=>({
  source,target,direction:'directed',id:'e'+i,kind:'reasoning',relation:type,v2:{type,role,reason:'Evidence '+i},
  source_semantic_refs:[[source,'F1']],target_semantic_refs:[[target,'F2']]}));
 return {diana_version:2,version:'0.1.0',format:'diana.reading-map',paper:{id:'t',title:'Paper'},
  navigation:{version:'1.0.0'},cards,links,grounds:[],sources:[],claims:[],roots,overview:['question','methods','result','reason'],
  view_blocks:parts.map(part=>({id:'block-'+part,label:part,part,members:cards.filter(c=>c.part===part).map(c=>c.id),roots:roots[part]})),
  logical_order:[{source:'m1',target:'m2',basis:'Input'}]};
}
function visibleLinks(model,view,selected=null){
 const scope=scopeFor(model,view),blocks=blocksFor(model,view,scope);
 const {ordinary,answers,attached}=separateAnswers(scope);
 const ranked=compressRankedEdges(projectBlockEdges(ordinary,blocks),blocks,model);
 return displayLinks(ranked.edges,answers,scope.ids,selected,true,attached).filter(e=>!e.containment);
}
test('support carries references in both directions, independent of input order',()=>{
 const data=fixture(),support=data.links[3];
 const same={...support,id:'same',v2:{type:'Reference',role:'relationship',reason:'Same relationship'}};
 const back={...same,id:'back',source:support.target,target:support.source,
   source_semantic_refs:support.target_semantic_refs,target_semantic_refs:support.source_semantic_refs};
 for(const links of [[back,same,support],[support,same,back]]){
   const model=prepareData({...data,links}),before=JSON.stringify(model.raw);
   const rows=visibleLinks(model,{}, {members:[back]});
   assert.equal(rows.length,1);assert.equal(rows[0].inspecting,true);
   assert.deepEqual(rows[0].members.map(m=>m.id).sort(),['back','e3','same']);
   assert.equal(rows[0].members.find(m=>m.id==='back'),back);
   assert.equal(linkStyle(rows[0]).label,'Supports');
   assert.match(linkStyle(rows[0]).color,/edge-supports/);
   assert.equal(JSON.stringify(model.raw),before);
 }
});
test('one line for collapsed owners, separate lines when distinct children are revealed',()=>{
 const data=fixture(),process=data.links[2];
 const ref={...data.links[4],target:'m1',target_semantic_refs:[['m1','F1']],v2:{type:'Reference',role:'context',reason:'Related context'}};
 const model=prepareData({...data,links:[process,ref]});
 const folded=visibleLinks(model,{});
 assert.equal(folded.length,1);assert.deepEqual(folded[0].members,[process,ref]);
 const open=visibleLinks(model,{expanded:['methods']});
 assert.deepEqual(open.map(e=>linkStyle(e).label).sort(),['Process','Reference']);
});
test('a real reverse link survives and a lone reference stays visible',()=>{
 const data=fixture(),support=data.links[3];
 const reverse={...support,id:'reverse',source:support.target,target:support.source,
   source_semantic_refs:support.target_semantic_refs,target_semantic_refs:support.source_semantic_refs,v2:{type:'Explains',role:'fact',reason:'Independent explanation'}};
 const ref={...reverse,id:'ref',v2:{type:'Reference',role:'context',reason:'Related context'}};
 const pair=visibleLinks(prepareData({...data,links:[support,reverse,ref]}),{});
 assert.deepEqual(pair.map(e=>linkStyle(e).label).sort(),['Explains','Supports']);
 assert.deepEqual(visibleLinks(prepareData({...data,links:[ref]}),{}).map(e=>linkStyle(e).label),['Reference']);
});
test('fold upstream after exact traversal, expand relevant siblings before unrelated siblings',()=>{
 const data=fixture(),model=prepareData(data),view={mode:'focus',focusId:'result'};
 const folded=scopeFor(model,view);
 assert.deepEqual(new Set(folded.ids),new Set(['result','question','methods','reason']));
 assert.deepEqual(folded.focusPaths.methods,['m1','m2']);
 const projected=folded.edges.find(e=>e.source==='methods'&&e.target==='result');
 assert.deepEqual(projected.members[0].source_semantic_refs,[['m2','F1']]);
 const expanded=scopeFor(model,{...view,expanded:['methods']});
 assert.deepEqual(new Set(expanded.ids),new Set([...folded.ids,'m1','m2']));
 assert(expanded.edges.some(e=>e.source==='m2'&&e.target==='result'));
 assert(scopeFor(model,{...view,expanded:['methods'],fullFamilies:['methods']}).ids.includes('unrelated'));
 assert.deepEqual(scopeFor(model,view),folded);
 assert(!scopeFor(model,{mode:'focus',focusId:'m2'}).ids.includes('methods'));
});
test('answers cannot drive rank traversal, and unrepresented endpoints stay hidden until requested',()=>{
 const data=fixture();data.links=data.links.filter(l=>l.v2.role==='answer');
 const model=prepareData(data);
 assert.deepEqual(scopeFor(model,{mode:'focus',focusId:'result'}).ids,['result']);
 const {ordinary,answers}=separateAnswers(scopeFor(model));
 assert.equal(ordinary.edges.length,0);assert.equal(answers.length,1);
 assert.equal(displayLinks([],answers,[],null,false).length,0);
 assert.equal(displayLinks([],answers,[],null,true).length,1);
 assert.equal(displayLinks([],answers,[],answers[0],false).length,1);
});
test('a hidden prerequisite projected onto its parent must not create a false cycle',()=>{
 const data=fixture();
 // Same structure as the mammal spin model → temperature → transition.
 // Projecting the hidden transition onto the model creates a false return.
 data.logical_order.push({source:'methods',target:'m1',basis:'Setup'},
   {source:'m1',target:'unrelated',basis:'Another use of this parameter'});
 data.links.push({...data.links[1],id:'setup',source:'methods',target:'m1',
   source_semantic_refs:[],target_semantic_refs:[]});
 const model=prepareData(data),view={mode:'focus',focusId:'m2'};
 const scope=scopeFor(model,view),blocks=blocksFor(model,view,scope);
 assert(scope.projection_expansions.includes('unrelated'));
 const nodes=arrangeRankedBlocks(scope.ids.map(id=>({id,width:330,height:240})),blocks,model);
 const y=id=>nodes.find(n=>n.id===id).position.y;
 assert(y('methods')<y('m1')&&y('m1')<y('unrelated'));
});
test('automatic answer routes hide crossings, explicit selection restores the route',()=>{
 const line=(points,answerOnly=false)=>({data:{record:{answerOnly},route:{points}}});
 const a=line([[0,0],[100,0]]),b=line([[10,20],[10,-20]],true),c=line([[20,20],[50,20]],true);
 assert.deepEqual(visibleRoutes([a,b,c],false),[a,c]);
 assert.deepEqual(visibleRoutes([a,b,c],true),[a,b,c]);
 b.data.record.inspecting=true;
 assert.deepEqual(visibleRoutes([a,b,c],false),[a,b,c]);
});
test('same-type routes keep color, mixed ones use neutral, previews retain exact statements',()=>{
 const {cards,links}=fixture();
 assert.match(linkStyle({members:links.slice(1,3)}).color,/edge-process/);
 const style=linkStyle({members:links.slice(0,3)});
 assert.match(style.color,/edge-neutral/);assert.equal(style.label,'Motivates · Process');
 assert.equal(endpointPreview(cards[5],links[2].target_semantic_refs),'result < 9');
});
