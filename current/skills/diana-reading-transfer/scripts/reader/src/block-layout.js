import { dimensions } from './layout.js';

export const blockHeader = (b,width=340) => b.introduction ? 56 + Math.ceil(b.introduction.text.length / Math.max(1,Math.floor(Math.min(720,width-36)/7.5))) * 20 : 48;

export function blockGeometry(blocks,nodes) {
  const lookup=new Map(nodes.map(n=>[n.id,n]));
  const cache=new Map();
  const calculate=b=>{
    if(cache.has(b.id))return cache.get(b.id);
    const items=b.cardIds.map(id=>lookup.get(id)).filter(Boolean);
    if(!items.length)return null;
    const nested=blocks.filter(child=>child.parentId===b.id).map(calculate).filter(Boolean);
    const rects=[...items.map(n=>({...n.position,...dimensions(n)})),...nested];
    const x=Math.min(...rects.map(n=>n.x))-24;
    const right=Math.max(...rects.map(n=>n.x+n.width))+24;
    const width=Math.max(b.introduction ? 340 : 120,right-x);
    const y=Math.min(...rects.map(n=>n.y))-blockHeader(b,width);
    const bottom=Math.max(...rects.map(n=>n.y+n.height))+24;
    const value={...b,x,y,width,height:Math.max(80,bottom-y)};
    cache.set(b.id,value);return value;
  };
  return blocks.map(calculate).filter(Boolean);
}

// Layout each nested container as a rectangle, then lay out its siblings.
export async function arrangeBlocks(nodes, edges, blocks, arrange) {
  const byId=new Map(nodes.map(n=>[n.id,n]));
  const valid=blocks.filter(b=>b.cardIds.some(id=>byId.has(id)));
  const children=parent=>valid.filter(b=>(b.parentId ?? null)===parent);
  const positions=new Map();
  async function level(parent, ids) {
    const nested=children(parent), claimed=new Set(nested.flatMap(b=>b.cardIds));
    const items=[];
    for(const block of nested) {
      const inside=await level(block.id,ids.filter(id=>block.cardIds.includes(id)));
      items.push({id:`block:${block.id}`,width:inside.width,height:inside.height,position:{x:0,y:0},inside,cardIds:block.cardIds});
    }
    for(const id of ids) if(!claimed.has(id)) {
      const n=byId.get(id); if(n) items.push({...n,cardIds:[id]});
    }
    if(!items.length) return {width:0,height:0,positions:new Map()};
    const owner=new Map(); for(const item of items) for(const id of item.cardIds) owner.set(id,item.id);
    const localEdges=edges.flatMap((e,i)=>{
      const source=owner.get(e.source),target=owner.get(e.target);
      return source && target && source!==target ? [{...e,id:`local:${i}`,source,target}] : [];
    });
    const block=valid.find(b=>b.id===parent);
    const family=block?.kind==='family'||block?.id.startsWith('family:');
    let laid;
    if(family && items.some(n=>n.id===block.anchorId)) {
      laid=packFamily(items,block,localEdges);
    } else {
      const direction=parent===null || block?.kind==='context' ? 'DOWN' : 'RIGHT';
      laid=await arrange(items,localEdges,'independent',{direction,compact:false});
    }
    const map=new Map(), pad=parent===null?0:24;
    const contentWidth=Math.max(...laid.map(item=>item.position.x+dimensions(item).width),0)+2*pad;
    const header=parent===null?0:blockHeader(block,Math.max(block?.introduction?340:120,contentWidth));
    let right=0,bottom=0;
    for(const item of laid) {
      const x=item.position.x+pad,y=item.position.y+header;
      const original=items.find(v=>v.id===item.id);
      if(original.inside) for(const [id,p] of original.inside.positions) map.set(id,{x:x+p.x,y:y+p.y});
      else map.set(item.id,{x,y});
      const size=dimensions(item); right=Math.max(right,x+size.width);bottom=Math.max(bottom,y+size.height);
    }
    return {positions:map,width:right+pad,height:bottom+(parent===null?0:24)};
  }
  const result=await level(null,nodes.map(n=>n.id));
  for(const [id,pos] of result.positions) positions.set(id,pos);
  return nodes.map(n=>({...n,position:positions.get(n.id) ?? n.position}));
}

// Position independent children in short rows; a genuine sequence or recorded
// directed child relationship retains one left-to-right row.
function packFamily(items,block,edges=[]) {
  const anchor=items.find(n=>n.id===block.anchorId);
  if(!anchor)return items;
  const order=new Map(block.cardIds.map((id,i)=>[id,i]));
  const peers=items.filter(n=>n!==anchor).sort((a,b)=>(order.get(a.id)??Infinity)-(order.get(b.id)??Infinity));
  const ids=new Set(peers.map(n=>n.id));
  const links=edges.filter(e=>ids.has(e.source)&&ids.has(e.target)&&e.direction==='directed'&&!e.containment);
  const gap=32, result=[{...anchor,position:{x:0,y:0}}];
  let y=dimensions(anchor).height+gap;
  const components=[];
  if(block.arrangement==='sequence') components.push(peers);
  else {
    const remaining=new Set(peers.map(n=>n.id));
    while(remaining.size){
      const first=remaining.values().next().value, connected=new Set([first]),queue=[first];remaining.delete(first);
      while(queue.length){const id=queue.shift();for(const e of links){const other=e.source===id?e.target:e.target===id?e.source:null;if(other&&remaining.has(other)){remaining.delete(other);connected.add(other);queue.push(other)}}}
      const group=peers.filter(n=>connected.has(n.id)),pending=[...group],sorted=[];
      while(pending.length){const next=pending.find(n=>!links.some(e=>e.target===n.id&&pending.some(p=>p.id===e.source)));if(!next)break;sorted.push(next);pending.splice(pending.indexOf(next),1)}
      components.push(pending.length?group:sorted);
    }
  }
  // Components preserve dependencies within a row; independent singletons share rows.
  let singletons=[];
  const draw=row=>{let x=0,height=0;for(const item of row){result.push({...item,position:{x,y}});const size=dimensions(item);x+=size.width+gap;height=Math.max(height,size.height)}y+=height+gap};
  const flush=()=>{if(singletons.length){draw(singletons);singletons=[]}};
  for(const group of components.filter(g=>g.length>1))draw(group);
  for(const group of components.filter(g=>g.length===1)){singletons.push(group[0]);if(singletons.length===2)flush()}
  flush();
  return result;
}

export function placeExpandedFamily(nodes,blocks,anchorId,edges=[]) {
  const block=blocks.find(b=>b.anchorId===anchorId && (b.kind==='family'||b.id.startsWith('family:')));
  if(!block)return nodes;
  const ids=new Set(block.cardIds), nested=blocks.filter(b=>b.parentId===block.id), covered=new Set(nested.flatMap(b=>b.cardIds));
  const family=nodes.filter(n=>ids.has(n.id)&&!covered.has(n.id));
  const anchor=family.find(n=>n.id===anchorId);if(!anchor)return nodes;
  const geometry=blockGeometry(blocks,nodes);
  for(const child of nested){const box=geometry.find(b=>b.id===child.id);if(box)family.push({id:`block:${child.id}`,position:{x:box.x,y:box.y},width:box.width,height:box.height,child});}
  const owners=new Map(family.flatMap(n=>n.child?n.child.cardIds.map(id=>[id,n.id]):[[n.id,n.id]]));
  const projected=edges.flatMap(e=>{const source=owners.get(e.source),target=owners.get(e.target);return source&&target&&source!==target?[{...e,source,target}]:[]});
  const packed=packFamily(family,block,projected),positions=new Map();
  for(const item of packed){
    const target={x:item.position.x+anchor.position.x,y:item.position.y+anchor.position.y};
    if(item.child){const original=family.find(n=>n.id===item.id);for(const id of item.child.cardIds){const n=nodes.find(v=>v.id===id);if(n)positions.set(id,{x:n.position.x+target.x-original.position.x,y:n.position.y+target.y-original.position.y})}}
    else positions.set(item.id,target);
  }
  const updated=nodes.map(n=>positions.has(n.id)?{...n,position:positions.get(n.id)}:n);
  return repairBlocks(updated,blocks,anchorId);
}

// Repair siblings from the anchor's deepest container outward. Nested groups
// remain rigid when an enclosing level moves them.
export function repairBlocks(nodes,blocks,anchorId,{direction}={}) {
  const result=nodes.map(n=>({...n,position:{...n.position}}));
  const lookup=new Map(result.map(n=>[n.id,n]));
  if(!lookup.has(anchorId))return result;
  const children=parent=>blocks.filter(b=>(b.parentId ?? null)===parent);
  const rect=g=>g.block ? blockGeometry(blocks,result).find(b=>b.id===g.block.id) :
    {...lookup.get(g.ids[0]).position,...dimensions(lookup.get(g.ids[0]))};
  const gap=32; // Leave room for the router's 12px clearance on both sides.
  const intersects=(a,b)=>a.x < b.x+b.width+gap && a.x+a.width+gap > b.x && a.y < b.y+b.height+gap && a.y+a.height+gap > b.y;
  function repairLevel(parent,ids) {
    const nested=children(parent).filter(b=>b.cardIds.some(id=>lookup.has(id)));
    const assigned=new Set(nested.flatMap(b=>b.cardIds));
    const groups=nested.map(block=>({block,ids:block.cardIds.filter(id=>lookup.has(id))}));
    for(const id of ids)if(lookup.has(id)&&!assigned.has(id))groups.push({ids:[id]});
    const anchor=groups.find(g=>g.ids.includes(anchorId));
    if(!anchor)return;
    if(anchor.block)repairLevel(anchor.block.id,anchor.ids);
    const fixed=[anchor],queue=[anchor],moved=new Set([anchor]);
    while(queue.length){
      const current=queue.shift();
      for(const group of groups){
        if(moved.has(group)||!intersects(rect(current),rect(group)))continue;
        const box=rect(group);
        let x=box.x,y=box.y;
        while(true){const hit=fixed.map(rect).find(o=>intersects({...box,x},o));if(!hit)break;x=hit.x+hit.width+gap;}
        while(true){const hit=fixed.map(rect).find(o=>intersects({...box,y},o));if(!hit)break;y=hit.y+hit.height+gap;}
        const dx=direction==='DOWN'?0:x-box.x<=y-box.y?x-box.x:0,dy=dx?0:y-box.y;
        for(const id of group.ids){const n=lookup.get(id);n.position.x+=dx;n.position.y+=dy;}
        moved.add(group);fixed.push(group);queue.push(group);
      }
    }
  }
  repairLevel(null,result.map(n=>n.id));
  return result;
}
