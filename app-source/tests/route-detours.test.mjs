import test from 'node:test';
import assert from 'node:assert/strict';
import {simpleRoute} from '../src/simple-routes.js';
import {routeEdges} from '../src/routing.js';
import {routeQuality} from '../qa-route-quality.mjs';

const box=(id,x,y,width=100,height=100)=>({id,x,y,width,height});
const s=box('a',0,0),t=box('b',0,800);
const route=(target,prior,obstacles=[])=>simpleRoute(s,target,[s,target,...obstacles],prior,{autoPorts:true});
const barrier=[[-200,300],[300,300]];

test('a crossing-free elbow wins over a straight crossing, then over longer bypasses',()=>{
  const result=route(box('t',70,300),[[[30,200],[130,200]]]);
  assert.equal(result.points.length,3);
  assert.ok(result.points[1][0]>130);
  assert.equal(result.targetSide,'top');
});

test('a longer outside lane can save a crossing even when one crossing remains unavoidable',()=>{
  for (const extra of [[],[[[-600,500],[600,500]]]]) {
    const prior=[barrier,...extra];
    const result=route(t,prior);
    assert.equal(result.points.length,4);
    assert.ok(result.points[1][0]<=-214 || result.points[1][0]>=314);
    const quality=routeQuality([result,...prior.map(points=>({points}))]);
    assert.equal(quality.crossings,extra.length);
  }
});

test('outside lanes still clear cards and avoid the occupied parallel channel',()=>{
  const prior=[barrier,[[314,200],[314,450]]];
  const result=route(t,prior,[box('left',-420,405,350,30)]);
  assert.equal(result.sourceSide,'right');
  assert.ok(result.points[1][0]>=328);
  assert.equal(result.points[1][0],result.points[2][0]);
  assert.equal(result.targetSide,'right');
});

test('one visible shared stem counts once and a distant detour has a limit',()=>{
  const shared=[[-10,300],[110,300]];
  const sides=[400,500].flatMap(y=>[[[-600,y],[0,y]],[[100,y],[600,y]]]);
  assert.deepEqual(route(t,[shared,shared,shared,...sides]).points,[[50,100],[50,800]]);
  assert.deepEqual(route(t,[[[-500,300],[600,300]]]).points,[[50,100],[50,800]]);
});

test('opposite diagonals can use an outside corner without touching or crossing',()=>{
  const nodes=[s,box('b',400,0),box('c',0,300),box('d',400,300)]
    .map(({id,x,y,width,height})=>({id,position:{x,y},measured:{width,height}}));
  const edges=[{id:'ad',source:'a',target:'d',autoPorts:true},
    {id:'bc',source:'b',target:'c',autoPorts:true}];
  for (const order of [edges,edges.toReversed()]) {
    const routes=routeEdges(nodes,order).map(e=>({...e,...e.data.route}));
    const quality=routeQuality(routes);
    assert.equal(quality.blocked,0);
    assert.equal(quality.crossings,0);
    assert.equal(quality.unrelatedOverlapLength,0);
    assert.equal(routes[1].points.length,5);
  }
});
