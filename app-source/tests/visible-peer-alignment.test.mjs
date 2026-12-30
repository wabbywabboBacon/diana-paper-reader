import test from 'node:test';
import assert from 'node:assert/strict';
import {arrangeRankedBlocks,repairRankedBlock} from '../src/ranked-layout.js';
import {blockGeometry} from '../src/block-layout.js';
import {refineLinkedRows} from '../src/peer-row-order.js';

const edge=(source,target,type='Supports')=>({source,target,members:[{v2:{type}}]});
const box=(id,width=200)=>({id,width,height:100});
const center=(node,targets)=>targets.get(node.id).x+node.width/2;

test('visible evidence aligns with its interpretation across parts without a rank change',()=>{
  const ids=['analysis-a','analysis-b','reading-b','reading-a'];
  const parts=['results','results','discussion','discussion'];
  const blocks=ids.map(id=>({id:'box-'+id,cardIds:[id]}));
  const nodes=ids.map(id=>box(id));
  const model={
    ranks:{sorted:ids,coordinates:new Map(ids.map((id,i)=>[id,{part:parts[i]}]))},
    raw:{diana_version:2,logical_order:[],view_blocks:blocks.map((b,i)=>({...b,order:i,members:b.cardIds})),
      // Local links outside the current projection favor the opposite order.
      links:[edge('analysis-a','reading-b'),edge('analysis-b','reading-a')]},
  };
  const displayEdges=[edge('box-analysis-a','box-reading-a'),edge('box-analysis-b','box-reading-b','Explains')];
  const layout=opts=>arrangeRankedBlocks(nodes,blocks,model,opts);
  const before=layout(),after=layout({displayEdges});
  const positions=ns=>Object.fromEntries(blockGeometry(blocks,ns).map(b=>[b.cardIds[0],b]));
  const a=positions(before),b=positions(after);
  assert.notEqual(a['analysis-a'].x,a['reading-a'].x);
  for(const id of ids)assert.equal(b[id].y,a[id].y);
  for(const suffix of ['a','b'])assert.equal(b['analysis-'+suffix].x,b['reading-'+suffix].x);
  assert.deepEqual(layout({displayEdges:displayEdges.toReversed()}),after);
  assert.deepEqual(layout({displayEdges:[]}),before);
  assert.deepEqual(layout({displayEdges,optimizePeers:false}),before);
  const moved=structuredClone(after);
  moved[3].position.x+=1500;
  const repaired=repairRankedBlock(moved,blocks,moved[0].id,model);
  assert.deepEqual(repaired[0].position,moved[0].position);
  assert.deepEqual(repaired[3].position,moved[3].position);
});

test('a conclusion aligns beneath the median supporting branch, counting each neighbor once',()=>{
  const rows=[[box('wide',400),box('central'),box('right')],[box('conclusion')]];
  const initial=new Map([['wide',{x:0,y:20}],['central',{x:464,y:20}],['right',{x:728,y:20}],
    ['conclusion',{x:364,y:320}]]);
  const links=[edge('wide','conclusion'),edge('central','conclusion'),
    edge('right','conclusion','Explains'),...Array(5).fill(edge('wide','conclusion'))];
  const next=structuredClone(initial);
  refineLinkedRows(rows,links,next,928,64);
  assert.equal(center(rows[1][0],next),center(rows[0][1],next));
  assert.deepEqual([...next.values()].map(p=>p.y),[20,20,20,320]);
  assert.equal(next.get('wide').x,0);
  assert.equal(next.get('right').x+200,928);
  const reverse=structuredClone(initial);
  refineLinkedRows(rows,links.toReversed(),reverse,928,64);
  assert.deepEqual(reverse,next);
  refineLinkedRows(rows,links,next,928,64);
  assert.deepEqual(next,reverse);
});

test('ties leave symmetric branches in their original order and shared stems keep their space',()=>{
  const rows=[[box('a'),box('b')],[box('goal')]];
  for(const spread of [0,128]){
    const initial=new Map([['a',{x:0,y:0}],['b',{x:264+spread,y:0}],['goal',{x:132,y:260}]]);
    const targets=structuredClone(initial);
    const edges=spread?[edge('a','goal')]:[edge('a','goal'),edge('b','goal')];
    refineLinkedRows(rows,edges,targets,464+spread,64);
    assert.deepEqual(targets,initial);
  }
});

test('link length cannot trade away an existing straight scientific branch',()=>{
  const rows=[[box('left'),box('middle'),box('right')],[box('goal')]];
  const initial=new Map([['left',{x:0,y:0}],['middle',{x:264,y:0}],['right',{x:528,y:0}],['goal',{x:0,y:260}]]);
  const targets=structuredClone(initial);
  refineLinkedRows(rows,[edge('left','goal'),edge('middle','goal'),edge('right','goal')],targets,728,64);
  assert.deepEqual(targets,initial);
});

test('a shared comparison input belongs between two single-use peers in a horizontal family',()=>{
  const ids=['head','setup','baseline','spare','extra','shared','left','right','compare-left','compare-right'];
  const nodes=ids.map(id=>box(id));
  const blocks=[{id:'family',kind:'family',anchorId:'head',cardIds:ids}];
  const step=(source,target)=>edge(source,target,'Process');
  const displayEdges=[
    ...['setup','baseline'].flatMap(source=>['shared','left','right'].map(target=>step(source,target))),
    step('shared','compare-left'),step('shared','compare-right'),
    step('left','compare-left'),step('right','compare-right'),
  ];
  const model={
    ranks:{sorted:ids,coordinates:new Map(ids.map(id=>[id,{part:'methods'}]))},
    raw:{diana_version:2,logical_order:displayEdges,view_blocks:blocks},
  };
  const layout=edges=>arrangeRankedBlocks(nodes,blocks,model,{displayEdges:edges});
  const coords=ns=>Object.fromEntries(ns.map(n=>[n.id,n.position]));
  const before=layout([]),after=layout(displayEdges),a=coords(before),b=coords(after);
  for(const id of ids)assert.equal(b[id].x,a[id].x);
  assert(b.left.y<b.shared.y&&b.shared.y<b.right.y);
  assert.equal((b.setup.y+b.baseline.y)/2,b.shared.y);
  assert.deepEqual(layout(displayEdges.toReversed()),after);
  assert.deepEqual(layout([...displayEdges,step('shared','outside')]),before);
  const taller=after.map(n=>n.id==='shared'?{...n,height:300}:n);
  const repaired=coords(repairRankedBlock(taller,blocks,'shared',model));
  assert.deepEqual(repaired.shared,b.shared);
  assert(repaired.left.y<repaired.shared.y&&repaired.shared.y+300<repaired.right.y);
});
