import {flankChecks} from './branches.js';
import {dimensions} from './layout.js';
import {nearestVisible} from './map-model.js';
import {repairBlocks,blockGeometry,blockHeader} from './block-layout.js';
import {alignProcessRows,optimizePeerRows,orderFamilyColumns,refineLinkedRows} from './peer-row-order.js';

// Recursive packing reserves the complete measured rectangle of each family.
export function arrangeRankedBlocks(nodes, blocks, model, {optimizePeers=true,repairAnchor=null,displayEdges}={}) {
 const byId=new Map(nodes.map(n=>[n.id,n]));
 const visible=new Set(byId.keys());
 const projected=new Map();
 const endpoint=id=>{
  if(visible.has(id))return id;
  if(!projected.has(id))projected.set(id,model.parents?nearestVisible(model,id,visible):null);
  return projected.get(id);
 };
 const constraints=(model.raw.logical_order||[]).map(e=>({source:endpoint(e.source),target:endpoint(e.target)})).filter(e=>e.source&&e.target&&e.source!==e.target);
 const ordered=model.ranks.sorted.filter(id=>byId.has(id));
 for(const n of nodes)if(!ordered.includes(n.id))ordered.push(n.id);
 const index=new Map(ordered.map((id,i)=>[id,i]));
 const groups=blocks.map(b=>({...b,cardIds:b.cardIds.filter(id=>byId.has(id))})).filter(b=>b.cardIds.length);
 const subset=(a,b)=>a.every(id=>b.includes(id));
 const parent=new Map();
 for(const g of groups){const p=groups.filter(x=>x!==g&&(x.cardIds.length>g.cardIds.length||(x.cardIds.length===g.cardIds.length&&g.kind==='family'&&x.kind!=='family'))&&subset(g.cardIds,x.cardIds)).sort((a,b)=>a.cardIds.length-b.cardIds.length)[0];if(p)parent.set(g.id,p.id);}
 const positions=new Map();
 const topological=(units,owner,compare,label,sequence=[],section=()=>0)=>{
  const out=new Map(units.map(u=>[u.id,new Set()])),degree=new Map(units.map(u=>[u.id,0]));
  const levels=new Map(units.map(u=>[u.id,0]));
  const add=(a,b)=>{if(a&&b&&a!==b&&!out.get(a).has(b)){out.get(a).add(b);degree.set(b,degree.get(b)+1);}};
  for(const edge of constraints)add(owner.get(edge.source),owner.get(edge.target));
  sequence.slice(1).forEach((id,i)=>add(sequence[i],id));
  const queue=units.filter(u=>degree.get(u.id)===0).sort(compare),result=[];
  while(queue.length){
   const unit=queue.shift();
   result.push({...unit,level:levels.get(unit.id)});
   for(const id of out.get(unit.id)){
    if(section(id)===section(unit.id))levels.set(id,Math.max(levels.get(id),levels.get(unit.id)+1));
    degree.set(id,degree.get(id)-1);
    if(!degree.get(id)){queue.push(units.find(u=>u.id===id));queue.sort(compare);}
   }
  }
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
  if(model.raw.diana_version===2 && g.kind==='family' && rows.length){
   // A column is one dependency level. Parallel steps share its x coordinate.
   // The family occupies a single measured rectangle in its parent block.
   const peerGap=28;
   const columns=optimizePeers&&!repairAnchor?orderFamilyColumns(rows,displayEdges,peerGap):rows.slice();
   if(repairAnchor){
    // Reopening a detail changes heights, not the order of this family.
    const priorY=item=>Math.min(...item.placements.map(p=>byId.get(p.id)?.position?.y??Infinity));
    for(const col of columns)col.sort((a,b)=>priorY(a)-priorY(b));
   }
   if(anchorWidth)columns.unshift([{...dimensions(byId.get(g.anchorId)),placements:[{id:g.anchorId,x:0,y:0}]}]);
   const heights=columns.map(col=>col.reduce((h,c)=>h+c.height,0)+(col.length-1)*peerGap);
   const body=Math.max(...heights),width=columns.reduce((w,col)=>w+Math.max(...col.map(c=>c.width)),0)+(columns.length-1)*64;
   const top=blockHeader(g,width+48);
   let x=32;
   placements.length=0;
   columns.forEach((col,i)=>{
    let y=top+(body-heights[i])/2;
    for(const item of col){
     for(const p of item.placements)placements.push({...p,x:x+p.x,y:y+p.y});
     y+=item.height+peerGap;
    }
    x+=Math.max(...col.map(c=>c.width))+64;
   });
   return {width:width+64,height:top+body+32,placements};
  }
  if(model.raw.diana_version===2 && children.length){
   // Expanded families get their own lanes. Keep collapsed peers together.
   const families=new Set(children.map(c=>c.id));
   rows=rows.flatMap(row=>{
    const peers=row.filter(c=>!families.has(c.id));
    return [...(peers.length?[peers]:[]),...row.filter(c=>families.has(c.id)).map(c=>[c])];
   });
  }
  const rowWidths=rows.map(row=>row.reduce((n,item)=>n+item.width,0)+48*(row.length-1));
  const width=Math.max(anchorWidth,...rowWidths,g.introduction?292:0);
  let tracks;
  if(optimizePeers||model.raw.diana_version===2){
   const peerOwner=new Map(owner);if(anchorWidth)peerOwner.set(g.anchorId,g.anchorId);
   const links=[...constraints,...(model.raw.links||[]).filter(e=>e.kind!=='containment').map(e=>({...e,source:endpoint(e.source),target:endpoint(e.target)}))]
    .map(e=>({source:peerOwner.get(e.source),target:peerOwner.get(e.target),process:e.v2?.type==='Process'})).filter(e=>e.source&&e.target&&e.source!==e.target);
   const fixedPositions=anchorWidth?new Map([[g.anchorId,{x:width/2,y:-dimensions(byId.get(g.anchorId)).height/2-64}]]):new Map();
   if(optimizePeers)rows=optimizePeerRows(rows,links,{gap:48,width,fixedPositions});
   if(model.raw.diana_version===2)tracks=alignProcessRows(rows,links,{gap:48,baseGap:64,width,align:optimizePeers});
  }
  rows.forEach((row,i)=>{
   let x=32+(width-rowWidths[i])/2;
   for(const item of row){
    const left=tracks?32+tracks.centers.get(item.id)-item.width/2:x;
    for(const p of item.placements)placements.push({id:p.id,x:p.x+left,y:p.y+y});
    x+=item.width+48;
   }
   y+=Math.max(...row.map(item=>item.height))+(tracks?.gaps[i]??64);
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
 const metadata=id=>{const root=byRoot.get(id),raw=(model.raw.view_blocks||[]).find(b=>b.id===id),coord=model.ranks.coordinates.get(root.cardIds[0]);return [parts.indexOf(coord?.part??raw?.part),raw?.order??Infinity,Math.min(...root.cardIds.map(x=>index.get(x)))];};
 const compareRoots=(a,b)=>{const x=metadata(a),y=metadata(b);for(let i=0;i<x.length;i++)if(x[i]!==y[i])return x[i]-y[i];return a.localeCompare(b);};
 const part=id=>metadata(id)[0];
 const sorted=topological(roots,owner,(a,b)=>compareRoots(a.id,b.id),'block',[],part);
 for(let i=1;i<sorted.length;i++)if(part(sorted[i].id)<part(sorted[i-1].id))throw new Error('Logical block precedence reverses part order');
 if(model.raw.diana_version===2){
  const links=[...constraints,...(model.raw.links||[]).filter(e=>e.kind!=='containment')]
   .map(e=>({source:owner.get(endpoint(e.source)),target:owner.get(endpoint(e.target)),process:e.v2?.type==='Process'}))
   .filter(e=>e.source&&e.target&&e.source!==e.target);
  const projectedOwner=id=>owner.get(endpoint(id));
  return parallelBlocks({nodes,groups,sorted,part,pack,links,raw:model.raw,repairAnchor,projectedOwner,optimizePeers,displayEdges});
 }
 const packed=sorted.map(g=>pack(g)),width=Math.max(0,...packed.map(item=>item.width));
 let y=24;for(const item of packed){const x=(width-item.width)/2;for(const p of item.placements)positions.set(p.id,{x:p.x+x,y:p.y+y});y+=item.height+48;}
 return nodes.map(n=>({...n,position:positions.get(n.id)??{x:32,y}}));
}

// Consult the complete block, including hidden children. Omitting a scientific
// link in Focus must never turn an ordinary procedure into a software note.
function resourceOnly(block,raw,projectedOwner){
 const full=raw.view_blocks?.find(b=>b.id===block.id);
 const members=new Set([...block.cardIds,...(full?.members??[]),...(full?.roots??[])]);
 const belongs=id=>members.has(id)||projectedOwner(id)===block.id;
 const external=e=>belongs(e.source)!==belongs(e.target);
 if(raw.logical_order?.some(external))return false;
 const links=(raw.links||[]).filter(external);
 return links.length>0&&links.every(e=>e.v2?.type==='Reference'&&e.v2.role==='resource');
}

const rowGap=120, peerGap=64, sideGap=144;
const rowWidth=row=>row.reduce((w,item)=>w+item.width,0)+(row.length-1)*peerGap;

function parallelBlocks({nodes,groups,sorted,part,pack,links,raw,repairAnchor,projectedOwner,optimizePeers,displayEdges}){
 const held=nodes.find(n=>n.id===repairAnchor), home=held&&projectedOwner(repairAnchor);
 // Use the actual block bounds, including wrapped introductions and nested
 // padding. During a repair retain the user positions of unaffected families.
 const positions=new Map(nodes.map(n=>[n.id,n.position]));
 for(const root of sorted){
  if(held&&root.id!==home)continue;
  const {placements}=pack(root);
  const anchor=held&&placements.find(p=>p.id===repairAnchor);
  const dx=anchor?held.position.x-anchor.x:0,dy=anchor?held.position.y-anchor.y:0;
  for(const p of placements)positions.set(p.id,{x:p.x+dx,y:p.y+dy});
 }
 const placed=nodes.map(n=>({...n,position:positions.get(n.id)}));
 const rects=new Map(blockGeometry(groups,placed).map(b=>[b.id,b]));
 const bands=new Map();
 for(const root of sorted){
  const p=part(root.id);
  if(!bands.has(p))bands.set(p,{rows:[],side:[]});
  const band=bands.get(p);
  const single=placed.find(n=>n.id===root.cardIds[0]);
  const rect=rects.get(root.id)??{...single.position,...dimensions(single)};
  const item={...root,x:rect.x,y:rect.y,width:rect.width,height:rect.height};
  if(resourceOnly(root,raw,projectedOwner))band.side.push(item);
  else (band.rows[root.level]??=[]).push(item);
 }
 const rows=[];
 for(const band of bands.values()){
  if(!band.rows.length)band.rows.push(band.side.splice(0));
  const main=!held&&optimizePeers?optimizePeerRows(band.rows,links,{gap:peerGap}):band.rows;
  const bandWidth=Math.max(...main.map(rowWidth));
  const {centers,gaps}=alignProcessRows(main,links,{gap:peerGap,baseGap:rowGap,width:bandWidth,align:optimizePeers&&!held});
  for(const [level,items] of main.entries()){
   const side=level===0?band.side:[];
   // Put a resource above its first dependent branch when that flank is free.
   for(const item of side){
    const neighbors=new Set(links.flatMap(e=>e.source===item.id?[e.target]:e.target===item.id?[e.source]:[]));
    const first=main.find(r=>r.some(b=>neighbors.has(b.id)))?.filter(b=>neighbors.has(b.id));
    if(first?.length===1)item.alignTo=centers.get(first[0].id);
   }
   rows.push({items,side,all:[...items,...side],bandWidth,centers,gap:gaps[level]});
  }
 }
 const targets=new Map();
 if(held){
  repairRows(rows,home,targets);
 }else{
  const width=Math.max(0,...rows.map(row=>rowWidth(row.items)));
  let y=24;
  for(const {items,side,centers,bandWidth,gap} of rows){
   let x=0;
   for(const item of items){
    x=(width-bandWidth)/2+centers.get(item.id)-item.width/2;
    targets.set(item.id,{x,y});
    x+=item.width;
   }
   const h=Math.max(...items.map(item=>item.height));
   // Offset ancillary material outside the main rank, using the empty
   // flank of a short first row rather than widening every section.
   let bottom=y+h;
   x+=sideGap;
   let left=targets.get(items[0].id).x-sideGap;
   for(const item of side){
    const top=y+Math.max(40,(h-item.height)/2);
    const preferred=(width-bandWidth)/2+item.alignTo-item.width/2;
    if(preferred>=0&&preferred+item.width<=left){
     targets.set(item.id,{x:preferred,y:top});
     left=preferred-peerGap;
     bottom=Math.max(bottom,top+item.height);
     continue;
    }
    targets.set(item.id,{x,y:top});
    bottom=Math.max(bottom,top+item.height);
    x+=item.width+peerGap;
   }
   y=bottom+gap;
  }
  if(optimizePeers&&displayEdges&&!rows.some(r=>r.side.length)){
   refineLinkedRows(rows.map(r=>r.items),displayEdges,targets,width,peerGap);
   flankChecks(rows,targets,displayEdges,links,part);
  }
 }
 for(const {all} of rows)for(const item of all){
  const target=targets.get(item.id);
  for(const id of item.cardIds){
   const p=positions.get(id);
   positions.set(id,{x:p.x+(target.x-item.x),y:p.y+(target.y-item.y)});
  }
 }
 return nodes.map(n=>({...n,position:positions.get(n.id)}));
}

// Resize only as far as the new bounds require. Keep peers on their row,
// preserve prior horizontal order and leave distant rows at their old y.
function repairRows(rows,home,targets){
 const active=rows.findIndex(r=>r.all.some(item=>item.id===home));
 for(const row of rows){
  const ordered=[...row.all].sort((a,b)=>a.x-b.x);
  const anchor=Math.max(0,ordered.findIndex(item=>item.id===home));
  for(const item of ordered)targets.set(item.id,{x:item.x,y:item.y});
  const gap=i=>row.side.includes(ordered[i-1])!==row.side.includes(ordered[i])?sideGap:peerGap;
  for(let i=anchor-1;i>=0;i--){
   const a=ordered[i],b=ordered[i+1];
   targets.get(a.id).x=Math.min(a.x,targets.get(b.id).x-gap(i+1)-a.width);
  }
  for(let i=anchor+1;i<ordered.length;i++){
   const a=ordered[i-1],b=ordered[i];
   targets.get(b.id).x=Math.max(b.x,targets.get(a.id).x+a.width+gap(i));
  }
  const pivot=row.items.find(item=>item.id===home);
  if(pivot)for(const item of row.items)targets.get(item.id).y=pivot.y;
  row.top=Math.min(...ordered.map(item=>targets.get(item.id).y));
  row.bottom=Math.max(...ordered.map(item=>targets.get(item.id).y+item.height));
 }
 const shift=(row,dy)=>{
  if(!dy)return;
  row.top+=dy;row.bottom+=dy;
  for(const item of row.all)targets.get(item.id).y+=dy;
 };
 for(let i=active-1;i>=0;i--)shift(rows[i],Math.min(0,rows[i+1].top-rows[i].gap-rows[i].bottom));
 for(let i=active+1;i<rows.length;i++)shift(rows[i],Math.max(0,rows[i-1].bottom+rows[i-1].gap-rows[i].top));
}

// Expansion and detail growth reflow just the affected logical block. This also
// moves following rows when a nested family grows. Hold the interacted card and
// preserve the order of surrounding blocks on either side of that fixed anchor.
export function repairRankedBlock(nodes,blocks,anchorId,model) {
 if(model.raw.diana_version===2&&nodes.some(n=>n.id===anchorId)){
  return arrangeRankedBlocks(nodes,blocks,model,{repairAnchor:anchorId});
 }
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
