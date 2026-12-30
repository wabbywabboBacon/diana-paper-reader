import test from 'node:test';
import assert from 'node:assert/strict';
import {routeEdges} from '../src/routing.js';
import {exactPaths} from '../src/progressive-routes.js';
import {optimizePeerRows} from '../src/peer-row-order.js';

const node=(id,x,y)=>({id,position:{x,y},measured:{width:120,height:100}});
const link=(source,target)=>({id:source+'-'+target,source,target,autoPorts:true,direction:'directed',
  members:[{v2:{type:'Process',role:target==='early'?'next':'input'}}]});
const nodes=[node('a',160,200),node('b',360,200),node('x',650,0),
  node('early',0,420),node('late1',260,420),node('late2',500,420),node('late3',740,420)];
const links=[link('a','early'),link('b','early'),
  ...['late1','late2','late3'].flatMap(t=>['a','b','x'].map(s=>link(s,t)))];
test('a shared process branches before an additional input joins, in either direction',()=>{
  for(const side of [1,-1]){
    const layout=nodes.map(n=>node(n.id,n.position.x*side,n.position.y));
    const edges=routeEdges(layout,links,'DOWN');
    const routes=new Map(edges.map(e=>[e,e.data.route]));
    assert(exactPaths(routes));
    assert.deepEqual(edges.map(e=>e.id),links.map(e=>e.id));
    const legs=[...routes.values()];
    assert.equal(legs.filter(r=>r.showArrow).length,4);
    assert.deepEqual(legs.filter(r=>r.showMarker).map(r=>r.bundle.length),[2,9]);
    assert.deepEqual(legs.filter(r=>r.transfer).map(r=>r.transfer.side),[side]);
    assert(legs.every(r=>!r.blocked));
    assert(legs.slice(0,2).every(r=>r.sharedStem));
    assert(legs.every(r=>!r.showArrow||r.paint));
  }
});
test('tracing rejects an accidental entry to the first junction',()=>{
  const routes=new Map(routeEdges(nodes,links,'DOWN').map(e=>[e,e.data.route]));
  const bad=[...routes].find(([e])=>e.source==='x')[1];
  const joint=[...routes.values()][0].sharedStem.from;
  bad.points=[bad.points[0],[joint[0],bad.points[0][1]],joint,[joint[0],bad.points.at(-1)[1]],bad.points.at(-1)];
  assert(!exactPaths(routes));
});
test('incomplete, obstructed or differently typed paths fall back without a false junction',()=>{
  const modified=links.map(e=>e.source==='b'&&e.target==='early'?{...e,members:[{v2:{type:'Supports'}}]}:e);
  for(const [layout,edges] of [[nodes,modified],[nodes,links.slice(1)],[[...nodes,node('obstacle',300,304)],links]]){
    const routed=routeEdges(layout,edges,'DOWN');
    assert(routed.every(e=>!e.data.route.transfer));
    assert.deepEqual(routed.map(e=>e.id),edges.map(e=>e.id));
  }
});
test('peer search places the smaller calculation beside its own inputs without changing rank',()=>{
  const rows=[['x'],['a','b'],['late2','onlyA','late3','late1','early']]
    .map(row=>row.map(id=>({id,width:120,height:100})));
  const edges=[...links,link('a','onlyA'),link('x','a'),link('x','b')].map(e=>({...e,process:true}));
  const result=optimizePeerRows(rows,edges);
  assert.deepEqual(result.map(row=>row.map(n=>n.id).sort()),rows.map(row=>row.map(n=>n.id).sort()));
  const last=result[2].map(n=>n.id);
  if(result[1][0].id==='b')last.reverse();
  assert.deepEqual(last.slice(0,2),['onlyA','early']);
});
