import {routeEdges} from './routing.js';
self.onmessage=({data})=>{
  try{
    const started=performance.now();
    const edges=routeEdges(data.nodes,data.edges,data.direction);
    // Dense samples are for collision validation inside this worker, not render
    // state. Sending them would burden the UI with thousands of unused points.
    self.postMessage({id:data.id,routes:edges.map(e=>{const {curveSamples,...route}=e.data.route;return {id:e.id,route}}),elapsed:performance.now()-started});
  }catch(error){self.postMessage({id:data.id,error:error.message})}
};
