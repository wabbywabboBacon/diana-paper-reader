import {useEffect,useMemo,useRef,useState} from 'react';
import {dimensions} from './layout.js';
import {inputFlags} from './routing.js';

// Expensive path search never runs during React rendering or pointer movement.
// While dragging, React Flow draws lightweight temporary connections. Rebuild
// the obstacle-aware paths once measured geometry settles, off the UI thread.
export function useRoutedEdges(nodes,baseEdges,direction,paused=false){
  const geometry=nodes.map(n=>({id:n.id,position:n.position,measured:dimensions(n),members:n.data?.block?.cardIds}));
  const links=baseEdges.map(edge=>{
    const {id,source,target,axis,returnLink,autoPorts}=edge;
    return {id,source,target,axis,returnLink,autoPorts,...inputFlags(edge)};
  });
  const key=JSON.stringify([direction,geometry,links]);
  const dragging=nodes.some(n=>n.dragging);
  const ready=nodes.length>0&&nodes.every(n=>n.measured?.height)&&links.every(e=>nodes.some(n=>n.id===e.source)&&nodes.some(n=>n.id===e.target));
  const worker=useRef(null),version=useRef(0),requests=useRef(0);
  const [result,setResult]=useState(null);
  const latest=useRef(key);latest.current=key;
  useEffect(()=>{
    const id=++version.current;
    if(!ready||dragging||paused||!links.length)return;
    const timer=setTimeout(()=>{
      const url=URL.createObjectURL(new Blob([window.__ROUTING_WORKER_SOURCE__],{type:'text/javascript'}));
      const instance=new Worker(url);URL.revokeObjectURL(url);worker.current=instance;requests.current++;
      instance.onmessage=({data})=>{
        if(data.id===version.current&&key===latest.current)setResult({...data,key});
        instance.terminate();if(worker.current===instance)worker.current=null;
      };
      instance.onerror=event=>{
        if(id===version.current&&key===latest.current)setResult({key,error:event.message,routes:[]});
        instance.terminate();if(worker.current===instance)worker.current=null;
      };
      instance.postMessage({id,nodes:geometry,edges:links,direction});
    },70);
    return()=>{clearTimeout(timer);worker.current?.terminate();worker.current=null;};
  },[key,ready,dragging,paused]);
  const current=result?.key===key?result:null;
  const edges=useMemo(()=>{
    const byId=new Map(current?.routes?.map(r=>[r.id,r.route]));
    const records=new Map(baseEdges.map(e=>[e.id,e.data.record]));
    return baseEdges.map(e=>{const route=byId.get(e.id);
      const bundleRecord=route?.bundle && {relation:'Shared connections',
        members:route.bundle.flatMap(id=>records.get(id).members)};
      return {...e,
      sourceHandle:route?.sourceSide?'source-'+route.sourceSide:e.sourceHandle,
      targetHandle:route?.targetSide?'target-'+route.targetSide:e.targetHandle,
      data:{...e.data,route,bundleRecord}}});
  },[baseEdges,current]);
  return {edges,routingPending:ready&&links.length>0&&!current,
    routingError:current?.error?`Could not route connections: ${current.error}`:'',
    routingRequests:requests.current,routingMs:current?.elapsed??null};
}
