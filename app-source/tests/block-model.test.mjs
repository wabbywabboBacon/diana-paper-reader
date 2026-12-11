import test from 'node:test';
import assert from 'node:assert/strict';
import {blocksFor,projectBlockEdges} from '../src/block-model.js';
const edge=(id,source,target)=>({id,source,target,direction:'directed',members:[{id,source,target}]});
test('bundles meanings while preserving exact members and inspection endpoints',()=>{
 const scope={ids:['a','b','c'],edges:[edge('x','a','c'),edge('y','b','c')]};
 const out=projectBlockEdges(scope,[{id:'B',cardIds:['a','b']}]);
 assert.equal(out.edges.length,1);assert.equal(out.edges[0].members.length,2);assert.deepEqual(out.edges[0].sourceCards,['a','b']);assert.equal(scope.edges.length,2);
});
test('artificial cycle falls back to exact endpoints',()=>{
 const scope={edges:[edge('x','a','c'),edge('y','d','b')]};
 const out=projectBlockEdges(scope,[{id:'A',cardIds:['a','b']},{id:'B',cardIds:['c','d']}]);
 assert.deepEqual(out.edges.map(e=>[e.source,e.target]),[['a','c'],['d','b']]);
});
test('genuine opposite directions remain separate',()=>{
 const out=projectBlockEdges({edges:[edge('x','a','c'),edge('y','c','a')]},[{id:'A',cardIds:['a','b']}]);assert.equal(out.edges.length,2);assert.ok(out.edges.every(e=>e.boundary));assert.deepEqual(out.edges.map(e=>e.source),['A','c']);
});
test('focus context encloses a nested family once',()=>{
 const model={raw:{},cards:new Map([['a',{children:['b','c'],arrangement:'sequence'}],['b',{children:[]}],['c',{children:[]}],['m',{children:[]}]])};
 const out=blocksFor(model,{mode:'focus',focusId:'a'},{ids:['a','b','c','m']});assert.equal(out.length,2);assert.equal(out[1].parentId,'focus:a');assert.deepEqual(out[1].cardIds,['a','b','c']);assert.equal(out[1].arrangement,'sequence');
});
test('unrelated shared families do not overlap',()=>{
 const model={raw:{},cards:new Map([['a',{children:['s','x']}],['b',{children:['s','y']}],...['s','x','y'].map(id=>[id,{children:[]}])])};
 const out=blocksFor(model,{mode:'section',section:'results',expanded:['a','b']},{ids:['a','b','s','x','y']});assert.equal(out.length,2);assert.ok(!out[0].cardIds.some(id=>out[1].cardIds.includes(id)));
});
test('nested crossblock endpoints use outer boundary',()=>{
 const out=projectBlockEdges({edges:[edge('x','a','z')]},[{id:'inner',cardIds:['a','b']},{id:'outer',cardIds:['a','b','c']}]);assert.equal(out.edges[0].source,'outer');
});
test('genuine subcycle cannot hide an aggregate-only cyclic component',()=>{
 const out=projectBlockEdges({edges:[edge('ab','a','b'),edge('ba','b','a'),edge('cd','c','d'),edge('ef','e','f')]},[{id:'A',cardIds:['a','c','f']},{id:'B',cardIds:['b','d','e']}]);assert.ok(out.edges.every(e=>!e.boundary));
});
