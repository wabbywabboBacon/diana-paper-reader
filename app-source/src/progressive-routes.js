// A shared path is a drawing of a directed graph. With input sets S and
// S + X, destinations that use only S leave the line BEFORE X enters.
// Never share the reverse direction, even when it saves a corner.
const middle = b => b.x+b.width/2;
const bottom = b => b.y+b.height;
const line = points => 'M '+points.map(p=>p.join(' ')).join(' L ');
const same = (a,b) => a[0]===b[0] && a[1]===b[1];
const clean = points => points.filter((p,i)=>!i||!same(p,points[i-1]));

// Trace directed strokes up to the first real destination. Include ports
// in the middle of a rail. An accidental extra junction invalidates the plan.
export function exactPaths(routes){
  const graph=new Map(), ends=new Map(), starts=new Map(), expected=new Map();
  const key=p=>p.join(',');
  for(const [edge,{points}] of routes){
    for(const p of points)graph.set(key(p),new Set());
    const target=key(points.at(-1));
    if(ends.has(target)&&ends.get(target)!==edge.target)return false;
    ends.set(target,edge.target);
    if(!starts.has(edge.source)){
      starts.set(edge.source,new Set());
      expected.set(edge.source,new Set());
    }
    starts.get(edge.source).add(key(points[0]));
    expected.get(edge.source).add(edge.target);
  }
  const vertices=[...graph.keys()].map(k=>k.split(',').map(Number));
  for(const {points} of routes.values())for(let i=1;i<points.length;i++){
    const a=points[i-1],b=points[i],axis=a[0]===b[0]?1:0,other=1-axis;
    if(a[other]!==b[other])return false;
    const pointsOnLine=vertices.filter(p=>p[other]===a[other]&&(p[axis]-a[axis])*(p[axis]-b[axis])<=0)
      .sort((u,v)=>(u[axis]-v[axis])*Math.sign(b[axis]-a[axis]));
    for(let j=1;j<pointsOnLine.length;j++)graph.get(key(pointsOnLine[j-1])).add(key(pointsOnLine[j]));
  }
  for(const [source,ports] of starts){
    const found=new Set(),seen=new Set(),todo=[...ports];
    while(todo.length){
      const v=todo.pop();
      if(seen.has(v))continue;
      seen.add(v);
      if(ends.has(v))found.add(ends.get(v));
      else todo.push(...graph.get(v));
    }
    const wanted=expected.get(source);
    if(found.size!==wanted.size||[...found].some(id=>!wanted.has(id)))return false;
  }
  return true;
}

function candidates(edges,boxes,flags){
  const byTarget=new Map(),sets=new Map();
  for(const e of edges){
    const type=e.branchStyle??flags(e).branchStyle;
    if(type!=='Process'||e.returnLink||!e.autoPorts)continue;
    const a=boxes.get(e.source),b=boxes.get(e.target);
    if(!a||!b||bottom(a)>b.y-96)continue;
    if(!byTarget.has(e.target))byTarget.set(e.target,[]);
    byTarget.get(e.target).push(e);
  }
  for(const [id,links] of byTarget){
    const sources=new Set(links.map(e=>e.source));
    if(sources.size!==links.length)continue;
    const b=boxes.get(id),key=JSON.stringify([b.y,[...sources].sort()]);
    if(!sets.has(key))sets.set(key,{sources,targets:[],links:[],y:b.y});
    const group=sets.get(key);
    group.targets.push(b);
    group.links.push(...links);
  }
  const pairs=[];
  for(const small of sets.values())for(const large of sets.values()){
    if(large.y!==small.y||large.sources.size!==small.sources.size+1)continue;
    // A single trunk can feed an earlier fork and collect an extra input
    // before a second fork. An isolated pair needs no staged crossing.
    if(small.sources.size===1&&(small.targets.length<2||large.targets.length<2))continue;
    if(![...small.sources].every(id=>large.sources.has(id)))continue;
    const extra=boxes.get([...large.sources].find(id=>!small.sources.has(id)));
    const common=[...small.sources].map(id=>boxes.get(id)).sort((a,b)=>a.x-b.x);
    // Use one rail only when the shared parents occupy a common band.
    if(Math.max(...common.map(b=>b.y))>=Math.min(...common.map(bottom)))continue;
    const xs=g=>g.targets.map(middle);
    const side=Math.max(...xs(small))<Math.min(...xs(large))?1:
      Math.min(...xs(small))>Math.max(...xs(large))?-1:0;
    if(side)pairs.push({small,large,extra,common,side,weight:small.links.length+large.links.length});
  }
  return pairs.sort((a,b)=>b.weight-a.weight);
}

function geometry({small,large,extra,common,side},boxes,prior,intersects,straight){
  const y=small.y,space=Math.min(240,y-Math.max(...common.map(bottom)));
  const join=y-space*.75,split=y-space*.5,bar=y-space*.25;
  const near=small.targets.map(middle),far=large.targets.map(middle);
  const hub=(Math.min(...far)+Math.max(...far))/2;
  const first=side===1?Math.max(...near):Math.min(...near);
  // Reserve the center port for an independent straight drop. Start the
  // shared arm farther inward so the two paths never look like a fork.
  const xs=common.map(b=>{
    const x=middle(b);
    if(!straight.has(b.id))return x;
    const shift=Math.min(b.width*.22,Math.max(0,Math.abs(first-x)-62));
    return x+Math.sign(first-x)*shift;
  });
  const lo=xs[0],hi=xs.at(-1);
  const inset=Math.min(60,(hi-lo)/3);
  const pivot=Math.max(lo+inset,Math.min(hi-inset,first));
  if((hub-pivot)*side<56||near.some(x=>(x-pivot)*side>0))return;
  const routes=new Map(), junction=[pivot,join],fork=[pivot,split],merge=[hub,split],exit=[hub,bar];
  const arms=common.map((b,i)=>[[xs[i],bottom(b)],[xs[i],join]]);
  const outside=side===1?common.at(-1).x+common.at(-1).width+24:common[0].x-24;
  const end=side===1?extra.x+extra.width:extra.x;
  const destinations=[...small.targets,...large.targets];
  const ends=[...common,extra,...destinations];
  const contains=(b,c)=>b.members?.length&&(c.members?.length?c.members.every(id=>b.members.includes(id)):b.members.includes(c.id));
  const obstacles=boxes.flatMap(b=>{
    if(ends.includes(b))return [b];
    if(ends.some(p=>contains(p,b)))return [];
    if(ends.some(p=>contains(b,p)))return b.heading?[b.heading]:[];
    return [{x:b.x-12,y:b.y-12,width:b.width+24,height:b.height+24}];
  });
  // Approach the second join from the outside, never through the first bar.
  const options=[];
  const outer=side===1?Math.max(...far):Math.min(...far);
  for(const x of new Set([outer,hub,outside,Math.max(outside*side,hub*side,middle(extra)*side)*side])){
    if((x-hub)*side<0)continue;
    if(x>extra.x+14&&x<extra.x+extra.width-14)
      options.push(['bottom',[[x,bottom(extra)],[x,split],merge]]);
    if((x-end)*side>=16){
      for(const v of [bottom(extra)-24,extra.y+extra.height/2])
        options.push([side===1?'right':'left',[[end,v],[x,v],[x,split],merge]]);
    }
    if(extra.width>48&&bottom(extra)+24<join)
      options.push(['bottom',[[middle(extra)+side*24,bottom(extra)],[middle(extra)+side*24,bottom(extra)+24],[x,bottom(extra)+24],[x,split],merge]]);
  }
  const barPath=(x,y)=>[[Math.min(...x),y],[Math.max(...x),y]];
  const shared=[...arms,barPath(xs,join),[junction,fork],barPath([...near,pivot],split),[fork,merge],
    [merge,exit],barPath([...far,hub],bar),...near.map(x=>[[x,split],[x,y]]),...far.map(x=>[[x,bar],[x,y]])];
  const segments=paths=>paths.flatMap(path=>path.slice(1).flatMap((b,i)=>same(path[i],b)?[]:[[path[i],b]]));
  const fixed=segments(shared);
  const blocked=([a,b])=>obstacles.some(box=>intersects(a,b,box));
  if(fixed.some(blocked))return;
  let best;
  for(const [sourceSide,path] of options){
    const input=clean(path),parts=segments([input]);
    if(parts.some(blocked))continue;
    if(parts.some(([a,b])=>a[0]===b[0]&&Math.min(a[1],b[1])<=join&&a[0]>=lo-12&&a[0]<=hi+12))continue;
    const all=[...fixed,...parts];
    if(all.some(([a,b])=>prior.some(([u,v])=>intersects(a,b,{x:Math.min(u[0],v[0])-12,y:Math.min(u[1],v[1])-12,width:Math.abs(u[0]-v[0])+24,height:Math.abs(u[1]-v[1])+24}))))continue;
    const cost=parts.reduce((n,[a,b])=>n+Math.hypot(b[0]-a[0],b[1]-a[1])+30,0);
    // Continue down the outer target column so the extra input is visible
    // before it joins the common trunk. Prefer it when the lane is clear.
    const aligned=outer!==hub&&input.at(-2)[0]===outer&&input.at(-2)[1]===split;
    if(!best||(aligned!==best.aligned?aligned:cost<best.cost))best={cost,input,sourceSide,all,aligned};
  }
  if(!best)return;
  // Keep each exact Cartesian product separately inspectable. The only
  // way between the two groups is the forward arrow from fork to merge.
  const dot=([x,y])=>({x,y});
  for(const group of [small,large]){
    const late=group===large;
    const bundle=group.links.map(e=>e.id);
    const strokes=late?[best.input,[fork,merge],[merge,exit],barPath(far,bar)]:
      [...arms,barPath(xs,join),[junction,fork],barPath([...near,pivot],split)];
    const rail=strokes.filter(p=>!same(p[0],p.at(-1))).map(line).join(' ');
    let marked=false;
    for(const e of group.links){
      const x=middle(boxes.find(b=>b.id===e.target)),isExtra=e.source===extra.id;
      const arm=arms[common.findIndex(b=>b.id===e.source)];
      const start=isExtra?best.input:[...arm,junction,fork,...(late?[merge]:[])];
      const tail=[[x,late?bar:split],[x,y]];
      const points=clean([...start,...(late?[exit]:[]),...tail]);
      const showArrow=e.source===common[0].id,showMarker=showArrow&&!marked;
      const single=common.length===1;
      const marker=dot(late?merge:single?fork:junction);
      routes.set(e,{points,curveSamples:points,path:line(points),sourceSide:isExtra?best.sourceSide:'bottom',
        targetSide:'top',blocked:false,bundle,showMarker,marker,showArrow,
        paint:showArrow?(showMarker?rail+' ':'')+line(tail):'',
        halo:showArrow?(showMarker?(late?[best.input,[[pivot+side*6,split],merge],[merge,exit],barPath(far,bar)].map(line).join(' '):rail)+' ':'')+
          line([[x,tail[0][1]+6],tail[1]]):'',
        junctions:showMarker&&(late||!single)?[late?exit:fork].map(dot):[],
        transfer:showMarker&&late?{x:(pivot+hub)/2,y:split,side}:undefined,
        sharedStem:isExtra?undefined:{from:junction,to:fork}});
      if(showMarker)marked=true;
    }
  }
  return {routes,segments:best.all};
}

export function progressiveRoutes(boxes,edges,prior,intersects,flags){
  const byId=new Map(boxes.map(b=>[b.id,b])),selected=new Map();
  for(const pair of candidates(edges,byId,flags)){
    const grouped=new Set([...pair.small.links,...pair.large.links]);
    if([...grouped].some(e=>selected.has(e)))continue;
    const straight=new Set();
    for(const e of edges){
      if(grouped.has(e))continue;
      const a=byId.get(e.source),b=byId.get(e.target);
      if(a&&b&&e.autoPorts&&!e.returnLink&&bottom(a)<b.y&&middle(a)===middle(b))straight.add(a.id);
    }
    const plan=geometry(pair,boxes,prior,intersects,straight);
    if(!plan||!exactPaths(plan.routes))continue;
    for(const [e,route] of plan.routes)selected.set(e,{...e,data:{...e.data,route}});
    for(const [a,b] of plan.segments)prior.push([a,b,null,null,true]);
  }
  return selected;
}
