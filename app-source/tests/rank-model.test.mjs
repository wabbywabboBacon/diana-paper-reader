import test from 'node:test';
import assert from 'node:assert/strict';
import {compileRanks,rankedFocus} from '../src/rank-model.js';

function fixture(edges, links, children={}) {
  const parts={m1:'methods',m2:'methods',a:'results',b:'results',p:'results',c:'results',d:'discussion'};
  const cards=new Map(Object.entries(parts).map(([id,part])=>[id,{id,part,children:children[id]??[],source_refs:[]}]));
  const parents=new Map([...cards.keys()].map(id=>[id,[]]));
  for(const [id,c] of cards)for(const child of c.children)parents.get(child).push(id);
  const raw={navigation:{version:'1.0.0'},sources:[],claims:[],view_blocks:Object.entries(parts).map(([id,part])=>({id:`block-${id}`,part,members:[id]})),logical_order:edges.map(([source,target])=>({source,target})),links:links.map(([source,target])=>({source,target}))};
  const model={raw,cards,parents};model.ranks=compileRanks(model);return model;
}
test('upstream chain, peers, downward step and retained return',()=>{
  const m=fixture([['m1','m2'],['a','c']],[['m1','m2'],['m2','a'],['a','b'],['a','c'],['c','m1'],['c','d']]);
  assert.deepEqual(new Set(rankedFocus(m,'a')),new Set(['m1','m2','a','c']));
  assert.equal(m.ranks.compare('a','b'),0);assert.equal(m.ranks.compare('m2','a'),-1);
});
test('family uses real endpoints without jumping to siblings',()=>{
  const m=fixture([], [['m1','a'],['m2','b']],{p:['a','b']});
  assert.deepEqual(new Set(rankedFocus(m,'p')),new Set(['p','m1','m2']));
  assert.deepEqual(new Set(rankedFocus(m,'a')),new Set(['a','m1']));
});
test('precedence cycles rejected and addresses deterministic',()=>{
  assert.throws(()=>fixture([['a','b'],['b','a']],[]),/cycle/);
  const m=fixture([['a','b']],[]);assert.deepEqual(compileRanks(m).coordinate, m.ranks.coordinate);
});

function completeFixture(){
  const ids=['a','b','c','parent'];
  const cards=new Map(ids.map(id=>[id,{id,part:'methods',children:id==='parent'?['a','b']:[],source_refs:['P1']}]));
  const parents=new Map(ids.map(id=>[id,['a','b'].includes(id)?['parent']:[]]));
  const raw={navigation:{version:'1.0.0'},sources:[{block_id:'P1'}],claims:[],view_blocks:[{id:'methods',members:ids}],
    logical_order:[{source:'a',target:'b',link_id:'ab',basis:'A is needed for B.',source_refs:['P1']}],
    links:[{id:'ab',source:'a',target:'b',direction:'directed'},{id:'ba',source:'b',target:'a',direction:'directed'},{id:'bc',source:'b',target:'c',direction:'directed'}],
    rank_review:{version:'1.0.0',cards:ids,links:[{link_id:'ab',disposition:'order',basis:'A is needed for B.',source_refs:['P1']},
      {link_id:'ba',disposition:'return',basis:'B refers back to A.',source_refs:['P1']},
      {link_id:'bc',disposition:'reference',basis:'Related context.',source_refs:['P1']}]},
    rank_accounting:{version:'1.0.0',scopes:[{id:'block:methods',block_id:'methods',rows:[['c','parent']]},
      {id:'family:parent',block_id:'methods',rows:[['a'],['b']]}],cards:[
        {card_id:'a',owner:'family:parent',role:'ordered',family_path:['parent'],sibling_rank:1,peer_ids:[],predecessor_units:[],successor_units:['b']},
        {card_id:'b',owner:'family:parent',role:'ordered',family_path:['parent'],sibling_rank:2,peer_ids:[],predecessor_units:['a'],successor_units:[]},
        {card_id:'c',owner:'block:methods',role:'peer',family_path:[],sibling_rank:1,peer_ids:['parent'],predecessor_units:[],successor_units:[]},
        {card_id:'parent',owner:'block:methods',role:'container',family_path:[],sibling_rank:1,peer_ids:['c'],predecessor_units:[],successor_units:[]},
      ].map(row=>({...row,block_id:'methods',reviewed:true}))}};
  return {raw,cards,parents};
}

test('complete accounting keeps family ownership, deliberate peers and return arrows',()=>{
  const m=completeFixture(),ranks=compileRanks(m);
  assert.equal(ranks.coordinates.get('a').owner,'family:parent');
  assert.equal(ranks.coordinates.get('b').siblingRank,2);
  assert.equal(ranks.coordinates.get('parent').role,'container');
  assert.deepEqual(ranks.coordinates.get('c').peerIds,['parent']);
  assert.equal(ranks.compare('a','b'),-1);
  assert.equal(ranks.compare('b','c'),0);
  assert.equal(m.raw.links.length,3);
  assert.deepEqual(compileRanks(m).coordinates,ranks.coordinates);
});

test('complete exports reject missing review and missing prerequisite even without logical_order',()=>{
  for(const which of ['card','link','order','accounting']){
    const m=completeFixture();
    if(which==='card')m.raw.rank_review.cards=m.raw.rank_review.cards.filter(id=>id!=='c');
    if(which==='link')m.raw.rank_review.links.pop();
    if(which==='order')m.raw.logical_order=[];
    if(which==='accounting')delete m.raw.rank_accounting;
    assert.throws(()=>compileRanks(m),/missing|requires/);
  }
});

test('complete exports reject stale ranks and incompatible independent family metadata',()=>{
  const m=completeFixture();m.raw.rank_accounting.cards[0].sibling_rank=2;
  assert.throws(()=>compileRanks(m),/stale rank accounting sibling_rank/);
  const independent=completeFixture();independent.cards.get('parent').arrangement='independent';
  assert.throws(()=>compileRanks(independent),/independent metadata conflicts/);
});

test('complete exports support compact grouped references without inferring order',()=>{
  const m=completeFixture();
  m.raw.rank_review.links.splice(1,2,{link_ids:['ba','bc'],disposition:'reference',basis:'Reading references.',source_refs:['P1']});
  assert.equal(compileRanks(m).compare('b','c'),0);
  m.raw.rank_review.links.push({link_id:'bc',disposition:'order',basis:'Duplicate decision.',source_refs:['P1']});
  assert.throws(()=>compileRanks(m),/duplicate link_id/);
});

test('return link cannot silently enter complete logical_order',()=>{
  const m=completeFixture();
  m.raw.logical_order=[{source:'b',target:'a',link_id:'ba'}];
  assert.throws(()=>compileRanks(m),/missing reviewed prerequisite/);
});
