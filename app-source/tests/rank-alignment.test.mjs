import assert from 'node:assert/strict';
import test from 'node:test';
import {alignProcessRows} from '../src/peer-row-order.js';
import {routeEdges} from '../src/routing.js';

const peer=(id,width=240)=>({id,width});
const link=(source,target)=>({id:source+'-'+target,source,target,process:true,
  autoPorts:true,direction:'directed',members:[{v2:{type:'Process',role:'input'}}]});
const graph=[link('raw','a'),link('raw','b'),link('a','check'),
  link('a','combine'),link('b','combine'),
  ...['first','second','third'].flatMap(t=>['a','b','raw'].map(s=>link(s,t)))];
const layout=(rows,edges=graph)=>{
  const gap=64,width=Math.max(...rows.map(r=>r.reduce((w,b)=>w+b.width+gap,-gap)));
  const {centers,gaps}=alignProcessRows(rows,edges,{gap,baseGap:120,width});
  let y=0;
  const nodes=rows.flatMap((row,i)=>{
    const result=row.map(({id,width})=>({id,position:{x:centers.get(id)-width/2,y},measured:{width,height:200}}));
    y+=200+gaps[i];
    return result;
  });
  return {centers,gaps,nodes,width};
};

test('alignment works in both directions across widths, before ports are chosen',()=>{
  for(const w of [180,330,540])for(const mirror of [false,true]){
    const rows=[['raw'],['a','b'],['check','combine','first','second','third']]
      .map(r=>(mirror?r.toReversed():r).map(id=>peer(id,w)));
    const {centers,gaps,nodes,width}=layout(rows);
    assert.equal(centers.get('raw'),width/2);
    assert.equal(centers.get('a'),centers.get('check'));
    assert.equal((centers.get('a')+centers.get('b'))/2,centers.get('combine'));
    assert.deepEqual(gaps.slice(0,2),[120,240]);
    const paths=new Map(routeEdges(nodes,graph,'DOWN').map(e=>[e.id,e.data.route]));
    assert.deepEqual(paths.get('a-check').points,[[centers.get('check'),520],[centers.get('check'),760]]);
    for(const source of ['a','b']){
      const {from,to}=paths.get(source+'-combine').sharedStem;
      assert.equal(from[0],centers.get('combine'));
      assert.equal(from[0],to[0]);
      assert.equal(to[1]-from[1],60);
    }
    assert.equal([...paths.values()].filter(r=>r.transfer).length,1);
  }
});

test('use spare room only, including for incompatible alignment requests',()=>{
  const rows=[[peer('a',280),peer('b',190),peer('c',350)],
    [peer('left',530),peer('middle',370),peer('right',230)]];
  const edges=[link('a','right'),link('c','left')];
  const {nodes,width,gaps}=layout(rows,edges);
  assert.deepEqual(layout(rows,edges.toReversed()).nodes,nodes);
  assert.equal(gaps[0],120);
  for(const n of nodes){
    assert(n.position.x>=0&&n.position.x+n.measured.width<=width);
  }
  for(const i of [0,1,3,4])assert(nodes[i+1].position.x>=nodes[i].position.x+nodes[i].measured.width+64);
});

test('reserve space by number of rails and ignore references, duplicates and returns',()=>{
  const rows=[['a','b'],['first','second','third']].map(r=>r.map(id=>peer(id)));
  const sets=['first','second'].flatMap(t=>['a','b'].map(s=>link(s,t)));
  assert.equal(layout(rows,sets).gaps[0],180);
  const simple=[link('a','first'),link('a','first'),link('second','b'),{...link('b','first'),process:false}];
  assert.equal(layout(rows,simple).gaps[0],120);
  assert.equal(layout(rows,simple).centers.get('a'),layout(rows,simple).centers.get('first'));
});

test('shared input routes and both resource edges are independent of names and paper sections',()=>{
  for(const mirror of [false,true]){
    const rows=[['raw'],['a','b'],['check','combine','first','second','third']]
      .map(row=>(mirror?row.toReversed():row).map(id=>peer(id)));
    const {nodes,centers}=layout(rows);
    nodes.push({id:'repository',position:{x:centers.get('a')-120,y:40},measured:{width:240,height:100}});
    const refs=['a','second'].map(t=>({...link('repository',t),members:[{v2:{type:'Reference',role:'resource'}}]}));
    const links=[...graph,...refs];
    const edges=routeEdges(nodes,links,'DOWN');
    const ids=new Map(nodes.map((n,i)=>[n.id,'unit-'+(nodes.length-i)]));
    const renamed=routeEdges(nodes.map(n=>({...n,id:ids.get(n.id),part:'results'})),
      links.map((e,i)=>({...e,id:'edge-'+i,source:ids.get(e.source),target:ids.get(e.target)})),'DOWN');
    const shape=es=>es.map(({data:{route:r}})=>[r.points,r.paint,r.transfer,r.showArrow,r.junctions]);
    assert.deepEqual(shape(renamed),shape(edges));
    assert.deepEqual(edges.filter(e=>e.source==='repository').map(e=>e.target),['a','second']);
    assert.equal(edges.find(e=>e.data.route.transfer).data.route.transfer.side,mirror?-1:1);
    assert(edges.every(e=>!e.data.route.captions));
  }
});
