import {test} from 'node:test';
import {strict as assert} from 'node:assert';
import {routeEdges,segmentIntersectsBox} from '../src/routing.js';
import {routeQuality} from '../qa-route-quality.mjs';
const n=(id,x,y)=>({id,position:{x,y},measured:{width:100,height:100}});
const nodes=[n('a',0,0),n('b',400,0),n('obstacle',200,-20),n('c',400,180)];
const edges=[{id:'1',source:'a',target:'b',data:{tag:42}},{id:'2',source:'a',target:'c'},{id:'3',source:'c',target:'a'}];
test('different dependency rows use vertical ports even when far apart horizontally',()=>{
 const r=routeEdges([n('a',0,0),n('b',800,200)],[{id:'down',source:'a',target:'b',autoPorts:true}])[0].data.route;
 assert.equal(r.sourceSide,'bottom');assert.equal(r.targetSide,'top');assert.equal(r.blocked,false);
});
test('a tall detail card keeps horizontal ports to peers on its own row',()=>{
 const tall={...n('a',0,0),measured:{width:100,height:1000}};
 const r=routeEdges([tall,n('b',300,0)],[{id:'peer',source:'a',target:'b',autoPorts:true}])[0].data.route;
 assert.equal(r.sourceSide,'right');assert.equal(r.targetSide,'left');assert.equal(r.blocked,false);
});
test('incoming and outgoing connections on the same side have separate attachment lanes',()=>{
 const routes=routeEdges([n('a',0,0),n('b',0,300),n('c',200,300)],[{id:'in',source:'b',target:'a',autoPorts:true},{id:'out',source:'a',target:'c',autoPorts:true}]);
 const incoming=routes[0].data.route,outgoing=routes[1].data.route;
 assert.equal(incoming.targetSide,outgoing.sourceSide);assert.notDeepEqual(incoming.points.at(-1),outgoing.points[0]);
 assert(routes.every(e=>!e.data.route.blocked));
});
test('unrelated crossing routes remain separate rather than merging into a false junction',()=>{
 const ns=[n('a',0,0),n('b',400,0),n('c',0,300),n('d',400,300)];
 const es=[{id:'across1',source:'a',target:'d',autoPorts:true},{id:'across2',source:'b',target:'c',autoPorts:true}];
 const routes=routeEdges(ns,es),flat=routes.map(e=>({source:e.source,target:e.target,...e.data.route}));
 assert.equal(routeQuality(flat).unrelatedOverlapLength,0);assert(routes.every(e=>!e.data.route.blocked));assert.deepEqual(routes,routeEdges(ns,es));
});
test('mixed layout axes use matching ports without changing scientific metadata',()=>{
 const ns=[n('a',0,0),n('b',300,0),n('c',0,300)];
 const routes=routeEdges(ns,[{id:'inside',source:'a',target:'b',axis:'RIGHT'},{id:'outside',source:'a',target:'c',axis:'DOWN'}],'DOWN');
 assert.deepEqual(routes[0].data.route.points[0],[100,50]);assert.deepEqual(routes[0].data.route.points.at(-1),[300,50]);
 assert.deepEqual(routes[1].data.route.points[0],[50,100]);assert.deepEqual(routes[1].data.route.points.at(-1),[50,300]);
 assert(routes.every(e=>!e.data.route.blocked));
});
test('routes around cards in both directions, preserves metadata and is deterministic',()=>{const routes=routeEdges(nodes,edges);assert.deepEqual(routes,routeEdges(nodes,edges));assert.equal(routes[0].data.tag,42);for(const e of routes){assert.equal(e.data.route.blocked,false,e.id);assert.match(e.data.route.path,/^M /);for(let i=1;i<e.data.route.points.length;i++)for(const b of nodes) assert.equal(segmentIntersectsBox(e.data.route.points[i-1],e.data.route.points[i],{...b.position,...b.measured}),false,e.id)}});
test('shares fan-out ports and responds to drag',()=>{let a=routeEdges(nodes,edges);assert.deepEqual(a[0].data.route.points[0],a[1].data.route.points[0]);let moved=nodes.map(x=>x.id==='b'?{...x,position:{x:500,y:50}}:x);assert.notDeepEqual(a[0].data.route.points,routeEdges(moved,edges)[0].data.route.points)});
test('reports overlapping cards as blocked',()=>{let r=routeEdges([n('a',0,0),n('b',50,0)],[edges[0]])[0];assert.equal(r.data.route.blocked,true)});
test('visible cubic samples avoid card interiors and marker lies on the curve',()=>{
  const routes=routeEdges(nodes,edges);
  for(const {data:{route}} of routes){
    assert.match(route.path,/C /);
    assert.ok(route.curveSamples.length>2);
    for(const [x,y] of route.curveSamples) for(const b of nodes) {
      assert.ok(!(x>b.position.x+1e-5 && x<b.position.x+b.measured.width-1e-5 && y>b.position.y+1e-5 && y<b.position.y+b.measured.height-1e-5));
    }
    assert.ok(route.curveSamples.some(([x,y])=>Math.hypot(x-route.marker.x,y-route.marker.y)<2));
  }
});

test('shared target ports and distinct parallel edges preserve identities',()=>{
  const ns=[n('a',0,0),n('b',400,0),n('c',0,180)];
  const es=[{id:'one',source:'a',target:'b',data:{kind:'containment'}},{id:'two',source:'a',target:'b',data:{kind:'scientific'}},{id:'three',source:'c',target:'b'}];
  for(const direction of ['RIGHT','DOWN']) {
    const r=routeEdges(ns,es,direction); assert.deepEqual(r.map(e=>e.id),es.map(e=>e.id));
    assert.deepEqual(r[0].data.route.points[0],r[1].data.route.points[0]);
    assert.deepEqual(r[0].data.route.points.at(-1),r[2].data.route.points.at(-1));
    assert.notEqual(r[0].data.route.path,r[1].data.route.path);
    assert.equal(r[1].data.kind,'scientific');
  }
});
const block=(id,x,y,width,height,cardIds)=>({id,position:{x,y},measured:{width,height},data:{block:{cardIds}}});
const retraces=points=>points.slice(1).some((b,i)=>points.slice(i+2).some((d,j)=>{
 const a=points[i],c=points[i+j+1],horizontal=a[1]===b[1],axis=horizontal?0:1,fixed=1-axis;
 if(c[fixed]!==d[fixed]||a[fixed]!==c[fixed])return false;
 return (b[axis]-a[axis])*(d[axis]-c[axis])<0&&Math.min(Math.max(a[axis],b[axis]),Math.max(c[axis],d[axis]))>Math.max(Math.min(a[axis],b[axis]),Math.min(c[axis],d[axis]));
}));
test('returns traverse an outside lane without dead-end spurs in either orientation',()=>{
 for(const ns of [
   [n('a',40,70),n('b',240,70),block('family',0,0,500,500,['a','b'])],
   [n('a',40,70),n('b',40,300),block('family',0,0,500,500,['a','b'])]
 ]){
   const edges=[{id:'return',source:'b',target:'a',autoPorts:true,returnLink:true,data:{original:'evidence'}}];
   const result=routeEdges(ns,edges),r=result[0].data.route;
   assert.equal(r.blocked,false);assert.equal(retraces(r.points),false,JSON.stringify(r.points));
   assert.equal(new Set(r.points.map(p=>p.join(','))).size,r.points.length,'No repeated vertex');
   assert(r.points.some(([x,y])=>x<=-40||x>=540||y<=-40||y>=540));
   assert.equal(r.sourceSide,r.targetSide,'Both ends face the outside passage');
   assert.equal(result[0].data.original,'evidence');assert.deepEqual(result,routeEdges(ns,edges));
 }
});
test('nested return spans reserve separate 24-unit lanes with short spans nearer the block',()=>{
 const ns=[n('a',40,70),n('b',240,70),n('c',440,70),block('family',0,0,700,500,['a','b','c'])];
 const edges=[{id:'long',source:'c',target:'a',autoPorts:true,returnLink:true},{id:'short',source:'b',target:'a',autoPorts:true,returnLink:true}];
 const result=routeEdges(ns,edges),[long,short]=result.map(e=>e.data.route);
 assert.equal(short.lane.side,'top');assert.equal(long.lane.side,'top');
 assert.equal(short.lane.coordinate,-40);assert.equal(long.lane.coordinate,-64);
 assert(result.every(e=>!e.data.route.blocked&&!retraces(e.data.route.points)));
 assert.deepEqual(result,routeEdges(ns,edges));
});
test('return lane avoids a neighboring block instead of stopping inside it',()=>{
 const ns=[n('a',40,70),n('b',240,70),block('family',0,0,500,500,['a','b']),block('neighbor',10,-80,400,70,['other'])];
 const r=routeEdges(ns,[{id:'return',source:'b',target:'a',autoPorts:true,returnLink:true}])[0].data.route;
 assert.equal(r.blocked,false);assert.equal(retraces(r.points),false);
 assert(r.lane.side!=='top'||r.lane.coordinate<=-94,'Lane lies beyond the neighboring block');
 for(let i=1;i<r.points.length;i++)assert.equal(segmentIntersectsBox(r.points[i-1],r.points[i],{x:10,y:-80,width:400,height:70}),false);
});
test('rank return takes an outside lane without moving cards',()=>{
 const ns=[n('a',40,70),n('b',240,70),block('family',0,0,400,220,['a','b'])];
 const before=structuredClone(ns);
 const route=routeEdges(ns,[{id:'return',source:'b',target:'a',axis:'RIGHT',returnLink:true}])[0].data.route;
 assert.equal(route.blocked,false);
 assert(route.points.some(p=>p[0]>=440));
 assert(route.curveSamples.some(p=>p[0]>400));
 assert.deepEqual(ns,before);
});
test('internal connection ignores its containing block',()=>{
 const result=routeEdges([n('a',50,50),n('b',350,50),block('outer',0,0,500,200,['a','b'])],[{id:'inside',source:'a',target:'b'}]);assert.equal(result[0].data.route.blocked,false);
});
test('nested block endpoint ignores ancestors and its own descendants',()=>{
 const result=routeEdges([n('a',60,60),n('b',600,60),block('child',30,30,180,180,['a']),block('outer',0,0,800,260,['a','b'])],[{id:'nested',source:'child',target:'b'}]);assert.equal(result[0].data.route.blocked,false);
});
test('boundary connection avoids unrelated block',()=>{
 const unrelated=block('other',280,-40,180,200,['x']);
 const result=routeEdges([block('left',0,0,180,120,['a']),n('a',20,10),block('right',600,0,180,120,['b']),n('b',620,10),unrelated],[{id:'cross',source:'left',target:'right'}])[0].data.route;
 assert.equal(result.blocked,false);
 for(const [x,y] of result.curveSamples)assert.ok(!(x>280&&x<460&&y>-40&&y<160));
});

test('adaptive ports face vertical and horizontal neighbors in either direction',()=>{
 const ns=[n('top',0,0),n('bottom',0,300),n('right',300,0)];
 const es=[{id:'up',source:'bottom',target:'top',autoPorts:true},{id:'down',source:'top',target:'bottom',autoPorts:true},{id:'horizontal',source:'top',target:'right',autoPorts:true}];
 const routes=routeEdges(ns,es);
 assert.deepEqual(routes.map(e=>[e.data.route.sourceSide,e.data.route.targetSide]),[['top','bottom'],['bottom','top'],['right','left']]);
 assert(routes.every(e=>!e.data.route.blocked));
 assert.deepEqual(routes,routeEdges(ns,es));
});
test('adaptive routing avoids obstacles and takes a nearby outside lane for returns',()=>{
 const obstacle=n('obstacle',200,0);
 const route=routeEdges([n('a',0,0),n('b',400,0),obstacle],[{id:'x',source:'a',target:'b',autoPorts:true}])[0].data.route;
 assert.equal(route.blocked,false);
 for(let i=1;i<route.points.length;i++) assert.equal(segmentIntersectsBox(route.points[i-1],route.points[i],{...obstacle.position,...obstacle.measured}),false);
 const ns=[n('a',40,70),n('b',240,70),block('family',0,0,400,220,['a','b'])];
 const ret=routeEdges(ns,[{id:'return',source:'b',target:'a',autoPorts:true,returnLink:true}])[0].data.route;
 assert.equal(ret.blocked,false);
 assert(ret.points.some(([x,y])=>x<=-40||x>=440||y<=-40||y>=260));
});
