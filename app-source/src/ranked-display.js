// Compress only where existing visible structure supplies a shared boundary or
// an explicit forward chain. Exact original edges remain attached for inspection.
import {isFrameReference} from './map-model.js';
export function compressRankedEdges(scope, blocks, model) {
 const coord=id=>model.ranks.coordinates.get(id);
 const compare=(a,b)=>coord(a)&&coord(b)?model.ranks.compare(a,b):0;
 const reviewedReturn=e=>model.ranks.linkDispositions?.get(e.id)==='return';
 const isReturn=e=>e.direction==='directed'&&(reviewedReturn(e)||(coord(e.source)&&coord(e.target)&&compare(e.source,e.target)>0));
 const original=scope.edges.flatMap(e=>{
  const sourceEdges=e.sourceEdges?.length?e.sourceEdges:[e],members=e.members||[];
  if(!members.length)return [{...e,sourceEdges:[...sourceEdges],members:[],returnLink:sourceEdges.every(isReturn)}];
  const buckets=[false,true].map(returnLink=>({returnLink,members:members.filter(m=>!!isReturn(m)===returnLink)})).filter(b=>b.members.length);
  return buckets.map(bucket=>{const ids=new Set(bucket.members.map(m=>m.id));return {...e,id:buckets.length>1?e.id+(bucket.returnLink?':return':':forward'):e.id,...bucket,
   sourceEdges:sourceEdges.map(s=>({...s,members:(s.members||[]).filter(m=>ids.has(m.id))})).filter(s=>s.members.length||ids.has(s.id))};});
 });
 // A frame's pointer to a condition/argument is a reading reference. When
 // the very same two scientific endpoints already have an opposite flow
 // connection, retain that pointer in its inspection record, not as feedback.
 const sourcesFor=(e,ids)=>e.sourceEdges.map(s=>({...s,members:(s.members||[]).filter(m=>ids.has(m.id))})).filter(s=>s.members.length||ids.has(s.id));
 for(const e of original){
  if(e.containment||e.direction!=='directed')continue;
  const retained=[];
  for(const member of e.members){
   const companion=isFrameReference(member)&&!reviewedReturn(member)&&original.find(other=>other!==e&&!other.containment&&other.direction==='directed'&&other.source===e.target&&other.target===e.source&&
    other.members.some(m=>!isFrameReference(m)&&m.direction==='directed'&&m.source===member.target&&m.target===member.source));
   if(companion){companion.members.push(member);companion.sourceEdges.push(...sourcesFor(e,new Set([member.id])));}
   else retained.push(member);
  }
  if(retained.length!==e.members.length){e.members=retained;e.sourceEdges=sourcesFor(e,new Set(retained.map(m=>m.id)));}
 }
 const grouped=new Map(),edges=[];
 for(const e of original.filter(e=>e.members.length||e.sourceEdges.length)){
  const key=JSON.stringify([e.source,e.target,e.direction,!!e.containment,!!e.returnLink]);
  const prev=grouped.get(key);
  if(prev){prev.sourceEdges.push(...e.sourceEdges);prev.members.push(...e.members);prev.sourceCards=[...new Set([...(prev.sourceCards||[]),...(e.sourceCards||[])])];prev.targetCards=[...new Set([...(prev.targetCards||[]),...(e.targetCards||[])])];}
  else{grouped.set(key,e);edges.push(e);}
 }
 // Shortcuts are absorbed only when a real directed forward chain reaches the
 // same endpoint; do not infer new scientific links from adjacent positions.
 const removed=new Set();
 for(const e of edges){
  if(e.returnLink||e.containment||e.direction!=='directed'||!coord(e.source)||!coord(e.target))continue;
  const q=[{id:e.source,path:[]}],seen=new Set([e.source]);let path;
  while(q.length&&!path){const cur=q.shift();for(const step of edges){
   if(step===e||removed.has(step)||step.returnLink||step.containment||step.direction!=='directed'||step.source!==cur.id||compare(step.source,step.target)>=0)continue;
   const next=[...cur.path,step];if(step.target===e.target&&next.length>1){path=next;break;}
   if(!seen.has(step.target)){seen.add(step.target);q.push({id:step.target,path:next});}
  }}
  if(path){path[0].sourceEdges.push(...e.sourceEdges);path[0].members.push(...e.members);removed.add(e);}
 }
 const remaining=edges.filter(e=>!removed.has(e)), consumed=new Set(),display=[];
 for(const e of remaining){
  if(consumed.has(e))continue;
  if(e.returnLink||e.containment){consumed.add(e);display.push(e);continue;}
  const peers=remaining.filter(x=>!consumed.has(x)&&!x.returnLink&&!x.containment&&x.direction===e.direction&&x.source===e.source&&coord(x.target)&&compare(e.target,x.target)===0);
  const sourceCards=blocks.find(b=>b.id===e.source)?.cardIds??e.sourceCards??[e.source];
  const home=blocks.filter(b=>!sourceCards.some(id=>b.cardIds.includes(id))&&peers.length>1&&peers.every(x=>b.cardIds.includes(x.target))).sort((a,b)=>a.cardIds.length-b.cardIds.length)[0];
  if(home){for(const x of peers)consumed.add(x);display.push({...e,id:`ranked-boundary:${e.id}`,target:home.id,boundary:true,sourceEdges:peers.flatMap(x=>x.sourceEdges),members:peers.flatMap(x=>x.members),targetCards:[...new Set(peers.flatMap(x=>x.targetCards?.length?x.targetCards:[x.target]))]});}
  else {consumed.add(e);display.push(e);}
 }
 return {...scope,edges:display,junctions:[]};
}
