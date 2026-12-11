import test from 'node:test';
import assert from 'node:assert/strict';
import {prepareData,familyIds,scopeFor,projectLinks} from '../src/map-model.js';

function fixture() {
  const card = (id,part,children=[])=>({id,part,children,title:id,natural:id,semantic_front:id,source_refs:[],ground_ids:[],details:[]});
  return {format:'diana.reading-map',version:'0.1.0',paper:{id:'test',title:'Test'},
    cards:[card('C','results',['F1','F2']),card('F1','results'),card('F2','results'),card('Other','results'),card('M1','methods'),card('M2','methods'),card('Prep','methods')],
    links:[['M1','F1'],['M2','F2'],['M1','Other'],['Prep','M1']].map(([source,target],i)=>({id:`e${i}`,source,target,kind:'procedure',direction:'directed',relation:'produces'})),
    roots:{background:[],methods:['Prep','M1','M2'],results:['C','Other'],discussion:[]},overview:['C','M1','M2'],grounds:[],sources:[],claims:[]};
}

function rankedFixture() {
 const d=fixture();d.navigation={version:'1.0.0'};
 d.view_blocks=[{id:'bm',label:'Methods',part:'methods',order:1,members:['Prep','M1','M2'],roots:['Prep','M1','M2']},
  {id:'br',label:'Results',part:'results',order:1,members:['C','F1','F2','Other'],roots:['C','Other']}];
 d.logical_order=[{source:'Prep',target:'M1',basis:'reviewed',source_refs:[]}];return d;
}

test('ranked Focus keeps context fixed during expansion and preserves return edges',()=>{
 const d=rankedFixture();d.links.push({id:'return',source:'F1',target:'M1',kind:'reasoning',direction:'directed',relation:'return'});
 const m=prepareData(d),closed=scopeFor(m,{mode:'focus',focusId:'C'});
 assert.deepEqual(new Set(closed.ids),new Set(['C','M1','M2','Prep']));
 assert(!closed.ids.includes('F1'));assert(!closed.ids.includes('F2'));
 assert(closed.edges.some(e=>e.members.some(x=>x.id==='return')));
 const opened=scopeFor(m,{mode:'focus',focusId:'C',expanded:['C']});
 assert.deepEqual(new Set(opened.ids),new Set([...closed.ids,'F1','F2']));
 assert(opened.edges.some(e=>e.source==='F1'&&e.target==='M1'));
 const child=scopeFor(m,{mode:'focus',focusId:'F1'});
 assert.deepEqual(new Set(child.ids),new Set(['F1','M1','Prep']));
 assert(!child.ids.includes('M2'));assert(!child.ids.includes('F2'));
 assert.deepEqual([...m.ranks.coordinate.values()].filter(x=>x.blockId==='bm').map(x=>x.blockPosition).sort(),[1,2,3]);
});

test('ranked navigation rejects invalid block order',()=>{
 const d=rankedFixture();d.view_blocks[0].order='first';assert.throws(()=>prepareData(d),/invalid block order/);
});

test('new rank declaration cannot bypass checking by omitting navigation',()=>{
 const d=fixture();d.rank_review={version:'1.0.0',cards:[],links:[]};
 assert.throws(()=>prepareData(d),/Unsupported navigation version/);
});

test('block declarations reject conflicting identities, foreign roots and duplicate membership',()=>{
 const valid=fixture();valid.view_blocks=[{id:'block:m',label:'Methods',part:'methods',members:['M1','M2'],roots:['M1']}];
 assert.doesNotThrow(()=>prepareData(valid));
 for(const [mutate,error] of [
  [d=>d.view_blocks[0].id='M1',/conflicts with card/],
  [d=>d.view_blocks[0].roots=['Prep'],/root is not a member/],
  [d=>d.view_blocks.push({id:'block:other',label:'Other',part:'methods',members:['M1'],roots:['M1']}),/duplicate block membership/]
 ]){const d=structuredClone(valid);mutate(d);assert.throws(()=>prepareData(d),error)}
});

test('inspection reveals exact endpoints and removing reveals restores the scope',()=>{
 const m=prepareData(fixture()),before=scopeFor(m);
 const inspected=scopeFor(m,{revealed:['F1']});
 assert(inspected.ids.includes('F1'));assert(inspected.edges.some(e=>e.source==='M1'&&e.target==='F1'));
 assert.deepEqual(scopeFor(m,{revealed:[]}),before);
});
test('collapsed projection retains exact findings and distinct methods',()=>{
  const m=prepareData(fixture()),s=scopeFor(m);
  const edges=s.edges.filter(e=>!e.containment);
  assert.equal(edges.length,2);
  assert.deepEqual(edges.map(e=>[e.source,e.target,e.members[0].target]),[['M1','C','F1'],['M2','C','F2']]);
});
test('focused finding includes producing method and keeps upstream steps accessible',()=>{
  const s=scopeFor(prepareData(fixture()),{mode:'focus',focusId:'F1'});
  assert.deepEqual(new Set(s.ids),new Set(['F1','M1']));
  assert(s.external.some(e=>e.target==='Prep'));
  assert(s.external.some(e=>e.target==='Other'));
  assert(!s.ids.includes('Prep'));assert(!s.ids.includes('Other'));
});
test('focus includes direct scientific neighbors in either direction across parts',()=>{
  const d=fixture(),card=(id,part,children=[])=>({id,part,children,title:id,natural:id,semantic_front:id,source_refs:[],ground_ids:[],details:[]});
  d.cards.push(card('B1','background',['Q1']),card('Q1','background'),card('R3b','results'),card('X14','methods'));
  d.roots.background=['B1'];d.roots.results.push('R3b');d.roots.methods.push('X14');
  d.links.push(
    {id:'b1-q1',source:'B1',target:'Q1',kind:'reasoning',direction:'directed',relation:'asks'},
    {id:'x14-r3b',source:'X14',target:'R3b',kind:'study',direction:'directed',relation:'produces'},
  );
  const model=prepareData(d);
  const b1=scopeFor(model,{mode:'focus',focusId:'B1'});
  assert(b1.ids.includes('Q1'));
  const r3b=scopeFor(model,{mode:'focus',focusId:'R3b'});
  assert(r3b.ids.includes('X14'));
});
test('shared method does not pull unrelated results into focus',()=>{
  const d=fixture();
  d.links.push({id:'M1-F2',source:'M1',target:'F2',kind:'study',direction:'directed',relation:'produces'});
  const s=scopeFor(prepareData(d),{mode:'focus',focusId:'F1'});
  assert(s.ids.includes('M1'));assert(!s.ids.includes('F2'));
});
test('outneighbors own neighbors are not automatically included',()=>{
  const d=fixture();
  d.links.push({id:'F1-M1',source:'F1',target:'M1',kind:'study',direction:'directed',relation:'uses'});
  const s=scopeFor(prepareData(d),{mode:'focus',focusId:'F1'});
  assert(s.ids.includes('M1'));assert(!s.ids.includes('Other'));assert(!s.ids.includes('Prep'));
});
test('expanded siblings keep method bindings separate',()=>{
  const s=scopeFor(prepareData(fixture()),{expanded:['C']});
  assert(s.edges.some(e=>e.source==='M1'&&e.target==='F1'));
  assert(!s.edges.some(e=>e.source==='M1'&&e.target==='F2'));
});
test('children expand in the same scope one level at a time, preserving ancestors',()=>{
  const d=fixture();d.cards[1].children=['Other'];const m=prepareData(d);
  const first=scopeFor(m,{expanded:['C']});assert.deepEqual(new Set(first.ids),new Set(['C','M1','M2','F1','F2']));
  const nested=scopeFor(m,{expanded:['F1','C']});assert(nested.ids.includes('Other'));assert(nested.ids.includes('C'));assert(nested.ids.includes('F1'));
  const collapsed=scopeFor(m,{expanded:['F1']});assert(!collapsed.ids.includes('F1'));assert(!collapsed.ids.includes('Other'));
});
test('separate branch retains its parent and immediate children without unrelated context',()=>{
 const d=fixture();d.cards[1].children=['Other'];const s=scopeFor(prepareData(d),{mode:'branch',focusId:'C'});
 assert.deepEqual(new Set(s.ids),new Set(['C','F1','F2']));assert(s.external.some(e=>e.target==='M1'));
});
test('opposite directed links never imply symmetric connection',()=>{
  const d=fixture();d.links.push({...d.links[0],id:'reverse',source:'F1',target:'M1'});
  const s=projectLinks(prepareData(d),['M1','F1']);
  assert.equal(s.edges.length,2);assert(s.edges.every(e=>e.direction==='directed'));
});
test('containment cycle and cross-section nesting rejected',()=>{
  const d=fixture();d.cards[1].children=['C'];assert.throws(()=>prepareData(d),/cycle/);
  d.cards[1].children=['M1'];assert.throws(()=>prepareData(d),/cross-part/);
});
test('ambiguous visible ancestor is not chosen arbitrarily',()=>{
  const d=fixture();d.cards[3].children=['F1'];
  const s=projectLinks(prepareData(d),['C','Other','M1']);
  assert(!s.edges.some(e=>e.source==='M1'&&e.target==='C'));
  assert(s.external.some(e=>e.target==='F1'));
});
test('family counts unique shared descendants',()=>{
  const d=fixture();d.cards[2].children=['F1'];assert.equal(familyIds(prepareData(d),'C').length,3);
});
test('missing Ground and unknown link endpoint fail clearly',()=>{
  const d=fixture();d.cards[0].details=[{rows:[{ground_ids:['G_bad']}]}];assert.throws(()=>prepareData(d),/missing Ground/);
  d.cards[0].details=[];d.links[0].target='missing';assert.throws(()=>prepareData(d),/unknown card/);
});

test('artificial projected cycles reveal endpoints without losing links or parents',()=>{
  const d=fixture(), card=id=>({id,part:'results',children:[],title:id,natural:id,semantic_front:id,source_refs:[]});
  d.cards=[{...card('A'),children:['A1','A2']},{...card('B'),children:['B1','B2']},...['A1','A2','B1','B2'].map(card)];
  d.overview=['A','B'];d.roots.results=['A','B'];d.roots.methods=[];
  d.links=[['A1','B1'],['B2','A2']].map(([source,target],i)=>({id:`e${i}`,source,target,kind:'study',direction:'directed',relation:'relates'}));
  const m=prepareData(d),s=scopeFor(m);
  assert(s.ids.includes('A')&&s.ids.includes('B'));
  assert(s.projection_expansions.length>0);
  const edges=s.edges.filter(e=>!e.containment);
  assert(!edges.some(e=>edges.some(f=>e.source===f.target&&e.target===f.source)));
  assert.deepEqual([...edges.flatMap(e=>e.members.map(x=>x.id)),...s.internal.map(x=>x.link.id),...s.external.map(x=>x.link.id)].sort(),['e0','e1']);
  d.overview.reverse();assert.deepEqual(scopeFor(prepareData(d)).projection_expansions,s.projection_expansions);
  d.links[1].source='B1';d.links[1].target='A1';
  const real=scopeFor(prepareData(d));assert.deepEqual(real.projection_expansions,[]);
  assert.equal(real.edges.filter(e=>!e.containment).length,2);
});

test('ranked collapse reveals only needed endpoints instead of creating a feedback loop',()=>{
 const d=fixture(),card=id=>({id,part:'results',children:[],title:id,natural:id,semantic_front:id,source_refs:[]});
 d.cards=[{...card('A'),children:['A1','A2']},{...card('B'),children:['B1','B2']},...['A1','A2','B1','B2'].map(card)];
 d.overview=['A','B'];d.roots.results=['A','B'];d.roots.methods=[];
 d.links=[['A1','B1'],['B2','A2']].map(([source,target],i)=>({id:`e${i}`,source,target,kind:'study',direction:'directed',relation:'supports'}));
 d.navigation={version:'1.0.0'};d.logical_order=[];
 d.view_blocks=['A','B'].map((id,i)=>({id:'block'+id,label:id,part:'results',order:i+1,members:[id,id+'1',id+'2'],roots:[id]}));
 const m=prepareData(d),before=structuredClone(d),s=scopeFor(m);
 assert(s.ids.includes('A')&&s.ids.includes('B'));assert.equal(s.projection_expansions.length,1);
 const edges=s.edges.filter(e=>!e.containment);
 assert(!edges.some(e=>edges.some(f=>e.source===f.target&&e.target===f.source)));
 assert.deepEqual(d,before);assert.deepEqual(scopeFor(m).projection_expansions,s.projection_expansions);
 d.links[1].source='B1';d.links[1].target='A1';
 assert.deepEqual(scopeFor(prepareData(d)).projection_expansions,[],'Actual feedback remains visible');
});

test('a genuine cycle does not hide a separate artificial cycle in the same projected component',()=>{
  const d=fixture(), card=id=>({id,part:'results',children:[],title:id,natural:id,semantic_front:id,source_refs:[]});
  d.cards=[...['A','B','C'].map(id=>({...card(id),children:[`${id}1`,`${id}2`]})),...['A1','A2','B1','B2','C1','C2'].map(card)];
  d.overview=['A','B','C'];d.roots.results=['A','B','C'];d.roots.methods=[];
  d.links=[['A1','B1'],['B1','A1'],['B2','C1'],['C2','A2']].map(([source,target],i)=>({id:`e${i}`,source,target,kind:'study',direction:'directed',relation:'relates'}));
  const s=scopeFor(prepareData(d));
  assert(['A','B','C'].every(id=>s.ids.includes(id)));
  assert(s.projection_expansions.length>0);
  const edges=s.edges.filter(e=>!e.containment);
  const byId=id=>edges.find(e=>e.members.some(m=>m.id===id));
  assert.equal(byId('e0').source,byId('e1').target);
  assert.equal(byId('e0').target,byId('e1').source);
  // The two unrelated links no longer both participate in the same projected cycle.
  const reachable=(from,to,seen=new Set())=>from===to||(!seen.has(from)&&(seen.add(from),edges.some(e=>e.source===from&&reachable(e.target,to,seen))));
  assert(!reachable(byId('e2').target,byId('e2').source)||!reachable(byId('e3').target,byId('e3').source));
  assert.deepEqual([...edges.flatMap(e=>e.members.map(x=>x.id)),...s.internal.map(x=>x.link.id),...s.external.map(x=>x.link.id)].sort(),['e0','e1','e2','e3']);
});
test('separate genuine cycles cannot be fused into one larger projected feedback loop',()=>{
 const d=fixture(),card=id=>({id,part:'results',children:[],title:id,natural:id,semantic_front:id,source_refs:[]});
 d.cards=[...['A','B','C'].map(id=>({...card(id),children:[id+'1',id+'2']})),...['A1','A2','B1','B2','C1','C2'].map(card)];
 d.overview=['A','B','C'];d.roots.results=['A','B','C'];d.roots.methods=[];
 d.links=[['A1','B1'],['B1','A1'],['B2','C1'],['C1','B2'],['C2','A2'],['A2','C2']].map(([source,target],i)=>({id:'e'+i,source,target,kind:'study',direction:'directed',relation:'feedback'}));
 const s=scopeFor(prepareData(d)),edges=s.edges.filter(e=>!e.containment),byId=id=>edges.find(e=>e.members.some(m=>m.id===id));
 assert(s.projection_expansions.length>0);for(const [a,b] of [['e0','e1'],['e2','e3'],['e4','e5']]){assert.equal(byId(a).source,byId(b).target);assert.equal(byId(a).target,byId(b).source);}
 const reachable=(a,b,seen=new Set())=>a===b||(!seen.has(a)&&(seen.add(a),edges.some(e=>e.source===a&&reachable(e.target,b,seen))));
 assert(!reachable(byId('e0').source,byId('e2').source)||!reachable(byId('e2').source,byId('e0').source));
 assert.equal(edges.flatMap(e=>e.members).length,6);
});


test('introduction validates text and source and card references',()=>{
 const valid=rankedFixture();valid.sources=[{block_id:'s1'}];
 valid.view_blocks[0].introduction={text:'Participants performed the tasks.',card_ids:['C'],source_refs:['s1']};
 assert.doesNotThrow(()=>prepareData(valid));
 for(const [edit,error] of [
  [i=>i.text='  ',/missing introduction text/],
  [i=>i.card_ids=['missing'],/unknown card/],
  [i=>i.source_refs=['missing'],/missing source/],
  [i=>i.card_ids=null,/must be an array/]
 ]){const d=structuredClone(valid);edit(d.view_blocks[0].introduction);assert.throws(()=>prepareData(d),error)}
});
