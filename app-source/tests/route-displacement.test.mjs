import test from 'node:test';
import assert from 'node:assert/strict';
import {isDeepStrictEqual} from 'node:util';
import {untangleRoutes} from '../src/untangle-routes.js';
import {exactPaths} from '../src/progressive-routes.js';
import {segmentIntersectsBox} from '../src/routing.js';

// A B C     B→E cuts across A→F. Two clear paths run around the outside
// D E F     to D. Reopening a single wire or a pair leaves the crossing.
const wires=[
  ['B','E',[[260,80],[260,170]]],
  ['D','E',[[120,210],[200,210]]],
  ['B','D',[[220,0],[220,-10],[-10,-10],[-10,160],[20,160],[20,170]]],
  ['B','C',[[320,40],[400,40]]],
  ['C','D',[[420,0],[420,-20],[-20,-20],[-20,190],[0,190]]],
  ['C','F',[[460,80],[460,170]]],
  ['A','F',[[100,80],[100,150],[420,150],[420,170]]]
];
const points=e=>e.data.route.points;
const spans=e=>points(e).slice(1).map((p,i)=>[points(e)[i],p]);
// These links have separate ports. Check contact at corners and parallel
// overlap too, so turning the crossing into a false join cannot pass.
function contacts(edges){
  const pairs=[];
  const touches=([a,b],[c,d])=>[0,1].every(k=>
    Math.max(Math.min(a[k],b[k]),Math.min(c[k],d[k]))<=Math.min(Math.max(a[k],b[k]),Math.max(c[k],d[k])));
  for(const [i,e] of edges.entries())for(const f of edges.slice(i+1)){
    if(spans(e).some(line=>spans(f).some(other=>touches(line,other))))pairs.push([e.id,f.id]);
  }
  return pairs;
}

for(const axis of ['DOWN','RIGHT']){
  test('displace an initially clear path to escape a trapped crossing, '+axis,()=>{
    const orient=([x,y])=>axis==='DOWN'?[x,y]:[y,x];
    const [width,height]=orient([120,80]);
    const boxes=Array.from('ABCDEF',(id,i)=>{
      const [x,y]=orient([i%3*200,Math.floor(i/3)*170]);
      return {id,x,y,width,height};
    });
    const edges=wires.map(([source,target,path],i)=>({source,target,id:'edge-'+i,
      autoPorts:true,axis,data:{route:{points:path.map(orient)}}}));
    const before=structuredClone(edges);
    const collisions=contacts(before);
    assert.deepEqual(collisions,[[before[0].id,before.at(-1).id]]);
    const trapped=new Set(collisions.flat());
    const result=untangleRoutes(boxes,edges,pts=>({safe:true,curveSamples:pts}));
    const identity=({id,source,target})=>[id,source,target];
    assert.deepEqual(result.map(identity),before.map(identity));
    assert.ok(result.some((e,i)=>!trapped.has(e.id)&&!isDeepStrictEqual(points(e),points(before[i]))));
    assert.deepEqual(contacts(result),[]);
    assert.ok(exactPaths(new Map(result.map(e=>[e,e.data.route]))));
    const onCard=(id,[x,y])=>{
      const b=boxes.find(box=>box.id===id);
      return x>=b.x&&x<=b.x+width&&y>=b.y&&y<=b.y+height&&
        (x===b.x||x===b.x+width||y===b.y||y===b.y+height);
    };
    for(const e of result){
      assert.ok(onCard(e.source,points(e)[0])&&onCard(e.target,points(e).at(-1)));
      for(const [a,b] of spans(e))assert.ok(boxes.every(box=>!segmentIntersectsBox(a,b,box)));
    }
  });
}
