import {dimensions} from './layout.js';
import {nearestVisible} from './map-model.js';
import {repairBlocks,blockGeometry,blockHeader} from './block-layout.js';
import {optimizePeerRows} from './peer-row-order.js';

// Recursive packing reserves the complete measured rectangle of each family.
export function arrangeRankedBlocks(nodes, blocks, model, {optimizePeers=true}={}) {
 const byId=new Map(nodes.map(n=>[n.id,n]));
 const visible=new Set(byId.keys());
 const endpoint=id=>visible.has(id)?id:model.parents?nearestVisible(model,id,visible):null;
 const constraints=(model.raw.logical_order||[]).map(e=>({source:endpoint(e.source),target:endpoint(e.target)})).filter(e=>e.source&&e.target&&e.source!==e.target);
 const ordered=model.ranks.sorted.filter(id=>byId.has(id));
 for(const n of nodes)if(!ordered.includes(n.id))ordered.push(n.id);
 const index=new Map(ordered.map((id,i)=>[id,i]));
 const groups=blocks.map(b=>({...b,cardIds:b.cardIds.filter(id=>byId.has(id))})).filter(b=>b.cardIds.length);
 const subset=(a,b)=>a.every(id=>b.includes(id));
 const parent=new Map();
 for(const g of groups){const p=groups.filter(x=>x!==g&&(x.cardIds.length>g.cardIds.length||(x.cardIds.length===g.cardIds.length&&g.kind==='family'&&x.kind!=='family'))&&subset(g.cardIds,x.cardIds)).sort((a,b)=>a.cardIds.length-b.cardIds.length)[0];if(p)parent.set(g.id,p.id);}
 const positions=new Map();
 const topological=(units,owner,compare,label,sequence=[])=>{
  const out=new Map(units.map(u=>[u.id,new Set()])),degree=new Map(units.map(u=>[u.id,0]));
  const levels=new Map(units.map(u=>[u.id,0]));
  const add=(a,b)=>{if(a&&b&&a!==b&&!out.get(a).has(b)){out.get(a).add(b);degree.set(b,degree.get(b)+1);}};
  for(const edge of constraints)add(owner.get(edge.source),owner.get(edge.target));
  sequence.slice(1).forEach((id,i)=>add(sequence[i],id));
  const queue=units.filter(u=>degree.get(u.id)===0).sort(compare),result=[];
  while(queue.length){const unit=queue.shift();result.push({...unit,level:levels.get(unit.id)});for(const id of out.get(unit.id)){levels.set(id,Math.max(levels.get(id),levels.get(unit.id)+1));degree.set(id,degree.get(id)-1);if(!degree.get(id)){queue.push(units.find(u=>u.id===id));queue.sort(compare);}}}
  if(result.length!==units.length)throw new Error(`Logical ${label} precedence cycle: review block assignments`);
  return result;
 };
 const pack=(g)=>{
  const children=groups.filter(x=>parent.get(x.id)===g.id);
  const covered=new Set(children.flatMap(x=>x.cardIds));
  let units=[...children.map(child=>({id:child.id,first:Math.min(...child.cardIds.map(id=>index.get(id))),child})),...g.cardIds.filter(id=>!covered.has(id)).map(id=>({id,first:index.get(id)}))];
  let y=48,anchorWidth=0;const placements=[];
  if(g.kind==='family'&&g.anchorId&&byId.has(g.anchorId)){
   const anchor=units.findIndex(unit=>unit.id===g.anchorId);
   if(anchor>=0){units.splice(anchor,1);const size=dimensions(byId.get(g.anchorId));placements.push({id:g.anchorId,x:32,y});anchorWidth=size.width;y+=size.height+64;}
  }
  const owner=new Map();for(const unit of units)for(const id of unit.child?.cardIds||[unit.id])owner.set(id,unit.id);
  const sequence=g.arrangement==='sequence'?[...new Set((model.cards?.get(g.anchorId)?.children||g.cardIds).map(id=>owner.get(id)).filter(Boolean))]:[];
  units=topological(units,owner,(a,b)=>a.first-b.first||a.id.localeCompare(b.id),`group ${g.id}`,sequence);
  // A row is one dependency level, never a fixed number of cards. Nested
  // families remain measured rectangles; their header is not a prerequisite.
  let rows=[];
  for(const unit of units){const item=unit.child?pack(unit.child):{...dimensions(byId.get(unit.id)),placements:[{id:unit.id,x:0,y:0}]};(rows[unit.level]??=[]).push({...item,id:unit.id});}
  const rowWidths=rows.map(row=>row.reduce((n,item)=>n+item.width,0)+48*(row.length-1));
  const width=Math.max(anchorWidth,...rowWidths,g.introduction?292:0);
  if(optimizePeers){
   const peerOwner=new Map(owner);if(anchorWidth)peerOwner.set(g.anchorId,g.anchorId);
   const links=[...constraints,...(model.raw.links||[]).filter(e=>e.kind!=='containment').map(e=>({source:endpoint(e.source),target:endpoint(e.target)}))]
    .map(e=>({source:peerOwner.get(e.source),target:peerOwner.get(e.target)})).filter(e=>e.source&&e.target&&e.source!==e.target);
   const fixedPositions=anchorWidth?new Map([[g.anchorId,{x:width/2,y:-dimensions(byId.get(g.anchorId)).height/2-64}]]):new Map();
   rows=optimizePeerRows(rows,links,{gap:48,width,fixedPositions});
  }
  rows.forEach((row,i)=>{
   let x=32+(width-rowWidths[i])/2;
   for(const item of row){for(const p of item.placements)placements.push({id:p.id,x:p.x+x,y:p.y+y});x+=item.width+48;}
   y+=Math.max(...row.map(item=>item.height))+64;
  });
  if(rows.length)y-=64;
  const anchor=placements.find(p=>p.id===g.anchorId);
  if(g.kind==='family'&&anchor)anchor.x=32+(width-dimensions(byId.get(g.anchorId)).width)/2;
  const extra=blockHeader(g,width+48)-48;
  if(extra)for(const placement of placements)placement.y+=extra;
  return {width:width+64,height:y+32+extra,placements};
 };
 const roots=groups.filter(g=>!parent.has(g.id));const assigned=new Set(roots.flatMap(g=>g.cardIds));
 for(const id of ordered)if(!assigned.has(id))roots.push({id:`unassigned:${id}`,cardIds:[id]});
 const owner=new Map(roots.flatMap(g=>g.cardIds.map(id=>[id,g.id]))),byRoot=new Map(roots.map(g=>[g.id,g]));
 const parts=['background','methods','results','discussion'];
 const metadata=id=>{const root=byRoot.get(id),raw=(model.raw.view_blocks||[]).find(b=>b.id===id),coord=model.ranks.coordinates.get(root.cardIds[0]);return [parts.indexOf(coord?.part),raw?.order??Infinity,Math.min(...root.cardIds.map(x=>index.get(x)))];};
 const compareRoots=(a,b)=>{const x=metadata(a),y=metadata(b);for(let i=0;i<x.length;i++)if(x[i]!==y[i])return x[i]-y[i];return a.localeCompare(b);};
 const sorted=topological(roots,owner,(a,b)=>compareRoots(a.id,b.id),'block').map(x=>x.id);
 for(let i=1;i<sorted.length;i++)if(metadata(sorted[i])[0]<metadata(sorted[i-1])[0])throw new Error('Logical block precedence reverses part order');
 const packed=sorted.map(id=>pack(byRoot.get(id))),width=Math.max(0,...packed.map(item=>item.width));
 let y=24;for(const item of packed){const x=(width-item.width)/2;for(const p of item.placements)positions.set(p.id,{x:p.x+x,y:p.y+y});y+=item.height+48;}
 return nodes.map(n=>({...n,position:positions.get(n.id)??{x:32,y}}));
}

// Expansion and detail growth reflow just the affected logical block. This also
// moves following rows when a nested family grows. Hold the interacted card and
// preserve the order of surrounding blocks on either side of that fixed anchor.
export function repairRankedBlock(nodes,blocks,anchorId,model) {
 const family=blocks.filter(b=>b.cardIds.includes(anchorId)).sort((a,b)=>b.cardIds.length-a.cardIds.length)[0];
 const anchor=nodes.find(n=>n.id===anchorId);
 if(!family||!anchor)return repairBlocks(nodes,blocks,anchorId,{direction:'DOWN'});
 const ids=new Set(family.cardIds);
 const localBlocks=blocks.filter(b=>b.cardIds.every(id=>ids.has(id)));
 const laid=arrangeRankedBlocks(nodes.filter(n=>ids.has(n.id)),localBlocks,model);
 const origin=laid.find(n=>n.id===anchorId).position;
 const positions=new Map(laid.map(n=>[n.id,{x:n.position.x+anchor.position.x-origin.x,y:n.position.y+anchor.position.y-origin.y}]));
 const result=nodes.map(n=>positions.has(n.id)?{...n,position:positions.get(n.id)}:{...n,position:{...n.position}});
 // Obtain the same canonical root ordering as initial layout without packing
 // every nested family again. Each root is treated as one ordering unit.
 const roots=blocks.filter(b=>!blocks.some(p=>p!==b&&(p.cardIds.length>b.cardIds.length||(p.cardIds.length===b.cardIds.length&&b.kind==='family'&&p.kind!=='family'))&&b.cardIds.every(id=>p.cardIds.includes(id))));
 const assigned=new Set(roots.flatMap(b=>b.cardIds));
 for(const n of result)if(!assigned.has(n.id))roots.push({id:`unassigned:${n.id}`,cardIds:[n.id]});
 const owner=new Map(roots.flatMap(b=>b.cardIds.map(id=>[id,b.id]))),visible=new Set(result.map(n=>n.id));
 const endpoint=id=>visible.has(id)?id:model.parents?nearestVisible(model,id,visible):null;
 const edges=(model.raw.logical_order||[]).map(e=>({source:owner.get(endpoint(e.source)),target:owner.get(endpoint(e.target))})).filter(e=>e.source&&e.target&&e.source!==e.target);
 const index=new Map(model.ranks.sorted.map((id,i)=>[id,i])),parts=['background','methods','results','discussion'];
 const metadata=b=>[parts.indexOf(model.ranks.coordinates.get(b.cardIds[0])?.part),(model.raw.view_blocks||[]).find(x=>x.id===b.id)?.order??Infinity,Math.min(...b.cardIds.map(id=>index.get(id)??Infinity))];
 const compare=(a,b)=>{const x=metadata(a),y=metadata(b);for(let i=0;i<x.length;i++)if(x[i]!==y[i])return x[i]-y[i];return a.id.localeCompare(b.id)};
 const pending=[...roots],ordered=[];
 while(pending.length){const ready=pending.filter(b=>!edges.some(e=>e.target===b.id&&pending.some(p=>p.id===e.source))).sort(compare);if(!ready.length)throw new Error('Logical block precedence cycle: review block assignments');const next=ready[0];ordered.push(next);pending.splice(pending.indexOf(next),1)}
 const anchorIndex=ordered.findIndex(b=>b.cardIds.includes(anchorId));
 const geometry=b=>blockGeometry(blocks,result).find(x=>x.id===b.id)??(()=>{const n=result.find(x=>x.id===b.cardIds[0]);return {...n.position,...dimensions(n)}})();
 const shift=(b,dy)=>{for(const n of result)if(b.cardIds.includes(n.id))n.position.y+=dy};
 for(let i=anchorIndex-1;i>=0;i--){const a=geometry(ordered[i]),b=geometry(ordered[i+1]);const dy=b.y-32-(a.y+a.height);if(dy<0)shift(ordered[i],dy)}
 for(let i=anchorIndex+1;i<ordered.length;i++){const a=geometry(ordered[i-1]),b=geometry(ordered[i]);const dy=a.y+a.height+32-b.y;if(dy>0)shift(ordered[i],dy)}
 return result;
}
