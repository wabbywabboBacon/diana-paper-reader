import {preserveResize} from './resize.js';
import {GroundArticle,GroundBrowser} from './GroundBrowser.jsx';
import './reader-access.css';
import {frontText} from './statements.js';
import {DetailLinkPanel,headingType} from './DetailRelations.jsx';
import React,{useState,useMemo,useEffect,useRef,useCallback} from 'react';
import {ConnectionPanel,LinkKey} from './ConnectionPanel.jsx';
import {displayLinks, endpointPreview, isAnswer, linkStyle, separateAnswers, visibleRoutes} from './scientific-links.js';
import Appearance from './Appearance.jsx';
import GrammarGuide from './GrammarGuide.jsx';
import {metrics, readTheme} from './theme.js';
import {ReactFlow,Background,Controls,MarkerType,useReactFlow} from '@xyflow/react';
import {prepareData,scopeFor,familyIds,dataIdentity,nearestVisible} from './map-model.js';
import {blocksFor,projectBlockEdges,edgeAxis} from './block-model.js';
import {blockGeometry,arrangeBlocks,repairBlocks,placeExpandedFamily} from './block-layout.js';
import {arrangeRankedBlocks,repairRankedBlock} from './ranked-layout.js';
import {expansionBounds,placeRankedExpansion,recordExpansion,collapseExpansion} from './expansion-layout.js';
import {compressRankedEdges} from './ranked-display.js';
import ReadingCard from './ReadingCard.jsx';
import EquationStory from './EquationStory.jsx';
import ReadingEdge from './ReadingEdge.jsx';
import ConnectionHandles from './ConnectionHandles.jsx';
import {useRoutedEdges} from './useRoutedEdges.js';
import {arrange,dimensions,nearestFree} from './layout.js';
export function ReadingBlock({data}){return <div className={'reading-block '+(data.block.parentId?'nested ':'')+(data.block.kind||'section')} style={{'--block-fill':data.fill,'--block-border':data.border}}><ConnectionHandles/><div className="block-heading" title="Drag to move this block">{data.block.label||'⋮⋮'}{data.block.arrangement&&data.block.arrangement!=='independent'&&(data.block.arrangement!=='sequence'||data.visibleStepCount>1)&&<small>{({sequence:'In order',simultaneous:'Together',either:'Either'})[data.block.arrangement]}</small>}</div>{data.block.introduction&&<p className="block-introduction">{data.block.introduction.text}</p>}</div>}
const nodeTypes={reading:ReadingCard,block:ReadingBlock};
const edgeTypes={reading:ReadingEdge};
const initial=()=>({mode:'overview',section:'background',focusId:null,expanded:[],revealed:[],positions:{},faces:{},panels:{},viewport:null,direction:'DOWN'});
const copy=value=>structuredClone(value);

export default function App({initialPaper=null}){
 const [raw,setRaw]=useState(initialPaper),[error,setError]=useState('');
 const load=async event=>{
   const file=event.target.files?.[0];if(!file)return;
   try{const data=JSON.parse(await file.text());prepareData(data);setError('');setRaw(data)}catch(e){setError('Could not open reading file: '+e.message)}
   event.target.value='';
 };
 if(!raw)return <div className="app welcome">
   <header><div>
     <svg className="welcome-mark" width="72" height="55" viewBox="0 0 72 55" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.5">
       <path d="M36 15v10m-24 13v-6q0-7 7-7h34q7 0 7 7v6M36 25v13"/>
       <rect x="22" y="1" width="28" height="14" rx="4" fill="var(--block-1)"/>
       <rect x="1" y="38" width="21" height="14" rx="4" fill="var(--block-2)"/>
       <rect x="26" y="38" width="20" height="14" rx="4" fill="var(--block-3)"/>
       <rect x="50" y="38" width="21" height="14" rx="4" fill="var(--block-4)"/>
     </svg>
     <small>DIANA · PAPER MAP</small>
     <h1>Open a paper</h1>
     <p>Choose a Diana reading-map JSON file to begin.</p>
     <label className="button">Open paper<input type="file" accept="application/json,.json" onChange={load}/></label>
     <GrammarGuide/>
     <Appearance/>
     {error&&<div className="error" role="alert">{error}</div>}
   </div></header>
 </div>;
 return <Paper key={dataIdentity(raw)} raw={raw} load={load} error={error} setError={setError}/>;
}
function Paper({raw,load,error,setError}){
 const model=useMemo(()=>prepareData(raw),[raw]);
 const identity=useMemo(()=>dataIdentity(raw),[raw]),storageKey='diana-map:aligned-v6:'+identity;
 const [view,setView]=useState(initial),[history,setHistory]=useState([]),[undo,setUndo]=useState([]),[hydrated,setHydrated]=useState(null);
 const [nodes,setNodes]=useState([]),[busy,setBusy]=useState(false),[query,setQuery]=useState('');
 const [source,setSource]=useState(null),[selectedEdge,setSelectedEdge]=useState(null),[popup,setPopup]=useState(null),[pins,setPins]=useState([]);
 const flow=useReactFlow(),viewRef=useRef(view),nodesRef=useRef(nodes),job=useRef(0),laidOut=useRef(''),dragStart=useRef(null),repairAnchor=useRef(null);
 const focusAnchor=useRef(null),blockDrag=useRef(null),pendingExpansion=useRef(null);
 viewRef.current=view;nodesRef.current=nodes;
 const v2=raw.diana_version===2;
 const [treeOpen,setTreeOpen]=useState(false),[detached,setDetached]=useState(false);
 const [treeAxis,setTreeAxis]=useState('Topics');
 const [selection,setSelection]=useState(null),[groundTarget,setGroundTarget]=useState(null);
 const selectGround=(id,returnTo,inspect=false)=>{
   const ground=model.grounds.get(id);
   if(!ground)return;
   if(!inspect)setGroundTarget({id});
   setSelection(id);setSelectedEdge(null);setSource(null);
   setPopup({type:'ground',ground,returnTo});
 };
 const widthAnchor=useRef(null);
 const widthKey='diana:widths:'+identity;
 const [baseWidth,setBaseWidth]=useState(()=>{try{return Number(localStorage.getItem('diana:width'))||330}catch{return 330}});
 const [widths,setWidths]=useState(()=>{try{return JSON.parse(localStorage.getItem(widthKey))||{}}catch{return {}}});
 const resize=(id,value)=>{
   const next={...widths};
   if(value===null)delete next[id];else next[id]=Math.round(Math.max(280,Math.min(760,value)));
   widthAnchor.current=id;repairAnchor.current=null;setWidths(next);setView(v=>({...v,expansionTrail:[]}));
   setHistory(h=>h.map(v=>({...v,positions:{}})));setUndo([]);
   try{localStorage.setItem(widthKey,JSON.stringify(next))}catch{}
 };
 const resizeAll=value=>{
   const anchor=nodesRef.current.find(n=>n.id===viewRef.current.focusId)||nodesRef.current[0];
   widthAnchor.current=anchor?.id;repairAnchor.current=null;setView(v=>({...v,expansionTrail:[]}));
   setHistory(h=>h.map(v=>({...v,positions:{}})));setUndo([]);
   setBaseWidth(value);
   try{localStorage.setItem('diana:width',String(value))}catch{}
 };
 const [showAll,setShowAll]=useState(false);
 const answers=useMemo(()=>raw.links.filter(isAnswer).map(link=>{
   const q=[link.source,link.target].find(id=>model.cards.get(id)?.v2?.type==='question')||link.target;
   return {link,q,title:model.cards.get(q).title};
 }),[model]);
 const scopeKey=identity+'|'+[view.mode,view.section,view.focusId,...view.expanded,'full',...(view.fullFamilies||[]),'reveal',...(view.revealed||[])].join('|');
 const scope=useMemo(()=>scopeFor(model,view),[model,view.mode,view.section,view.focusId,view.expanded,view.fullFamilies,view.revealed]);
 const blocks=useMemo(()=>blocksFor(model,view,scope),[model,view.mode,view.section,view.focusId,view.expanded,scope]);
 const blocksRef=useRef(blocks);blocksRef.current=blocks;
 const {ordinary,answers:answerEdges,attached}=useMemo(()=>separateAnswers(scope),[scope]);
 const projected=useMemo(()=>{const projected=projectBlockEdges(ordinary,blocks);return model.ranks?compressRankedEdges(projected,blocks,model):projected},[ordinary,blocks,model]);
 const selectedIds=new Set(selectedEdge?.members?.flatMap(e=>[e.source,e.target])||[]);
 const visible=new Set(scope.ids);
 const selectedOwners=new Set([...selectedIds].map(id=>nearestVisible(model,id,visible)));
 const currentScope=useRef(scopeKey);currentScope.current=scopeKey;
 const clearTransient=()=>{setSource(null);setSelectedEdge(null);setPopup(null)};

 useEffect(()=>{
   let restored=initial();
   try{
     // Keep the previous reader's saved map intact. Carry its reading place
     // forward without carrying over independently centered rows.
     const current=localStorage.getItem(storageKey);
     const saved=JSON.parse(current||localStorage.getItem('diana-map:aligned-v5:'+identity)||localStorage.getItem('diana-map:aligned-v4:'+identity)||localStorage.getItem('diana-map:parallel-v3:'+identity)||
       localStorage.getItem('diana-map:family-v2:'+identity)||'null');
     if(saved){
       scopeFor(model,saved);
       if(!current||saved.typography!==metrics(readTheme())||saved.cardWidth!==baseWidth){saved.positions={};saved.viewport=null;saved.expansionTrail=[]}
       restored={...restored,...saved};
     }
   }catch{}
   job.current++;laidOut.current='';setView(restored);setHistory([]);setUndo([]);setPins([]);clearTransient();setHydrated(identity);
   if(restored.viewport)flow.setViewport(restored.viewport);
 },[identity]);
 useEffect(()=>{if(hydrated===identity)try{localStorage.setItem(storageKey,JSON.stringify({...view,typography:metrics(readTheme()),cardWidth:baseWidth}))}catch{}},[view,hydrated,identity,baseWidth]);

 const remember=()=>setUndo(items=>[...items.slice(-24),copy(viewRef.current)]);
 const navigate=(patch,anchorId=null)=>{
   pendingExpansion.current=null;
   repairAnchor.current=null;
   const anchor=nodesRef.current.find(n=>n.id===anchorId);
   focusAnchor.current=anchor?{id:anchorId,position:{...anchor.position},viewport:flow.getViewport()}:null;
   job.current++;setBusy(false);laidOut.current='';
   setHistory(items=>[...items,copy({...viewRef.current,viewport:flow.getViewport()})]);
   setUndo([]);setView({...initial(),faces:viewRef.current.faces,...patch});clearTransient();
 };
 const preview=ref=>{
   const card=model.cards.get(ref.target);
   setSelectedEdge(null);setPopup({type:'card',card,ref});
 };
 const focus=(id,anchor=true)=>navigate({mode:'focus',focusId:id},anchor?id:null);
 const beginExpansion=(id,closing=false)=>{
   remember();job.current++;setBusy(false);
   const local=v2&&model.ranks&&view.positions[id];
   pendingExpansion.current=local&&!closing?{id,before:expansionBounds(nodesRef.current,blocksRef.current)}:null;
   repairAnchor.current=local?null:id;
 };
 const expand=id=>{
   if(!(v2&&view.mode==='focus')&&familyIds(model,id).length>5){navigate({mode:'branch',focusId:id},id);return;}
   const closing=view.expanded.includes(id);
   beginExpansion(id,closing);
   setView(v=>{
     const next={...v,fullFamilies:(v.fullFamilies||[]).filter(k=>k!==id),expanded:closing?v.expanded.filter(k=>k!==id):[...v.expanded,id]};
     if(!closing||!v2||!model.ranks)return next;
     const restored=collapseExpansion(v,id);
     const visible=new Set(scopeFor(model,next).ids);
     for(const key of Object.keys(restored.positions))if(!visible.has(key))delete restored.positions[key];
     return {...next,...restored};
   });
 };
 const showMore=id=>{
   beginExpansion(id);
   setView(v=>({...v,fullFamilies:[...(v.fullFamilies||[]),id]}));
 };
 const togglePanel=(id,path,open)=>{widthAnchor.current=id;repairAnchor.current=null;setView(v=>({...v,expansionTrail:[],panels:{...v.panels,[id]:{...v.panels[id],[path]:open}}}))};
 const callbacks=useRef({});callbacks.current={focus,expand,showMore,preview,togglePanel,selectGround,resize};
 useEffect(()=>{
   setNodes(previous=>{
     const old=new Map(previous.map(n=>[n.id,n]));
     return scope.ids.map((id,i)=>{
       const prior=old.get(id),card=model.cards.get(id);
       const path=Object.hasOwn(scope.focusPaths,id)?scope.focusPaths[id]:null;
       const answerLinks=answers.filter(({q})=>q===id).map(x=>x.link);
       const selectedRefs=(selectedEdge?.members||[]).flatMap(e=>
         [...(e.source===id?e.source_semantic_refs||[]:[]),...(e.target===id?e.target_semantic_refs||[]:[])]);
       return {...prior,id,type:'reading',style:{width:widths[id]??baseWidth},className:selectedOwners.has(id)?'endpoint-highlight':'',dragHandle:'.card-heading',position:view.positions[id]||prior?.position||{x:(i%3)*400,y:Math.floor(i/3)*330},
         data:{card,model,selectedRefs,expandCount:path?.length,
           moreChildren:path&&view.expanded.includes(id)?card.children.filter(x=>!visible.has(x)).length:0,
           onShowAll:()=>callbacks.current.showMore(id),
           answerCount:answerLinks.length,onAnswers:()=>{clearTransient();setSelectedEdge({members:answerLinks,relation:'Answer'})},
           focused:view.mode==='focus'&&view.focusId===id,compact:view.mode==='overview',familyMember:blocks.some(b=>b.kind==='family'&&b.cardIds.includes(id)),horizontal:view.direction==='RIGHT',flipped:!!view.faces[id],expanded:view.expanded.includes(id),childrenVisible:card.children.every(child=>scope.ids.includes(child)),panels:view.panels[id]||{},
           external:scope.external.filter(e=>e.card===id),internal:scope.internal.filter(e=>e.card===id),
           onPanelToggle:(path,open)=>callbacks.current.togglePanel(id,path,open),
           onFlip:()=>{repairAnchor.current=id;setView(v=>({...v,expansionTrail:[],faces:{...v.faces,[id]:!v.faces[id]}}))},
           onSource:()=>{setSelectedEdge(null);setSource(card)},onFocus:()=>callbacks.current.focus(id),onExpand:()=>callbacks.current.expand(id),
           onTerm:g=>callbacks.current.selectGround(g),onResize:value=>callbacks.current.resize(id,value),
           onEquation:ref=>{setSelectedEdge(null);setSource(null);setPopup({type:'equation',...ref})},
           onPreview:r=>callbacks.current.preview(r),onRelation:link=>{clearTransient();setSelectedEdge({relation:link.relation,members:[link]})}}};
     });
   });
 },[model,scope,blocks,view.positions,view.faces,view.panels,view.direction,selectedEdge,widths,baseWidth]);
 const geometry=useMemo(()=>blockGeometry(blocks,nodes),[blocks,nodes]);
 const blockNodes=useMemo(()=>geometry.map(b=>{const palette=[1,2,3,4].map(n=>['var(--block-'+n+')','color-mix(in srgb, var(--block-'+n+') 62%, var(--muted))']);const owner=b.parentId||b.id;const hue=[...owner].reduce((s,c)=>s+c.charCodeAt(0),0)%palette.length;return {id:b.id,type:'block',position:{x:b.x,y:b.y},width:b.width,height:b.height,measured:{width:b.width,height:b.height},style:{width:b.width,height:b.height},zIndex:b.parentId?-1:-2,dragHandle:'.block-heading',selectable:false,data:{block:b,visibleStepCount:b.anchorId?(model.cards.get(b.anchorId)?.children||[]).filter(id=>b.cardIds.includes(id)).length:b.cardIds.length,fill:palette[hue][0],border:palette[hue][1]}}}),[geometry,model]);
 const displayNodes=useMemo(()=>[...blockNodes,...nodes],[blockNodes,nodes]);
 const displayedEdges=useMemo(()=>{
   if(v2)return displayLinks(projected.edges,answerEdges,scope.ids,selectedEdge,showAll,attached);
   const inspection=(selectedEdge?.members||[]).filter(e=>scope.ids.includes(e.source)&&scope.ids.includes(e.target)).map(e=>({...e,id:'inspect:'+e.id,members:[e],inspecting:true}));
   return [...projected.edges,...inspection];
 },[projected,selectedEdge,scope,answerEdges,showAll,attached]);
 const baseEdges=useMemo(()=>displayedEdges.map(e=>{
   const {color,label}=linkStyle(e);
   return {...e,ariaLabel:label,autoPorts:true,axis:edgeAxis(e,blocks),sourceHandle:edgeAxis(e,blocks)==='RIGHT'?'source-right':'source-bottom',targetHandle:edgeAxis(e,blocks)==='RIGHT'?'target-left':'target-top',type:'reading',data:{record:e,scientific:v2&&!e.containment},
   markerEnd:e.direction==='directed'?{type:MarkerType.ArrowClosed,width:15,height:15,color:v2?color:'#688e9e'}:undefined,
   style:{stroke:v2&&!e.containment?color:e.inspecting?'#bd7638':e.containment?'#7b75a3':'#4a8295',strokeWidth:e.inspecting?2.5:e.containment?2:1.8},
   interactionWidth:18}}),[displayedEdges,blocks]);
 const {edges:routed,routingPending,routingError,routingRequests,routingMs}=useRoutedEdges(displayNodes,baseEdges,view.direction,busy);
 const edges=useMemo(()=>visibleRoutes(routed,showAll),[routed,showAll]);
 useEffect(()=>{if(routingError)setError(routingError)},[routingError]);

 const performLayout=async(force=false)=>{
   const expected=currentScope.current,token=++job.current;
   if(!nodesRef.current.length)return;
   setBusy(true);
   try{
     await new Promise(resolve=>setTimeout(resolve,90));
     if(token!==job.current||expected!==currentScope.current)return;
     const starting=nodesRef.current;
     const heldViewport=flow.getViewport();
     let next,direction=viewRef.current.direction;
     const present=viewRef.current.positions;
     const expansion=!force&&pendingExpansion.current;
     const fullFocusReflow=!expansion&&v2&&viewRef.current.mode==='focus'&&!force&&repairAnchor.current;
     const inlineExpansion=!force&&!fullFocusReflow&&Object.keys(present).length&&repairAnchor.current;
     if(expansion){
       next=placeRankedExpansion(starting,blocksRef.current,expansion.id,model,expansion.before,displayedEdges);
     }else if(inlineExpansion){
       const anchor=starting.find(n=>n.id===repairAnchor.current)||starting[0];
       const occupied=starting.filter(n=>present[n.id]);
       const serial=model.cards.get(anchor.id)?.arrangement==='sequence';
       let along=serial?anchor.position.x+dimensions(anchor).width+64:anchor.position.y;
       for(const node of starting.filter(n=>!present[n.id])){
         const desired={x:serial?along:anchor.position.x+dimensions(anchor).width+64,y:serial?anchor.position.y:along};
         const after=p=>p.x>=desired.x&&p.y>=desired.y;
         const position=nearestFree(node,occupied,desired,after);occupied.push({...node,position});
         along=serial?position.x+dimensions(node).width+64:position.y+dimensions(node).height+24;
       }
       next=model.ranks?repairRankedBlock(occupied,blocksRef.current,anchor.id,model):blocksRef.current.some(b=>b.kind==='family'&&b.anchorId===anchor.id)?placeExpandedFamily(occupied,blocksRef.current,anchor.id,scope.edges):repairBlocks(occupied,blocksRef.current,anchor.id);
     }else{
       const visible=new Set(starting.map(n=>n.id));
       const ordering=model.raw.logical_order?.map((e,i)=>({...e,id:'rank:'+i,source:nearestVisible(model,e.source,visible),target:nearestVisible(model,e.target,visible)})).filter(e=>e.source&&e.target&&e.source!==e.target)||[...scope.edges];
       // Ownership and recorded sibling order guide positions only; neither is
       // exported as a new scientific relationship.
       ordering.push(...scope.edges.filter(e=>e.containment||e.direction==='directed'));
       for(const id of visible){const c=model.cards.get(id),children=c.children.filter(child=>visible.has(child));if(c.arrangement==='sequence')children.slice(1).forEach((target,i)=>ordering.push({id:`sibling:${id}:${i}`,source:children[i],target}));}
       next=model.ranks?arrangeRankedBlocks(starting,blocksRef.current,model,{displayEdges:displayedEdges}):await arrangeBlocks(starting,ordering,blocksRef.current,arrange);direction='DOWN';
       const held=focusAnchor.current||((force||fullFocusReflow)&&viewRef.current.focusId?{id:viewRef.current.focusId,position:starting.find(n=>n.id===viewRef.current.focusId)?.position,viewport:heldViewport}:null);
       const moved=held&&next.find(n=>n.id===held.id);
       if(moved&&held.position){const dx=held.position.x-moved.position.x,dy=held.position.y-moved.position.y;next=next.map(n=>({...n,position:{x:n.position.x+dx,y:n.position.y+dy}}));}
     }
     if(token!==job.current||expected!==currentScope.current)return;
     repairAnchor.current=null;pendingExpansion.current=null;
     const positions=Object.fromEntries(next.map(n=>[n.id,n.position]));
     setNodes(next);setView(v=>({...v,direction,positions,
       expansionTrail:expansion?recordExpansion(v.expansionTrail,expansion.id,present,positions):[]}));
     await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
     if(token===job.current&&expected===currentScope.current){
       if(expansion||inlineExpansion||fullFocusReflow){await flow.setViewport(heldViewport);setView(v=>({...v,viewport:heldViewport}));return;}
       const held=focusAnchor.current||(force&&viewRef.current.focusId?{viewport:heldViewport}:null);
       if(held){focusAnchor.current=null;await flow.setViewport(held.viewport);setView(v=>({...v,viewport:held.viewport}));return;}
       const box=document.querySelector('main').getBoundingClientRect();
       const bounds=[...next.map(n=>({...n.position,...dimensions(n)})),...blockGeometry(blocksRef.current,next)];
       const left=Math.min(...bounds.map(n=>n.x)),top=Math.min(...bounds.map(n=>n.y));
       const right=Math.max(...bounds.map(n=>n.x+n.width)),bottom=Math.max(...bounds.map(n=>n.y+n.height));
       const fit=Math.max(.12,Math.min(.95,(box.width-100)/(right-left),(box.height-130)/(bottom-top)));
       // Searching a large Focus should land on the statement at reading size.
       // Button navigation and Back restore their held viewport above.
       const centerFocus=v2&&viewRef.current.mode==='focus'&&fit<.82;
       const zoom=centerFocus ? .92 : fit;
       const viewport={x:box.width/2-(left+right)/2*zoom,y:box.height/2-(top+bottom)/2*zoom,zoom};
       const anchor=next.find(n=>n.id===viewRef.current.focusId);
       if(anchor&&(centerFocus||viewport.x+anchor.position.x*zoom<20||viewport.x+(anchor.position.x+dimensions(anchor).width)*zoom>box.width-20||viewport.y+anchor.position.y*zoom<50||viewport.y+(anchor.position.y+dimensions(anchor).height)*zoom>box.height-20)){
         viewport.x=box.width*(centerFocus ? .5 : .35)-(anchor.position.x+dimensions(anchor).width/2)*zoom;
         viewport.y=box.height/2-(anchor.position.y+dimensions(anchor).height/2)*zoom;
       }
       await flow.setViewport(viewport);setView(v=>({...v,viewport}));
     }
   }catch(e){if(token===job.current)setError('Could not arrange this view: '+e.message)}
   finally{if(token===job.current)setBusy(false)}
 };
 useEffect(()=>{
   if(hydrated!==identity||!nodes.length||nodes.length!==scope.ids.length||nodes.some(n=>!scope.ids.includes(n.id))||nodes.some(n=>!n.measured?.height)||laidOut.current===scopeKey)return;
   laidOut.current=scopeKey;
   if(nodes.every(n=>viewRef.current.positions[n.id])){
     pendingExpansion.current=null;
     if(viewRef.current.viewport)flow.setViewport(viewRef.current.viewport);return;
   }
   performLayout();
 },[nodes,scopeKey,hydrated]);
 const onNodesChange=useCallback(changes=>{
   setNodes(old=>{
     let next=changes.applyTo(old);
     const resized=[...changes].find(c=>c.type==='dimensions'&&next.some(n=>n.id===c.id));
     const changedWidth=resized&&next.some((n,i)=>n.measured?.width!==old[i]?.measured?.width||n.measured?.height!==old[i]?.measured?.height);
     if(changedWidth&&widthAnchor.current&&next.every(n=>n.measured?.height&&viewRef.current.positions[n.id])){
       const anchor=widthAnchor.current;
       next=preserveResize(old,next,blocksRef.current,anchor,blockGeometry);
       const current=viewRef.current;
       queueMicrotask(()=>{
         if(widthAnchor.current===anchor&&next.every(n=>n.measured.width===n.style.width))widthAnchor.current=null;
         setView(v=>v===current?{...v,positions:Object.fromEntries(next.map(n=>[n.id,n.position]))}:v);
       });
     }else if(resized&&repairAnchor.current&&next.every(n=>n.measured?.height)&&next.every(n=>viewRef.current.positions[n.id])){
       next=model.ranks?repairRankedBlock(next,blocksRef.current,repairAnchor.current||resized.id,model):repairBlocks(next,blocksRef.current,repairAnchor.current||resized.id);repairAnchor.current=null;
       if(next.some(n=>{const p=viewRef.current.positions[n.id];return p.x!==n.position.x||p.y!==n.position.y}))queueMicrotask(()=>setView(v=>({...v,positions:Object.fromEntries(next.map(n=>[n.id,n.position]))})));
     }
     return next;
   });
 },[model]);
 const back=()=>{
   pendingExpansion.current=null;
   repairAnchor.current=null;
   focusAnchor.current=null;
   job.current++;setBusy(false);laidOut.current='';const previous=history.at(-1);if(!previous)return;
   setHistory(h=>h.slice(0,-1));setUndo([]);setView(previous);clearTransient();if(previous.viewport)flow.setViewport(previous.viewport);
 };
 const tidy=()=>{remember();performLayout(true)};
 const undoLayout=()=>{job.current++;setBusy(false);focusAnchor.current=null;pendingExpansion.current=null;repairAnchor.current=null;const previous=undo.at(-1);if(!previous)return;setUndo(u=>u.slice(0,-1));setView(previous);if(previous.viewport)flow.setViewport(previous.viewport)};
 const inspectConnection=record=>{
   setSource(null);setPopup(null);setSelectedEdge(record);
   if(v2)return;
   const ids=[...new Set((record.members||[]).flatMap(e=>[e.source,e.target]))];
   if(ids.some(id=>!scope.ids.includes(id))){repairAnchor.current=record.sourceCards?.[0]||scope.ids[0];setView(v=>({...v,revealed:[...new Set([...(v.revealed||[]),...ids])]}));}
 };
 const reveal=id=>{
   remember();
   repairAnchor.current=view.focusId||nearestVisible(model,id,visible)||scope.ids[0];
   setView(v=>({...v,revealed:[...new Set([...(v.revealed||[]),id])]}));
 };
 const download=(value,name)=>{const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
 const matches=useMemo(()=>{
   const q=query.trim().toLowerCase();if(!q)return[];
   const ids=new Set();for(const c of raw.claims)if((c.id+' '+c.original).toLowerCase().includes(q))c.card_ids.forEach(id=>ids.add(id));
   for(const c of raw.cards)if((c.title+' '+c.natural+' '+frontText(c)).toLowerCase().includes(q))ids.add(c.id);
   return [...ids].map(id=>model.cards.get(id));
 },[query,model]);
 useEffect(()=>{window.__dianaSnapshot=()=>({view:copy(viewRef.current),scope:copy(scope),blocks:copy(geometry),displayEdges:copy(edges.map(e=>e.data.record)),nodes:nodesRef.current.map(({id,position,measured})=>({id,position,measured})),routes:edges.map(e=>({id:e.id,source:e.source,target:e.target,...e.data.route})),busy,routingPending,routingRequests,routingMs,identity});return()=>delete window.__dianaSnapshot},[scope,geometry,displayedEdges,edges,busy,routingPending,routingRequests,routingMs,identity]);
 const showPopup=popup&&!(detached&&popup.type==='ground');
 const hasSidebar=!!(source||selectedEdge||showPopup||pins.length);
 return <div className="app"><header><div><small>DIANA · PAPER MAP</small><h1>{raw.paper.title}</h1></div><nav aria-label="Map views">
   <button aria-pressed={view.mode==='overview'} onClick={()=>navigate(initial())}>Overview</button>
   {['background','methods','results','discussion'].filter(p=>raw.roots[p]?.length).map(part=><button aria-pressed={view.mode==='section'&&view.section===part} key={part} onClick={()=>navigate({mode:'section',section:part})}>{part[0].toUpperCase()+part.slice(1)}</button>)}
   <button onClick={back} disabled={!history.length}>Back</button><button onClick={undoLayout} disabled={!undo.length}>Undo</button><button onClick={tidy} disabled={busy}>Tidy</button>
   <input aria-label="Search cards or claims" placeholder="Find a claim…" value={query} onChange={e=>setQuery(e.target.value)}/>
   <label className="button">Open paper<input type="file" accept="application/json,.json" onChange={load}/></label>
   <button onClick={()=>download(raw,raw.paper.id+'.reading.json')}>Save paper</button>
   {raw.statement_grammar===2&&<GrammarGuide/>}
   {v2&&<button onClick={()=>{clearTransient();setSelectedEdge({keyPanel:true})}}>Links</button>}
   {raw.ground_tree&&<button aria-pressed={treeOpen} onClick={()=>setTreeOpen(v=>!v)}>Ground Tree</button>}
   <Appearance cardWidth={baseWidth} onWidthChange={resizeAll} onMetricsChange={()=>{
     setHistory(previous=>previous.map(v=>({...v,positions:{},viewport:null})));
     setUndo([]);performLayout(true);
   }}/>
 </nav></header>{error&&<div className="error" role="alert">{error} <button onClick={()=>setError('')}>Dismiss</button></div>}
 <div className="workspace"><main onKeyDownCapture={event=>{
   if(!v2||!['Enter',' '].includes(event.key))return;
   const element=event.target.closest('.react-flow__edge');
   const edge=element&&edges.find(e=>e.id===element.dataset.id);
   if(edge){event.preventDefault();event.stopPropagation();inspectConnection(edge.data.record)}
 }}><div className="scope">{scope.title}</div>
 {query&&<div className="search" role="dialog" aria-label="Search results"><button onClick={()=>setQuery('')}>Close search</button>{matches.length?matches.map(card=><button key={card.id} onClick={()=>{focus(card.id,!v2);setQuery('')}}>{card.title}</button>):<p>No matching cards or claims.</p>}</div>}
 <ReactFlow nodes={displayNodes} edges={edges} nodeTypes={nodeTypes} edgeTypes={edgeTypes} onNodesChange={onNodesChange} minZoom={.12} maxZoom={1.7} nodesConnectable={false} edgesReconnectable={false} deleteKeyCode={null}
   onNodeDragStart={(_,node)=>{job.current++;dragStart.current=copy(viewRef.current);blockDrag.current=node.type==='block'?{origin:{...node.position},ids:node.data.block.cardIds,positions:copy(viewRef.current.positions)}:null;}}
   onNodeDrag={(_,node)=>{const drag=blockDrag.current;if(!drag)return;const dx=node.position.x-drag.origin.x,dy=node.position.y-drag.origin.y;setView(v=>({...v,positions:{...v.positions,...Object.fromEntries(drag.ids.filter(id=>drag.positions[id]).map(id=>[id,{x:drag.positions[id].x+dx,y:drag.positions[id].y+dy}]))}}));}}
   onNodeDragStop={(_,node)=>{const before=dragStart.current;if(before)setUndo(u=>[...u.slice(-24),before]);dragStart.current=null;setView(v=>({...v,expansionTrail:[],positions:node.type==='block'?v.positions:{...v.positions,[node.id]:node.position}}));blockDrag.current=null;}}
   onMoveEnd={(_,viewport)=>setView(v=>({...v,viewport}))} onEdgeClick={(_,edge)=>inspectConnection(edge.data.bundleRecord ?? edge.data.record)}>
   <Background color="#c2dce4" gap={24} size={1}/><Controls showInteractive={false}/>
 </ReactFlow>{busy&&<div className="loading" role="status">Arranging the map…</div>}</main>
 {treeOpen&&<GroundBrowser model={model} selected={selection} request={groundTarget} onSelect={id=>selectGround(id)} onInspect={id=>selectGround(id,null,true)} onClose={()=>setTreeOpen(false)} onDetached={setDetached} onAxisChange={setTreeAxis}/>}
 {hasSidebar&&<aside aria-label="Source and references"><button onClick={()=>{clearTransient();setPins([]);setView(v=>({...v,revealed:[]}))}}>Close panel</button>
   {source&&<section><h2>Source</h2><p>{source.title}</p>{[...new Set([...source.source_refs,...(source.motivation?.source_refs||[])])].map(id=>{const s=model.sources.get(id);return <blockquote key={id}>{s.text}<footer>{id} · page {s.pages?.join(', ')}</footer></blockquote>})}</section>}
   {selectedEdge?.keyPanel&&<LinkKey showAll={showAll} onToggle={()=>setShowAll(v=>!v)} answers={answers} inspect={inspectConnection}/>}
   {selectedEdge&&!selectedEdge.keyPanel&&v2&&<ConnectionPanel model={model} record={selectedEdge} visible={scope.ids} onReveal={reveal} onSource={setSource}/>}
   {selectedEdge&&!v2&&<section><h2>{selectedEdge.containment?'Belongs to':selectedEdge.relation}</h2>{selectedEdge.containment?<p>This branch shows ownership, rather than an additional scientific claim.</p>:selectedEdge.members.map(link=><div key={link.id}><p>{model.cards.get(link.source).title} <b>→</b> {model.cards.get(link.target).title}</p><p>{link.relation}</p><details><summary>Evidence</summary><p>{link.basis}</p><p>{link.claim_ids?.join(', ')}</p>{link.source_refs?.map(id=><button key={id} onClick={()=>setSource({title:link.relation,source_refs:[id]})}>{id}</button>)}</details></div>)}</section>}
   {showPopup&&<section><div className="actions">{popup.returnTo&&<button onClick={()=>setPopup(popup.returnTo)}>Back to equation</button>}<button onClick={()=>{setPins(p=>[...p,popup]);setPopup(null)}}>Pin</button><button onClick={()=>setPopup(null)}>Close preview</button></div><Preview item={popup} focus={focus} model={model} showSource={setSource} showGround={id=>selectGround(id,popup.type==='equation'?popup:popup.returnTo,treeOpen&&treeAxis==='Prerequisites'&&popup.type==='ground')}/></section>}
   {pins.map((pin,i)=><section key={i}><button onClick={()=>setPins(p=>p.filter((_,j)=>j!==i))}>Unpin</button><Preview item={pin} focus={focus} model={model} showSource={setSource} showGround={id=>selectGround(id,pin.type==='equation'?pin:pin.returnTo)}/></section>)}
 </aside>}</div></div>;
}
export function GroundDefinition({ground:g}){
 return <><p>{g.definition}</p>{g.reading_help?.explanation&&<p>{g.reading_help.explanation}</p>}{g.reading_help?.example&&<p><strong>Example (illustration): </strong>{g.reading_help.example}</p>}</>;
}
export function Preview({item,focus,model,showGround,showSource}){
 if(item.type==='equation')return <EquationStory story={model.equationStories?.get(item.story_id)} stepId={item.step_id} showGround={showGround} showSource={showSource}/>;
 if(item.type==='ground'){const g=item.ground;if(!g)return <p>Definition unavailable.</p>;
 if(model.raw?.ground_tree)return <GroundArticle model={model} id={g.ground_id} onSelect={showGround}/>;return <><h2>{g.name}</h2><GroundDefinition ground={g}/>{g.definition_refs?.map((r,i)=><button key={i} onClick={()=>showGround(r.ground_id)}>{r.text}</button>)}</>}
 const c=item.card,ref=item.ref;
 if(ref?.detailLinks?.length)return <DetailLinkPanel refData={ref} focus={focus}/>;
 if(ref?.statementTargets?.length)return <>
   {ref.statementTargets.length>1&&<h2>{ref.label}</h2>}
   {ref.statementTargets.map(({target,refs})=>{
     const card=model.cards.get(target);
     return card&&<section key={target}>
       <small className="statement-kind">{headingType(card)}</small>
       <h3>{endpointPreview(card,refs)}</h3>
       <button onClick={()=>focus(target)}>Focus here</button>
     </section>;
   })}
 </>;
 if(ref?.ground_ids?.length||ref?.local_refs?.length)return <><h2>{ref.label}</h2>{[...new Set(ref.ground_ids||[])].map(id=>{const g=model.grounds.get(id);return g&&<section key={id}><h3>{g.name}</h3><GroundDefinition ground={g}/><button onClick={()=>showGround(id)}>Full definition</button></section>})}{ref.local_note&&<p><strong>In this paper: </strong>{ref.local_note}</p>}{[...new Map((ref.local_refs||[]).filter(r=>model.cards.has(r.target)).map(r=>[r.target,r])).values()].map(r=>{const target=model.cards.get(r.target);return <section key={r.target}><h3>{target.title||r.label}</h3>{!ref.ground_ids?.length&&<p>{target.natural}</p>}<button onClick={()=>focus(r.target)}>Focus here</button></section>;})}</>;
 return <><h2>{ref?.label||c?.title||'Local reference'}</h2><p>{ref?.meaning||c?.natural||'The local reference is retained; a procedure card has not yet been assigned.'}</p>{c&&<><small>{ref?.meaning?'Related procedure':'Connected card'}</small><p>{c.title}</p><button onClick={()=>focus(c.id)}>Focus here</button></>}</>;
}
