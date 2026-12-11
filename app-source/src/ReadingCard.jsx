import React, {useEffect,useMemo,useRef,useState} from 'react';
import {useUpdateNodeInternals} from '@xyflow/react';
import ConnectionHandles from './ConnectionHandles.jsx';
import {expressionParts,sameWording} from './expression-parts.js';
import {prepareCardDetails,nextDetailSelection,selectableDetailIds} from './detail-presentation.js';
import DetailConnections from './DetailConnections.jsx';
import {EquationButtons} from './EquationStory.jsx';
const ranks={sequence:'In order',simultaneous:'Together',either:'Either'};
const stop=e=>e.stopPropagation();
function Badge({badge}){return badge?.text?<span className={`badge ${badge.tone||''}`}>{badge.text}</span>:null;}
function Term({id,text,data}){return data.model.grounds.has(id)?<button className="term nodrag nopan" data-ground-id={id} onClick={e=>{stop(e);data.onTerm(id)}}>{text}</button>:text;}
function LinkedPart({part:p,data}){
 if(p.ground_ids?.length||p.local_refs?.length||p.local_note)return <button className="term nodrag nopan" onClick={e=>{stop(e);data.onPreview({label:p.text,ground_ids:p.ground_ids||[p.ground_id].filter(Boolean),local_refs:p.local_refs||[p.local_ref].filter(Boolean),local_note:p.local_note})}}>{p.text}</button>;
 if(p.local_ref)return <button className="local-ref nodrag nopan" onClick={e=>{stop(e);data.onPreview(p.local_ref)}}>{p.text}</button>;
 return p.ground_id?<Term id={p.ground_id} text={p.text} data={data}/>:p.text;
}
function Expression({row,data}){
 const {parts,statementRefs}=expressionParts(row,data.model.grounds);
 return <><span>{parts.map((p,i)=><LinkedPart key={i} part={p} data={data}/>)}</span><Badge badge={row.badge}/><EquationButtons refs={row.equation_refs} data={data}/>{!!statementRefs.length&&<button className="statement-connection nodrag nopan" title="Show connected statements" onClick={e=>{stop(e);data.onPreview({label:'Connected statements',local_refs:statementRefs});}}>Connection{statementRefs.length>1?` (${statementRefs.length})`:''}</button>}</>;
}
function DetailSelect({id,label,data}){
 if(!id||!data.onDetailSelect||!data.detailConnectable?.has(id))return null;
 return <button type="button" className="detail-select nodrag nopan" data-detail-select={id} aria-label={`Show connections for ${label||'detail'}`} aria-pressed={data.selectedDetail===id} title="Show direct connections" onClick={e=>{stop(e);e.preventDefault();data.onDetailSelect(id)}}>Connections</button>;
}
export function ReadingGroup({group,data,depth=0,path=group.id||group.label}){
 const rows=new Map((group.rows||[]).map((r,i)=>[r.id||String(i),r])),children=new Map((group.children||[]).map((g,i)=>[g.id||String(i),g]));
 const order=group.order||[...rows.keys()].map(row=>({row})).concat([...children.keys()].map(group=>({group})));
 const headingRow=group.label?[...rows.values()].find(r=>sameWording(r.expression,group.label)):null;
 const heading={...(headingRow||{expression:group.label||'Details'}),equation_refs:[...(group.equation_refs||[]),...(headingRow?.equation_refs||[])]};
 if(!rows.size&&!children.size&&!group.shared_settings?.length&&!group.connections?.length)return (group.coverage_statement||group.equation_refs?.length)?<div className="detail-row" data-group-id={group.id}><div className="detail-line"><span className="detail-text"><Expression row={heading} data={data}/></span><DetailSelect id={group.id} label={group.label} data={data}/></div></div>:null;
 if(headingRow&&rows.size===1&&!children.size&&!headingRow.reading_groups?.length&&!group.shared_settings?.length&&!group.connections?.length)return <div className="detail-row" data-group-id={group.id} data-detail-row={headingRow.id}><div className="detail-line"><span className="detail-text"><Expression row={heading} data={data}/></span><DetailSelect id={data.detailConnectable?.has(headingRow.id)?headingRow.id:group.id} label={headingRow.expression} data={data}/></div>{headingRow.qualifier&&<p>{headingRow.qualifier}</p>}</div>;
 const entries=order.filter(({row,group:child})=>{const item=rows.get(row);return item?(item!==headingRow||item.qualifier||item.reading_groups?.length):children.has(child);});
 const sequence=group.arrangement==='sequence'&&entries.length>1;
 const List=sequence?'ol':'ul';
 const arrangementLabel=group.arrangement==='sequence'&&!sequence?null:ranks[group.arrangement];
 return <details className="reading-group nodrag nopan" data-group-id={group.id} data-arrangement={group.arrangement||'independent'} open={!!data.panels?.[path]}><summary data-detail-row={headingRow?.id} onClick={e=>{stop(e);e.preventDefault();data.onPanelToggle(path,!data.panels?.[path])}}><span className="group-heading"><span className="detail-text"><Expression row={heading} data={data}/>{arrangementLabel&&<small>{arrangementLabel}</small>}</span><DetailSelect id={group.id||headingRow?.id} label={group.label} data={data}/></span></summary>{data.panels?.[path]&&<div className="group-content">
 {group.shared_settings?.map((r,i)=><div className="shared-setting" data-detail-row={r.id} key={r.id||i}><div className="detail-line"><span className="detail-text"><Expression row={r} data={data}/></span><DetailSelect id={r.id} label={r.expression} data={data}/></div>{r.qualifier&&<p>{r.qualifier}</p>}{r.reading_groups?.map((g,j)=><ReadingGroup key={g.id||j} group={g} data={data} depth={depth+1} path={`${path}/settings/${r.id||i}/${g.id||j}`}/>)}</div>)}
 <List className="detail-entries">{entries.map(({row,group:child},i)=>{const item=rows.get(row),nested=children.get(child);return <li key={row??child??i}>{i>0&&group.arrangement==='either'&&<div className="rank-separator">OR</div>}{item&&<div className="detail-row" data-detail-row={item.id}><div className="detail-line"><span className="detail-text">{item!==headingRow&&<Expression row={item} data={data}/>}</span><DetailSelect id={item.id} label={item.expression} data={data}/></div>{item.qualifier&&<p>{item.qualifier}</p>}{item.reading_groups?.map((g,j)=><ReadingGroup key={g.id||j} group={g} data={data} depth={depth+1} path={`${path}/${row}/${g.id||j}`}/>)}</div>}{nested&&<ReadingGroup group={nested} data={data} depth={depth+1} path={`${path}/${child}`}/>}</li>})}</List></div>}</details>;
}
export default function ReadingCard({data}){
 const {flipped,onFlip,onSource,onExpand,onFocus,model}=data;
 const card=useMemo(()=>prepareCardDetails(data.card,model.grounds),[data.card,model.grounds]);
 const content=useRef(null);
 const [selectedDetail,setSelectedDetail]=useState(null);
 const detailConnectable=useMemo(()=>selectableDetailIds(card.detail_projection),[card]);
 const detailData={...data,selectedDetail,detailConnectable,onDetailSelect:id=>setSelectedDetail(current=>nextDetailSelection(current,id))};
 useEffect(()=>{
  const clear=e=>{const control=e.target.closest?.('[data-detail-select]');if(!control||!content.current?.contains(control))setSelectedDetail(null);};
  const escape=e=>{if(e.key==='Escape')setSelectedDetail(null);};
  document.addEventListener('pointerdown',clear,true);document.addEventListener('keydown',escape);
  return()=>{document.removeEventListener('pointerdown',clear,true);document.removeEventListener('keydown',escape);};
 },[]);
 useEffect(()=>{setSelectedDetail(null)},[card.id,data.panels?.details]);
 const update=useUpdateNodeInternals();useEffect(()=>{update(card.id)},[data.horizontal,data.compact,card.id,update]);
 return <article className={'card '+(data.focused?'focused-card ':'')+(data.compact?'compact ':'')+(data.familyMember?'family-member ':'')+(card.issues?.length?'issue':'')} data-card-id={card.id}><ConnectionHandles/>
 <div className="card-heading"><span>{card.role==='question'?'Question':card.part==='background'?'Background':card.role==='finding'?'Finding':card.part==='methods'?'Method':'Claim'}{data.focused&&<span className="focus-label">Focus</span>}</span><span className="drag-grip">⠿</span></div>
 <div data-detail-front="front" className="face nodrag nopan" role="button" tabIndex={0} aria-label={`${flipped?'Show semantic view':'Show natural wording'}: ${card.title}`} onClick={onFlip} onKeyDown={e=>{if(e.target===e.currentTarget&&['Enter',' '].includes(e.key)){e.preventDefault();onFlip()}}}>
 {flipped?<h2>{card.natural}<EquationButtons refs={card.equation_refs} data={data}/></h2>:<h2 className="semantic-front"><Expression row={{expression:card.semantic_front,terms:card.front_terms,equation_refs:card.equation_refs}} data={data}/></h2>}<Badge badge={card.badge}/>{flipped&&<small className="face-label">Natural wording</small>}</div>
 <div className="actions nodrag nopan"><div className="actions-left">{!!card.details?.length&&<button className="details-toggle" aria-expanded={!!data.panels?.details} aria-controls={`details-${card.id}`} onClick={()=>data.onPanelToggle('details',!data.panels?.details)}>Details</button>}</div><div className="actions-right"><button onClick={onFocus}>Focus</button><button onClick={onSource}>Source</button></div></div>
 {!!card.children?.length&&(data.expanded||!data.childrenVisible)&&<div className="expansion-control actions nodrag nopan"><button className="expand" onClick={onExpand}>{data.expanded?'Hide children':`Show children (${card.children.length})`} ↗</button>{card.children.length>1&&ranks[card.arrangement]&&<small>{ranks[card.arrangement]}</small>}</div>}
 {!!card.details?.length&&data.panels?.details&&<div id={`details-${card.id}`} className="card-details nodrag nopan"><div className="detail-scroll nowheel"><div ref={content} className="detail-surface"><DetailConnections container={content} panels={data.panels} projection={card.detail_projection} selected={selectedDetail}/>{card.details.map((g,i)=><ReadingGroup key={i} group={g} data={detailData}/>)}</div></div></div>}
 {!!data.internal?.length&&<details className="card-details nodrag nopan"><summary>Connections inside</summary>{data.internal.map(({link},i)=><button className="related-ref" key={i} onClick={()=>data.onRelation(link)}>{link.relation}</button>)}</details>}
 {!!card.issues?.length&&<details className="issue-detail nodrag nopan"><summary>About this claim</summary>{card.issues.map(id=><p key={id}>{model.raw.issues?.find(x=>x.id===id)?.reason||id}</p>)}</details>}
 </article>;
}
