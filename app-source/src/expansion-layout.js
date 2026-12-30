import {dimensions} from './layout.js';
import {blockGeometry} from './block-layout.js';
import {arrangeRankedBlocks,repairRankedBlock} from './ranked-layout.js';

// Use the pre-click rectangles to distinguish peers from earlier/later ranks.
// A new family boundary can extend beyond the old card on all four sides.
export function expansionBounds(nodes,blocks){
 return new Map([
  ...nodes.map(n=>[n.id,{...n.position,...dimensions(n)}]),
  ...blockGeometry(blocks,nodes).map(b=>[b.id,b])
 ]);
}

const end=(b,axis)=>b[axis]+(axis==='x'?b.width:b.height);
const overlaps=(a,b,axis,gap=0)=>a[axis]<end(b,axis)+gap&&b[axis]<end(a,axis)+gap;

// Within a section, preserve the row. Within a family, preserve the column.
// Each displaced sibling travels intact. Stop as soon as the gap absorbs
// the new space, including on the next row where only some peers may collide.
function makeRoom(items,active,inFamily,outer,move){
 const rank=inFamily?'x':'y',peer=inFamily?'y':'x';
 const band=items.filter(b=>overlaps(active.old,b.old,rank));
 const push=(fixed,others,axis,gap,sign)=>{
  const across=axis==='x'?'y':'x';
  others.sort((a,b)=>sign*(a.old[axis]-b.old[axis]));
  for(const item of others){
   let delta=0;
   for(const obstacle of fixed){
    if(!obstacle.moved||!overlaps(item,obstacle,across,24))continue;
    // Retain a pre-existing tight gap instead of inflating it on every click.
    const [left,right]=sign>0?[obstacle,item]:[item,obstacle];
    // Let a fresh family border consume spare space on its leading edge.
    // Only push predecessors back if even the routing clearance won't fit.
    const clearance=Math.min(sign<0?24:gap,Math.max(0,right.old[axis]-end(left.old,axis)));
    delta=Math.max(delta,end(left,axis)+clearance-right[axis]);
   }
   if(delta>0){
    item[axis]+=sign*delta;
    move(item.cardIds,axis,sign*delta);
    item.moved=true;
   }
   fixed.push(item);
  }
 };
 active.moved=true;
 for(const sign of [-1,1]){
  const onSide=(b,axis)=>sign*(b.old[axis]-active.old[axis])>0;
  push([active],band.filter(b=>onSide(b,peer)),peer,inFamily?28:outer?64:48,sign);
  // Leave the baseline inter-rank channel for progressive routes.
  push([...band],items.filter(b=>!band.includes(b)&&onSide(b,rank)),rank,outer?120:64,sign);
 }
}

export function placeRankedExpansion(nodes,blocks,anchorId,model,before,displayEdges){
 const family=blocks.find(b=>b.kind==='family'&&b.anchorId===anchorId);
 // e.g. a reference reveal with no containment family
 if(!family||nodes.some(n=>!before.has(n.id)&&!family.cardIds.includes(n.id)))
  return repairRankedBlock(nodes,blocks,anchorId,model);
 const result=nodes.map(n=>({...n,position:{...n.position}}));
 const byId=new Map(result.map(n=>[n.id,n]));
 const local=blocks.filter(b=>b.cardIds.every(id=>family.cardIds.includes(id)));
 const packed=arrangeRankedBlocks(result.filter(n=>family.cardIds.includes(n.id)),local,model,{displayEdges});
 const anchor=byId.get(anchorId),origin=packed.find(n=>n.id===anchorId).position;
 // Keep the first child level at or below the clicked card. Centering the
 // anchor on a long column would push every preceding rank upwards.
 const top=Math.min(origin.y,...packed.map(n=>n.position.y),
  ...blockGeometry(local,packed).filter(b=>b.id!==family.id).map(b=>b.y));
 for(const n of packed)if(n.id!==anchorId){
  byId.get(n.id).position={x:anchor.position.x+(n.position.x-origin.x),y:anchor.position.y+(n.position.y-top)};
 }
 const move=(ids,axis,delta)=>{for(const id of ids)byId.get(id).position[axis]+=delta};
 for(let active=family;active;){
  const parent=blocks.find(b=>b.id===active.parentId);
  const nested=blocks.filter(b=>b.parentId===active.parentId);
  const covered=new Set(nested.flatMap(b=>b.cardIds));
  const ids=parent?.cardIds??[...byId.keys()];
  const siblings=[...nested,...ids.filter(id=>!covered.has(id)).map(id=>({id,cardIds:[id]}))];
  const now=expansionBounds(result,blocks);
  const items=siblings.map(b=>({...now.get(b.id),id:b.id,cardIds:b.cardIds,
   old:before.get(b.id)??before.get(b.anchorId)}));
  if(items.some(item=>!item.old))return repairRankedBlock(nodes,blocks,anchorId,model);
  makeRoom(items,items.find(b=>b.id===active.id),parent?.kind==='family',!parent,move);
  active=parent;
 }
 return result;
}

// Keep only displacement deltas, so undo/back and saved views need no DOM
// snapshots. Never restore a stale position after a drag, resize or Tidy.
export function recordExpansion(trail=[],id,prior,positions){
 const changed=Object.fromEntries(Object.entries(prior).filter(([key,p])=>
  p.x!==positions[key]?.x||p.y!==positions[key]?.y));
 const added=Object.keys(positions).filter(key=>!prior[key]);
 return [...trail,{id,changed,added}];
}

export function collapseExpansion(view,id){
 const positions={...view.positions},trail=[...(view.expansionTrail||[])];
 if(trail.at(-1)?.id!==id)return {positions,expansionTrail:[]};
 // "Show more" may have added another layer to the same family.
 while(trail.at(-1)?.id===id){
  const {changed,added}=trail.pop();
  for(const key of added)delete positions[key];
  Object.assign(positions,changed);
 }
 return {positions,expansionTrail:trail};
}
