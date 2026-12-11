let worker;
let nextJob = 0;
const pending = new Map();
export function dimensions(node) {
  return { width: node.measured?.width || node.width || 360,
    height: node.measured?.height || node.height || 300 };
}
function box(node, position = node.position) { return { ...position, ...dimensions(node) }; }
function intersects(a,b,gap=20) {
  return a.x < b.x+b.width+gap && a.x+a.width+gap > b.x &&
    a.y < b.y+b.height+gap && a.y+a.height+gap > b.y;
}
export function overlappingPairs(nodes, gap=0) {
  const result=[];
  for(let i=0;i<nodes.length;i++) for(let j=i+1;j<nodes.length;j++)
    if(intersects(box(nodes[i]),box(nodes[j]),gap)) result.push([nodes[i].id,nodes[j].id]);
  return result;
}
export function nearestFree(node,nodes,desired=node.position,allowed=()=>true) {
  const others=nodes.filter(n=>n.id!==node.id&&!n.hidden);
  const size=dimensions(node), available=p=>allowed(p)&&!others.some(n=>intersects({...p,...size},box(n)));
  if(available(desired)) return {...desired};
  const candidates=[];
  for(const n of others) {
    const b=box(n);
    candidates.push({x:b.x-size.width-20,y:desired.y},{x:b.x+b.width+20,y:desired.y},
      {x:desired.x,y:b.y-size.height-20},{x:desired.x,y:b.y+b.height+20});
    for(const x of [b.x-size.width-20,b.x+b.width+20])
      for(const y of [b.y-size.height-20,b.y+b.height+20]) candidates.push({x,y});
  }
  candidates.sort((a,b)=>(a.x-desired.x)**2+(a.y-desired.y)**2-((b.x-desired.x)**2+(b.y-desired.y)**2));
  return candidates.find(available) || {x:desired.x,y:Math.max(desired.y,...others.map(n=>n.position.y+dimensions(n).height))+20};
}
export function repairExpansion(nodes,anchorId,arrangement='independent') {
  const result=nodes.map(n=>({...n,position:{...n.position}}));
  const anchor=result.find(n=>n.id===anchorId);
  if(!anchor) return result;
  const queue=[anchor.id], placed=new Set([anchor.id]);
  while(queue.length) {
    const currentId=queue.shift();
    const current=result.find(n=>n.id===currentId);
    for(const item of result) {
      if(placed.has(item.id)||!intersects(box(current),box(item))) continue;
      // Keep the expanding item and already repaired neighbors fixed. Downward
      // displacement preserves sibling order without rerunning global layout.
      const obstacles=result.filter(n=>placed.has(n.id));
      let y=item.position.y;
      for(let k=0;k<=obstacles.length;k++) {
        const hit=obstacles.find(n=>intersects({...box(item),y},box(n)));
        if(!hit) break;
        y=hit.position.y+dimensions(hit).height+20;
      }
      item.position={x:item.position.x,y};
      placed.add(item.id);queue.push(item.id);
    }
  }
  return result;
}
function callWorker(graph) {
  if(!worker) {
    const url=URL.createObjectURL(new Blob([window.__ELK_WORKER_SOURCE__],{type:'text/javascript'}));
    worker=new Worker(url);URL.revokeObjectURL(url);
    worker.onmessage=({data})=>{const job=pending.get(data.id);if(!job)return;pending.delete(data.id);data.error?job.reject(new Error(data.error)):job.resolve(data.graph);};
    worker.onerror=error=>{for(const job of pending.values())job.reject(new Error(error.message));pending.clear();worker.terminate();worker=undefined;};
  }
  return new Promise((resolve,reject)=>{const id=++nextJob;pending.set(id,{resolve,reject});worker.postMessage({id,graph});});
}
export async function arrange(nodes,edges,arrangement='independent',{direction,compact=false}={}) {
  if(!nodes.length) return nodes;
  const ids=new Set(nodes.map(n=>n.id));
  const serial=arrangement==='sequence';
  const graph={id:'board',layoutOptions:{'elk.algorithm':'layered','elk.direction':direction ?? (serial?'RIGHT':'DOWN'),
    'elk.spacing.nodeNode':compact?'32':'48','elk.layered.spacing.nodeNodeBetweenLayers':compact?'64':'88',
    'elk.spacing.componentComponent':compact?'48':'72',
    'elk.spacing.edgeEdge':'16','elk.layered.spacing.edgeNodeBetweenLayers':'24',
    'elk.layered.crossingMinimization.strategy':'LAYER_SWEEP',
    'elk.padding':'[top=24,left=24,bottom=24,right=24]','elk.randomSeed':'7',
    'elk.edgeRouting':'ORTHOGONAL','elk.separateConnectedComponents':'true'},
    children:nodes.map(n=>({id:n.id,...dimensions(n)})),
    edges:serial?nodes.slice(1).map((n,i)=>({id:'order-'+i,sources:[nodes[i].id],targets:[n.id]})):
      edges.filter(e=>ids.has(e.source)&&ids.has(e.target)&&e.source!==e.target).map(e=>({id:e.id,sources:[e.source],targets:[e.target]}))};
  const result=await callWorker(graph);
  const positions=new Map(result.children.map(n=>[n.id,{x:n.x,y:n.y}]));
  return nodes.map(n=>({...n,position:positions.get(n.id)}));
}
