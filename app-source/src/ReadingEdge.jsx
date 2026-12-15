import {BaseEdge,getBezierPath} from '@xyflow/react';
import {linkStyle} from './scientific-links.js';
export default function ReadingEdge(props){
 const route=props.data?.route;
 const fallback=route?null:getBezierPath(props);
 const path=route?.path??fallback[0],x=route?.marker.x??fallback[1],y=route?.marker.y??fallback[2];
 const {scientific,record}=props.data;
 const {label,color}=linkStyle(record);
 const width=16+label.length*8;
 return <g className={scientific?'scientific-path':undefined} style={{'--relation-color':color}}>
   <path d={path} fill="none" stroke="var(--wash,#edf5f6)" strokeWidth={5} strokeLinecap="round" pointerEvents="none"/>
   <BaseEdge id={props.id} path={path} markerEnd={props.markerEnd} style={props.style} interactionWidth={12}/>
   <circle className="connection-dot" cx={x} cy={y} r={4} fill="#fffdf8" stroke="#83a8b7" strokeWidth={1.2} style={{pointerEvents:'all',cursor:'pointer'}}><title>{scientific?label:'Inspect connection'}</title></circle>
   {scientific&&<g className="edge-caption" transform={`translate(${x},${y-23})`}>
     <rect x={-width/2} y={-13} width={width} height={26} rx={6}/>
     <text textAnchor="middle" y={5}>{label}</text>
   </g>}
 </g>;
}
