// Presentation only: link names already bound in the reading file. Never infer
// new aliases or referents from a similar-looking phrase.
export const sameWording=(a,b)=>String(a||'').trim().replace(/\s+/g,' ').toLowerCase()===String(b||'').trim().replace(/\s+/g,' ').toLowerCase();
const localKey=r=>r.id||JSON.stringify([r.target,r.label,r.meaning]);
export function expressionParts(row,grounds,index=[]){
  const text=typeof row.expression==='string'?row.expression:'';
  const candidates=[],statementRefs=new Map(),declaredGrounds=new Set(),declaredLocals=new Set();
  // A scientific connection belongs to the statement, not to the meanings of
  // words inside its selector. Keep its exact identity outside term overlap.
  const wordRef=ref=>{if(ref?.semantic_connection){statementRefs.set(localKey(ref),ref);return false;}return !!ref?.target;};
  for(const original of row.terms||[]){
    for(const id of [...(original.ground_ids||[]),...(original.ground_id?[original.ground_id]:[])])declaredGrounds.add(id);
    for(const ref of [...(original.local_refs||[]),...(original.local_ref?[original.local_ref]:[])])declaredLocals.add(localKey(ref));
    if(original.visibility==='internal')continue;
    const t={...original,local_refs:original.local_refs?.filter(wordRef)};
    if(t.local_ref&&!wordRef(t.local_ref))delete t.local_ref;
    // Legacy component fallbacks preserve identities but are not word aliases.
    // Extract scientific connections above, then leave the fallback internal.
    if(t.binding_role==='components')continue;
    if(t.local_ref||grounds.has(t.ground_id)||t.local_refs?.length||t.ground_ids?.some(id=>grounds.has(id)))candidates.push({...t,explicit:true});
  }
  for(const id of new Set(row.ground_ids||[]))if(grounds.has(id)&&!declaredGrounds.has(id))candidates.push({text:grounds.get(id).name,ground_id:id});
  const localRefs=(row.local_refs||[]).filter(wordRef);
  for(const ref of localRefs)if(!declaredLocals.has(localKey(ref)))candidates.push({text:ref.label,local_ref:ref});
  // Prefer a precise authored phrase. Overlap never manufactures a collection.
  candidates.sort((a,b)=>Number(!!b.explicit)-Number(!!a.explicit)||(a.text?.length||0)-(b.text?.length||0));
  // Paper-wide exact names and reviewed aliases only fill uncovered spans.
  // Explicit local meanings, selectors and component bindings win.
  const lower=text.toLowerCase();
  for(const term of index)if(lower.includes(term.text)&&
    !(row.terms||[]).some(t=>(t.visibility==='internal'||t.binding_role==='components')&&t.text?.toLowerCase()===term.text))
    candidates.push(term);
  const spans=[];
  for(const c of candidates){
    if(!c.text)continue;
    const hay=c.explicit?text:lower,needle=c.explicit?c.text:c.text.toLowerCase();
    let from=0,index;
    while((index=hay.indexOf(needle,from))>=0){
      const end=index+needle.length;from=end;
      const word=x=>!!x&&/[\p{L}\p{N}_]/u.test(x);
      if(!c.explicit&&((word(text[index-1])&&word(text[index]))||(word(text[end-1])&&word(text[end]))))continue;
      const overlaps=spans.filter(s=>index<s.end&&end>s.start);
      if(!overlaps.length)spans.push({start:index,end,...c});
    }
  }
  spans.sort((a,b)=>a.start-b.start);
  const parts=[],usedGround=new Set(),usedLocal=new Set();let at=0;
  for(const s of spans){
    if(at<s.start)parts.push({text:text.slice(at,s.start)});
    const part={text:text.slice(s.start,s.end),ground_id:s.ground_id,local_ref:s.local_ref};
    if(s.local_note)part.local_note=s.local_note;
    if(s.binding_role)part.binding_role=s.binding_role;
    if(s.ground_ids||s.local_refs){part.ground_ids=(s.ground_ids||[]).filter(id=>grounds.has(id));part.local_refs=s.local_refs||[];part.ground_ids.forEach(id=>usedGround.add(id));part.local_refs.forEach(ref=>usedLocal.add(localKey(ref)));}
    parts.push(part);
    if(s.ground_id)usedGround.add(s.ground_id);if(s.local_ref)usedLocal.add(localKey(s.local_ref));at=s.end;
  }
  if(at<text.length)parts.push({text:text.slice(at)});
  const refs=new Map(localRefs.map(r=>[localKey(r),r]));
  return {parts,groundIds:[...new Set(row.ground_ids||[])].filter(id=>grounds.has(id)&&!usedGround.has(id)),localRefs:[...refs].filter(([id])=>!usedLocal.has(id)).map(([,r])=>r),statementRefs:[...statementRefs.values()]};
}
