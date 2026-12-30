import test from 'node:test';
import assert from 'node:assert/strict';
import {simpleRoute} from '../src/simple-routes.js';

const box=(id,x,y,width=100,height=100)=>({id,x,y,width,height});
const a=box('a',0,0);
const route=(s,t,obs=[],prior=[],flags={})=>simpleRoute(s,t,[s,t,...obs],prior,
  {autoPorts:true,source:s.id,target:t.id,...flags});

test('sliding ports leave one straight segment for shifted and differently sized boxes',()=>{
  const vertical=route(a,box('b',1,300));
  assert.deepEqual(vertical,{sourceSide:'bottom',targetSide:'top',points:[[50.5,100],[50.5,300]]});
  assert.deepEqual(route(box('tall',0,0,100,980),box('short',320,0)).points,[[100,50],[320,50]]);
  assert.deepEqual(route(box('right',440,1),a).points,[[440,50.5],[100,50.5]]);
  assert.deepEqual(route(box('below',1,300),a).points,vertical.points.toReversed());
});

test('straight lanes can slip beside an obstacle, and cannot reuse an occupied port',()=>{
  const t=box('target',0,280,800), s=box('source',0,0,800);
  const result=route(s,t,[box('other',200,150,400)]);
  assert.equal(result.points.length,2);
  assert.ok(result.points[0][0]<=186 || result.points[0][0]>=614);
  const occupied=[[[50,300],[50,100],'b','a']];
  const free=route(a,box('b',0,300),[],occupied);
  assert.equal(free.points.length,2);
  assert.ok(Math.abs(free.points[0][0]-50)>=14);
});

test('diagonal endpoints use one elbow and take the other orientation if obstructed',()=>{
  const t=box('t',400,220);
  // Use the closest legal ports, keeping a 16px inset from each corner.
  assert.deepEqual(route(a,t).points,[[84,100],[84,236],[400,236]]);
  const right=route(a,t,[box('other',0,140)]);
  assert.deepEqual(right,{sourceSide:'right',targetSide:'top',points:[[100,84],[416,84],[416,220]]});
  assert.deepEqual(route(a,t,[],[],{axis:'RIGHT'}),right);
  assert.deepEqual(route(a,t,[],[],{resource:true}),route(a,t));
});

test('two elbows clear barriers that obstruct both one-turn choices',()=>{
  const target=box('t',400,220);
  const via=route(a,target,[box('below',0,150),box('right',300,0)]);
  assert.equal(via.points.length,4);
  assert.deepEqual(via.points,[[100,84],[250,84],[250,236],[400,236]]);
  const bypass=route(a,box('t',400,0),[box('middle',200,0)]);
  assert.equal(bypass.points.length,4);
  assert.ok(bypass.points[1][1]<0 || bypass.points[1][1]>100);
});

test('crossings stay transverse and the fast path falls back for blocked or reserved links',()=>{
  const t=box('t',0,300);
  assert.deepEqual(route(a,t,[],[[[-100,200],[200,200]]]).points,[[50,100],[50,300]]);
  assert.equal(route(a,t,[box('wall',-200,135,800,80)]),null);
  assert.equal(route(a,box('overlap',10,10)),null);
  for (const flags of [{returnLink:true},{autoPorts:false},{sharedArm:true}])
    assert.equal(route(a,t,[],[],flags),null);
});
