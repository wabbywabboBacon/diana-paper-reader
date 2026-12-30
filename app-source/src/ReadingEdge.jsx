import {BaseEdge,getBezierPath} from '@xyflow/react';
import {linkStyle} from './scientific-links.js';
export default function ReadingEdge(props){
 const route=props.data?.route;
 const fallback=route?null:getBezierPath(props);
 const path=route?.paint??route?.path??fallback[0],x=route?.marker.x??fallback[1],y=route?.marker.y??fallback[2];
 if(!path)return null;
 const {scientific,record}=props.data;
 const {label,color}=linkStyle(record);
 const width=16+label.length*8;
 return <g className={scientific?'scientific-path':undefined} style={{'--relation-color':color}}>
   <path d={route?.halo??path} fill="none" stroke="var(--wash,#edf5f6)" strokeWidth={5} strokeLinecap={route?.bundle?'butt':'round'} pointerEvents="none"/>
   <BaseEdge id={props.id} path={path} markerEnd={route?.showArrow===false?undefined:props.markerEnd} style={props.style} interactionWidth={12}/>
   {route?.showMarker!==false&&<>
   {route?.transfer&&<path d={`M ${route.transfer.x-8*route.transfer.side} ${route.transfer.y} h ${16*route.transfer.side}`}
     style={props.style} markerEnd={props.markerEnd} fill="none" pointerEvents="none"/>}
   {route?.junctions?.map((p,i)=><circle key={i} cx={p.x} cy={p.y} r={5} fill={color}/>)}
   <circle className="connection-dot" cx={x} cy={y} r={route?.bundle?5:4} fill="#fffdf8" stroke="#83a8b7" strokeWidth={1.2} style={{pointerEvents:'all',cursor:'pointer',...(route?.bundle?{fill:color}:{})}}><title>{scientific?label:'Inspect connection'}</title></circle>
   {scientific&&<g className="edge-caption" transform={`translate(${x},${y-23})`}>
     <rect x={-width/2} y={-13} width={width} height={26} rx={6}/>
     <text textAnchor="middle" y={5}>{label}</text>
   </g>}
   </>}
 </g>;
}
