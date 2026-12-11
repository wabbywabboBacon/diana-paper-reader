import test from 'node:test';
import assert from 'node:assert/strict';
import {compressRankedEdges} from '../src/ranked-display.js';
const model={ranks:{coordinates:new Map(['a','b','c','d'].map(x=>[x,{}])),compare:(a,b)=>a===b||(['b','c'].includes(a)&&['b','c'].includes(b))?0:'abcd'.indexOf(a)<'abcd'.indexOf(b)?-1:1}};
const edge=(id,source,target)=>({id,source,target,direction:'directed'});
test('peer targets use a boundary with exact members',()=>{const result=compressRankedEdges({edges:[edge('ab','a','b'),edge('ac','a','c')]},[{id:'block',cardIds:['b','c']}],model);assert.equal(result.edges.length,1);assert.equal(result.edges[0].target,'block');assert.deepEqual(result.edges[0].sourceEdges.map(e=>e.id),['ab','ac']);});
test('shortcut is absorbed and reverse retained',()=>{const m={ranks:{...model.ranks,compare:(a,b)=>'abcd'.indexOf(a)-'abcd'.indexOf(b)}};const result=compressRankedEdges({edges:[edge('ab','a','b'),edge('bc','b','c'),edge('ac','a','c'),edge('ca','c','a')]},[],m);assert.equal(result.edges.length,3);assert.deepEqual(result.edges.find(e=>e.id==='ab').sourceEdges.map(e=>e.id),['ab','ac']);assert.equal(result.edges.find(e=>e.id==='ca').returnLink,true);});
test('nested source never bundles into its own ancestor boundary',()=>{
 const blocks=[{id:'outer',cardIds:['a','b','c']},{id:'family',cardIds:['a']}];
 const result=compressRankedEdges({edges:[edge('ab','family','b'),edge('ac','family','c')]},blocks,model);
 assert.equal(result.edges.length,2);
 assert(result.edges.every(e=>e.target!=='outer'));
});
test('collapsed mixed bundle retains exact return direction separately',()=>{
 const forwards=edge('ab','a','b'),backwards=edge('ca','c','a');
 const e={...edge('collapsed','parent1','parent2'),members:[forwards,backwards]};
 const m={ranks:{coordinates:new Map(['a','b','c','parent1','parent2'].map(id=>[id,{}])),compare:(a,b)=>a.startsWith('parent')||b.startsWith('parent')?0:'abc'.indexOf(a)-'abc'.indexOf(b)}};
 const result=compressRankedEdges({edges:[e]},[],m);
 assert.equal(result.edges.length,2);
 assert.deepEqual(result.edges.find(e=>e.returnLink).members.map(e=>e.id),['ca']);
 assert.deepEqual(result.edges.find(e=>!e.returnLink).members.map(e=>e.id),['ab']);
});

test('paired result-to-condition reference shares the scientific flow line without losing its record',()=>{
 const forward={...edge('scientific','a','b'),kind:'method_result'};
 const reference={...edge('condition','b','a'),origin:'stage03b',kind:'frame_modifier',semantic_relation:'ARGM-CND',basis:'source condition'};
 const scope={edges:[{...forward,members:[forward]},{...reference,members:[reference]}]};
 const before=structuredClone(scope),result=compressRankedEdges(scope,[],model);
 assert.equal(result.edges.length,1);assert.equal(result.edges[0].source,'a');assert.equal(result.edges[0].target,'b');
 assert.deepEqual(result.edges[0].members,[forward,reference]);assert.equal(result.edges[0].returnLink,false);
 assert.deepEqual(scope,before,'Scientific input remains immutable');
 assert(result.edges[0].sourceEdges.some(e=>e.source==='b'&&e.target==='a'&&e.members[0].id==='condition'));
});

test('argument references consolidate in either input order but genuine reverse relations stay visible',()=>{
 const forward={...edge('scientific','a','b'),kind:'method_result'};
 const reference={...edge('argument','b','a'),origin:'stage03b',kind:'frame_argument'};
 const wrap=e=>({...e,members:[e]});
 for(const list of [[reference,forward],[forward,reference]]){
  const result=compressRankedEdges({edges:list.map(wrap)},[],model);
  assert.equal(result.edges.length,1);assert.deepEqual(new Set(result.edges[0].members.map(m=>m.id)),new Set(['scientific','argument']));
 }
 for(const real of [{...reference,kind:'reasoning'},{...reference,kind:'frame_modifier',semantic_relation:'ARGM-CAU'}]){
  assert.equal(compressRankedEdges({edges:[forward,real].map(wrap)},[],model).edges.length,2);
 }
 assert.equal(compressRankedEdges({edges:[wrap(reference)]},[],model).edges.length,1);
});

test('collapsed labels alone cannot merge references between different exact children',()=>{
 const forward=edge('scientific','a','b');
 const different={...edge('reference','d','c'),origin:'stage03b',kind:'frame_argument'};
 const result=compressRankedEdges({edges:[{...edge('out','parent1','parent2'),members:[forward]},
  {...edge('back','parent2','parent1'),members:[different]}]},[],model);
 assert.equal(result.edges.length,2);
});

test('explicit reviewed return is retained even between same-rank peers',()=>{
 const m={ranks:{...model.ranks,linkDispositions:new Map([['cb','return']])}};
 const result=compressRankedEdges({edges:[edge('cb','c','b')]},[],m);
 assert.equal(result.edges[0].returnLink,true);
 assert.equal(result.edges[0].source,'c');assert.equal(result.edges[0].target,'b');
});

test('explicit reviewed return is not absorbed as an ordinary argument reference',()=>{
 const forward={...edge('scientific','a','b'),kind:'method_result'};
 const reference={...edge('argument','b','a'),origin:'stage03b',kind:'frame_argument'};
 const m={ranks:{...model.ranks,linkDispositions:new Map([['argument','return']])}};
 const result=compressRankedEdges({edges:[forward,reference].map(e=>({...e,members:[e]}))},[],m);
 assert.equal(result.edges.length,2);
 assert.equal(result.edges.find(e=>e.id==='argument').returnLink,true);
});
