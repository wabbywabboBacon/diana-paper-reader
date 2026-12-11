import {familyIds} from './map-model.js';
const subset=(a,b)=>a.every(x=>b.includes(x));
export function edgeAxis(edge,blocks){
 const includes=(b,id)=>{const endpoint=blocks.find(x=>x.id===id);return endpoint?b.id!==id&&subset(endpoint.cardIds,b.cardIds):b.cardIds.includes(id)};
 const common=blocks.filter(b=>includes(b,edge.source)&&includes(b,edge.target)).sort((a,b)=>a.cardIds.length-b.cardIds.length)[0];
 return common&&common.kind!=='context'?'RIGHT':'DOWN';
}
export function blocksFor(model,view,scope){
 if(model.ranks){
  const visible=new Set(scope.ids),order=new Map(model.ranks.sorted.map((id,i)=>[id,i]));
  const blocks=(model.raw.view_blocks||[]).map(b=>({id:b.id,label:b.label,introduction:b.introduction,kind:'section',cardIds:[...(b.members||[]),...(b.roots||[])].filter(id=>visible.has(id))})).filter(b=>b.cardIds.length);
  const homes=[...blocks];
  for(const b of blocks)b.cardIds=[...new Set(b.cardIds)].sort((a,c)=>(order.get(a)??Infinity)-(order.get(c)??Infinity));
  const expanded=new Set(view.expanded||[]);if(['focus','branch'].includes(view.mode))expanded.add(view.focusId);
  for(const id of expanded){
   const home=homes.find(b=>b.cardIds.includes(id));if(!home)continue;
   const ids=familyIds(model,id).filter(x=>home.cardIds.includes(x));
   if(ids.length>1&&ids.length===home.cardIds.length)Object.assign(home,{kind:'family',anchorId:id,arrangement:model.cards.get(id)?.arrangement});
   else if(ids.length>1)blocks.push({id:`family:${id}`,label:'',kind:'family',cardIds:ids,anchorId:id,arrangement:model.cards.get(id)?.arrangement});
  }
  for(const b of blocks){const p=blocks.filter(a=>a!==b&&a.cardIds.length>b.cardIds.length&&subset(b.cardIds,a.cardIds)).sort((a,c)=>a.cardIds.length-c.cardIds.length)[0];if(p)b.parentId=p.id;}
  return blocks;
 }
 const visible=new Set(scope.ids),blocks=[];
 const add=b=>{b.cardIds=[...new Set(b.cardIds)].filter(x=>visible.has(x));const duplicate=blocks.find(a=>a.cardIds.length===b.cardIds.length&&subset(a.cardIds,b.cardIds));if(duplicate&&b.kind==='family')Object.assign(duplicate,{kind:b.kind,anchorId:b.anchorId,arrangement:b.arrangement});else if(b.cardIds.length>1&&!duplicate)blocks.push(b);};
 if(view.mode==='section')for(const b of model.raw.view_blocks||[])if(b.part===view.section)add({id:b.id,label:b.label,introduction:b.introduction,kind:'section',cardIds:[...(b.members||[]),...(b.roots||[])]});
 if(['focus','branch'].includes(view.mode)){const family=familyIds(model,view.focusId),onlyFamily=scope.ids.every(id=>family.includes(id));add({id:`focus:${view.focusId}`,label:'',kind:onlyFamily?'family':'context',cardIds:scope.ids,anchorId:view.focusId,arrangement:onlyFamily?model.cards.get(view.focusId)?.arrangement:undefined});}
 const expanded=new Set(view.expanded||[]);if(['focus','branch'].includes(view.mode))expanded.add(view.focusId);
 for(const id of expanded)if(visible.has(id))add({id:`family:${id}`,label:'',kind:'family',cardIds:familyIds(model,id),anchorId:id,arrangement:model.cards.get(id)?.arrangement});
 // Shared identities belong to the common container, never two unrelated siblings.
 for(let i=0;i<blocks.length;i++)for(let j=i+1;j<blocks.length;j++){
  const a=blocks[i],b=blocks[j];if(subset(a.cardIds,b.cardIds)||subset(b.cardIds,a.cardIds))continue;
  const shared=a.cardIds.filter(x=>b.cardIds.includes(x));a.cardIds=a.cardIds.filter(x=>!shared.includes(x));b.cardIds=b.cardIds.filter(x=>!shared.includes(x));
 }
 const result=blocks.filter((b,i)=>b.cardIds.length>1&&!blocks.slice(0,i).some(a=>a.cardIds.length===b.cardIds.length&&subset(a.cardIds,b.cardIds)));
 for(const b of result){const parent=result.filter(a=>a!==b&&a.cardIds.length>b.cardIds.length&&subset(b.cardIds,a.cardIds)).sort((a,c)=>a.cardIds.length-c.cardIds.length)[0];if(parent)b.parentId=parent.id;}
 return result;
}
function cyclicEdges(edges){
 const adj=new Map();for(const e of edges)if(e.direction==='directed'&&!e.containment){if(!adj.has(e.source))adj.set(e.source,[]);adj.get(e.source).push(e.target);}
 const reaches=(a,b,seen=new Set())=>{if(a===b)return true;if(seen.has(a))return false;seen.add(a);return (adj.get(a)||[]).some(x=>reaches(x,b,seen));};
 return new Set(edges.filter(e=>e.direction==='directed'&&!e.containment&&reaches(e.target,e.source)));
}
export function projectBlockEdges(scope,blocks){
 const containers=id=>blocks.filter(b=>b.cardIds.includes(id)).sort((a,b)=>a.cardIds.length-b.cardIds.length);
 const candidates=[];
 for(const edge of scope.edges){
  const a=containers(edge.source),b=containers(edge.target),common=a.find(x=>b.includes(x));
  if(edge.containment&&common)continue;
  const endpoint=(list,id)=>list.filter(x=>!common||x.cardIds.length<common.cardIds.length).at(-1)?.id||id;
  const source=endpoint(a,edge.source),target=endpoint(b,edge.target);
  candidates.push({...edge,source,target,boundary:source!==edge.source||target!==edge.target,sourceEdges:[edge],sourceCards:[edge.source],targetCards:[edge.target]});
 }
 // A projected cyclic component needs a single exact strongly connected witness.
 // A genuine cycle elsewhere cannot excuse an aggregate-only return edge.
 const directed=scope.edges.filter(e=>e.direction==='directed'&&!e.containment);
 const reachable=(edges,a,b)=>{const seen=new Set(),pending=[a];while(pending.length){const x=pending.pop();if(x===b)return true;if(seen.has(x))continue;seen.add(x);for(const e of edges)if(e.source===x)pending.push(e.target);}return false;};
 const cyclic=cyclicEdges(candidates),handled=new Set();
 for(const seed of cyclic){
  if(handled.has(seed))continue;
  const component=[...cyclic].filter(e=>reachable(candidates.filter(x=>x.direction==='directed'&&!x.containment),seed.source,e.source)&&reachable(candidates.filter(x=>x.direction==='directed'&&!x.containment),e.source,seed.source));
  component.forEach(e=>handled.add(e));
  const witness=component[0].sourceEdges[0].source;
  const valid=component.every(e=>e.sourceEdges.every(original=>[original.source,original.target].every(id=>reachable(directed,witness,id)&&reachable(directed,id,witness))));
  if(!valid)for(const edge of component)if(edge.boundary){const original=edge.sourceEdges[0];edge.source=original.source;edge.target=original.target;edge.boundary=false;}
 }
 const bundled=new Map(),edges=[];
 for(const e of candidates){if(!e.boundary){edges.push(e);continue;}const key=JSON.stringify([e.source,e.target,e.direction]);const previous=bundled.get(key);if(previous){previous.sourceEdges.push(...e.sourceEdges);previous.members.push(...(e.members||[]));previous.sourceCards=[...new Set([...previous.sourceCards,...e.sourceCards])];previous.targetCards=[...new Set([...previous.targetCards,...e.targetCards])];}else{const next={...e,id:`boundary:${edges.length}:${e.id}`,members:[...(e.members||[])]};bundled.set(key,next);edges.push(next);}}
 return {...scope,edges};
}
