import {useEffect,useId,useState} from 'react';
import {projectDetailConnections,selectDetailConnections,routeDetailConnections} from './detail-presentation.js';

// A single projection covers the card, including routes across sibling groups.
// The SVG occupies only the gutter, never the detail content or its list markers.
export default function DetailConnections({container,panels,projection,selected}){
 const [drawing,setDrawing]=useState({width:22,height:0,paths:[]});
 const marker='detail-arrow-'+useId().replace(/[^a-zA-Z0-9_-]/g,'');
 useEffect(()=>{
  const element=container.current;if(!element)return;
  let disposed=false;
  const clear=()=>{for(const e of element.querySelectorAll('[data-detail-connection-state]'))delete e.dataset.detailConnectionState;};
  const measure=()=>{
   if(disposed)return;
   clear();
   const box=element.getBoundingClientRect(),scale=element.offsetWidth?box.width/element.offsetWidth:1;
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
    const control=head.querySelector('[data-detail-select]');
    if(control)representatives.set(id,control.dataset.detailSelect);
   }
   const routes=projectDetailConnections(projection,new Set([...visible.keys(),'front']),representatives);
   // An ancestor with only internal collapsed links has nothing extra to show.
   // Keep controls only for endpoints of the actual visible projection.
   const connected=new Set(routes.flatMap(route=>[route.source,route.target]));
   for(const control of element.querySelectorAll('[data-detail-select]'))control.hidden=!connected.has(control.dataset.detailSelect);
   const {connections,neighbors}=selectDetailConnections(routes,selected);
   const points=new Map([['front',{y:10}]]);
   for(const [id,e] of visible){
    const head=heads.get(id),r=head.getBoundingClientRect(),representative=representatives.get(id)||id;
    points.set(representative,{y:(r.top-box.top+r.height/2)/scale});
    if(representative===selected)e.dataset.detailConnectionState='selected';
    else if(neighbors.has(representative)&&e.dataset.detailConnectionState!=='selected')e.dataset.detailConnectionState='neighbor';
   }
   const drawing=routeDetailConnections(connections,points);
   element.style.setProperty('--detail-gutter',`${drawing.width}px`);
   setDrawing({...drawing,height:element.offsetHeight});
  };
  const observer=new ResizeObserver(measure);observer.observe(element);measure();
  return()=>{disposed=true;observer.disconnect();clear();element.style.removeProperty('--detail-gutter');};
 },[container,panels,projection,selected]);
 if(!drawing.paths.length)return null;
 return <>{drawing.paths.some(p=>p.source==='front'||p.target==='front')&&<div className="detail-front-anchor" data-detail-front="front">Card statement</div>}<svg className="detail-connections" style={{width:drawing.width,height:drawing.height}} aria-label="Direct connections of the selected detail"><defs><marker id={marker} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#668c9c"/></marker></defs>{drawing.paths.map((p,i)=><path key={i} d={p.path} markerEnd={`url(#${marker})`} tabIndex={0} aria-label={p.titles.join('; ')}><title>{p.titles.join('\n\n')}</title></path>)}</svg></>;
}
