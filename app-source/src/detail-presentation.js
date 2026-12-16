const word=c=>!!c&&/[\p{L}\p{N}_]/u.test(c);
function occurrence(text,phrase){
 const h=text.toLowerCase(),n=phrase.toLowerCase();if(!n)return null;
 let p=-1;while((p=h.indexOf(n,p+1))>=0){const e=p+n.length;if(!(word(text[p-1])&&word(text[p]))&&!(word(text[e-1])&&word(text[e])))return text.slice(p,e);}return null;
}
function bind(target,source){
 const text=occurrence(target.expression||'',source.expression||'');if(!text)return false;
 target.terms||=[];
 if(source.terms?.length){
  if(target!==source){
   target.terms.push(...source.terms.map(term=>({...term,text:occurrence(target.expression,term.text)||term.text})));
   target.ground_ids=[...new Set([...(target.ground_ids||[]),...(source.ground_ids||[])])];
   target.local_refs=[...(target.local_refs||[]),...(source.local_refs||[])];
  }
  return true;
 }
 const ids=[...new Set(source.ground_ids||[])],refs=source.local_refs||[];
 if(ids.length+refs.length>1)target.terms.push({text,ground_ids:ids,local_refs:refs});
 else if(ids.length)target.terms.push({text,ground_id:ids[0]});
 else if(refs.length)target.terms.push({text,local_ref:refs[0]});
 return true;
}
const compact=s=>String(s||'').replace(/\s/g,'').toLowerCase();
const objectGroup=g=>g.label==='Objects'&&(!g.arrangement||g.arrangement==='independent')&&!g.equation_refs?.length;
const payload=r=>r.qualifier||r.badge||r.reading_groups?.length||r.equation_refs?.length;
// A split declaration imported from JSON must still offer every referenced
// meaning on the surviving pieces. Do not count a covered descendant as visible.
function splitKeepsReferences(record,units,aliases){
 const ids=(item,set,visible)=>{
   if(visible&&item!==units.get('front')&&aliases.has(item.id))return;
   const terms=item.v2?.terms??item.terms??item.front_terms??[];
   for(const t of terms){
     for(const id of t.ground_ids||[])set.add('g:'+id);
     if(t.ground_id)set.add('g:'+t.ground_id);
     for(const ref of t.local_refs||[])set.add('l:'+ref.id);
     if(t.local_ref)set.add('l:'+t.local_ref.id);
   }
   for(const children of [item.v2?.rows,item.rows,item.shared_settings,item.reading_groups,item.children]){
     for(const child of children||[])if(typeof child==='object'&&child)ids(child,set,visible);
   }
 };
 const before=new Set(),after=new Set();
 ids(units.get(record.hidden_id),before,false);
 for(const target of [record.target_id,...record.covered_by.map(p=>p.id)])ids(units.get(target),after,true);
 return [...before].every(id=>after.has(id));
}
export function prepareCardDetails(card,grounds){
 const copy=structuredClone(card),front={expression:copy.semantic_front||'',terms:copy.front_terms||[]};
 // Coverage is local to this card. The caller keeps the authoritative raw card.
 // Do not infer scientific redundancy from matching words or numbers.
 const projection=indexDetailConnections(copy.details,copy.display_coverage,copy);
 // Explicit reviewed coverage can hide an equation's original occurrence. Keep
 // access on that same surviving statement, without changing the raw records.
 const units=new Map([['front',copy]]);
 function indexUnits(g){
  if(g.id)units.set(g.id,g);
  for(const r of [...(g.rows||[]),...(g.shared_settings||[])]){if(r.id)units.set(r.id,r);for(const c of r.reading_groups||[])indexUnits(c);}
  for(const c of g.children||[])indexUnits(c);
 }
 for(const g of copy.details||[])indexUnits(g);
 if(!projection.coverage_error&&copy.display_coverage?.some(c=>c.covered_by&&!splitKeepsReferences(c,units,projection.aliases))){
  projection.aliases.clear();
  projection.coverage_error='Split coverage loses definition/local access; all details retained';
 }
 for(const [hidden,target] of projection.aliases){
  const refs=units.get(hidden)?.equation_refs,owner=units.get(target);
  if(refs?.length&&owner)owner.equation_refs=[...new Map([...(owner.equation_refs||[]),...refs].map(ref=>[JSON.stringify([ref.story_id,ref.step_id]),ref])).values()];
 }
 copy.detail_projection=projection;
 if(projection.coverage_error)return copy;
 const hidden=new Set(projection.aliases.keys()),retained=new Set(projection.aliases.values());
 for(const record of copy.display_coverage||[])for(const part of record.covered_by||[])retained.add(part.id);
 function coveredGroup(g){
  if(hidden.has(g.id))return [];
  for(const key of ['rows','shared_settings'])g[key]=(g[key]||[]).filter(r=>!hidden.has(r.id)).map(r=>({...r,reading_groups:(r.reading_groups||[]).flatMap(coveredGroup)}));
  g.children=(g.children||[]).flatMap(coveredGroup);
  if(g.order){const rows=new Set(g.rows.map(r=>r.id)),groups=new Set(g.children.map(c=>c.id));g.order=g.order.filter(e=>e.row!==undefined?rows.has(e.row):groups.has(e.group));}
  if(retained.has(g.id))g.coverage_statement=true;
  return g.rows.length||g.children.length||g.shared_settings.length||g.connections?.length||g.coverage_statement||g.equation_refs?.length?[g]:[];
 }
 if(copy.display_coverage?.length){copy.details=(copy.details||[]).flatMap(coveredGroup);copy.detail_projection=projection;return copy;}
 function objectRow(row,owners){
  const localKey=ref=>JSON.stringify([ref.id,ref.target,ref.meaning]);
  const identities=(item,boundOnly=false)=>{
   const ids=new Set();
   if(!boundOnly){for(const id of item.ground_ids||[])ids.add('g:'+id);for(const ref of item.local_refs||[])ids.add('l:'+localKey(ref));}
   for(const term of item.terms||[]){if(boundOnly&&!occurrence(item.expression||'',term.text||''))continue;
    for(const id of [...(term.ground_ids||[]),...(term.ground_id?[term.ground_id]:[])])ids.add('g:'+id);
    for(const ref of [...(term.local_refs||[]),...(term.local_ref?[term.local_ref]:[])])ids.add('l:'+localKey(ref));
   }return ids;
  };
  const refs=identities(row),bound=new Set(owners.flatMap(owner=>[...identities(owner,true)]));
  const redundant=refs.size>0&&[...refs].every(id=>bound.has(id))&&!row.semantic_expression;
  const matched=redundant||owners.some(owner=>bind(owner,row));
  if(!matched)bind(row,row);
  return !matched||payload(row);
 }
 function group(g,ancestors=[],owners=[]){
  if(g.label==='Objects')g.label='Details';
  const contexts=[...(/condition/i.test(g.label||'')?[]:ancestors),g.label||''];
  const heading=(g.rows||[]).find(r=>compact(r.expression)===compact(g.label));
  const localOwners=heading?[heading,...owners]:owners;
  const rows=[],children=[],order=[];
  const rowMap=new Map((g.rows||[]).map((r,i)=>[r.id||String(i),r]));
  const childMap=new Map((g.children||[]).map((r,i)=>[r.id||String(i),r]));
  const entries=g.order||[...rowMap.keys()].map(row=>({row})).concat([...childMap.keys()].map(group=>({group})));
  function addRow(row,isObject=false){
   if(isObject&&!objectRow(row,localOwners))return;
   
   row.reading_groups=(row.reading_groups||[]).flatMap(sub=>{
    if(objectGroup(sub)){
     const kept=(sub.rows||[]).filter(r=>objectRow(r,[row,...localOwners]));
     if(!kept.length&&!sub.children?.length&&!sub.shared_settings?.length)return [];
     return [group({...sub,label:'Details',rows:kept},[...contexts,row.expression||''],[row,...localOwners])];
    }
    return [group(sub,[...contexts,row.expression||''],[row,...localOwners])];
   });
   rows.push(row);order.push({row:row.id||String(rows.length-1)});

  }
  for(const entry of entries){
   if(entry.row!==undefined){const r=rowMap.get(entry.row);if(r)addRow(r);}
   else{const c=childMap.get(entry.group);if(!c)continue;
    if(objectGroup(c)){for(const r of c.rows||[])addRow(r,true);for(const sub of c.children||[]){children.push(group(sub,contexts,localOwners));order.push({group:sub.id});}}
    else{children.push(group(c,contexts,localOwners));order.push({group:c.id||String(children.length-1)});}
   }
  }
  g.rows=rows;g.children=children;if(g.order)g.order=order;return g;
 }
 copy.details=(copy.details||[]).flatMap(g=>{
  if(!objectGroup(g))return [group(g,[],[front])];
  const rows=(g.rows||[]).filter(r=>objectRow(r,[front]));
  return [...rows.map(r=>group({id:r.id,label:r.expression,rows:[r],children:[]},[],[front])),...(g.children||[]).map(c=>group(c,[],[front]))];
 });
 copy.front_terms=front.terms;
 return copy;
}

// Index raw units, including rows/settings, before any display projection.
export function indexDetailConnections(groups=[],coverage=[],card){
 const parents=new Map(),labels=new Map([['front','Card statement']]),aliases=new Map(),connections=[];
 let duplicate=false;
 function add(id,parent,label){if(parents.has(id)||id==='front'){duplicate=true;return;}parents.set(id,parent);labels.set(id,label);}
 function row(r,parent){if(r.id)add(r.id,parent,r.expression);for(const g of r.reading_groups||[])group(g,r.id||parent);}
 function group(g,parent){if(g.id)add(g.id,parent,g.label);connections.push(...(g.connections||[]));for(const r of [...(g.rows||[]),...(g.shared_settings||[])])row(r,g.id||parent);for(const c of g.children||[])group(c,g.id||parent);}
 for(const g of groups)group(g,null);
 const declared=new Map((Array.isArray(coverage)?coverage:[]).map(c=>[c?.hidden_id,c?.target_id]));
 const ancestorOf=(ancestor,id)=>{const seen=new Set();for(let p=parents.get(id);p&&!seen.has(p);p=parents.get(p)){seen.add(p);if(p===ancestor)return true;}return false;};
 // Direct JSON imports need to fail open (show all facts) if structurally malformed
 // declarations bypass the compiler. No hidden chains, overlap or missing IDs.
 const insideHidden=id=>[...declared.keys()].some(hidden=>ancestorOf(hidden,id));
 const survives=id=>id==='front'||(parents.has(id)&&!declared.has(id)&&!insideHidden(id));
 const hash=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
 const valid=!duplicate&&Array.isArray(coverage)&&declared.size===coverage.length&&coverage.every(c=>{
   if(!c||!parents.has(c.hidden_id)||insideHidden(c.hidden_id)||!survives(c.target_id))return false;
   if(c.card_id!==undefined&&card?.id!==undefined&&c.card_id!==card.id)return false;
   if(c.kind==='parent_statement')return !('covered_by' in c)&&(c.target_id==='front'||ancestorOf(c.target_id,c.hidden_id));
   if(c.kind!=='same_fact')return false;
   if(!('covered_by' in c))return true;
   // The compiler verifies content digests. Imports must at least preserve
   // the reviewed shape and every contributing endpoint on this card.
   const parts=c.covered_by;
   return Array.isArray(parts)&&parts.length>0&&hash(c.hidden_sha256)&&hash(c.target_sha256)&&
     typeof c.basis==='string'&&!!c.basis.trim()&&typeof c.card_id==='string'&&
     parts.every(p=>p&&Object.keys(p).length===2&&typeof p.id==='string'&&survives(p.id)&&hash(p.sha256))&&
     new Set([c.target_id,...parts.map(p=>p.id)]).size===parts.length+1;
 });
 if(!valid)return {parents,labels,aliases,connections,coverage_error:'Invalid display coverage; all details retained'};
 for(const id of parents.keys()){
  let ancestor=id;
  while(ancestor&&!declared.has(ancestor))ancestor=parents.get(ancestor);
  if(ancestor)aliases.set(id,declared.get(ancestor));
 }
 return {parents,labels,aliases,connections};
}

// Alias first, then fall back through collapsed ancestors. Visual routes may
// combine, but each exact connection (including evidence) remains inspectable.
export function projectDetailConnections(index,visible,representatives=new Map()){
 const endpoint=start=>{let id=start;const seen=new Set();while(id&&!seen.has(id)){seen.add(id);if(index.aliases.has(id)){id=index.aliases.get(id);continue;}if(visible.has(id))return representatives.get(id)||id;id=index.parents.get(id);}return null;};
 const routes=new Map();
 for(const c of index.connections){
  const source=endpoint(c.source),target=endpoint(c.target);
  if(!source||!target||source===target)continue;
  const key=JSON.stringify([source,target]);
  if(!routes.has(key))routes.set(key,{source,target,connections:[],titles:[]});
  const route=routes.get(key);route.connections.push(c);
  const title=`${index.labels.get(c.source)||c.source} — ${c.relation} → ${index.labels.get(c.target)||c.target}`;
  if(!route.titles.includes(title))route.titles.push(title);
 }
 return [...routes.values()];
}

// Selection operates on the visible projection, so a collapsed heading exposes
// exactly the routes of its hidden descendants without changing their evidence.
export function selectDetailConnections(routes,selected){
 const connections=selected?routes.filter(r=>r.source===selected||r.target===selected):[];
 const neighbors=new Set(connections.flatMap(r=>[r.source,r.target]));
 neighbors.delete(selected);
 return {connections,neighbors};
}

// All x coordinates stay in the reserved gutter. Even endpoints stop before
// indentation, list markers and content; no connector crosses a text column.
export function routeDetailConnections(routes,points,{pitch=7,padding=5}={}){
 const width=Math.max(22,padding*2+routes.length*pitch+7),edge=width-padding;
 return {width,paths:routes.flatMap((route,i)=>{
  const source=points.get(route.source),target=points.get(route.target);
  if(!source||!target)return [];
  const lane=padding+i*pitch;
  return [{...route,lane,path:`M ${edge} ${source.y} H ${lane} V ${target.y} H ${edge}`}];
 })};
}

export function nextDetailSelection(current,id){return current===id?null:id;}

// Only endpoints (and headings that can represent collapsed endpoints) need a
// selection control. Coverage is resolved before collecting visible ancestors.
export function selectableDetailIds(index){
 const ids=new Set();
 for(const connection of index.connections){
  for(let id of [connection.source,connection.target]){
   const seen=new Set();
   while(id&&!seen.has(id)){
    seen.add(id);
    if(index.aliases.has(id)){id=index.aliases.get(id);continue;}
    ids.add(id);id=index.parents.get(id);
   }
  }
 }
 return ids;
}


