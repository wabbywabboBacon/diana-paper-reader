// Independent paper-map links. Choose the attachment points and the route
// together, before committing the graph search to a pair of fixed ports.
const pad = 14;
const lower = (box,axis) => axis ? box.y : box.x;
const upper = (box,axis) => axis ? box.y+box.height : box.x+box.width;
const side = (axis,sign) => axis ? (sign>0?'bottom':'top') : (sign>0?'right':'left');
const face = (box,axis,sign) => sign>0 ? upper(box,axis) : lower(box,axis);
const point = (axis,a,b) => axis ? [b,a] : [a,b];
const middle = (a,b) => (a+b)/2;

// Edges can meet only at planned junctions. A proper transverse crossing
// is possible, but touching an unrelated corner would suggest a T junction.
function segmentCrossings(a,b,boxes,prior) {
  const axis = a[1]===b[1] ? 0 : 1, other = 1-axis;
  const lo = Math.min(a[axis],b[axis]), hi = Math.max(a[axis],b[axis]), line = a[other];
  if (hi-lo < pad) return Infinity;
  for (const box of boxes) {
    if (line > lower(box,other)-pad && line < upper(box,other)+pad &&
        hi > lower(box,axis)-pad && lo < upper(box,axis)+pad) return Infinity;
  }
  let hits;
  for (const [u,v] of prior) {
    if (u[other]===v[other]) {
      if (Math.abs(line-u[other])<pad && hi>=Math.min(u[axis],v[axis]) &&
          lo<=Math.max(u[axis],v[axis])) return Infinity;
    } else if (u[axis]>=lo && u[axis]<=hi &&
        line>=Math.min(u[other],v[other]) && line<=Math.max(u[other],v[other])) {
      if (Math.min(u[axis]-lo,hi-u[axis],Math.abs(line-u[other]),Math.abs(line-v[other]))<6) return Infinity;
      // A shared stem may be recorded once for each of its members.
      (hits ??= new Set()).add(u[axis]);
    }
  }
  return hits?.size ?? 0;
}

export function simpleRoute(s,t,obstacles,prior,e) {
  if (!e.autoPorts || e.returnLink || e.sharedArm || s.id===t.id) return null;
  if (s.x<t.x+t.width && t.x<s.x+s.width && s.y<t.y+t.height && t.y<s.y+s.height) return null;
  const boxes = obstacles.filter(b=>b.id!==s.id && b.id!==t.id);
  const axes = e.axis==='RIGHT' ? [0,1] : [1,0];
  const center = (box,axis) => middle(lower(box,axis),upper(box,axis));
  const sign = axis => center(t,axis)>=center(s,axis) ? 1 : -1;
  const inset = (box,axis) => Math.min(16,(upper(box,axis)-lower(box,axis))/4);
  const range = (box,axis) => [lower(box,axis)+inset(box,axis),upper(box,axis)-inset(box,axis)];
  const reference=e.branchStyle==='Reference';
  const spacing=reference?40:pad;
  // A clear channel can begin at an obstacle edge or beside a previous route.
  const cuts = [0,1].map(axis=>new Set([
    ...boxes.flatMap(box=>[lower(box,axis)-pad,upper(box,axis)+pad]),
    ...prior.flatMap(([p,q])=>[p[axis]-spacing,p[axis]+spacing,q[axis]-spacing,q[axis]+spacing])
  ]));
  function lanes(axis,lo,hi) {
    if (lo>hi) return [];
    const mid=middle(lo,hi);
    return [...new Set([mid,lo,hi,...[...cuts[axis]].filter(v=>v>lo&&v<hi)])]
      .sort((a,b)=>Math.abs(a-mid)-Math.abs(b-mid));
  }
  // Limit outside excursions relative to the clear distance between boxes.
  // Also bound total length: going around a very wide card can be costly
  // even if the lane itself is only a few pixels beyond its edge.
  const gap = a => Math.max(0,lower(t,a)-upper(s,a),lower(s,a)-upper(t,a));
  const distance=gap(0)+gap(1);
  const reach=Math.max(64,Math.min(480,distance*.45));
  const outsideLimit=distance+2*reach+32;
  let best=null, crossings=Infinity, score=Infinity;
  function consider(points,sourceSide,targetSide,shift,limit=Infinity,perimeter=false) {
    // A side reference must not frame the entire paper like a feedback loop.
    // For a lower destination keep it in the band between the two ranks.
    if(reference&&!perimeter&&s.y+s.height<t.y&&
        points.some(([,y])=>y<s.y||y>t.y+t.height))return;
    let hits=0, length=0;
    for (let i=1;i<points.length;i++) {
      const a=points[i-1],b=points[i];
      length+=Math.abs(a[0]-b[0])+Math.abs(a[1]-b[1]);
      if (length>limit) return;
      hits+=segmentCrossings(a,b,boxes,prior);
      if (!Number.isFinite(hits) || hits>crossings) return;
    }
    // Compare actual intersections before bends, then length and port shift.
    const next=length+shift*.32;
    if (hits===crossings && (points.length>best.points.length ||
        (points.length===best.points.length && next>=score))) return;
    best={points,sourceSide,targetSide};
    crossings=hits;
    score=next;
  }
  for (const a of axes) {
    const b=1-a, dir=sign(a), start=face(s,a,dir), end=face(t,a,-dir);
    if ((end-start)*dir<pad) continue;
    const [sl,sh]=range(s,b),[tl,th]=range(t,b);
    const low=Math.max(sl,tl), high=Math.min(sh,th);
    for (const lane of lanes(b,low,high)) {
      consider([point(a,start,lane),point(a,end,lane)],side(a,dir),side(a,-dir),Math.abs(lane-middle(low,high)));
    }
  }
  if (!crossings) return best;

  const ports = (box,axis) => lanes(axis,...range(box,axis));
  for (const a of axes) {
    const b=1-a, da=sign(a), db=sign(b), start=face(s,a,da), end=face(t,b,-db);
    const source=ports(s,b).filter(y=>(end-y)*db>=pad);
    const target=ports(t,a).filter(x=>(x-start)*da>=pad);
    for (const y of source) for (const x of target) {
      consider([point(a,start,y),point(a,x,y),point(a,x,end)],side(a,da),side(b,-db),
        Math.abs(y-center(s,b))+Math.abs(x-center(t,a))+(a===axes[0]?0:pad));
    }
  }
  if (!crossings) return best;

  // Test a crossbar between facing ports or a bypass on the same side.
  // Keep both extremes even in dense diagrams with many interior cuts.
  const sample=(values,n)=>values.length<=n ? values :
    [...new Set([...values.slice(0,n-2),Math.min(...values),Math.max(...values)])];
  for (const a of axes) {
    const b=1-a;
    const from=sample(ports(s,b),8),to=sample(ports(t,b),8);
    for (const [out,into] of [[sign(a),-sign(a)],[-1,-1],[1,1]]) {
      const start=face(s,a,out), end=face(t,a,into);
      let low=Math.min(start,end)+pad, high=Math.max(start,end)-pad;
      if (out===into) {
        if (upper(s,b)>lower(t,b) && upper(t,b)>lower(s,b)) continue;
        const limit=out>0 ? Math.max(start,end) : Math.min(start,end);
        low=limit+(out>0?pad:-reach); high=limit+(out>0?reach:-pad);
      } else if ((end-start)*out<2*pad) continue;
      for (const lane of sample(lanes(a,low,high),16)) {
        for (const y of from) for (const z of to) {
          if ((out===into && (z-y)*sign(b)<pad) || Math.abs(z-y)<pad) continue;
          consider([point(a,start,y),point(a,lane,y),point(a,lane,z),point(a,end,z)],
            side(a,out),side(a,into),Math.abs(y-center(s,b))+Math.abs(z-center(t,b))+Math.abs(lane-middle(low,high))*.15,
            out===into ? outsideLimit : Infinity);
        }
      }
    }
  }
  // Opposite diagonals of a four-card layout can force a crossing for
  // every two-bend route. Try the two outer corners of that rectangle.
  if (best && crossings && gap(0)>0 && gap(1)>0) for (const a of axes) {
    const b=1-a, out=-sign(a), into=sign(b);
    const start=face(s,a,out),end=face(t,b,into);
    const outside=(axis,edge,dir)=>lanes(axis,edge+(dir>0?pad:-reach),edge+(dir>0?reach:-pad))
      .sort((x,y)=>Math.abs(x-edge)-Math.abs(y-edge)).slice(0,6);
    const xs=outside(a,start,out),ys=outside(b,end,into);
    const from=sample(ports(s,b),4),to=sample(ports(t,a),4);
    for (const x of xs) for (const y of ys) for (const u of from) for (const v of to) {
      consider([point(a,start,u),point(a,x,u),point(a,x,y),point(a,v,y),point(a,v,end)],
        side(a,out),side(b,into),Math.abs(u-center(s,b))+Math.abs(v-center(t,a)),outsideLimit);
    }
  }
  // A resource beside the first rank can reach a later, interior column
  // along the outside of the last rank. Try this only to remove crossings.
  // Test the complete path against all boxes and previously painted lines.
  if(reference&&crossings&&upper(s,1)<t.y){
    const band=[s,t,...boxes.filter(b=>b.y<=upper(t,1)&&upper(b,1)>=s.y)];
    const bottom=Math.max(...band.map(b=>upper(b,1)));
    if(bottom-upper(t,1)<=reach)for(const x of sample(ports(s,0),8)){
      const y=bottom+spacing,end=center(t,0);
      consider([[x,upper(s,1)],[x,y],[end,y],[end,upper(t,1)]],
        'bottom','bottom',Math.abs(x-center(s,0)),Infinity,true);
    }
    for(const dir of [-1,1]){
      const far=dir*Math.max(...band.map(b=>dir*face(b,0,dir)));
      if(Math.abs(far-face(s,0,dir))>reach||bottom-upper(t,1)>reach)continue;
      for(const offset of [spacing,spacing*2]){
        const x=far+dir*offset,y=bottom+offset;
        const start=center(s,1),end=center(t,0);
        consider([[face(s,0,dir),start],[x,start],[x,y],[end,y],[end,upper(t,1)]],
          side(0,dir),'bottom',0,Infinity,true);
      }
    }
  }
  return best;
}
