function segmentIntersectsBox(a, b, box) {
  const { x, y, width, height } = box, eps = 1e-7;
  if (a[0] === b[0]) return a[0] > x + eps && a[0] < x + width - eps && Math.max(a[1], b[1]) > y + eps && Math.min(a[1], b[1]) < y + height - eps;
  if (a[1] === b[1]) return a[1] > y + eps && a[1] < y + height - eps && Math.max(a[0], b[0]) > x + eps && Math.min(a[0], b[0]) < x + width - eps;
  return false;
}
// Flatten cubic segments to short chords for collision checks and marker placement.
function cubicPoint(c, t) {
  const u = 1 - t;
  return [0, 1].map(i => u*u*u*c[0][i] + 3*u*u*t*c[1][i] + 3*u*t*t*c[2][i] + t*t*t*c[3][i]);
}
function samplesFor(curves) {
  const result = [curves[0][0]];
  for (const c of curves) {
    const length = [1,2,3].reduce((n,i) => n + Math.hypot(c[i][0]-c[i-1][0],c[i][1]-c[i-1][1]),0);
    const steps = Math.max(1, Math.ceil(length / 0.5));
    for (let i=1;i<=steps;i++) result.push(cubicPoint(c,i/steps));
  }
  return result;
}
// Liang-Barsky clipping against a slightly inset interior: touching borders is allowed.
function chordHitsBox(a,b,box) {
  const eps=1e-5, left=box.x+eps, right=box.x+box.width-eps, top=box.y+eps, bottom=box.y+box.height-eps;
  const dx=b[0]-a[0],dy=b[1]-a[1]; let lo=0,hi=1;
  for (const [p,q] of [[-dx,a[0]-left],[dx,right-a[0]],[-dy,a[1]-top],[dy,bottom-a[1]]]) {
    if (p===0) { if(q<0) return false; continue; }
    const r=q/p; if(p<0) lo=Math.max(lo,r); else hi=Math.min(hi,r);
    if(lo>hi) return false;
  }
  return true;
}
function safeCurve(curves, boxes) {
  const samples=samplesFor(curves);
  return {samples, safe: !samples.some((p,i)=>i && boxes.some(b=>chordHitsBox(samples[i-1],p,b)))};
}
function fitCurve(points, boxes, down, laneOffset = 0, forcePolyline = false) {
  const start=points[0], end=points.at(-1), delta=down?end[1]-start[1]:end[0]-start[0];
  const handle=Math.max(30,Math.abs(delta)*0.45);
  const direct=[[start,down?[start[0],start[1]+handle]:[start[0]+handle,start[1]],down?[end[0],end[1]-handle]:[end[0]-handle,end[1]],end]];
  let curves=direct;
  if (laneOffset) {
    const mid=[(start[0]+end[0])/2+(down?laneOffset:0),(start[1]+end[1])/2+(down?0:laneOffset)];
    const tangent=[(end[0]-start[0])/6,(end[1]-start[1])/6];
    curves=[[start,direct[0][1],[mid[0]-tangent[0],mid[1]-tangent[1]],mid],
      [mid,[mid[0]+tangent[0],mid[1]+tangent[1]],direct[0][2],end]];
  }
  let checked=safeCurve(curves,boxes);
  if (!checked.safe || forcePolyline) {
    for (const radius of [12,6,0]) {
      curves=[]; let current=start;
      for(let i=1;i<points.length-1;i++) {
        const a=points[i-1],b=points[i],c=points[i+1];
        const l=Math.hypot(b[0]-a[0],b[1]-a[1]),m=Math.hypot(c[0]-b[0],c[1]-b[1]);
        const r=Math.min(radius,l/2,m/2); if(!l||!m) continue;
        const u=[(b[0]-a[0])/l,(b[1]-a[1])/l],v=[(c[0]-b[0])/m,(c[1]-b[1])/m];
        const entry=[b[0]-u[0]*r,b[1]-u[1]*r], exit=[b[0]+v[0]*r,b[1]+v[1]*r];
        curves.push([current,current,entry,entry]);
        if(r) curves.push([entry,[entry[0]+u[0]*r*.55,entry[1]+u[1]*r*.55],[exit[0]-v[0]*r*.55,exit[1]-v[1]*r*.55],exit]);
        current=exit;
      }
      curves.push([current,current,end,end]); checked=safeCurve(curves,boxes);
      if(checked.safe) break;
    }
  }
  const path=`M ${start[0]} ${start[1]} `+curves.map(c=>`C ${c[1][0]} ${c[1][1]} ${c[2][0]} ${c[2][1]} ${c[3][0]} ${c[3][1]}`).join(' ');
  const samples=checked.samples, lengths=samples.slice(1).map((p,i)=>Math.hypot(p[0]-samples[i][0],p[1]-samples[i][1]));
  let half=lengths.reduce((a,b)=>a+b,0)/2, marker={x:start[0],y:start[1]};
  for(let i=0;i<lengths.length;i++){ if(half<=lengths[i]){let f=lengths[i]?half/lengths[i]:0;marker={x:samples[i][0]+f*(samples[i+1][0]-samples[i][0]),y:samples[i][1]+f*(samples[i+1][1]-samples[i][1])};break} half-=lengths[i]; }
  return {path,curveSamples:samples,marker,safe:checked.safe};
}
class Heap {
  constructor() {
    this.a = [];
  }
  push(v) {
    let a = this.a, i = a.length;
    a.push(v);
    while (i) {
      let p = i - 1 >> 1;
      if (a[p].cost <= v.cost) break;
      a[i] = a[p];
      i = p;
    }
    a[i] = v;
  }
  pop() {
    let a = this.a, r = a[0], v = a.pop();
    if (a.length) {
      let i = 0;
      while (2 * i + 1 < a.length) {
        let c = 2 * i + 1;
        if (c + 1 < a.length && a[c + 1].cost < a[c].cost) c++;
        if (a[c].cost >= v.cost) break;
        a[i] = a[c];
        i = c;
      }
      a[i] = v;
    }
    return r;
  }
}
function routeEdges(nodes, edges, direction = "RIGHT") {
  const boxes = nodes.map((n) => ({ id: n.id, members:n.members||n.data?.block?.cardIds, x: n.position.x, y: n.position.y, width: n.measured?.width || n.width || 330, height: n.measured?.height || n.height || 300 })), byId = new Map(boxes.map((b) => [b.id, b])), prior = [];
  const pairCounts = new Map(), pairUsed = new Map();
  const laneGap=24;
  const contains=(outer,inner)=>outer.members&&inner.id!==outer.id&&(inner.members?inner.members.every(id=>outer.members.includes(id)):outer.members.includes(inner.id));
  const commonFor=(s,t)=>boxes.filter(q=>contains(q,s)&&contains(q,t)).sort((a,b)=>a.width*a.height-b.width*b.height)[0];
  const returnPlans=new Map(),reserved=[];
  const span=e=>{const s=byId.get(e.source),t=byId.get(e.target);return s&&t?Math.abs(s.x+s.width/2-t.x-t.width/2)+Math.abs(s.y+s.height/2-t.y-t.height/2):0};
  // Short returns take the inner lane. Longer overlapping intervals get their
  // own outer lane; disjoint intervals can reuse the same space.
  for(const e of edges.filter(e=>e.returnLink&&e.autoPorts).sort((a,b)=>span(a)-span(b)||a.id.localeCompare(b.id))){
    const s=byId.get(e.source),t=byId.get(e.target);if(!s||!t)continue;
    const common=commonFor(s,t),boundary=common||{x:Math.min(s.x,t.x),y:Math.min(s.y,t.y),width:Math.max(s.x+s.width,t.x+t.width)-Math.min(s.x,t.x),height:Math.max(s.y+s.height,t.y+t.height)-Math.min(s.y,t.y)};
    const candidates=[['left',boundary.x-40],['right',boundary.x+boundary.width+40],['top',boundary.y-40],['bottom',boundary.y+boundary.height+40]].map(([side,coordinate])=>{
      const vertical=side==='left'||side==='right',axis=vertical?0:1,tangent=1-axis;
      const centers=[s,t].map(q=>[q.x+q.width/2,q.y+q.height/2]),interval=centers.map(p=>p[tangent]).sort((a,b)=>a-b);
      const sign=side==='left'||side==='top'?-1:1;
      const obstacles=boxes.filter(q=>q.id!==s.id&&q.id!==t.id&&![s,t].some(endpoint=>contains(q,endpoint)||contains(endpoint,q))).map(q=>({...q,x:q.x-14,y:q.y-14,width:q.width+28,height:q.height+28}));
      // A reserved perimeter must itself be clear, not run through a neighboring
      // block. Move outward past blocking boxes before choosing the cheapest side.
      while(true){
        const ends=centers.map(p=>p.map((v,i)=>i===axis?coordinate:v));
        const hits=obstacles.filter(q=>segmentIntersectsBox(ends[0],ends[1],q));
        const crowded=reserved.some(p=>p.axis===axis&&Math.abs(p.coordinate-coordinate)<laneGap&&p.interval[0]<interval[1]&&interval[0]<p.interval[1]);
        if(!hits.length&&!crowded)break;
        coordinate=hits.length?(sign<0?Math.min(...hits.map(q=>axis===0?q.x:q.y))-laneGap:Math.max(...hits.map(q=>axis===0?q.x+q.width:q.y+q.height))+laneGap):coordinate+sign*laneGap;
      }
      const score=Math.abs(centers[0][axis]-coordinate)+Math.abs(centers[1][axis]-coordinate)+interval[1]-interval[0];
      return {side,coordinate,axis,interval,score};
    }).filter(p=>p.interval[1]-p.interval[0]>1).sort((a,b)=>a.score-b.score);
    const plan=candidates[0];if(!plan)continue;
    reserved.push(plan);returnPlans.set(e.id,plan);
  }
  const sidesFor=(s,t,down,auto)=>{
    const dx=(t.x+t.width/2)-(s.x+s.width/2),dy=(t.y+t.height/2)-(s.y+s.height/2);
    // Different rows read vertically, including diagonally placed peers' successors.
    const horizontalOverlap=t.x<s.x+s.width&&s.x<t.x+t.width;
    const vertical=t.y>=s.y+s.height+12||s.y>=t.y+t.height+12||(horizontalOverlap&&Math.abs(dy)>Math.abs(dx));
    const source=auto?(vertical?(dy>=0?'bottom':'top'):(dx>=0?'right':'left')):(down?'bottom':'right');
    return [source,auto?({bottom:'top',top:'bottom',right:'left',left:'right'})[source]:(down?'top':'left')];
  };
  const portRoles=new Map();
  for(const e of edges){const s=byId.get(e.source),t=byId.get(e.target);if(!s||!t||!e.autoPorts)continue;
    const plan=returnPlans.get(e.id),sides=plan?[plan.side,plan.side]:sidesFor(s,t,(e.axis||direction)==='DOWN',true);
    for(const [id,side,role] of [[e.source,sides[0],'source'],[e.target,sides[1],'target']]){const key=JSON.stringify([id,side]);if(!portRoles.has(key))portRoles.set(key,new Set());portRoles.get(key).add(role);}
  }
  for (const e of edges) {
    const key = JSON.stringify([e.source,e.target]);
    pairCounts.set(key, (pairCounts.get(key) || 0) + 1);
  }
  return edges.map((e) => {
    const down = (e.axis || direction) === "DOWN";
    const port = (b, source) => down
      ? [b.x + b.width / 2, source ? b.y + b.height : b.y]
      : [source ? b.x + b.width : b.x, b.y + b.height / 2];
    const s = byId.get(e.source), t = byId.get(e.target);
    if (!s || !t) {
      return { ...e, data: { ...e.data, route: { points: [], path: "", marker: { x: 0, y: 0 }, blocked: true } } };
    }
    ;
    const plan=returnPlans.get(e.id);
    const [sourceSide,targetSide]=plan?[plan.side,plan.side]:sidesFor(s,t,down,e.autoPorts);
    const sidePort=(box,side,role)=>{
      const p=({left:[box.x,box.y+box.height/2],right:[box.x+box.width,box.y+box.height/2],top:[box.x+box.width/2,box.y],bottom:[box.x+box.width/2,box.y+box.height]})[side];
      if(portRoles.get(JSON.stringify([box.id,side]))?.size===2)p[side==='top'||side==='bottom'?0:1]+=role==='source'?8:-8;
      return p;
    };
    const vector={left:[-14,0],right:[14,0],top:[0,-14],bottom:[0,14]};
    const start=e.autoPorts?sidePort(s,sourceSide,'source'):port(s,true), end=e.autoPorts?sidePort(t,targetSide,'target'):port(t,false);
    const a=start.map((v,i)=>v+vector[sourceSide][i]), b=end.map((v,i)=>v+vector[targetSide][i]);
    const endpoints=[s,t];
    const obstacles=boxes.filter(q=>{
      if(endpoints.some(endpoint=>q.id===endpoint.id))return true;
      if(endpoints.some(endpoint=>contains(q,endpoint)))return false;
      if(endpoints.some(endpoint=>contains(endpoint,q)))return false;
      return true;
    });
    const clearance=e.autoPorts?14:12;
    const expanded = obstacles.map((q) => ({ ...q, x: q.x - clearance, y: q.y - clearance, width: q.width + 2*clearance, height: q.height + 2*clearance }));
    const common=commonFor(s,t);
    const returnX=e.returnLink?Math.max(s.x+s.width,t.x+t.width,common?common.x+common.width:0)+40:null;
    const returnY=e.returnLink?Math.max(s.y+s.height,t.y+t.height,common?common.y+common.height:0)+40:null;
    // An outside passage has distinct entry and exit points. A one-bit "touched
    // the lane" condition permits a dead-end spur followed by retracing.
    const waypoints=plan?[a,b].map(p=>p.map((v,i)=>i===plan.axis?plan.coordinate:v)):
      e.returnLink?[[returnX,a[1]],[returnX,returnY],[b[0],returnY]]:[];
    const xs = [a[0], b[0],...waypoints.map(p=>p[0])], ys = [a[1], b[1],...waypoints.map(p=>p[1])];
    for (const q of expanded) {
      for (const offset of [0, e.autoPorts?laneGap:12]) {
        xs.push(q.x - offset, q.x + q.width + offset);
        ys.push(q.y - offset, q.y + q.height + offset);
      }
    }
    // Nearby lanes let unrelated lines pass side by side instead of sharing a
    // long segment or taking a wide detour to the next obstacle boundary.
    if(e.autoPorts)for(const [u,v] of prior){if(u[0]===v[0])xs.push(u[0]-laneGap,u[0]+laneGap);if(u[1]===v[1])ys.push(u[1]-laneGap,u[1]+laneGap);}
    const X = [...new Set(xs)].sort((a2, b2) => a2 - b2), Y = [...new Set(ys)].sort((a2, b2) => a2 - b2), nx = X.length, ny = Y.length, id = (x, y) => y * nx + x, coord = (k) => [X[k % nx], Y[Math.floor(k / nx)]], startId = id(X.indexOf(a[0]), Y.indexOf(a[1])), endId = id(X.indexOf(b[0]), Y.indexOf(b[1]));
    const stride=3*(waypoints.length+1);
    const remaining = (cell,stage=0) => {let p=coord(cell),distance=0;for(const q of [...waypoints.slice(stage),b]){distance+=Math.abs(p[0]-q[0])+Math.abs(p[1]-q[1]);p=q;}return distance;};
    let heap = new Heap(), dist = /* @__PURE__ */ new Map(), prev = /* @__PURE__ */ new Map(), initial = startId * stride;
    dist.set(initial, 0);
    heap.push({ key: initial, cost: remaining(startId), travel: 0 });
    let finish = null;
    while (heap.a.length) {
      let { key, travel: cost } = heap.pop();
      if (cost !== dist.get(key)) continue;
      let cell = Math.floor(key / stride), dir = key % 3, stage=Math.floor((key%stride)/3);
      if (cell === endId && stage===waypoints.length) {
        finish = key;
        break;
      }
      let x = cell % nx, y = Math.floor(cell / nx);
      for (const [xx, yy, nd] of [[x - 1, y, 1], [x + 1, y, 1], [x, y - 1, 2], [x, y + 1, 2]]) {
        if (xx < 0 || xx >= nx || yy < 0 || yy >= ny) continue;
        let p = coord(cell), q = [X[xx], Y[yy]];
        if (expanded.some((o) => segmentIntersectsBox(p, q, o))) continue;
        if(plan){
          const axis=plan.axis,tangent=1-axis,sign=plan.side==='left'||plan.side==='top'?-1:1;
          // Enter from inside, travel along the reserved lane, leave toward the
          // target. Touching a waypoint from its far side would recreate a spur.
          if(stage===1){
            if(q[axis]!==plan.coordinate||(q[tangent]-p[tangent])*(waypoints[1][tangent]-waypoints[0][tangent])<=0)continue;
          }else if((q[axis]-plan.coordinate)*sign>=0&&!(stage===0&&q[0]===waypoints[0][0]&&q[1]===waypoints[0][1]))continue;
        }
        let penalty = 0;
        for (const [u, v, priorSource, priorTarget] of prior) {
          // A shared endpoint can use one visual trunk. Penalizing that overlap
          // sends otherwise related arrows to opposite sides of the same block.
          const shared=e.autoPorts&&(priorSource===e.source||priorTarget===e.target);
          if(e.autoPorts&&!shared){
            const axis=nd===1?0:1,fixed=1-axis;
            if(u[fixed]===v[fixed]){
              const gap=Math.abs(p[fixed]-u[fixed]),overlap=Math.max(0,Math.min(Math.max(p[axis],q[axis]),Math.max(u[axis],v[axis]))-Math.max(Math.min(p[axis],q[axis]),Math.min(u[axis],v[axis])));
              if(gap>0&&gap<laneGap)penalty+=overlap*(laneGap-gap)*2;
            }
          }
          if (nd === 1 && u[1] === v[1] && u[1] === p[1]) penalty += Math.max(0, Math.min(Math.max(p[0], q[0]), Math.max(u[0], v[0])) - Math.max(Math.min(p[0], q[0]), Math.min(u[0], v[0]))) * (shared&&(q[0]-p[0])*(v[0]-u[0])>0?0:e.autoPorts?1000:20);
          else if (nd === 2 && u[0] === v[0] && u[0] === p[0]) penalty += Math.max(0, Math.min(Math.max(p[1], q[1]), Math.max(u[1], v[1])) - Math.max(Math.min(p[1], q[1]), Math.min(u[1], v[1]))) * (shared&&(q[1]-p[1])*(v[1]-u[1])>0?0:e.autoPorts?1000:20);
          else if (nd === 1 && u[0] === v[0] && (q[0]>p[0]?u[0]>p[0]&&u[0]<=q[0]:u[0]<p[0]&&u[0]>=q[0]) && p[1] > Math.min(u[1], v[1]) && p[1] < Math.max(u[1], v[1])) penalty += e.autoPorts ? 400 : 35;
          else if (nd === 2 && u[1] === v[1] && (q[1]>p[1]?u[1]>p[1]&&u[1]<=q[1]:u[1]<p[1]&&u[1]>=q[1]) && p[0] > Math.min(u[0], v[0]) && p[0] < Math.max(u[0], v[0])) penalty += e.autoPorts ? 400 : 35;
        }
        const nextStage=stage<waypoints.length&&q[0]===waypoints[stage][0]&&q[1]===waypoints[stage][1]?stage+1:stage;
        let next = id(xx, yy) * stride + nextStage*3 + nd, nc = cost + Math.abs(q[0] - p[0]) + Math.abs(q[1] - p[1]) + (dir && dir !== nd ? (e.autoPorts?12:24) : 0) + penalty;
        if (nc < (dist.get(next) ?? Infinity)) {
          dist.set(next, nc);
          prev.set(next, key);
          heap.push({ key: next, cost: nc + remaining(id(xx, yy),nextStage), travel: nc });
        }
      }
    }
    let mid = [];
    if (finish !== null) {
      for (let k = finish; k !== void 0; k = prev.get(k)) mid.push(coord(Math.floor(k / stride)));
      mid.reverse();
    } else mid = [a, b];
    let raw = [start, ...mid, end], points = [];
    for (const p of raw) {
      if (points.length && p[0] === points.at(-1)[0] && p[1] === points.at(-1)[1]) continue;
      while (points.length >= 2) {
        let u = points.at(-2), v = points.at(-1);
        if ((u[0] === v[0] && v[0] === p[0] && (v[1]-u[1])*(p[1]-v[1])>=0) || (u[1] === v[1] && v[1] === p[1] && (v[0]-u[0])*(p[0]-v[0])>=0)) points.pop();
        else break;
      }
      points.push(p);
    }
    let blocked = finish === null || points.some((p, i) => i && obstacles.some((q) => segmentIntersectsBox(points[i - 1], p, q)));
    for (let i = 1; i < points.length; i++) prior.push([points[i - 1], points[i],e.source,e.target]);
    const pairKey = JSON.stringify([e.source,e.target]);
    const pairIndex = pairUsed.get(pairKey) || 0;
    pairUsed.set(pairKey, pairIndex + 1);
    const laneOffset = (pairIndex - (pairCounts.get(pairKey) - 1) / 2) * 48;
    const curve = fitCurve(points, obstacles, down, e.autoPorts?0:laneOffset,!!e.returnLink || !!e.autoPorts);
    blocked ||= !curve.safe;
    return { ...e, data: { ...e.data, route: { points, path: curve.path, marker: curve.marker, curveSamples: curve.curveSamples, blocked, sourceSide, targetSide,...(plan?{lane:{side:plan.side,coordinate:plan.coordinate}}:{}) } } };
  });
}
export {
  routeEdges,
  segmentIntersectsBox
};

