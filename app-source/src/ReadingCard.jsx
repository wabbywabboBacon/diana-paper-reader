import {statementText,referencesSelected,expressionPartsV2} from './statements.js';
import {operandTargets,deepOperands} from './grouped-operands.js';
import './statements.css';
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
function InlineWords({text,terms,data}){
 const {parts}=expressionParts({expression:text,terms},data.model.grounds);
 return parts.map((p,i)=><LinkedPart key={i} part={p} data={data}/>);
}

function Operand({value,terms,data,depth,full}){
 const words=text=><InlineWords text={text} terms={terms} data={data}/>;
 if(typeof value==='string')return words(value);
 const collapsed=value.expr&&!full&&depth>=2;
 const targets=!collapsed&&operandTargets(data.model,data.preparedCard,value.refs);
 const label=value.label||(value.expr?statementText(value.expr,value.expr.type||'finding',true):value.items.join(' & '));
 const open=collapsed||targets?e=>{
   stop(e);e.preventDefault();
   if(collapsed)data.onDeep(value);
   else data.onOperand(targets,label);
 }:undefined;
 return <span className={(collapsed?'operand-short':'operand-group')+(open?' operand-linked nodrag nopan':'')} onClick={open}>
   {collapsed?words(label):value.expr?
     <StructuredExpression row={value.expr} type={value.expr.type||'finding'} depth={depth+1}
       data={data} full={full} terms={value.expr.terms||terms}/>:
     value.items.map((item,i)=><React.Fragment key={i}>{i>0&&' & '}{words(item)}</React.Fragment>)}
   {value.qual&&<span className="operand-scope"> {words(value.qual)}</span>}
   {open&&<button type="button" className="operand-action" title={collapsed?'Read full expression':'Show referenced statements'}
     aria-label={(collapsed?'Read full expression for ':'Show referenced statements for ')+label}
     onClick={open}>{collapsed?'…':'↗'}</button>}
 </span>;
}

function StructuredExpression({row,type,terms,data,depth=0,full=false}){
 const parts=expressionPartsV2(row,type);
 const words=text=><InlineWords text={text} terms={terms} data={data}/>;
 const grouped=parts.some(p=>p.kind==='operand'&&typeof p.value==='object');
 const splitLead=!full&&!grouped&&parts.some(p=>p.kind==='relation')&&
   parts.reduce((n,p)=>n+p.value.length,0)>28;
 return <span className={'structured-expression'+(grouped?' with-groups':'')}>
   {depth>0&&[row.condition,row.aspect].filter(Boolean).map((s,i)=><span key={i} className="operand-context">{words(s)}</span>)}
   {parts.map(({kind,value,question,negated},i)=>{
     let piece;
     if(kind==='operand')piece=<Operand value={value} terms={terms} data={data} depth={depth} full={full}/>;
     else if(kind==='text')piece=words(value);
     else piece=<span className={kind==='relation'?'relation-arrow':'relation-symbol'}>
       {kind==='relation'&&<span className="arrow-start">—</span>}{negated&&<span className="relation-negation" aria-label="not">✕ </span>}{value}{question?'?':''}{kind==='relation'&&<span className="arrow-end">→</span>}
     </span>;
     return <React.Fragment key={i}>{splitLead&&kind==='relation'?<br/>:i>0&&' '}{piece}</React.Fragment>;
   })}
   {depth>0&&row.qual&&<span className="operand-scope"> {words(row.qual)}</span>}
 </span>;
}

function Expression({row,data}){
 const detail=row.semantic_payload?.frame?.v2;
 const strict=data.model.raw?.statement_grammar===2&&(row.v2||detail);
 const display=detail&&!strict ? {...row,expression:[detail.condition,detail.aspect,statementText(detail,detail.type),detail.qual].filter(Boolean).join(' · ')} : row;
 const {parts,statementRefs}=expressionParts(display,data.model.grounds);
 const terms=strict?.terms||row.terms;
 const words=text=><InlineWords text={text} terms={terms} data={data}/>;
 const badgeMatches=strict?.qual&&strict.qual===row.badge?.text;
 return <><span className={referencesSelected(row.semantic_refs,data.selectedRefs)?"selected-statement":undefined}>
   {strict?<span className="structured-detail">
     {strict.type!==data.card?.v2?.type&&<span className="statement-kind">{strict.type}</span>}
     {[strict.condition,strict.aspect].filter(Boolean).map((s,i)=><span key={i} className="operand-context">{words(s)}</span>)}
     <StructuredExpression row={strict} type={strict.type} terms={terms} data={data} full/>
     {strict.qual&&!badgeMatches&&strict.qual!==row.qualifier&&<span className="operand-scope"> {words(strict.qual)}</span>}
   </span>:parts.map((p,i)=><LinkedPart key={i} part={p} data={data}/>)}
 </span><Badge badge={row.badge}/><EquationButtons refs={row.equation_refs} data={data}/>{!!statementRefs.length&&<button className="statement-connection nodrag nopan" title="Show connected statements" onClick={e=>{stop(e);data.onPreview({label:'Connected statements',local_refs:statementRefs});}}>Connection{statementRefs.length>1?` (${statementRefs.length})`:''}</button>}</>;
}
function StatementFront({card,data}){
 const {condition,type,rows}=card.v2;
 const words=(text,terms)=> <Expression row={{expression:text,terms:terms||card.v2.terms||card.front_terms}} data={data}/>;
 return <div className="semantic-front statement-front">
   {condition&&data.model.raw?.statement_grammar!==2&&<div className="statement-condition">{words(condition)}</div>}
   {rows.map((row,i)=>{
      const stat=/^(?:ns|sig(?::\*{1,3})?)$/.test(row.qual);
      return <div key={i} data-statement={i} className={'statement-row'+(referencesSelected(row.refs,data.selectedRefs)?' selected-statement':'')}>
        {row.aspect&&<div className="statement-aspect">{words(row.aspect,row.terms)}</div>}
        <h2>{data.model.raw?.statement_grammar===2?
          <StructuredExpression row={row} type={type} terms={row.terms||card.v2.terms||card.front_terms} data={data}/>:
          words(statementText(row,type),row.terms)}{stat&&<span className={'statement-stat '+(row.qual==='ns'?'quiet':'')}>{row.qual}</span>}</h2>
        {row.qual&&!stat&&<div className="statement-qual">{words(row.qual,row.terms)}</div>}
      </div>;
   })}
   <EquationButtons refs={card.equation_refs} data={data}/>
 </div>;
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
 const deep=useMemo(()=>model.raw?.statement_grammar===2?deepOperands(card.v2):[],[card,model]);
 const hasDetails=!!(card.details?.length||deep.length);
 const content=useRef(null),article=useRef(null);
 const [revealed,setRevealed]=useState(null);
 const [selectedDetail,setSelectedDetail]=useState(null);
 const detailConnectable=useMemo(()=>selectableDetailIds(card.detail_projection),[card]);
 const onOperand=({panels,local,remote},label)=>{
   for(const path of panels)data.onPanelToggle(path,true);
   setRevealed(local.length?{refs:local}:null);
   if(remote.length)data.onPreview({label,statementTargets:remote});
 };
 const onDeep=value=>{
   data.onPanelToggle('details',true);
   setRevealed({index:deep.findIndex(d=>d.value===value)});
 };
 const viewData={...data,preparedCard:card,onOperand,onDeep,
   selectedRefs:revealed?.refs||data.selectedRefs};
 const detailData={...viewData,selectedDetail,detailConnectable,onDetailSelect:id=>setSelectedDetail(current=>nextDetailSelection(current,id))};
 useEffect(()=>{
   if(!revealed)return;
   // Pan only the card's own detail area. A reference should never pan the map.
   const target=content.current?.querySelector('.selected-statement');
   const scroll=content.current?.parentElement;
   if(target&&scroll){
     const bounds=scroll.getBoundingClientRect();
     if(bounds.height)scroll.scrollTop+=(target.getBoundingClientRect().top-bounds.top)*scroll.offsetHeight/bounds.height-10;
   }
   const clear=e=>{if(!article.current?.contains(e.target))setRevealed(null);};
   const escape=e=>{if(e.key==='Escape')setRevealed(null);};
   document.addEventListener('pointerdown',clear,true);document.addEventListener('keydown',escape);
   return()=>{document.removeEventListener('pointerdown',clear,true);document.removeEventListener('keydown',escape);};
 },[revealed,data.panels]);
 useEffect(()=>{setRevealed(null)},[card.id,flipped]);
 useEffect(()=>{
  const clear=e=>{const control=e.target.closest?.('[data-detail-select]');if(!control||!content.current?.contains(control))setSelectedDetail(null);};
  const escape=e=>{if(e.key==='Escape')setSelectedDetail(null);};
  document.addEventListener('pointerdown',clear,true);document.addEventListener('keydown',escape);
  return()=>{document.removeEventListener('pointerdown',clear,true);document.removeEventListener('keydown',escape);};
 },[]);
 useEffect(()=>{setSelectedDetail(null)},[card.id,data.panels?.details]);
 const update=useUpdateNodeInternals();useEffect(()=>{update(card.id)},[data.horizontal,data.compact,card.id,update]);
 const shared=!flipped&&model.raw?.statement_grammar===2&&card.v2?.rows?.length?card.v2.condition:null;
 return <article ref={article} className={'card '+(data.focused?'focused-card ':'')+(data.compact?'compact ':'')+(data.familyMember?'family-member ':'')+(card.issues?.length?'issue':'')} data-card-id={card.id}><ConnectionHandles/>
 <div className={'card-heading'+(shared?' with-condition':'')}>
   <span>{card.v2?.type?card.v2.type:card.role==='question'?'Question':card.part==='background'?'Background':card.role==='finding'?'Finding':card.part==='methods'?'Method':'Claim'}{data.focused&&<span className="focus-label">Focus</span>}</span>
   {shared&&<span className="statement-condition"><Expression row={{expression:shared,terms:card.v2.terms||card.front_terms}} data={viewData}/></span>}
   <span className="drag-grip">⠿</span>
 </div>
 <div data-detail-front="front" className="face nodrag nopan" role="button" tabIndex={0} aria-label={`${flipped?'Show semantic view':'Show natural wording'}: ${card.title}`} onClick={onFlip} onKeyDown={e=>{if(e.target===e.currentTarget&&['Enter',' '].includes(e.key)){e.preventDefault();onFlip()}}}>
 {flipped?<h2>{card.natural}<EquationButtons refs={card.equation_refs} data={data}/></h2>:card.v2?.rows?.length?<StatementFront card={card} data={viewData}/>:<h2 className="semantic-front"><Expression row={{expression:card.semantic_front,terms:card.front_terms,equation_refs:card.equation_refs}} data={data}/></h2>}{(flipped||!card.v2?.rows?.length)&&<Badge badge={card.badge}/>}{flipped&&<small className="face-label">Natural wording</small>}</div>
 <div className="actions nodrag nopan"><div className="actions-left">{hasDetails&&<button className="details-toggle" aria-expanded={!!data.panels?.details} aria-controls={`details-${card.id}`} onClick={()=>data.onPanelToggle('details',!data.panels?.details)}>Details</button>}</div><div className="actions-right"><button onClick={onFocus}>Focus</button><button onClick={onSource}>Source</button></div></div>
 {!!card.children?.length&&(data.expanded||!data.childrenVisible)&&<div className="expansion-control actions nodrag nopan"><button className="expand" onClick={onExpand}>{data.expanded?'Hide children':`Show children (${data.expandCount??card.children.length})`} ↗</button>{data.moreChildren>0&&<button onClick={data.onShowAll}>Show {data.moreChildren} more</button>}{card.children.length>1&&ranks[card.arrangement]&&<small>{ranks[card.arrangement]}</small>}</div>}
 {!!data.answerCount&&<div className="actions nodrag nopan"><button onClick={data.onAnswers}>Answers ({data.answerCount})</button></div>}
 {hasDetails&&data.panels?.details&&<div id={`details-${card.id}`} className="card-details nodrag nopan"><div className="detail-scroll nowheel"><div ref={content} className="detail-surface">
   <DetailConnections container={content} panels={data.panels} projection={card.detail_projection} selected={selectedDetail}/>
   {deep.map(({value,terms},i)=><div key={i} className={'detail-row'+(revealed?.index===i?' selected-statement':'')}>
     <div className="statement-aspect">{value.label}</div>
     <Operand value={value} depth={0} terms={terms||card.front_terms} full data={viewData}/>
   </div>)}
   {card.details?.map((g,i)=><ReadingGroup key={i} group={g} data={detailData}/>)}
 </div></div></div>}
 {!!data.internal?.length&&<details className="card-details nodrag nopan"><summary>Connections inside</summary>{data.internal.map(({link},i)=><button className="related-ref" key={i} onClick={()=>data.onRelation(link)}>{link.relation}</button>)}</details>}
 {!!card.issues?.length&&<details className="issue-detail nodrag nopan"><summary>About this claim</summary>{card.issues.map(id=><p key={id}>{model.raw.issues?.find(x=>x.id===id)?.reason||id}</p>)}</details>}
 </article>;
}
