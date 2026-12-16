import React from 'react';
import {expressionParts} from './expression-parts.js';
import './detail-relations.css';

export function headingType(card){
 const kind=card.v2?.type;
 return card.part==='background'&&card.role==='background'&&kind==='finding'?'background':kind||card.role;
}

const roles={'ARGM-PRP':'Purpose','ARGM-CAU':'Reason','ARGM-CND':'Condition','ARGM-MNR':'How'};
const reverse={'supports':'Supported by','motivates':'Motivated by','may explain':'May be explained by','precedes':'Follows','refers to':'Referenced by','tests':'Tested by','consistent with':'Consistent with','qualifies':'Qualified by','addresses':'Addressed by','offers alternative to':'Alternative offered by'};
const upper=s=>s.charAt(0).toUpperCase()+s.slice(1);
function relationName(edge,incoming){
 const rel=edge.relation||'';
 if(roles[rel])return roles[rel];
 if(!incoming)return upper(rel);
 if(reverse[rel])return reverse[rel];
 // Keep the source on the left for unfamiliar relations, even on the target card.
 return rel;
}
export function cardConnections(card,model){
 const result=new Map();
 if(!model.cards)return [];
 function scan(row){
   const {statementRefs}=expressionParts(row,model.grounds);
   for(const ref of statementRefs){
    const edge=ref.semantic_connection;
    if(!edge?.relation||!ref.label||!model.cards.has(ref.target))continue;
    const incoming=edge.target_card===card.id&&edge.source_card===ref.target;
    const relation=relationName(edge,incoming);
    const id=edge.id||ref.id||JSON.stringify([row.semantic_refs,ref.semantic_refs,relation]);
    if(!result.has(id))result.set(id,{ref,relation,incoming,subject:row.expression,
       reverseOrder:incoming&&!reverse[edge.relation],sameCard:ref.target===card.id});
   }
   row.reading_groups?.forEach(group);
 }
 function group(g){g.rows?.forEach(scan);g.shared_settings?.forEach(scan);g.children?.forEach(group)}
 card.details?.forEach(group);
 // Group links with the same role and destination. Keep each exact pair inspectable.
 const groups=new Map();
 for(const item of result.values()){
   const key=JSON.stringify([item.ref.target,item.relation,item.incoming,item.sameCard?item.ref.id:null]);
   if(!groups.has(key))groups.set(key,{...item,pairs:[]});
   groups.get(key).pairs.push(item);
 }
 return [...groups.values()];
}
export function RelatedStatements({items,data}){
 if(!items.length)return null;
 return <div className="statement-index">
  <button className="nodrag nopan" onClick={e=>{e.stopPropagation();data.onPreview({detailLinks:items,label:data.card.title,targets:Object.fromEntries(items.map(({ref})=>[ref.target,data.model.cards.get(ref.target).title||ref.label]))})}}>
    How this connects ({items.length}) <span aria-hidden="true">↗</span>
  </button></div>;
}
export function DetailLinkPanel({refData,focus}){
 return <div className="detail-link-panel"><h2>How this connects</h2><p>{refData.label}</p>
 {refData.detailLinks.map(({ref,relation,reverseOrder,sameCard,subject,pairs},i)=>
 <section key={i}>
   {pairs.length>1?<><h4>{reverseOrder?'Incoming · ':''}{relation}</h4><p>{refData.targets[ref.target]}</p>
   <details><summary>Linked statements ({pairs.length})</summary>
    {pairs.map((p,j)=><p key={j}>{p.reverseOrder?p.ref.label:p.subject} <b>—{relation}→</b> {p.reverseOrder?p.subject:p.ref.label}</p>)}
   </details></>:reverseOrder?<><p>{ref.label}</p><h4>{relation} ↓</h4><p>{subject}</p></>:
   <><h4>{relation}</h4><p>{ref.label}</p>
   {subject&&subject!==refData.label&&<details><summary>Which detail?</summary><p>{subject}</p></details>}</>}
   {!sameCard&&<button onClick={()=>focus(ref.target)}>Focus here</button>}
 </section>)}</div>;
}
