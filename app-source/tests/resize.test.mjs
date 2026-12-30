import test from 'node:test';
import assert from 'node:assert/strict';
import {blockGeometry} from '../src/block-layout.js';
import {preserveResize} from '../src/resize.js';

const card=(id,x,y,width=300,height=140)=>({id,position:{x,y},measured:{width,height}});
const run=(before,after,anchor,blocks=[])=>preserveResize(before,after,blocks,anchor,blockGeometry);
const positions=nodes=>nodes.map(n=>n.position);

test('a modest resize or shrinking leaves all manual positions alone',()=>{
  const before=[card('hub',70,50),card('peer',500,60),card('last',170,370)];
  for(const width of [285,365]){
    const next=run(before,[card('hub',70,50,width,155),...before.slice(1)],'hub');
    assert.deepEqual(positions(next),positions(before));
    assert.equal(next[0].measured.width,width);
  }
});

test('only the necessary peers move, and the input snapshot stays immutable',()=>{
  const before=[card('a',0,0),card('b',350,12),card('c',700,0),card('d',1350,0)];
  const next=[card('a',0,0,520),...before.slice(1)];
  const moved=run(before,next,'a');
  assert.deepEqual(moved.map(n=>n.position.x),[0,552,884,1350]);
  assert.deepEqual(moved.map(n=>n.position.y),[0,12,0,0]);
  assert.deepEqual(next.map(n=>n.position.x),[0,350,700,1350]);
});

test('all widths can grow together with a middle anchor and a tight existing gap',()=>{
  const before=[card('a',0,0),card('b',325,0),card('c',690,0)];
  const after=before.map(n=>card(n.id,n.position.x,0,460));
  const moved=run(before,after,'b');
  assert.deepEqual(moved.map(n=>n.position.x),[-160,325,817]);
  assert.deepEqual(positions(run(moved,moved,'b')),positions(moved));
});

test('block headers and nested families are included and move together',()=>{
  const blocks=[{id:'A',cardIds:['first','second']},
    {id:'B',cardIds:['third','fourth'],introduction:{text:'Example text. '.repeat(6)}},
    {id:'inner',parentId:'B',cardIds:['third','fourth']}];
  const before=[card('first',0,0),card('second',0,200),card('third',0,620),card('fourth',0,820)];
  const next=run(before,[card('first',0,0,280,310),...before.slice(1)],'first',blocks);
  const [a,b]=blockGeometry(blocks,next);
  assert.equal(next[0].position.y,0);
  assert.equal(next[1].position.y,342);
  assert.equal(b.y-(a.y+a.height),32);
  assert.equal(next[3].position.y-next[2].position.y,200);
});

test('widening a block can shorten its header without shifting other blocks',()=>{
  const blocks=[{id:'A',cardIds:['a'],introduction:{text:'T'.repeat(130)}}];
  const before=[card('a',0,280),card('b',0,0,300,100)];
  const moved=run(before,[card('a',0,280,530),before[1]],'a',blocks);
  assert.deepEqual(positions(moved),positions(before));
});

test('a narrower but taller card can open space on a different axis',()=>{
  const before=[card('a',0,0,440),card('b',350,180)];
  const moved=run(before,[card('a',0,0,300,300),before[1]],'a');
  assert.deepEqual(positions(moved),positions(before));
});
