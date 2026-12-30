import {statementText,referencesSelected,expressionPartsV2} from './statements.js';
import {operandTargets,deepOperands} from './grouped-operands.js';
import {sharedSubject,omitHeading} from './reading-ownership.js';
import {projectCardDetails} from './detail-reading.js';
import './detail-reading.css';
import {headingType,cardConnections,RelatedStatements} from './DetailRelations.jsx';
import './statements.css';
import React, {useLayoutEffect,useEffect,useMemo,useRef,useState} from 'react';
import {useUpdateNodeInternals} from '@xyflow/react';
import ConnectionHandles from './ConnectionHandles.jsx';
import {expressionParts,sameWording} from './expression-parts.js';
import {nextDetailSelection,selectableDetailIds} from './detail-presentation.js';
import DetailConnections,{revealDetailTargets} from './DetailConnections.jsx';
import {EquationButtons} from './EquationStory.jsx';
const ranks={sequence:'In order',simultaneous:'Together',either:'Either'};
const stop=e=>e.stopPropagation();
function Badge({badge}){return badge?.text?<span className={`badge ${badge.tone||''}`}>{badge.text}</span>:null;}
function Term({id,text,data}){return data.model.grounds.has(id)?<button className="term nodrag nopan" data-ground-id={id} onClick={e=>{stop(e);data.onTerm(id)}}>{text}</button>:text;}
function LinkedPart({part:p,data}){
 if(p.ground_ids?.length===1&&!p.local_refs?.length&&!p.local_note&&!p.local_ref)
   return <Term id={p.ground_ids[0]} text={p.text} data={data}/>;
 if(p.ground_ids?.length||p.local_refs?.length||p.local_note)return <button className="term nodrag nopan" onClick={e=>{stop(e);data.onPreview({label:p.text,ground_ids:p.ground_ids||[p.ground_id].filter(Boolean),local_refs:p.local_refs||[p.local_ref].filter(Boolean),local_note:p.local_note})}}>{p.text}</button>;
 if(p.local_ref)return <button className="local-ref nodrag nopan" onClick={e=>{stop(e);data.onPreview(p.local_ref)}}>{p.text}</button>;
 return p.ground_id?<Term id={p.ground_id} text={p.text} data={data}/>:p.text;
}
function InlineWords({text,terms,data}){
 const {parts}=expressionParts({expression:text,terms},data.model.grounds,data.model.termIndex);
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

function StructuredExpression({row,type,terms,data,depth=0,full=false,omitSubject=false}){
 const parts=expressionPartsV2(row,type).slice(omitSubject?1:0);
 const words=text=><InlineWords text={text} terms={terms} data={data}/>;
 const grouped=parts.some(p=>p.kind==='operand'&&typeof p.value==='object');
 const splitLead=!omitSubject&&!full&&!grouped&&parts.some(p=>p.kind==='relation')&&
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

function Expression({row,data,compact=false}){
 const detail=row.semantic_payload?.frame?.v2;
 const strict=data.model.raw?.statement_grammar===2&&(row.v2||detail);
 const display=detail&&!strict ? {...row,expression:[detail.condition,detail.aspect,statementText(detail,detail.type),detail.qual].filter(Boolean).join(' · ')} : row;
 const {parts,statementRefs}=expressionParts(display,data.model.grounds,data.model.termIndex);
 const terms=strict?.terms||row.terms;
 const words=text=><InlineWords text={text} terms={terms} data={data}/>;
 const badgeMatches=strict?.qual&&strict.qual===row.badge?.text;
 return <><span className={referencesSelected(row.semantic_refs,data.selectedRefs)?"selected-statement":undefined}>
   {strict?<span className="structured-detail">
     {!compact&&strict.type!==data.card?.v2?.type&&!(strict.type==='finding'&&data.card?.part==='background')&&<span className="statement-kind">{strict.type}</span>}
     {[strict.condition,strict.aspect].filter(Boolean).map((s,i)=><span key={i} className="operand-context">{words(s)}</span>)}
     <StructuredExpression row={strict} type={strict.type} terms={terms} data={data} full/>
     {strict.qual&&!badgeMatches&&strict.qual!==row.qualifier&&<span className="operand-scope"> {words(strict.qual)}</span>}
   </span>:parts.map((p,i)=><LinkedPart key={i} part={p} data={data}/>)}
 </span><Badge badge={row.badge}/><EquationButtons refs={row.equation_refs} data={data}/>{!!statementRefs.length&&!data.groupLinks&&<button className="statement-connection nodrag nopan" title="Show connected statements" onClick={e=>{stop(e);data.onPreview({label:'Connected statements',local_refs:statementRefs});}}>Connection{statementRefs.length>1?` (${statementRefs.length})`:''}</button>}</>;
}
function StatementFront({card,data}){
 const {condition,type,rows}=card.v2;
 const subject=data.model.raw?.statement_grammar===2&&sharedSubject(card.v2);
 const words=(text,terms)=> <Expression row={{expression:text,terms:terms||card.v2.terms||card.front_terms}} data={data}/>;
 return <div className="semantic-front statement-front">
   {condition&&data.model.raw?.statement_grammar!==2&&<div className="statement-condition">{words(condition)}</div>}
   {subject&&<h2 className="shared-subject">{words(subject,rows[0].terms)}</h2>}
   {rows.map((row,i)=>{
      const stat=/^(?:ns|sig(?::\*{1,3})?)$/.test(row.qual);
      return <div key={i} data-statement={i} className={'statement-row'+(referencesSelected(row.refs,data.selectedRefs)?' selected-statement':'')}>
        {row.aspect&&<div className="statement-aspect">{words(row.aspect,row.terms)}</div>}
        <h2>{data.model.raw?.statement_grammar===2?
          <StructuredExpression row={row} type={type} terms={row.terms||card.v2.terms||card.front_terms} data={data} omitSubject={!!subject}/>:
          words(statementText(row,type),row.terms)}{stat&&<span className={'statement-stat '+(row.qual==='ns'?'quiet':'')}>{row.qual}</span>}</h2>
        {row.qual&&!stat&&row.qual!==condition&&<div className="statement-qual">{words(row.qual,row.terms)}</div>}
      </div>;
   })}
   <EquationButtons refs={card.equation_refs} data={data}/>
 </div>;
}
function DetailSelect({id,label,data}){
 if(!id||!data.onDetailSelect||!data.detailConnectable?.has(id))return null;
 return <button type="button" className="detail-select nodrag nopan" data-detail-select={id} aria-label={`Show connections for ${label||'detail'}`} aria-pressed={data.selectedDetail===id} title="Show direct connections" onClick={e=>{
   stop(e);e.preventDefault();
   if(data.selectedDetail!==id)revealDetailTargets(e.currentTarget,data);
   data.onDetailSelect(id);
 }}>
   <svg width="14" height="14" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" aria-hidden="true">
     <path d="M8 6l2.5-2.5a4.25 4.25 0 0 1 6 6L14 12M12 14l-2.5 2.5a4.25 4.25 0 0 1-6-6L6 8M7 13l6-6"/>
   </svg>
 </button>;
}
function PurposeGroup({group,data,continued}){
 const line=row=><div key={row.id} data-detail-row={row.id} className="detail-line">
   <span className="detail-text"><Expression row={row} data={data} compact/></span>
   <DetailSelect id={row.id} label={row.v2.a} data={data}/>
 </div>;
 const [main,...rest]=group.rows;
 const peers=group.supported?rest:group.rows;
 const common=peers[0];
 const parallel=group.parallel&&peers.every(r=>!r.equation_refs?.length&&!data.detailConnectable?.has(r.id));
 const observations=parallel?<div className="parallel-observations">
   <ul>{peers.map(r=><li key={r.id} data-detail-row={r.id} className={referencesSelected(r.semantic_refs,data.selectedRefs)?'selected-statement':''}>
     <InlineWords text={r.v2.a} terms={r.terms} data={data}/>
   </li>)}</ul>
   <div className="detail-text">
     {[common.v2.condition,common.v2.aspect].filter(Boolean).map((s,i)=><span key={i} className="operand-context"><InlineWords text={s} terms={common.terms} data={data}/></span>)}
     <StructuredExpression row={common.v2} type={common.v2.type} data={data} full omitSubject terms={common.terms}/>
     {common.v2.qual&&<div className="operand-scope"><InlineWords text={common.v2.qual} terms={common.terms} data={data}/></div>}
   </div>
 </div>:peers.map(line);
 const List=group.arrangement==='sequence'?'ol':'ul';
 return <section className="detail-purpose" data-continued={continued||undefined} data-group-id={group.id} data-arrangement={group.arrangement}>
   {group.label&&!continued&&<h4><InlineWords text={group.label} data={data}/></h4>}
   {group.scope&&<div className="detail-scope"><InlineWords text={group.scope} data={data}/></div>}
   {group.arrangement?<List className="detail-entries">
     {group.rows.map((r,i)=><li key={r.id}>{i>0&&group.arrangement!=='sequence'&&
       <div className="rank-separator">{group.arrangement==='either'?'OR':'AT THE SAME TIME'}</div>}{line(r)}</li>)}
   </List>:group.supported?<>{line(main)}<div className="supporting-observations"><h5>Supported by</h5>{observations}</div></>:observations}
 </section>;
}
export function ReadingGroup({group,data,depth=0,path=group.id||group.label}){
 const rows=new Map((group.rows||[]).map((r,i)=>[r.id||String(i),r])),children=new Map((group.children||[]).map((g,i)=>[g.id||String(i),g]));
 const order=group.order||[...rows.keys()].map(row=>({row})).concat([...children.keys()].map(group=>({group})));
 // A link between two descendants does not give their paragraph title a
 // display role. Keep an enclosing target only when an edge names it directly.
 if(omitHeading(group,data.model,data.preparedCard)){
   return <div data-group-id={group.id}>{order.map(({group:id})=>
     <ReadingGroup key={id} group={children.get(id)} data={data} depth={depth} path={`${path}/${id}`}/>)}</div>;
 }
 if(group.frontOnly){
   const item=group.rows[0],target=data.detailConnectable?.has(item.id)?item.id:group.id;
   return <div data-group-id={group.id} data-detail-row={item.id} className="retained-details">
     <Badge badge={item.badge}/><EquationButtons refs={[...(group.equation_refs||[]),...(item.equation_refs||[])]} data={data}/>
     <DetailSelect id={target} label={item.expression} data={data}/>
     {item.qualifier&&<p><InlineWords text={item.qualifier} data={data}/></p>}
     {group.shared_settings?.map((r,i)=><div key={r.id||i} data-detail-row={r.id}><Expression row={r} data={data}/>
       {r.qualifier&&<p><InlineWords text={r.qualifier} data={data}/></p>}{r.reading_groups?.map((g,j)=><ReadingGroup key={g.id||j} group={g} data={data} depth={depth+1} path={`${path}/settings/${r.id||i}/${g.id||j}`}/>)}</div>)}
     {item.reading_groups?.map((g,j)=><ReadingGroup key={g.id||j} group={g} data={data} depth={depth+1} path={`${path}/${item.id}/${g.id||j}`}/>)}
     {group.children?.map(g=><ReadingGroup key={g.id} group={g} data={data} depth={depth+1} path={`${path}/${g.id}`}/>)}
   </div>;
 }
 const headingRow=group.label?[...rows.values()].find(r=>sameWording(r.expression,group.label)):null;
 const heading={...(headingRow||{expression:group.label||'Details'}),equation_refs:[...(group.equation_refs||[]),...(headingRow?.equation_refs||[])]};
 if(!rows.size&&!children.size&&!group.shared_settings?.length&&!group.connections?.length)return (group.coverage_statement||group.equation_refs?.length)?<div className="detail-row" data-group-id={group.id}><div className="detail-line"><span className="detail-text"><Expression row={heading} data={data}/></span><DetailSelect id={group.id} label={group.label} data={data}/></div></div>:null;
 if(headingRow&&rows.size===1&&!children.size&&!headingRow.reading_groups?.length&&!group.shared_settings?.length&&!group.connections?.length)return <div className="detail-row" data-group-id={group.id} data-detail-row={headingRow.id}><div className="detail-line"><span className="detail-text"><Expression row={heading} data={data}/></span><DetailSelect id={data.detailConnectable?.has(headingRow.id)?headingRow.id:group.id} label={headingRow.expression} data={data}/></div>{headingRow.qualifier&&<p><InlineWords text={headingRow.qualifier} data={data}/></p>}</div>;
 const entries=order.filter(({row,group:child})=>{const item=rows.get(row);return item?(item!==headingRow||item.qualifier||item.reading_groups?.length):children.has(child);});
 const sequence=group.arrangement==='sequence'&&entries.length>1;
 const List=sequence?'ol':'ul';
 const arrangementLabel=group.arrangement==='sequence'&&!sequence?null:ranks[group.arrangement];
 return <details className="reading-group nodrag nopan" data-group-id={group.id} data-arrangement={group.arrangement||'independent'} open={!!data.panels?.[path]}><summary data-detail-row={headingRow?.id} onClick={e=>{stop(e);e.preventDefault();data.onPanelToggle(path,!data.panels?.[path])}}><span className="group-heading"><span className="detail-text"><Expression row={heading} data={data}/>{arrangementLabel&&<small>{arrangementLabel}</small>}</span><DetailSelect id={group.id||headingRow?.id} label={group.label} data={data}/></span></summary>{data.panels?.[path]&&<div className="group-content">
 {group.shared_settings?.map((r,i)=><div className="shared-setting" data-detail-row={r.id} key={r.id||i}><div className="detail-line"><span className="detail-text"><Expression row={r} data={data}/></span><DetailSelect id={r.id} label={r.expression} data={data}/></div>{r.qualifier&&<p><InlineWords text={r.qualifier} data={data}/></p>}{r.reading_groups?.map((g,j)=><ReadingGroup key={g.id||j} group={g} data={data} depth={depth+1} path={`${path}/settings/${r.id||i}/${g.id||j}`}/>)}</div>)}
 <List className="detail-entries">{entries.map(({row,group:child},i)=>{const item=rows.get(row),nested=children.get(child);return <li key={row??child??i}>{i>0&&group.arrangement==='either'&&<div className="rank-separator">OR</div>}{item&&<div className="detail-row" data-detail-row={item.id}><div className="detail-line"><span className="detail-text">{item!==headingRow&&<Expression row={item} data={data}/>}</span><DetailSelect id={item.id} label={item.expression} data={data}/></div>{item.qualifier&&<p><InlineWords text={item.qualifier} data={data}/></p>}{item.reading_groups?.map((g,j)=><ReadingGroup key={g.id||j} group={g} data={data} depth={depth+1} path={`${path}/${row}/${g.id||j}`}/>)}</div>}{nested&&<ReadingGroup group={nested} data={data} depth={depth+1} path={`${path}/${child}`}/>}</li>})}</List></div>}</details>;
}
export default function ReadingCard({data}){
 const {flipped,onFlip,onSource,onExpand,onFocus,model}=data;
 const card=useMemo(()=>projectCardDetails(data.card,model.grounds),[data.card,model.grounds]);
 const namedLinks=useMemo(()=>cardConnections(data.card,model),[data.card,model]);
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
 const detailData={...viewData,groupLinks:!!namedLinks.length,selectedDetail,detailConnectable,onDetailSelect:id=>setSelectedDetail(current=>nextDetailSelection(current,id))};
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
 useLayoutEffect(()=>{
   const seen=new Set();
   for(const element of article.current.querySelectorAll('[data-ground-id]')){
     const id=element.dataset.groundId;
     element.classList.toggle('repeated-term',seen.has(id));
     if(!element.closest('details:not([open]) > :not(summary)'))seen.add(id);
   }
 },[card,flipped,data.panels,hasDetails]);
 const shared=!flipped&&model.raw?.statement_grammar===2&&card.v2?.rows?.length?card.v2.condition:null;
 return <article ref={article} className={'card '+(data.focused?'focused-card ':'')+(data.compact?'compact ':'')+(data.familyMember?'family-member ':'')+(card.issues?.length?'issue':'')} data-card-id={card.id}><ConnectionHandles/>
 {card.motivation&&<div className="branch-question nodrag nopan"><InlineWords text={card.motivation.question} data={viewData}/></div>}
 <div className={'card-heading'+(shared?' with-condition':'')}>
   <span>{card.v2?.type?headingType(card):card.role==='question'?'Question':card.part==='background'?'Background':card.role==='finding'?'Finding':card.part==='methods'?'Method':'Claim'}{data.focused&&<span className="focus-label">Focus</span>}</span>
   {shared&&<span className="statement-condition"><Expression row={{expression:shared,terms:card.v2.terms||card.front_terms}} data={viewData}/></span>}
   <span className="drag-grip">⠿</span>
 </div>
 <div data-detail-front="front" className="face nodrag nopan" role="button" tabIndex={0} aria-label={`${flipped?'Show semantic view':'Show natural wording'}: ${card.title}`} onClick={onFlip} onKeyDown={e=>{if(e.target===e.currentTarget&&['Enter',' '].includes(e.key)){e.preventDefault();onFlip()}}}>
 {flipped?<h2><InlineWords text={card.natural} terms={card.front_terms} data={viewData}/><EquationButtons refs={card.equation_refs} data={data}/></h2>:card.v2?.rows?.length?<StatementFront card={card} data={viewData}/>:<h2 className="semantic-front"><Expression row={{expression:card.semantic_front,terms:card.front_terms,equation_refs:card.equation_refs}} data={data}/></h2>}{(flipped||!card.v2?.rows?.length)&&<Badge badge={card.badge}/>}{flipped&&<small className="face-label">Natural wording</small>}</div>
 <div className="actions nodrag nopan"><div className="actions-left">{hasDetails&&<button className="details-toggle" aria-expanded={!!data.panels?.details} aria-controls={`details-${card.id}`} onClick={()=>data.onPanelToggle('details',!data.panels?.details)}>Details</button>}</div><div className="actions-right"><button onClick={onFocus}>Focus</button><button onClick={onSource}>Source</button></div></div>
 {!!card.children?.length&&(data.expanded||!data.childrenVisible)&&<div className="expansion-control actions nodrag nopan"><button className="expand" onClick={onExpand}>{data.expanded?'Hide children':`Show children (${data.expandCount??card.children.length})`} ↗</button>{data.moreChildren>0&&<button onClick={data.onShowAll}>Show {data.moreChildren} more</button>}{card.children.length>1&&ranks[card.arrangement]&&<small>{ranks[card.arrangement]}</small>}</div>}
 {!!data.answerCount&&<div className="actions nodrag nopan"><button onClick={data.onAnswers}>Answers ({data.answerCount})</button></div>}
 {!hasDetails&&<RelatedStatements items={namedLinks} data={viewData}/>}
 {hasDetails&&data.panels?.details&&<div id={`details-${card.id}`} className="card-details nodrag nopan"><div className="detail-scroll nowheel"><div ref={content} className="detail-surface">
   <DetailConnections container={content} panels={data.panels} projection={card.detail_projection} selected={selectedDetail}/>
   {deep.map(({value,terms},i)=><div key={i} className={'detail-row'+(revealed?.index===i?' selected-statement':'')}>
     <div className="statement-aspect"><InlineWords text={value.label} terms={terms} data={viewData}/></div>
     <Operand value={value} depth={0} terms={terms||card.front_terms} full data={viewData}/>
   </div>)}
   {card.details?.map((g,i)=>card.detail_plan?<PurposeGroup key={g.id} group={g} continued={i>0&&!!g.scope&&card.details[i-1].label===g.label} data={detailData}/>:<ReadingGroup key={i} group={g} data={detailData}/>)}
   <RelatedStatements items={namedLinks} data={viewData}/>
 </div></div></div>}
 {!!data.internal?.length&&<details className="card-details nodrag nopan"><summary>Connections inside</summary>{data.internal.map(({link},i)=><button className="related-ref" key={i} onClick={()=>data.onRelation(link)}>{link.relation}</button>)}</details>}
 {!!card.issues?.length&&<details className="issue-detail nodrag nopan"><summary>About this claim</summary>{card.issues.map(id=><p key={id}><InlineWords text={model.raw.issues?.find(x=>x.id===id)?.reason||id} data={data}/></p>)}</details>}
 {data.onResize&&<WidthHandle data={data}/>}
 </article>;
}

function WidthHandle({data}){
 const drag=useRef(null);
 return <button type="button" className="card-width-handle nodrag nopan" aria-label="Resize card"
   title="Drag to resize · Double-click or Home to reset"
   onPointerDown={event=>{
    if(event.button!==0)return;
    event.currentTarget.setPointerCapture(event.pointerId);
    const box=event.currentTarget.closest('article');
    drag.current={x:event.clientX,width:box.offsetWidth,scale:box.getBoundingClientRect().width/box.offsetWidth};
   }}
   onPointerCancel={()=>{drag.current=null;}}
   onPointerUp={event=>{
     const d=drag.current;drag.current=null;
     if(d&&Math.abs(event.clientX-d.x)>2)data.onResize(d.width+(event.clientX-d.x)/d.scale);
   }}
   onDoubleClick={()=>data.onResize(null)}
   onKeyDown={e=>{
    if(!['ArrowLeft','ArrowRight','Home'].includes(e.key))return;
    e.preventDefault();e.stopPropagation();
    data.onResize(e.key==='Home'?null:e.currentTarget.closest('article').offsetWidth+(e.key==='ArrowLeft'?-20:20));
   }}/>;
}
