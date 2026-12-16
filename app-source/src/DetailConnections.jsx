import {useEffect,useId,useState} from 'react';
import {projectDetailConnections,selectDetailConnections,routeDetailConnections} from './detail-presentation.js';
import './detail-link-controls.css';

// The icon represents the current projection. Store only the opposite endpoints,
// including any exact targets represented by a folded heading.
const targetsByControl=new WeakMap();

export function panelsForTargets(groups,targets){
 const paths=new Set();
 function visit(group,path,ancestors){
  if(targets.has(group.id))ancestors.forEach(p=>paths.add(p));
  const here=[...ancestors,path];
  for(const key of ['rows','shared_settings']){
   (group[key]||[]).forEach((row,i)=>{
    if(targets.has(row.id))here.forEach(p=>paths.add(p));
    const prefix=key==='shared_settings'?'/settings/':'/';
    (row.reading_groups||[]).forEach((child,j)=>visit(child,path+prefix+(row.id||i)+'/'+(child.id||j),here));
   });
  }
  for(const child of group.children||[])visit(child,path+'/'+child.id,here);
 }
 for(const g of groups||[])visit(g,g.id||g.label,[]);
 return paths;
}

export function revealDetailTargets(button,data){
 const targets=targetsByControl.get(button);
 if(!targets?.size)return;
 for(const path of panelsForTargets(data.preparedCard.details,targets)){
  if(!data.panels?.[path])data.onPanelToggle(path,true);
 }
}

// A single projection covers the card, including routes across sibling groups.
// The SVG occupies only the gutter, never the detail content or its list markers.
export default function DetailConnections({container,panels,projection,selected}){
 const [drawing,setDrawing]=useState({width:22,height:0,paths:[]});
 const marker='detail-arrow-'+useId().replace(/[^a-zA-Z0-9_-]/g,'');
 useEffect(()=>{
  const element=container.current;if(!element)return;
  let disposed=false;
  const clear=()=>{
   for(const e of element.querySelectorAll('[data-detail-connection-state]'))delete e.dataset.detailConnectionState;
   for(const e of element.querySelectorAll('[data-direct-relation]'))delete e.dataset.directRelation;
  };
  const measure=()=>{
   if(disposed)return;
   clear();
   const visible=new Map();
   for(const e of element.querySelectorAll('[data-group-id],[data-detail-row],[data-detail-front]')){
    if(e.dataset.groupId)visible.set(e.dataset.groupId,e);
    if(e.dataset.detailRow)visible.set(e.dataset.detailRow,e);
    if(e.hasAttribute('data-detail-front'))visible.set('front',e);
   }
   // The front is a compact proxy inside this scroll surface, shown only when
   // the selected routes need it. It does not repeat the card's statement.
   const representatives=new Map(),heads=new Map();
   for(const [id,e] of visible){
    const head=e.querySelector(':scope > summary')||e.querySelector(':scope > .detail-line')||e;
    heads.set(id,head);
    const control=head.querySelector(':scope > [data-detail-select],:scope > .group-heading > [data-detail-select]');
    if(control)representatives.set(id,control.dataset.detailSelect);
   }
   const routes=projectDetailConnections(projection,new Set([...visible.keys(),'front']),representatives);
   // An ancestor with only internal collapsed links has nothing extra to show.
   // Keep controls only for endpoints of the actual visible projection.
   const connected=new Map();
   for(const route of routes){
    for(const [from,to] of [['source','target'],['target','source']]){
     const id=route[from];
     if(!connected.has(id))connected.set(id,new Set());
     for(const link of route.connections){
      const target=projection.aliases.get(link[to])||link[to];
      if(target!=='front'&&!visible.has(target))connected.get(id).add(target);
     }
    }
   }
   for(const control of element.querySelectorAll('[data-detail-select]')){
    const targets=connected.get(control.dataset.detailSelect);
    control.hidden=!targets;
    targetsByControl.set(control,targets);
   }
   const {connections,neighbors}=selectDetailConnections(routes,selected);
   const labels=new Map();
   for(const route of connections){
    const outgoing=route.source===selected,id=outgoing?route.target:route.source;
    if(!labels.has(id))labels.set(id,new Set());
    for(const {relation} of route.connections){
     const verb=relation||'links to';
     const readable={
      precedes:['Follows the selected step','Precedes the selected step'],
      supports:['Supported by the selection','Supports the selection'],
      equals:['Equivalent to the selection','Equivalent to the selection'],
      explains:['Explained by the selection','Explains the selection'],
      qualifies:['Qualified by the selection','Qualifies the selection']
     };
     labels.get(id).add(Object.hasOwn(readable,verb)?readable[verb][outgoing?0:1]:
       outgoing?`Selection —${verb}→ this`:`This —${verb}→ selection`);
    }
   }
   for(const [id,head] of heads){
    const label=labels.get(representatives.get(id)||id);
    if(label)(head.querySelector(':scope > .detail-text,:scope > .group-heading > .detail-text')||head).dataset.directRelation=[...label].join(' · ');
   }
   element.style.setProperty('--detail-gutter',connections.length?`${routeDetailConnections(connections,new Map()).width}px`:'0px');
   const box=element.getBoundingClientRect(),scale=element.offsetWidth?box.width/element.offsetWidth:1;
   const points=new Map([['front',{y:10}]]);
   for(const [id,e] of visible){
    const head=heads.get(id),r=head.getBoundingClientRect(),representative=representatives.get(id)||id;
    points.set(representative,{y:(r.top-box.top+r.height/2)/scale});
    if(representative===selected)e.dataset.detailConnectionState='selected';
    else if(neighbors.has(representative)&&e.dataset.detailConnectionState!=='selected')e.dataset.detailConnectionState='neighbor';
   }
   const drawing=routeDetailConnections(connections,points);
   setDrawing({...drawing,height:element.offsetHeight});
  };
  const observer=new ResizeObserver(measure);observer.observe(element);measure();
  return()=>{disposed=true;observer.disconnect();clear();element.style.removeProperty('--detail-gutter');};
 },[container,panels,projection,selected]);
 if(!drawing.paths.length)return null;
 return <><span role="status" className="detail-link-announcement">{drawing.paths.flatMap(p=>p.titles).join('. ')}</span>{drawing.paths.some(p=>p.source==='front'||p.target==='front')&&<div className="detail-front-anchor" data-detail-front="front">Card statement</div>}<svg className="detail-connections" style={{width:drawing.width,height:drawing.height}} aria-label="Direct connections of the selected detail"><defs><marker id={marker} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#668c9c"/></marker></defs>{drawing.paths.map((p,i)=><path key={i} d={p.path} markerEnd={`url(#${marker})`} tabIndex={0} aria-label={p.titles.join('; ')}><title>{p.titles.join('\n\n')}</title></path>)}</svg></>;
}
