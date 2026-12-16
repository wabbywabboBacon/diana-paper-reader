// Presentation works on prepared copies. Only an author's explicit retention
// decision can move a scientific statement to its front.
const pair=ref=>JSON.stringify(ref);
const list=items=>items||[];
export function sharedSubject(face){
 const rows=face?.rows;
 if(!rows||rows.length<2||face.type==='method')return null;
 const first=rows[0];
 if(typeof first.a!=='string'||!first.a.trim()||first.a==='?')return null;
 // Row-local terms may bind identical spellings to different identities.
 return rows.every(r=>r.a===first.a&&!r.aspect&&!r.condition&&r.b&&
   JSON.stringify(r.terms)===JSON.stringify(first.terms))?first.a:null;
}

// A paragraph group can feed several cards. Its scope is the original
// paragraph, so it cannot serve as a local heading on each projection.
const cache=new WeakMap();
function sharedGroups(model){
 if(cache.has(model))return cache.get(model);
 const owner=new Map(),shared=new Set();
 function visit(groups,cid){
  for(const g of list(groups)){
   const key=groupKey(g);
   if(key&&owner.has(key)&&owner.get(key)!==cid)shared.add(key);
   if(key)owner.set(key,cid);
   visit(g.children,cid);
   for(const row of [...list(g.rows),...list(g.shared_settings)])visit(row.reading_groups,cid);
  }
 }
 for(const card of model.cards.values())visit(card.details,card.id);
 cache.set(model,shared);
 return shared;
}
function groupKey(g){
 const ref=g.semantic_refs?.[0];
 return g.semantic_group&&ref&&g.semantic_refs.length===1&&ref[1]===g.semantic_group.id&&
  g.label===g.semantic_group.label?pair(ref):null;
}
export function splitHeading(g,model){
 const key=groupKey(g);
 return !!(key&&!g.purposeHeading&&model?.cards&&!g.rows?.length&&g.children?.length&&!g.shared_settings?.length&&
   !g.connections?.length&&!g.equation_refs?.length&&!g.coverage_statement&&
   (!g.arrangement||g.arrangement==='independent')&&sharedGroups(model).has(key));
}

// Both the renderer and the export audit need the same visible group boundary.
export function omitHeading(group,model,card){
 return splitHeading(group,model)&&!card?.detail_projection?.connections?.some(
   edge=>edge.source===group.id||edge.target===group.id);
}

export function applyFrontOwnership(card){
 if(card.detail_plan||!card.retained_front_refs?.length)return card;
 const kept=new Set(card.retained_front_refs.map(pair));
 const endpoints=new Set(card.detail_projection?.connections?.flatMap(c=>[c.source,c.target]));
 for(const id of card.detail_projection?.aliases?.values()||[])endpoints.add(id);
 function prune(g){
   const before=g.children?.length||0;
   g.children=list(g.children).filter(prune);
   if(g.order&&before!==g.children.length){
     const ids=new Set(g.children.map(child=>child.id));
     g.order=g.order.filter(x=>!x.group||ids.has(x.group));
   }
   const row=g.rows?.length===1&&g.rows[0];
   const owned=row&&g.label===row.expression&&row.semantic_expression&&row.semantic_refs?.length&&
     row.semantic_refs.every(ref=>kept.has(pair(ref)));
   if(owned){
     g.frontOnly=true;
     // Keep all presentation attachments and original IDs on their own row.
     const attachments=row.reading_groups?.length||row.qualifier||row.badge||row.equation_refs?.length||
      row.terms?.some(t=>t.local_ref?.semantic_connection||t.local_refs?.some(x=>x.semantic_connection));
     if(attachments||endpoints.has(row.id))return true;
   }
   const removable=owned||(before&&!g.rows?.length);
   return !removable||!!(g.children.length||g.shared_settings?.length||g.connections?.length||
     g.equation_refs?.length||g.coverage_statement||endpoints.has(g.id));
 }
 card.details=list(card.details).filter(prune);
 return card;
}
