import {referencesSelected,statementText,frontText} from './statements.js';

export const isAnswer=link=>link.v2?.type==='Reference'&&link.v2.role==='answer';
const isReference=m=>m.v2?.type==='Reference';
const scientific=m=>m.v2?.type&&!isReference(m);
export const linkTypes=edge=>{
  const members=edge.members||[];
  const shown=members.some(scientific)?members.filter(scientific):members;
  return [...new Set(shown.map(m=>isAnswer(m)?'Answer':m.v2?.type).filter(Boolean))];
};
export function linkStyle(edge){
  const types=linkTypes(edge), label=types.join(' · ')||edge.relation||'Connection';
  const type=types.length===1?types[0]:'';
  const tone=['Supports','Challenges','Explains','Motivates','Process'].includes(type)?type.toLowerCase():'neutral';
  return {label,color:'var(--edge-'+tone+', #4a8295)'};
}

export function endpointPreview(card,refs){
  const rows=card.v2?.rows?.filter(row=>referencesSelected(row.refs,refs));
  if(rows?.length)return [card.v2.condition,...rows.flatMap(row=>[row.aspect,statementText(row,card.v2.type),row.qual])].filter(Boolean).join(' · ');
  const details=[];
  function scan(groups){
    for(const group of groups||[]){
      for(const row of [...(group.rows||[]),...(group.shared_settings||[])]){
        if(referencesSelected(row.semantic_refs,refs))details.push([row.expression,row.qualifier].filter(Boolean).join(' · '));
        scan(row.reading_groups);
      }
      scan(group.children);
    }
  }
  if(refs?.length)scan(card.details);
  return details.length?[...new Set(details)].join(' · '):frontText(card)||card.title;
}

// Keep question returns out of scientific compression and ranking. The complete
// raw inventory remains available in the inspector even outside the current view.
export function separateAnswers(scope){
  // Scope already resolves hidden children to their visible owners. Keep paired
  // references out of routing and rank compression, then restore them by link ID.
  const ordinary=[], answers=[], attached=new Map(), hosts=new Map();
  const key=(a,b)=>JSON.stringify([a,b]);
  for(const e of scope.edges){
    if(e.containment)continue;
    const host=e.members.find(scientific);
    if(host)hosts.set(key(e.source,e.target),host);
  }
  for(const e of scope.edges){
    const host=!e.containment&&(hosts.get(key(e.source,e.target))||hosts.get(key(e.target,e.source)));
    if(host&&e.members.some(isReference)){
      const members=e.members.filter(m=>!isReference(m));
      if(members.length)ordinary.push({...e,members});
      if(!attached.has(host.id))attached.set(host.id,[]);
      attached.get(host.id).push(...e.members.filter(isReference));
      continue;
    }
    if(!e.members.some(isAnswer)){ordinary.push(e);continue;}
    const members=e.members.filter(m=>!isAnswer(m));
    if(members.length)ordinary.push({...e,members});
    answers.push({...e,id:'answer:'+e.id,members:e.members.filter(isAnswer),returnLink:true,answerOnly:true});
  }
  return {ordinary:{...scope,edges:ordinary},answers,attached};
}

export function displayLinks(projected,answers,ids,selected,showAll,attached){
  const active=new Set(selected?.members?.map(m=>m.id));
  const edges=projected.map(edge=>{
    const extra=attached?.size?edge.members.flatMap(m=>attached.get(m.id)||[]):[];
    const members=extra.length?[...edge.members,...extra]:edge.members;
    return {...edge,members,inspecting:members.some(m=>active.has(m.id))};
  });
  for(const edge of answers){
    const inspecting=edge.members.some(m=>active.has(m.id));
    if(!inspecting&&!showAll&&!edge.members.every(m=>ids.includes(m.source)&&ids.includes(m.target)))continue;
    const other=edges.find(e=>!e.containment&&e.source===edge.source&&e.target===edge.target&&e.direction===edge.direction);
    if(other){
      other.members=[...other.members,...edge.members];
      other.inspecting||=inspecting;
    }else edges.push({...edge,inspecting});
  }
  return edges;
}

function intersects([a,b],[c,d]){
  // Route centerlines are orthogonal, including their rounded corners' tangents.
  for(const i of [0,1]){
    if(Math.max(a[i],b[i])<Math.min(c[i],d[i])||Math.max(c[i],d[i])<Math.min(a[i],b[i]))return false;
  }
  return true;
}
const segments=points=>points.slice(1).map((p,i)=>[points[i],p]);
export function visibleRoutes(routed,showAll){
  if(showAll)return routed;
  const kept=routed.filter(e=>!e.data.record.answerOnly||e.data.record.inspecting);
  const shown=new Set(kept);
  for(const e of routed){
    if(shown.has(e))continue;
    const route=e.data.route;
    if(!route?.points||route.blocked)continue;
    const path=segments(route.points);
    const crosses=kept.some(other=>segments(other.data.route?.points||[]).some(s=>path.some(t=>intersects(s,t))));
    if(!crosses){kept.push(e);shown.add(e)}
  }
  return routed.filter(e=>shown.has(e));
}
