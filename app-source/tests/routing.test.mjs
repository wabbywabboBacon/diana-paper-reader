import {test} from 'node:test';
import {strict as assert} from 'node:assert';
import {routeEdges,segmentIntersectsBox,inputFlags} from '../src/routing.js';
import {routeQuality} from '../qa-route-quality.mjs';
const n=(id,x,y)=>({id,position:{x,y},measured:{width:100,height:100}});
const nodes=[n('a',0,0),n('b',400,0),n('obstacle',200,-20),n('c',400,180)];
const edges=[{id:'1',source:'a',target:'b',data:{tag:42}},{id:'2',source:'a',target:'c'},{id:'3',source:'c',target:'a'}];
test('a clear diagonal dependency turns once and enters the side',()=>{
 const r=routeEdges([n('a',0,0),n('b',800,200)],[{id:'down',source:'a',target:'b',autoPorts:true}])[0].data.route;
 assert.equal(r.sourceSide,'bottom');assert.equal(r.targetSide,'left');assert.equal(r.points.length,3);assert.equal(r.blocked,false);
});
test('a tall detail card keeps horizontal ports to peers on its own row',()=>{
 const tall={...n('a',0,0),measured:{width:100,height:1000}};
 const r=routeEdges([tall,n('b',300,0)],[{id:'peer',source:'a',target:'b',autoPorts:true}])[0].data.route;
 assert.equal(r.sourceSide,'right');assert.equal(r.targetSide,'left');assert.equal(r.blocked,false);
});
test('incoming and outgoing connections on the same side have separate attachment lanes',()=>{
 const routes=routeEdges([{...n('a',0,0),measured:{width:300,height:100}},n('b',0,300),n('c',200,300)],[{id:'in',source:'b',target:'a',autoPorts:true},{id:'out',source:'a',target:'c',autoPorts:true}]);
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
const sharedBlocks=[
  block('networks',220,0,100,100,['a']),
  block('spin',100,220,100,100,['b']),block('hopf',340,220,100,100,['c']),
  block('validation',-120,440,100,100,['d']),
  block('controls',40,440,100,100,['e']),block('ancestry',220,440,100,100,['f']),
  block('organization',400,440,100,100,['g'])
];
const inputEdge=(source,target,role='input')=>({
  id:source+'/'+target,source,target,autoPorts:true,direction:'directed',
  members:[{id:source+'-'+target,v2:{type:'Process',role}}]
});
const sharedEdges=['controls','ancestry','organization'].flatMap(target=>
  ['hopf','networks','spin'].map(source=>inputEdge(source,target)));
test('a complete input group shares a stem and keeps every endpoint and distinct input leg',()=>{
  const edges=[...sharedEdges,inputEdge('spin','validation')];
  const original=structuredClone(edges);
  const routes=routeEdges(sharedBlocks,edges,'DOWN');
  const bundle=routes.filter(e=>e.data.route.bundle);
  assert.equal(bundle.length,9);
  assert.equal(bundle.filter(e=>e.data.route.showArrow).length,3);
  assert.equal(bundle.filter(e=>e.data.route.showMarker).length,1);
  assert.equal(bundle.filter(e=>e.data.route.paint).length,3);
  assert.equal(routes.at(-1).data.route.bundle,undefined);
  assert.deepEqual(edges,original);
  assert.deepEqual(routes.map(e=>e.members),edges.map(e=>e.members));
  for(const e of bundle){
    const {points,marker,curveSamples,blocked}=e.data.route;
    const s=sharedBlocks.find(b=>b.id===e.source),t=sharedBlocks.find(b=>b.id===e.target);
    assert.equal(blocked,false);
    assert.equal(points[0][1],s.position.y+s.measured.height);
    assert.deepEqual(points.at(-1),[t.position.x+50,t.position.y]);
    assert.ok(curveSamples.some(([x,y])=>x===marker.x&&y===marker.y));
    assert.deepEqual(e.data.route.bundle,sharedEdges.map(edge=>edge.id));
  }
  const wire=edges.map(e=>({id:e.id,source:e.source,target:e.target,autoPorts:true,...inputFlags(e)}));
  assert.deepEqual(routeEdges(sharedBlocks,wire,'DOWN').map(e=>e.data.route),routes.map(e=>e.data.route));
});
test('a source forks on its direct stem above the join without picking up other inputs',()=>{
  const fork=['spin','hopf'].map(id=>inputEdge('networks',id,'next'));
  const routes=routeEdges(sharedBlocks,[...sharedEdges,...fork],'DOWN');
  const arm=routes.find(e=>e.source==='networks'&&e.target==='ancestry').data.route;
  const branch=routes.at(-1).data.route;
  assert.deepEqual(arm.points[0],branch.points[0]);
  assert.equal(arm.points[0][0],arm.marker.x);
  assert.equal(branch.marker.x,arm.marker.x);
  assert.ok(branch.marker.y<220);
  assert.deepEqual(branch.bundle,fork.map(e=>e.id));
  assert.deepEqual(arm.bundle,sharedEdges.map(e=>e.id));
  assert.equal(routes.filter(e=>e.data.route.showArrow).length,5);
});
test('partial inputs and mixed roles cannot form a many-to-many group',()=>{
  const pair=sharedEdges.slice(0,6);
  for(const tweak of [
    {members:[...pair[0].members,{v2:{type:'Process',role:'next'}}]},
    {members:[]},{returnLink:true},{direction:'undirected'}
  ]) {
    const edges=[{...pair[0],...tweak},...pair.slice(1)];
    const routes=routeEdges(sharedBlocks,edges);
    assert.ok(routes.every(e=>(e.data.route.bundle?.length??0)<=3));
    if(!tweak.members?.length)assert.equal(routes[0].data.route.bundle,undefined);
  }
  assert.ok(routeEdges(sharedBlocks,pair.slice(1)).every(e=>(e.data.route.bundle?.length??0)<=3));
});
test('one extra input to the middle peer preserves the exact fork, or its mirror join',()=>{
  for(const reverse of [false,true])for(const sideways of [false,true]){
    const box=(id,x,y)=>sideways?n(id,y,x):n(id,x,y);
    const nodes=[box('a',200,reverse?320:0),box('e',440,reverse?320:0),
      ...['b','c','d'].map((id,i)=>box(id,200*i,reverse?0:320))];
    const edge=(u,v)=>reverse?inputEdge(v,u):inputEdge(u,v);
    const edges=[edge('e','c'),...['b','c','d'].map(id=>edge('a',id))];
    const axis=sideways?'RIGHT':'DOWN';
    const routes=routeEdges(nodes,edges,axis).map(e=>e.data.route);
    assert.equal(routes[0].bundle,undefined);
    const group=routes.slice(1);
    for(const r of group)assert.deepEqual(r.bundle,edges.slice(1).map(e=>e.id));
    assert.equal(group.filter(r=>r.showArrow).length,reverse?1:3);
    assert.equal(group.filter(r=>r.showMarker).length,1);
    assert.equal(group[1].points.length,2);
    assert.equal(routeQuality(routes.map((r,i)=>({...edges[i],...r}))).unrelatedOverlapLength,0);
    const wire=edges.map(e=>({id:e.id,source:e.source,target:e.target,autoPorts:true,...inputFlags(e)}));
    assert.deepEqual(routeEdges(nodes,wire,axis).map(e=>e.data.route),routes);
  }
});
test('dragging an obstacle into the fan-out gutter restores individual routes',()=>{
  const routes=routeEdges([...sharedBlocks,n('other',190,333)],sharedEdges);
  assert.ok(routes.every(e=>!e.data.route.bundle));
});
test('a resource reference uses the same clear path rule and stays outside the input bundle',()=>{
  const resource={...inputEdge('code','ancestry'),members:[{v2:{type:'Reference',role:'resource'}}]};
  const routes=routeEdges([...sharedBlocks,block('code',620,100,100,100,['h'])],[...sharedEdges,resource]);
  assert.ok(routes.at(-1).data.route.points.length<=4);
  assert.equal(routes.at(-1).data.route.bundle,undefined);
  assert.equal(routes.at(-1).data.route.blocked,false);
  assert.equal(routes.filter(e=>e.data.route.bundle).length,9);
});
test('crossing a shared input stem stays in the inter-rank gutter instead of circling the destination row',()=>{
  const row=(id,x,y,height)=>block(id,x,y,378,height,[id+'-card']);
  const nodes=[row('networks',884,24,736),row('spin',663,880,354),row('hopf',1105,880,362),
    ...['validation','controls','ancestry','organization','statistics'].map((id,i)=>row(id,i*442,1362,360))];
  const edges=[inputEdge('spin','statistics','next'),inputEdge('hopf','statistics','next'),
    ...sharedEdges,inputEdge('spin','validation')];
  const routed=routeEdges(nodes,edges,'DOWN');
  assert.ok(routed.every(e=>!e.data.route.blocked));
  for(const e of routed.slice(0,2))assert.ok(e.data.route.points.every(([,y])=>y<=1362));
  assert.equal(routed.filter(e=>e.data.route.bundle?.length===9).length,9);
  assert.deepEqual(routed[0].data.route.bundle,edges.slice(0,2).map(e=>e.id));
  assert.equal(routed.at(-1).data.route.bundle,undefined);
});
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
test('a return across two blocks avoids their introductions when a side entry is clear',()=>{
 const nodes=[n('a',24,96),n('b',324,396),block('one',0,0,148,220,['a']),block('two',300,300,148,220,['b'])];
 const edge={...inputEdge('b','a'),returnLink:true};
 const r=routeEdges(nodes,[edge],'DOWN')[0].data.route;
 assert.equal(r.blocked,false);
 for(const box of [{x:14,y:6,width:120,height:60},{x:314,y:306,width:120,height:60}]){
   for(let i=1;i<r.points.length;i++)assert(!segmentIntersectsBox(r.points[i-1],r.points[i],box));
 }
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
