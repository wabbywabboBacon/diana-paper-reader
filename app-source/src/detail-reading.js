// A reviewed layout only changes what is read. Navigation and Source keep the
// raw card. Every abbreviated statement names the exact frames it represents.
import {prepareCardDetails} from './detail-presentation.js';
import {applyFrontOwnership} from './reading-ownership.js';

// The UI, structure audit and screenshot selector must see the same rows.
export function projectCardDetails(raw,grounds){
 return detailReading(applyFrontOwnership(prepareCardDetails(raw,grounds)));
}

const key=ref=>JSON.stringify(ref);
const rowsOf=g=>[...(g.rows||[]),...(g.shared_settings||[])];
function visit(groups,fn){
 for(const g of groups||[]){
  fn(g);
  for(const r of rowsOf(g))visit(r.reading_groups,fn);
  visit(g.children,fn);
 }
}

// Only the subject differs in a compact parallel list. Every other displayed
// word must lead to the same meaning, including links inherited from raw rows.
function sharedBindings({v2,terms}){
 const fields=[v2.b,v2.aspect,v2.qual,v2.condition];
 return JSON.stringify(terms.filter(t=>t.text&&fields.some(f=>f?.includes(t.text))).map(t=>[
   t.text,t.visibility,t.local_note,t.binding_role,
   t.ground_ids??(t.ground_id?[t.ground_id]:[]),
   t.local_refs??(t.local_ref?[t.local_ref]:[])
 ]).map(key).sort());
}

export function detailReading(card){
 const plan=card.detail_plan;
 if(!plan){
  visit(card.details,g=>{
   const title=card.detail_headings?.[g.id];
   if(title){g.label=title;g.purposeHeading=true;}
   // Older maps relied on the reader for two default labels.
   if(title)return;
   const frames=g.children?.flatMap(child=>child.rows?.filter(r=>r.v2)||[]);
   if(g.semantic_group&&frames?.length&&frames.length===g.children.length&&
      !rowsOf(g).length&&g.children.every(child=>child.rows?.length===1&&!child.children?.length)&&
      frames.every(r=>r.assertion==='prior_evidence')&&
      !/earlier|previous|prior|background/i.test([g.label,card.v2?.condition].join(' '))){
     g.label='Earlier work · '+g.label;
   }
   // Infer a statistical heading only for an explicit test result with p and
   // a statistic. A generic numeric value alone can just as easily be a setting.
   if(g.label==='Value or extent'&&!g.rows?.some(r=>r.semantic_modifier)&&g.rows?.some(r=>/^p\s*[<=>≤≥]/i.test(r.expression))&&
      g.rows.some(r=>/^(?:Pearson |Spearman )?(?:r|ρ|t|F|χ²|K)\s*[=<>]/i.test(r.expression)))g.label='Statistics';
  });
  return card;
 }
 const projection=card.detail_projection,byFrame=new Map(),links=new Map(),units=new Map();
 const owners=new Map(),extras=new Map();
 for(const ref of plan.onFront)owners.set(key(ref),'front');
 visit(card.details,g=>{
  units.set(g.id,g);
  for(const r of rowsOf(g)){
   units.set(r.id,r);
   if(!r.v2)continue;
   for(const ref of r.semantic_refs||[]){
    const k=key(ref);
    byFrame.set(k,[...(byFrame.get(k)||[]),g.id,r.id]);
    links.set(k,[...(links.get(k)||[]),...(r.terms||[])]);
   }
  }
 });
 const groups=plan.groups.map((group,i)=>{
  const id='purpose:'+i;
  const rows=group.rows.map(({refs,links:bindings,...v2},j)=>{
   const rowId=id+':'+j;
   const terms=Object.entries(bindings||{}).map(([text,ground_id])=>({text,ground_id}));
   for(const ref of refs){
    const k=key(ref);
    // The first detailed occurrence is the navigation destination. A joint
    // front/detail reference still has an inspectable destination in Details.
    if(!owners.has(k)||owners.get(k)==='front')owners.set(k,rowId);
    for(const term of links.get(k)||[]){
     if(term.text&&!terms.some(t=>t.text===term.text))terms.push(term);
    }
   }
   projection.parents.set(rowId,id);
   projection.labels.set(rowId,[v2.a,v2.op,v2.b].filter(Boolean).join(' '));
   const row={id:rowId,semantic_refs:refs,terms,v2};
   extras.set(rowId,row);
   return row;
  });
  projection.parents.set(id,null);
  projection.labels.set(id,[group.title,group.scope].filter(Boolean).join(" · "));
  const peers=group.supported?rows.slice(1):rows;
  const parallel=group.parallel&&new Set(peers.map(sharedBindings)).size===1;
  return {id,label:group.title,scope:group.scope,rows,supported:group.supported,parallel,arrangement:group.arrangement};
 });
 const aliases=new Map();
 for(const [k,ids] of byFrame)for(const id of ids)if(owners.has(k))aliases.set(id,owners.get(k));
 // Move attachments on modifiers to their closest retained frame.
 const equations=new Set((card.equation_refs||[]).map(key));
 for(const [id,item] of units){
  let p=id;
  while(p&&!aliases.has(p))p=projection.parents.get(p);
  if(p)aliases.set(id,aliases.get(p));
  for(const ref of item.equation_refs||[]){
   if(equations.has(key(ref)))continue;
   equations.add(key(ref));
   const dest=extras.get(aliases.get(id))||card;
   (dest.equation_refs??=[]).push(ref);
  }
 }
 // Only collapse an arrow when an explicit support group shows that exact
 // direction. Keep the raw edges on the source card for inspection.
 const covered=new Set();
 for(const g of groups.filter(g=>g.supported)){
  for(const row of g.rows.slice(1)){
   const edges=projection.connections.filter(e=>e.relation==='supports'&&aliases.get(e.source)===row.id&&aliases.get(e.target)===g.rows[0].id);
   if(!edges.length)throw Error(card.id+': missing support edge');
   for(const edge of edges)covered.add(edge);
  }
 }
 projection.aliases=aliases;
 projection.connections=projection.connections.filter(e=>!covered.has(e));
 card.details=groups;
 return card;
}
