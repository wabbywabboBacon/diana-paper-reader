import test from 'node:test';
import assert from 'node:assert/strict';
import {clearPath} from '../src/clear-path.js';
import {pairedRanks} from '../src/branch-routes.js';
import {untangleRoutes} from '../src/untangle-routes.js';
import {exactPaths} from '../src/progressive-routes.js';
import {inputFlags,routeEdges,segmentIntersectsBox} from '../src/routing.js';

const box=(id,x,y,width=120,height=80)=>({id,x,y,width,height});
const node=({id,x,y,width,height})=>({id,position:{x,y},measured:{width,height}});
const link=(source,target,type='Process')=>({id:JSON.stringify([source,target]),source,target,
  autoPorts:true,direction:'directed',members:[{v2:{type,role:'input'}}]});
const spans=points=>points.slice(1).map((p,i)=>[points[i],p]);
// Include corner touches and shared intervals as well as transverse crossings.
const touches=([a,b],[c,d])=>[0,1].every(i=>
  Math.max(Math.min(a[i],b[i]),Math.min(c[i],d[i]))<=Math.min(Math.max(a[i],b[i]),Math.max(c[i],d[i])));
function assertExact(edges,routed){
  const identity=({id,source,target})=>[id,source,target];
  assert.deepEqual(routed.map(identity),edges.map(identity));
  assert.ok(routed.every(e=>!e.data.route.blocked));
  assert.ok(exactPaths(new Map(routed.map(e=>[e,e.data.route]))));
}

const s=box('start',0,0),t=box('end',360,270);
const ring=spans([[-50,-50],[170,-50],[170,130],[-50,130],[-50,-50]]);
test('the clear exit can require both a different face and a sliding port, still with one elbow',()=>{
  // The bottom is sealed. The only exit faces right, with its centre occupied.
  const rails=ring.filter((_,i)=>i!==1).concat([[[200,40],[230,40]]]);
  const route=clearPath(s,t,[],rails,{preferredSide:'bottom'});
  assert.equal(route.sourceSide,'right');
  assert.equal(route.targetSide,'top');
  assert.equal(route.points.length,3);
  assert.ok(spans(route.points).every(line=>rails.every(rail=>!touches(line,rail))));
});

test('a closed ring has no clear path, even when both ends have free ports',()=>{
  assert.equal(clearPath(s,t,[],ring),undefined);
  // An explicitly penalized crossing is a different search, with no invented junction.
  const route=clearPath(s,t,[],ring,{crossingCost:10000});
  const hits=spans(route.points).flatMap(line=>ring.filter(rail=>touches(line,rail)).map(rail=>[line,rail]));
  assert.equal(hits.length,1);
  const [[a,b],[c,d]]=hits[0];
  assert.ok([0,1].every(i=>(a[i]-c[i])*(b[i]-d[i])<0));
});

test('two facing ranks share only their complete rectangle, including after rotation, reflection or renaming',()=>{
  const positions=[[0,0],[280,0],[0,250],[240,250],[480,250],[-250,250]];
  for(const direction of ['DOWN','RIGHT'])for(const sign of [-1,1]){
    for(const ids of [['a','b','c','d','e','f'],['Z.2','0','b.c','a,b','a','r:19']]){
      const boxes=positions.map(([x,y],i)=>direction==='DOWN'?
        box(ids[i],x*sign,y):box(ids[i],y,x*sign,80,120));
      const [a,b,c,d,e,f]=ids;
      const rectangle=[c,d,e].flatMap(dst=>[link(a,dst),link(b,dst)]);
      // f has just one input. It must never acquire a path from b.
      const edges=[...rectangle,link(a,f)];
      const routed=routeEdges(boxes.map(node),edges,direction);
      assertExact(edges,routed);
      const routes=routed.slice(0,-1).map(e=>e.data.route);
      const expected=new Set(rectangle.map(e=>e.id));
      for(const r of routes)assert.deepEqual(new Set(r.bundle),expected);
      assert.equal(routes.filter(r=>r.showMarker).length,1);
      const arrows=routed.slice(0,-1).filter(e=>e.data.route.showArrow&&e.data.route.paint);
      assert.deepEqual(arrows.map(e=>e.target).sort(),[c,d,e].sort());
      assert.ok(!routed.at(-1).data.route.bundle);
    }
  }
});

test('a missing or differently typed pair cannot complete a shared rectangle',()=>{
  const boxes=[box('a',0,0),box('b',280,0),box('c',0,250),box('d',240,250)];
  const incomplete=[link('a','c'),link('a','d'),link('b','c')];
  for(const edges of [incomplete,[...incomplete,link('b','d','Supports')]]){
    const prior=[];
    assert.equal(pairedRanks(boxes,edges,prior,segmentIntersectsBox,inputFlags).size,0);
    assert.equal(prior.length,0);
    assertExact(edges,routeEdges(boxes.map(node),edges,'DOWN'));
  }
});

test('reopening a crossing keeps a second family outlet and avoids the family heading',()=>{
  const heading=box('title',-10,-70,310,40);
  const family={...box('group',-20,-80,330,190),members:['a','e'],heading};
  const cards=[box('a',0,0),box('b',0,360),box('c',-260,180),box('d',260,180),
    box('e',170,0),box('f',450,360)];
  const initial=(a,b,points)=>({...link(a,b),axis:'DOWN',data:{route:{points}}});
  const edges=[initial('a','b',[[60,80],[60,360]]),initial('c','d',[[-140,220],[260,220]]),
    initial('e','f',[[290,40],[510,40],[510,360]])];
  // Keep the test about the new path, independent of SVG corner rounding.
  const polyline=(points,boxes)=>({safe:spans(points).every(([p,q])=>
    boxes.every(b=>!segmentIntersectsBox(p,q,b))),curveSamples:points});
  const routed=untangleRoutes([...cards,family],edges,polyline);
  assertExact(edges,routed);
  const paths=routed.map(e=>spans(e.data.route.points));
  for(const [i,path] of paths.entries())for(const line of path){
    assert.ok([...cards,heading].every(b=>!segmentIntersectsBox(...line,b)));
    assert.ok(paths.slice(0,i).flat().every(other=>!touches(line,other)));
  }
});
