import {clearPath,routeObstacles} from './clear-path.js';

const lineOf=e=>e.data.route;
const spans=points=>points.slice(1).map((p,i)=>[points[i],p]);
const length=([a,b])=>Math.abs(a[0]-b[0])+Math.abs(a[1]-b[1]);
const same=(p,q)=>p[0]===q[0]&&p[1]===q[1];
const inside=(v,a,b)=>v>Math.min(a,b)&&v<Math.max(a,b);
const between=(v,a,b)=>v>=Math.min(a,b)&&v<=Math.max(a,b);

// An exact fork/join is a single piece of geometry. A later injection shares
// only the earlier input stem. Ordinary paths cannot acquire new junctions.
function conflict(a,b){
  if(a.r.bundle?.includes(b.e.id)||b.r.bundle?.includes(a.e.id))return false;
  const common=a.e.source===b.e.source||a.e.target===b.e.target;
  const staged=a.r.sharedStem&&b.r.sharedStem&&same(a.r.sharedStem.from,b.r.sharedStem.from);
  for(const [p,q] of a.lines)for(const [s,t] of b.lines){
    const axis=p[0]===q[0]?1:0,f=1-axis;
    if(s[f]===t[f]){
      if(p[f]!==s[f])continue;
      const n=Math.min(Math.max(p[axis],q[axis]),Math.max(s[axis],t[axis]))-
        Math.max(Math.min(p[axis],q[axis]),Math.min(s[axis],t[axis]));
      if(n>0){
        // Only a common prefix or suffix can share ink. Reuniting in
        // the middle of unrelated detours creates a false connection.
        const first=a.e.source===b.e.source&&p===a.r.points[0]&&s===b.r.points[0]&&same(p,s);
        const last=a.e.target===b.e.target&&q===a.r.points.at(-1)&&t===b.r.points.at(-1)&&same(q,t);
        if(!(first||last||staged)||(q[axis]-p[axis])*(t[axis]-s[axis])<0)return true;
      }
    }else if(between(s[axis],p[axis],q[axis])&&between(p[f],s[f],t[f])){
      if(inside(s[axis],p[axis],q[axis])&&inside(p[f],s[f],t[f]))return true;
      if(!common&&!staged)return true;
    }
  }
  return false;
}

function descriptor(e){
  const r=lineOf(e),lines=spans(r.points);
  return {e,r,lines,cost:lines.reduce((n,line)=>n+length(line),0)+100*Math.max(0,lines.length-1)};
}

function selfCrosses({lines}){
  for(let i=0;i<lines.length;i++)for(let j=i+2;j<lines.length;j++){
    const [a,b]=lines[i],[p,q]=lines[j];
    if(Math.max(Math.min(a[0],b[0]),Math.min(p[0],q[0]))<=Math.min(Math.max(a[0],b[0]),Math.max(p[0],q[0]))&&
       Math.max(Math.min(a[1],b[1]),Math.min(p[1],q[1]))<=Math.min(Math.max(a[1],b[1]),Math.max(p[1],q[1])))return true;
  }
  return false;
}

function conflicts(items){
  const pairs=[],neighbors=items.map(()=>new Set());
  for(let i=0;i<items.length;i++){
    if(items[i].r.blocked||selfCrosses(items[i]))pairs.push([i,i]);
    for(let j=0;j<i;j++)if(conflict(items[i],items[j]))pairs.push([i,j]);
  }
  for(const [i,j] of pairs){neighbors[i].add(j);neighbors[j].add(i)}
  return {pairs,neighbors};
}

// A good exit may be occupied by a path which is itself perfectly clear.
// Follow that displacement through other paths, keeping the recent ones
// fixed to avoid ping-pong. A trial can move a crossing to another path
// internally, but only a completely solved set is returned to the reader.
// An unsuccessful search is not evidence that a graph is non-planar.
function displace(items,state,pairs){
  const movable=i=>!items[i].r.bundle;
  if(pairs.some(([a,b])=>!movable(a)&&!movable(b)))return;
  const covers=[true,false].map(longFirst=>{
    const ids=new Set();
    for(const [a,b] of pairs){
      if(ids.has(a)||ids.has(b))continue;
      const preferA=(items[a].cost>items[b].cost)===longFirst;
      ids.add(!movable(b)||movable(a)&&preferA?a:b);
    }
    return ids;
  });
  const intersects=([p,q],[a,b])=>
    Math.max(Math.min(p[0],q[0]),Math.min(a[0],b[0]))<=Math.min(Math.max(p[0],q[0]),Math.max(a[0],b[0]))&&
    Math.max(Math.min(p[1],q[1]),Math.min(a[1],b[1]))<=Math.min(Math.max(p[1],q[1]),Math.max(a[1],b[1]));
  for(const cover of covers){
    let budget=items.length>72?72:200;
    const visited=new Set();
    function search(layout,trail){
      const i=layout.indexOf(null);
      if(i<0)return layout;
      if(trail.length>=20||budget<=0)return;
      const {s,t,obstacles}=state[i];
      const recent=trail.slice(-4);
      for(const margin of [6,4,9]){
        for(const held of [[],recent,trail.slice(-1)]){
          if(budget--<=0)return;
          const rails=[],walls=obstacles.slice();
          for(const [k,it] of layout.entries()){
            if(!it)continue;
            if(!held.includes(k))rails.push(...it.lines);
            else for(const [a,b] of it.lines)walls.push({
              x:Math.min(a[0],b[0]),y:Math.min(a[1],b[1]),
              width:Math.abs(a[0]-b[0]),height:Math.abs(a[1]-b[1])
            });
          }
          const p=clearPath(s,t,walls,rails,{margin,spacing:margin,bend:104,crossingCost:100000});
          if(!p)continue;
          const {e}=items[i],next=descriptor({...e,data:{...e.data,route:p}});
          let hit=-1;
          for(const [j,it] of layout.entries()){
            if(!it||!next.lines.some(a=>it.lines.some(b=>intersects(a,b))))continue;
            if(hit>=0||!movable(j)){hit=-2;break}
            hit=j;
          }
          if(hit===-2)continue;
          const key=i+'|'+next.r.points.join('|')+'|'+hit;
          if(visited.has(key))continue;
          visited.add(key);
          const test=layout.slice();test[i]=next;
          if(hit>=0)test[hit]=null;
          const result=search(test,[...trail,i]);
          if(result)return result;
        }
      }
    }
    const solved=search(items.map((it,i)=>cover.has(i)?null:it),[]);
    if(solved&&!conflicts(solved).pairs.length)
      return {paths:new Map(solved.map((it,i)=>[i,it]).filter(([i,it])=>it!==items[i]))};
  }
}

// Reopen a route only after measuring the completed map. Earlier, short
// connections can be responsible for crossings much later in drawing order.
// A trial is committed as a whole or discarded, never partially applied.
export function untangleRoutes(boxes,edges,fitCurve){
  if(!edges.length||edges.some(e=>!e.autoPorts||!lineOf(e).points.length))return edges;
  const bounds=new Map(boxes.map(b=>[b.id,b]));
  const items=edges.map(descriptor);
  let current=conflicts(items);
  const worthShortening=it=>!it.r.bundle&&!it.r.lane&&it.lines.length>=4;
  if(!current.pairs.length&&!items.some(worthShortening))return edges;
  const state=items.map(({e})=>{
    const s=bounds.get(e.source),t=bounds.get(e.target);
    return {s,t,obstacles:routeObstacles(boxes,s,t)};
  });
  const changed=new Set();
  function reroute(order,margin,bend=92,soft=false){
    const removed=new Set(order);
    const rails=items.flatMap((it,i)=>removed.has(i)?[]:it.lines);
    const paths=new Map();
    let increase=0;
    for(const i of order){
      const {s,t,obstacles}=state[i],{e,r,cost}=items[i];
      const p=clearPath(s,t,obstacles,rails,{margin,spacing:margin,bend,crossingCost:soft?100000:0,axis:e.axis==='RIGHT'?0:1,
        preferredSide:r.lane?.side});
      if(!p){
        if(!soft)return;
        rails.push(...items[i].lines);continue;
      }
      const next=descriptor({...e,data:{...e.data,route:p}});
      rails.push(...next.lines);
      paths.set(i,next);
      increase+=next.cost-cost;
    }
    return {paths,increase};
  }
  function commit(plan){
    for(const [i,next] of plan.paths){
      items[i]=next;changed.add(i);
    }
    current=conflicts(items);
  }
  const byNeed=(a,b)=>current.neighbors[b].size-current.neighbors[a].size||items[b].cost-items[a].cost||a-b;
  // In a dense graph the shortest individual paths can close loops around
  // entire ranks. Lay the competing paths again from an empty channel, then
  // deal with the remaining local conflicts. There is no edge deletion.
  function negotiate(order,margin=10){
    if(!order.length)return;
    const plan=reroute(order,margin,110,true);
    const trial=items.map((it,i)=>plan.paths.get(i)??it),after=conflicts(trial);
    if(after.pairs.length<current.pairs.length||
      after.pairs.length===current.pairs.length&&plan.increase<-100)commit(plan);
  }
  const activeSet=()=>items.map((_,i)=>i).filter(i=>!items[i].r.bundle&&current.neighbors[i].size);
  if(current.pairs.length>10&&items.length>40){
    const candidates=items.map((_,i)=>i).filter(i=>!items[i].r.bundle);
    const shortFirst=[...candidates].sort((a,b)=>items[a].cost-items[b].cost||a-b);
    negotiate(shortFirst);
    if(current.pairs.length>4)negotiate(activeSet().sort(byNeed),8);
  }
  for(const margin of [16,10,6]){
    if(!current.pairs.length)break;
    const active=activeSet().sort(byNeed);
    for(const i of active){
      if(!current.neighbors[i].size)continue;
      const alternative=[...current.neighbors[i]].filter(j=>!items[j].r.bundle&&j!==i);
      let best=reroute([i],margin);
      // When one pair crosses, compare both detours before displacing either.
      if(alternative.length===1&&current.neighbors[i].size===1){
        const other=reroute(alternative,margin);
        if(other&&(!best||other.increase<best.increase))best=other;
      }
      if(best)commit(best);
    }
  }
  // A crossing can be trapped by a different, already clear path. Reopen
  // the neighborhood in both drawing orders. Keep exact combined stems
  // together, even if a shorter incomplete drawing could be made.
  const index=new Map(items.map((it,i)=>[it.e.id,i]));
  function group(i){
    const ids=items[i].r.bundle?.map(id=>index.get(id))??[i];
    if(ids.some(k=>k===undefined||items[k].r.sharedStem||items[k].r.transfer))return [];
    return ids;
  }
  // A peer in the middle of a column can be enclosed by its own fork
  // and by the outer wires of siblings feeding the same destination.
  // Give that peer the central channel first, then redraw the flanks.
  function reopenPorts(i){
    if(items[i].r.bundle)return;
    const {s}=state[i],{source,target}=items[i].e;
    const aligned=(a,b)=>a.x===b.x||a.y===b.y;
    const arms=[],peers=[];
    for(const [j,it] of items.entries()){
      if(j===i)continue;
      if(it.e.source===source&&group(j).every(k=>items[k].e.source===source))
        arms.push(...group(j));
      if(it.e.target===target&&!it.r.bundle&&aligned(s,state[j].s))peers.push(j);
    }
    const order=[...new Set([i,...arms,...peers])];
    if(order.length<3||order.length>12)return;
    const crossing=[...current.neighbors[i]].filter(k=>!items[k].r.bundle&&!order.includes(k));
    const frame=boxes.filter(b=>b.members?.includes(source)&&!b.members.includes(target))
      .sort((a,b)=>a.members.length-b.members.length)[0];
    const outside=[];
    if(frame){
      const members=new Set(frame.members);
      for(const [j,{e,r}] of items.entries()){
        if(order.includes(j)||r.bundle)continue;
        if(members.has(e.source)!==members.has(e.target)||crossing.includes(j)&&
          (frame.id===e.source||frame.id===e.target))outside.push(j);
      }
    }
    const variants=[order];
    // A path leaving one child may close the exit for another child.
    // Reopen just this frame's external ports, from either end.
    if(outside.length&&outside.length+order.length<=16)
      variants.push([...order,...outside],[...outside,...order]);
    if(crossing.length)variants.push([...order,...crossing],[...crossing,...order]);
    for(const m of [14,10,6]){
      for(const set of variants){
        const plan=reroute(set,m);
        if(plan)return plan;
      }
    }
  }
  function orders(batch){
    const byCost=[...batch].sort((a,b)=>items[a].cost-items[b].cost||a-b);
    const variants=[batch,[...batch].reverse(),byCost,[...byCost].reverse(),[...batch].sort(byNeed)];
    return [...new Map(variants.map(a=>[a.join(),a])).values()];
  }
  function tryBatch(batch,margin){
    let best;
    for(const order of orders(batch)){
      const plan=reroute(order,margin);
      if(plan&&(!best||plan.increase<best.increase))best=plan;
    }
    return best;
  }
  const touches=(a,b)=>a.source===b.source||a.target===b.target||a.source===b.target||a.target===b.source;
  function repair(i){
    const seed=group(i);
    if(!seed.length)return;
    const dense=current.pairs.length>8&&items.length>36;
    const opened=!dense&&reopenPorts(i);
    if(opened)return opened;
    const neighbors=[...current.neighbors[i]];
    const nearby=items.map((_,k)=>k).filter(k=>!seed.includes(k)&&!items[k].r.bundle)
      .sort((j,k)=>Number(neighbors.includes(k))-Number(neighbors.includes(j))||
        Number(touches(items[i].e,items[k].e))-Number(touches(items[i].e,items[j].e))||byNeed(j,k));
    // Search small, inexpensive changes before opening up a whole fork.
    for(const margin of [14,6]){
      let best=seed.length>1?tryBatch(seed,margin):undefined;
      for(const j of nearby.slice(0,dense?0:items.length>55?4:12)){
        const plan=tryBatch([...seed,j],margin);
        if(plan&&(!best||plan.increase<best.increase))best=plan;
        if(best&&best.increase<50)break;
      }
      if(best)return best;
    }
  }
  for(const bundled of [false,true]){
    if(!current.pairs.length)break;
    const active=items.map((_,i)=>i).filter(i=>current.neighbors[i].size&&!!items[i].r.bundle===bundled).sort(byNeed);
    const tested=new Set();
    for(const i of active){
      if(!current.neighbors[i].size||tested.has(i))continue;
      for(const j of group(i))tested.add(j);
      const plan=repair(i);
      if(plan)commit(plan);
    }
  }
  // Improve a crowded remainder one wire at a time. Accept a crossing
  // only when the total is lower, or unchanged on a much shorter path.
  if(current.pairs.length){
    const contested=activeSet().sort(byNeed);
    for(const i of contested)if(current.neighbors[i].size)negotiate([i],8);
    if(current.pairs.length)negotiate(activeSet().sort(byNeed).reverse(),6);
  }
  // Resolve tiny backtracks and long detours exposed after other paths
  // have moved. Keep stable ports when the improvement is negligible.
  for(let i=0;i<items.length;i++)if(worthShortening(items[i])){
    const plan=reroute([i],16,120);
    if(plan&&plan.increase<-70)commit(plan);
  }
  // Two paths can hold one another on the wrong side of a wide family.
  // Try them together only for a long detour, retaining both endpoints.
  for(let i=0;i<items.length;i++)if(worthShortening(items[i])&&items[i].lines.length>=6){
    const adjacent=items.map((_,j)=>j).filter(j=>j!==i&&!items[j].r.bundle&&
      items[j].lines.length>=4&&touches(items[i].e,items[j].e)).slice(0,4);
    for(const j of adjacent){
      const plan=tryBatch([i,j],14);
      if(plan&&plan.increase<-160){commit(plan);break}
    }
  }
  if(current.pairs.length&&current.pairs.length<=8){
    const plan=displace(items,state,current.pairs);
    if(plan)commit(plan);
  }
  // With three or more inputs down a column the middle one can be
  // marooned outside the entire map. Allocate the innermost channel
  // to the closest sibling, then work outwards in order of distance.
  if(!current.pairs.length){
    const direct=i=>{
      const {s,t}=state[i];
      return Math.max(s.x-t.x-t.width,t.x-s.x-s.width,0)+
             Math.max(s.y-t.y-t.height,t.y-s.y-s.height,0);
    };
    const seen=new Set();
    for(let i=0;i<items.length;i++){
      if(!worthShortening(items[i])||items[i].cost<direct(i)+600)continue;
      for(const end of ['target','source']){
        const key=end+'|'+items[i].e[end];
        if(seen.has(key))continue;
        seen.add(key);
        const group=items.map((_,k)=>k).filter(k=>!items[k].r.bundle&&
          !items[k].r.lane&&items[k].e[end]===items[i].e[end]);
        if(group.length<3||group.length>9)continue;
        group.sort((a,b)=>direct(a)-direct(b)||a-b);
        const plan=reroute(group,14,120);
        if(plan&&plan.increase<-200)commit(plan);
      }
      if(worthShortening(items[i])&&items[i].cost>direct(i)+800){
        const tighter=reroute([i],7,120);
        if(tighter&&tighter.increase<-450)commit(tighter);
      }
    }
  }
  if(!changed.size)return edges;
  return items.map(({e,r},i)=>{
    if(!changed.has(i))return e;
    const {obstacles,s,t}=state[i];
    const curve=fitCurve(r.points,[...obstacles,s,t],e.axis!=='RIGHT',0,true);
    return {...e,data:{...e.data,route:{...r,path:curve.path,marker:curve.marker,
      curveSamples:curve.curveSamples,blocked:!curve.safe}}};
  });
}
