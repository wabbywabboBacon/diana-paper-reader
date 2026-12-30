import test from 'node:test';
import assert from 'node:assert/strict';
import {prepareGroundAccess} from '../src/ground-access.js';
import {expressionParts} from '../src/expression-parts.js';
import {rankedFocus} from '../src/rank-model.js';
import {arrangeRankedBlocks} from '../src/ranked-layout.js';
import {overlappingPairs} from '../src/layout.js';

test('only direct neighbors can explain, motivate, challenge or support a focus',()=>{
 const sorted=['c','b','a'],cards=new Map(sorted.map(id=>[id,{children:[]}]));
 const ranks={sorted,compare:(x,y)=>sorted.indexOf(x)-sorted.indexOf(y)};
 for(const type of ['Supports','Explains','Motivates','Challenges']){
  const links=[{source:'c',target:'b',v2:{type:'Process'}},{source:'b',target:'a',v2:{type}}];
  const model={cards,ranks,raw:{links,diana_version:2}};
  assert.deepEqual(rankedFocus(model,'a'),['b','a']);
  links.push({source:'c',target:'a',v2:{type:'Process'}});
  assert.deepEqual(rankedFocus(model,'a'),sorted);
 }
});
test('confirmed aliases repeat, ambiguous aliases stay plain, authored spans take precedence',()=>{
 const grounds=new Map([['a',{name:'Brain volume'}],['b',{name:'Log brain volume'}]]);
 const terms=prepareGroundAccess({ground_aliases:{a:['volume','size'],b:['size']}},grounds);
 const row={expression:'Log brain volume, volume, volume, volumes, size, brain volume',terms:[{text:'brain volume',ground_id:'a',visibility:'internal'}]};
 assert.deepEqual(expressionParts(row,grounds,terms).parts.filter(p=>p.ground_id).map(p=>p.ground_id),['b','a','a','a']);
 assert.equal(expressionParts({expression:'volume',terms:[{text:'volume',local_ref:{target:'method'}}]},grounds,terms).parts[0].local_ref.target,'method');
});
test('v2 family ranks advance across columns, parallel steps align and ordered families stack',()=>{
 const sorted=['u','a','b','c','v','d'];
 const model={raw:{diana_version:2,logical_order:[{source:'a',target:'c'},{source:'b',target:'c'},{source:'c',target:'d'}]},ranks:{sorted,coordinates:new Map()}};
 const nodes=sorted.map(id=>({id,width:id==='b'?590:330,height:190}));
 const blocks=[{id:'block',cardIds:sorted},{id:'first',kind:'family',anchorId:'u',cardIds:sorted.slice(0,4)},{id:'second',kind:'family',anchorId:'v',cardIds:sorted.slice(4)}];
 const laid=arrangeRankedBlocks(nodes,blocks,model),p=Object.fromEntries(laid.map(n=>[n.id,n.position]));
 assert.equal(p.a.x,p.b.x);assert(p.u.x<p.a.x&&p.c.x>p.b.x+590);assert(p.v.y>p.b.y+190);assert.deepEqual(overlappingPairs(laid),[]);
});
