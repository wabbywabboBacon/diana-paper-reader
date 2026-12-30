// A downstream check with no further steps may sit alongside its subject.
// Only use free space in the same section. A single continuing branch stays
// below. Declared order and displayed arrows are different inputs here.
export function flankChecks(rows,targets,edges,links,part) {
  const roots=rows.flatMap(r=>r.all);
  const owner=new Map(roots.flatMap(b=>[b.id,...b.cardIds].map(id=>[id,b.id])));
  const external=edges.map(e=>({from:owner.get(e.source),to:owner.get(e.target),
    types:e.members?.map(m=>m.v2?.type)||[]})).filter(e=>e.from&&e.to&&e.from!==e.to);
  const incident=(id,list)=>list.filter(e=>e.from===id||e.to===id);
  for(let i=0;i+1<rows.length;i++) {
    const current=rows[i],next=rows[i+1];
    if(current.all.length!==1 || next.side.length || next.items.length<2)continue;
    const hub=current.items[0],p=targets.get(hub.id);
    if(next.items.some(b=>part(b.id)!==part(hub.id)))continue;
    const leaves=[],rest=[];
    for(const b of next.items) {
      const touching=incident(b.id,external);
      const distinct=links.every(e=>e.source!==b.id&&e.target!==b.id||
        (e.source===hub.id||e.target===hub.id)&&!e.process);
      const candidate=b.cardIds.length===1 && b.height<=hub.height && distinct &&
        touching.length===1 && [touching[0].from,touching[0].to].includes(hub.id) &&
        touching[0].types.length && touching[0].types.every(t=>t==='Motivates'||t==='Supports');
      if(candidate)leaves.push({b,out:touching[0].from===hub.id});
      else rest.push(b);
    }
    if(!leaves.length||leaves.length>2||rest.length!==1)continue;
    const trunk=rest[0];
    if(!incident(trunk.id,external).some(e=>e.from===hub.id&&e.types.includes('Process')))continue;
    const proposal=new Map();
    leaves.sort((a,b)=>Number(b.out)-Number(a.out));
    for(const [j,{b,out}] of leaves.entries()){
      const left=leaves.length===1?out:j===0;
      proposal.set(b.id,{x:left?p.x-b.width-112:p.x+hub.width+112,
        y:p.y+(hub.height-b.height)/2+Math.min(36,(hub.height-b.height)/2)});
    }
    proposal.set(trunk.id,{x:p.x+(hub.width-trunk.width)/2,y:targets.get(trunk.id).y});
    const at=b=>proposal.get(b.id)||targets.get(b.id);
    const clashes=next.items.some(b=>roots.some(q=>q!==b&&
      at(q).x<at(b).x+b.width+40&&at(b).x<at(q).x+q.width+40&&
      at(q).y<at(b).y+b.height+40&&at(b).y<at(q).y+q.height+40));
    if(!clashes)for(const [id,pos] of proposal)targets.set(id,pos);
  }
}

// For one piece of evidence supporting several stacked findings, share the
// vertical segment. Retain exact endpoints, one arrowhead per finding.
export function supportFans(boxes,edges,prior,intersects) {
  const byId=new Map(boxes.map(b=>[b.id,b])),groups=new Map(),fans=[];
  for(const e of edges)if(e.supportOnly&&e.autoPorts) {
    if(!groups.has(e.source))groups.set(e.source,[]);
    groups.get(e.source).push(e);
  }
  for(const [id,es] of groups){
    const src=byId.get(id),ts=es.map(e=>byId.get(e.target));
    if(!src||src.members||es.length<2||ts.some(t=>!t||t.members||t.y+t.height+40>src.y))continue;
    const family=boxes.find(q=>q.members&&!q.members.includes(id)&&ts.every(t=>q.members.includes(t.id)));
    if(!family||!boxes.some(q=>q.members?.includes(id)))continue;
    const topDown=ts.slice().sort((a,b)=>a.y-b.y);
    if(topDown.some((b,i)=>i&&topDown[i-1].y+topDown[i-1].height+20>b.y))continue;
    const aligned=[src,...ts];
    if(Math.max(...aligned.map(b=>b.x))>Math.min(...aligned.map(b=>b.x+b.width))-30)continue;
    const obstacles=boxes.flatMap(b=>aligned.includes(b)?[]:
      b.members?.some(m=>aligned.some(a=>a.id===m))?(b.heading?[b.heading]:[]):[b]);
    const sy=src.y+Math.min(56,src.height*.32);
    const level=t=>t.y+t.height*.65;
    const options=[];
    for(const sign of [-1,1]){
      const side=sign===-1?'left':'right',port=b=>sign===-1?b.x:b.x+b.width;
      const x=sign*Math.max(...aligned.map(b=>sign*port(b)))+sign*15;
      const pts=[[port(src),sy],[x,sy],[x,level(topDown[0])]];
      const arms=topDown.map(t=>[[x,level(t)],[port(t),level(t)]]);
      const segments=[[pts[0],pts[1]],[pts[1],pts[2]],...arms];
      if(segments.some(([a,b])=>obstacles.some(o=>intersects(a,b,{...o,x:o.x-4,y:o.y-4,width:o.width+8,height:o.height+8}))||
        prior.some(([p,q])=>intersects(a,b,{x:Math.min(p[0],q[0])-10,y:Math.min(p[1],q[1])-10,
          width:Math.abs(p[0]-q[0])+20,height:Math.abs(p[1]-q[1])+20}))))continue;
      const legs=topDown.map((t,j)=>{
        const points=[pts[0],pts[1],...arms[j]];
        const paint='M '+(j===0?points:arms[j]).map(p=>p.join(' ')).join(' L ');
        return {e:es[ts.indexOf(t)],points,paint,sourceSide:side,targetSide:side};
      });
      const cost=aligned.reduce((v,t)=>v+Math.abs(port(t)-x),0);
      options.push({legs,segments,cost,marker:{x,y:level(topDown.at(-1))}});
    }
    const best=options.sort((a,b)=>a.cost-b.cost)[0];
    if(!best)continue;
    for(const [a,b] of best.segments)prior.push([a,b,id,null,true]);
    fans.push(best);
  }
  return fans;
}

// A process moving back through the same two groups can use the opposite
// inside margin. Reject a candidate that touches a header or an existing line.
export function oppositeMargin(s,t,obstacles,prior,fans,boxes,intersects) {
  if (s.members||t.members||s.y+s.height+48>t.y)return null;
  const fan=fans.find(f=>f.legs.some(l=>l.e.target===s.id)&&
    boxes.some(b=>b.members?.includes(t.id)&&b.members.includes(f.legs[0].e.source)));
  if(!fan)return null;
  const right=fan.legs[0].sourceSide==='left',side=right?'right':'left';
  const port=b=>right?b.x+b.width:b.x;
  const sx=port(s),tx=port(t),x=right?Math.max(sx,tx)+15:Math.min(sx,tx)-15;
  const y=s.y+s.height-40,z=t.y+40;
  const points=[[sx,y],[x,y],[x,z],[tx,z]];
  for(let i=1;i<points.length;i++){
    const a=points[i-1],b=points[i];
    if(obstacles.some(o=>o!==s&&o!==t&&intersects(a,b,{x:o.x-5,y:o.y-5,width:o.width+10,height:o.height+10}))||
       prior.some(([p,q])=>intersects(a,b,{x:Math.min(p[0],q[0])-8,y:Math.min(p[1],q[1])-8,
          width:Math.abs(p[0]-q[0])+16,height:Math.abs(p[1]-q[1])+16})))return null;
  }
  return {points,sourceSide:side,targetSide:side};
}
