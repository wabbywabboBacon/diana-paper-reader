import {BaseEdge,getBezierPath} from '@xyflow/react';
export default function ReadingEdge(props){
 const route=props.data?.route;
 const fallback=route?null:getBezierPath(props);
 const path=route?.path??fallback[0],x=route?.marker.x??fallback[1],y=route?.marker.y??fallback[2];
 return <><path d={path} fill="none" stroke="#edf5f6" strokeWidth={5} strokeLinecap="round" pointerEvents="none"/>
   <BaseEdge id={props.id} path={path} markerEnd={props.markerEnd} style={props.style} interactionWidth={12}/>
   <circle className="connection-dot" cx={x} cy={y} r={4} fill="#fffdf8" stroke="#83a8b7" strokeWidth={1.2} style={{pointerEvents:'all',cursor:'pointer'}}><title>Inspect connection</title></circle>
 </>;
}
