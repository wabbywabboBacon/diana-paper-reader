// A fork has exactly one source, a join exactly one destination. Never
// combine two stars through an intermediate segment: that could introduce
// paths between endpoints that have no scientific link.
function candidates(edges, byId, direction, flags) {
  const buckets = new Map();
  for (const e of edges) {
    const style=e.branchStyle ?? flags(e).branchStyle;
    if (!style) continue;
    const a = byId.get(e.source), b = byId.get(e.target);
    if (!a || !b) continue;
    const axes = (e.axis || direction)==='RIGHT' ? [0,1] : [1,0];
    for (const axis of axes) {
      const gap = start(b,axis) - end(a,axis);
      if (gap < 42) continue;
      for (const join of [false,true]) {
        const anchor = join ? b : a, peer = join ? a : b;
        const key = JSON.stringify([anchor.id, join, axis, style]);
        if (!buckets.has(key)) buckets.set(key, {anchor,join,axis,items:[]});
        buckets.get(key).items.push({e,peer});
      }
    }
  }
  const groups=[];
  for(const {anchor,join,axis,items} of buckets.values()) {
    // Group peers on a common physical rank, allowing unequal heights.
    const sorted = items.sort((a,b)=>start(a.peer,axis)-start(b.peer,axis));
    let batch=[],limit=-Infinity;
    function flush(){
      if(batch.length>1){
        const positions=batch.map(({peer})=>mid(peer,1-axis));
        groups.push({anchor,join,axis,batch,span:Math.max(...positions)-Math.min(...positions)});
      }
    }
    for(const item of sorted){
      if(start(item.peer,axis)>=limit){flush();batch=[];limit=Infinity;}
      batch.push(item);
      limit=Math.min(limit,end(item.peer,axis));
    }
    flush();
  }
  // If both a fork and a join fit, prefer the closer siblings. This
  // avoids a crossbar spanning the whole row to serve its two extremes.
  return groups.sort((a,b)=>b.batch.length-a.batch.length || a.span-b.span || Number(a.join)-Number(b.join));
}

const start=(b,i)=>i?b.y:b.x;
const end=(b,i)=>start(b,i)+(i?b.height:b.width);
const mid=(b,i)=>(start(b,i)+end(b,i))/2;
function contains(box,item) {
  return box.members && (item.members ? item.members.every(id=>box.members.includes(id)) : box.members.includes(item.id));
}

function laneConflict([a,b], [c,d]) {
  const i = a[0]===b[0]?1:0;
  if (c[1-i]!==d[1-i]) return false;
  return Math.abs(a[1-i]-c[1-i])<13 &&
    Math.max(Math.min(a[i],b[i]),Math.min(c[i],d[i])) <
    Math.min(Math.max(a[i],b[i]),Math.max(c[i],d[i]))+4;
}

// Find complete rectangles of equal, directed links between facing ranks.
// Two brackets joined by a stem encode exactly S × T. No other pair may
// enter that stem. Rotate the construction for horizontal family columns.
export function pairedRanks(boxes,edges,prior,intersects,flags) {
  const byId=new Map(boxes.map(b=>[b.id,b])),accepted=new Map();
  const line=points=>'M '+points.map(p=>p.join(' ')).join(' L ');
  const directions=[['right','left'],['bottom','top']];
  const span=list=>[Math.min(...list),Math.max(...list)];
  for(const d of [1,0]){
    const across=1-d,point=(v,x)=>d?[x,v]:[v,x];
    const columns=new Map();
    for(const e of edges){
      const type=e.branchStyle??flags(e).branchStyle;
      if(!type||accepted.has(e)||!e.autoPorts||e.returnLink||type.includes('|')||type==='Reference')continue;
      const s=byId.get(e.source),t=byId.get(e.target);
      if(!s||!t||start(t,d)-end(s,d)<54)continue;
      // Multi-level block inputs have separate checks in sharedInputs.
      if(s.members||t.members)continue;
      const key=JSON.stringify([type,start(s,d),start(t,d)]);
      if(!columns.has(key))columns.set(key,new Map());
      const targets=columns.get(key);
      if(!targets.has(e.target))targets.set(e.target,[]);
      targets.get(e.target).push(e);
    }
    for(const targets of columns.values()){
      const groups=new Map();
      for(const [id,links] of targets){
        if(links.length<2)continue;
        const ids=links.map(e=>e.source).sort();
        if(new Set(ids).size!==links.length)continue;
        const key=JSON.stringify(ids);
        if(!groups.has(key))groups.set(key,{from:ids.map(id=>byId.get(id)),to:[],links:[]});
        const g=groups.get(key);
        g.to.push(byId.get(id));g.links.push(...links);
      }
      for(const {from,to,links} of groups.values()){
        if(to.length<2)continue;
        const front=Math.max(...from.map(b=>end(b,d))),back=Math.min(...to.map(b=>start(b,d)));
        const step=(back-front)/3,a=front+step,b=back-step;
        const sourceSpan=span(from.map(v=>mid(v,across))),targetSpan=span(to.map(v=>mid(v,across)));
        const low=Math.max(sourceSpan[0],targetSpan[0]),high=Math.min(sourceSpan[1],targetSpan[1]);
        const center=(low+high)/2,join=point(a,center),split=point(b,center);
        const bar=(v,[l,r])=>[point(v,Math.min(center,l)),point(v,Math.max(center,r))];
        const arm=s=>[point(end(s,d),mid(s,across)),point(a,mid(s,across))];
        const leaf=t=>[point(b,mid(t,across)),point(start(t,d),mid(t,across))];
        const core=[...from.map(arm),bar(a,sourceSpan),[join,split],bar(b,targetSpan)];
        const segments=[...core,...to.map(leaf)];
        const obstacles=boxes.flatMap(v=>{
          if([...from,...to].includes(v))return [];
          if([...from,...to].some(p=>contains(v,p)))return v.heading?[v.heading]:[];
          return [{x:v.x-10,y:v.y-10,width:v.width+20,height:v.height+20}];
        });
        if(segments.some(([p,q])=>obstacles.some(v=>intersects(p,q,v))||
          prior.some(([u,v])=>intersects(p,q,{x:Math.min(u[0],v[0])-10,y:Math.min(u[1],v[1])-10,
            width:Math.abs(u[0]-v[0])+20,height:Math.abs(u[1]-v[1])+20}))))continue;
        const bundle=links.map(e=>e.id),marker={x:join[0],y:join[1]};
        let first=true;
        for(const e of links){
          const s=byId.get(e.source),t=byId.get(e.target),tail=leaf(t);
          const points=[...arm(s),join,split,...tail].filter((p,i,arr)=>!i||p[0]!==arr[i-1][0]||p[1]!==arr[i-1][1]);
          const showArrow=s===from[0],showMarker=showArrow&&first;
          const paint=showArrow?(showMarker?core.map(line).join(' ')+' ':'')+line(tail):'';
          const route={points,curveSamples:points,path:line(points),marker,paint,showArrow,showMarker,bundle,
            sourceSide:directions[d][0],targetSide:directions[d][1],blocked:false,
            junctions:showMarker?[{x:split[0],y:split[1]}]:[]};
          if(showMarker)first=false;
          accepted.set(e,{...e,data:{...e.data,route}});
        }
        for(const [p,q] of segments)prior.push([p,q,null,null,true]);
      }
    }
  }
  return accepted;
}

export function planFans(boxes, edges, direction, prior, intersects, flags, stems) {
  const byId=new Map(boxes.map(b=>[b.id,b]));
  const used=new Set(), result=[];
  for(const {anchor,axis,join,batch} of candidates(edges,byId,direction,flags)){
    const items=batch.filter(item=>!used.has(item.e));
    if(items.length<2 || new Set(items.map(i=>i.peer.id)).size!==items.length) continue;
    const cross=1-axis;
    const point=(along,across)=>axis?[across,along]:[along,across];
    const peers=items.map(i=>i.peer);
    const front=join?start(anchor,axis):end(anchor,axis);
    const far=join?Math.max(...peers.map(b=>end(b,axis))):Math.min(...peers.map(b=>start(b,axis)));
    const obstacles=boxes.filter(b=>![anchor,...peers].some(p=>p===b||contains(b,p)||contains(p,b)))
      .map(b=>({x:b.x-10,y:b.y-10,width:b.width+20,height:b.height+20}));
    for(const b of boxes){
      if(b.heading&&[anchor,...peers].some(p=>b!==p&&contains(b,p)))obstacles.push(b.heading);
    }
    const center=mid(anchor,cross);
    let best;
    // Slide the trunk or peer ports if a previously reserved line is near.
    const offsets=[0,24,-24,48,-48];
    const ports=peers.map(b=>{
      const entrance=join?end(b,axis):start(b,axis);
      return offsets.map(offset=>mid(b,cross)+offset)
        .filter(v=>v>start(b,cross)+10&&v<end(b,cross)-10)
        .map(v=>point(entrance,v));
    });
    for(const fraction of [.5,.32,.68,.2,.8]){
      const lane=front+(far-front)*fraction;
      if(Math.min(Math.abs(lane-front),Math.abs(far-lane))<16)continue;
      const free=(a,b)=>!obstacles.some(box=>intersects(a,b,box))&&!prior.some(seg=>laneConflict([a,b],seg));
      const ends=ports.map(options=>options.find(p=>free(p,point(lane,p[cross]))));
      if(ends.some(p=>!p))continue;
      for(const offset of offsets){
        const trunk=center+offset;
        if(trunk<start(anchor,cross)+10||trunk>end(anchor,cross)-10)continue;
        const root=point(front,trunk),fork=point(lane,trunk);
        const xs=[trunk,...ends.map(p=>p[cross])];
        const left=point(lane,Math.min(...xs)), right=point(lane,Math.max(...xs));
        // A direct input can continue through a fork from the same source.
        // Stop before the first join so no other input can enter the fork.
        const stem=!join&&axis===1&&(items[0].e.branchStyle??flags(items[0].e).branchStyle)==='Process'
          && stems.find(s=>s.source===anchor.id && !s.split && s.x===trunk && s.top===front && lane<s.limit-14);
        if((!stem&&!free(root,fork))||!free(left,right))continue;
        const arms=ends.map(p=>[point(lane,p[cross]),p]);
        const segments=[[root,fork],[left,right],...arms];
        const collisions=segments.reduce((count,[a,b])=>count+prior.filter(([u,v])=>{
          const i=a[0]===b[0]?0:1;
          return u[i]!==v[i]&&Math.min(u[i],v[i])<=a[i]&&Math.max(u[i],v[i])>=a[i]&&
            Math.min(a[1-i],b[1-i])<=u[1-i]&&Math.max(a[1-i],b[1-i])>=u[1-i];
        }).length,0);
        const score=collisions*200+Math.abs(fraction-.5)*60+Math.abs(offset);
        if(!best||score<best.score)best={root,fork,left,right,arms,segments,score,stem};
      }
      if(best?.score===0)break;
    }
    if(!best)continue;
    const {root,fork,left,right,arms,segments,stem}=best;
    if(stem)stem.split=fork;
    const side=axis?['bottom','top']:['right','left'];
    const legs=items.map(({e},i)=>{
      const [bend,leaf]=arms[i];
      const points=leaf[cross]===root[cross]?[root,leaf]:[root,fork,bend,leaf];
      return {e,points:join?points.reverse():points,sourceSide:side[0],targetSide:side[1]};
    });
    for(const {e} of items)used.add(e);
    for(const [a,b] of segments)prior.push([a,b,join?null:anchor.id,join?anchor.id:null,true]);
    // Draw each arm exactly once. The last segment of a painted path
    // determines its arrowhead, so only incoming legs of joins omit it.
    const line=(a,b)=>'M '+a.join(' ')+' L '+b.join(' ');
    const bar=line(left,right);
    const marker={x:fork[0],y:fork[1]};
    for(const [i,leg] of legs.entries()){
      const [a,b]=arms[i];
      leg.paint=join ? line(b,a)+(i===0?' '+bar+' '+line(fork,root):'') :
        (i===0?line(root,fork)+' '+bar+' ':'')+line(a,b);
    }
    result.push({legs,marker,join});
  }
  return result;
}
