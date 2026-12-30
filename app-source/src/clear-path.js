// Search all four faces of both cards together. Unlike a fixed pair of ports,
// a face can offer a different escape from a closed loop of occupied lines.
// Every rectangle contributes its two boundaries and an interior coordinate,
// so consecutive free grid points can never jump across a thin obstacle.
const sideNames=[['left','right'],['top','bottom']];
const lower=(b,d)=>d?b.y:b.x;
const upper=(b,d)=>d?b.y+b.height:b.x+b.width;
const mid=(b,d)=>(lower(b,d)+upper(b,d))/2;
const contains=(outer,inner)=>outer.members?.length&&
  (inner.members?.length?inner.members.every(id=>outer.members.includes(id)):outer.members.includes(inner.id));

export function routeObstacles(boxes,s,t){
  const obstacles=[];
  for(const b of boxes){
    if(b===s||b===t||contains(s,b)||contains(t,b))continue;
    if(contains(b,s)||contains(b,t)){
      if(b.heading)obstacles.push(b.heading);
    }else obstacles.push(b);
  }
  return obstacles;
}

function simplify(points){
  const line=[];
  for(const p of points){
    const b=line.at(-1),a=line.at(-2);
    if(b&&p[0]===b[0]&&p[1]===b[1])continue;
    if(a&&((a[0]===b[0]&&p[0]===b[0])||(a[1]===b[1]&&p[1]===b[1])))line.pop();
    line.push(p);
  }
  return line;
}

function ports(box,other,coords,axes,margin,free,prefer){
  const result=[];
  for(const d of [0,1]){
    const c=1-d,span=upper(box,c)-lower(box,c),border=Math.min(16,span*.24);
    const begin=lower(box,c)+border,end=upper(box,c)-border;
    for(const high of [0,1]){
      const boundary=high?upper(box,d):lower(box,d);
      const sign=high?1:-1,exit=boundary+sign*margin;
      const side=sideNames[d][high],outer=sign*(mid(other,d)-boundary)<0;
      for(const pos of coords[c]){
        if(pos<begin||pos>end)continue;
        const x=d?axes[0].get(pos):axes[0].get(exit),y=d?axes[1].get(exit):axes[1].get(pos);
        const cell=x+y*coords[0].length;
        if(!free[cell])continue;
        const point=d?[pos,boundary]:[boundary,pos];
        // Check the entire short stub, including its actual attachment.
        if(!prefer.stub(point,d,exit))continue;
        const offset=Math.abs(pos-mid(box,c));
        const cost=offset*.38+(outer?36:0)+(d===prefer.axis?0:9)+(prefer.side&&side!==prefer.side?24:0);
        result.push({cell,d,side,point,cost});
      }
    }
  }
  return result;
}

// Multi-source shortest path with two states per grid point. Keeping the
// arrival axis lets an unbroken line win over an equally long staircase.
export function clearPath(s,t,obstacles,segments,options={}){
  const {margin=14,spacing=14,bend=92,axis=1,preferredSide,crossingCost=0}=options;
  if(s.x<t.x+t.width&&t.x<s.x+s.width&&s.y<t.y+t.height&&t.y<s.y+s.height)return;
  const values=[new Set(),new Set()],rects=[];
  function rect(x1,y1,x2,y2){
    rects.push([x1,y1,x2,y2]);
    values[0].add(x1).add((x1+x2)/2).add(x2);
    values[1].add(y1).add((y1+y2)/2).add(y2);
  }
  for(const b of obstacles)rect(b.x-margin,b.y-margin,b.x+b.width+margin,b.y+b.height+margin);
  for(const [a,b] of segments){
    rect(Math.min(a[0],b[0])-spacing,Math.min(a[1],b[1])-spacing,
      Math.max(a[0],b[0])+spacing,Math.max(a[1],b[1])+spacing);
  }
  const last=rects.length;
  for(const b of [s,t]){
    rect(b.x-margin,b.y-margin,b.x+b.width+margin,b.y+b.height+margin);
    for(const d of [0,1]){
      const edge=Math.min(16,(upper(b,d)-lower(b,d))*.24);
      values[d].add(lower(b,d)+edge).add(upper(b,d)-edge);
    }
  }
  const coords=values.map(set=>[...set].sort((a,b)=>a-b));
  const [xs,ys]=coords,nx=xs.length,ny=ys.length,N=nx*ny;
  // Avoid excessive allocation for pathological imported drawings. Such a
  // route stays unresolved and is never classified as impossible.
  if(N>500000)return;
  const axes=coords.map(arr=>new Map(arr.map((v,i)=>[v,i])));
  const free=new Uint8Array(N).fill(1);
  // In a crowded map a hard search may fail. A second search can pay
  // for a clean transverse crossing. Never allow a turn, a shared lane
  // or a near-endpoint crossing in this clearance band.
  const forbidden=crossingCost?new Uint8Array(N):null,fees=crossingCost?new Uint8Array(N):null;
  for(let k=0;k<rects.length;k++){
    const [x1,y1,x2,y2]=rects[k];
    const l=axes[0].get(x1)+1,r=axes[0].get(x2),b=axes[1].get(y2);
    if(crossingCost&&k>=obstacles.length&&k<last){
      const [a,z]=segments[k-obstacles.length],vertical=a[0]===z[0];
      const lo=(vertical?y1:x1)+2*spacing,hi=(vertical?y2:x2)-2*spacing;
      const cx=axes[0].get((x1+x2)/2),cy=axes[1].get((y1+y2)/2);
      for(let j=axes[1].get(y1)+1;j<b;j++){
        for(let i=l;i<r;i++){
          const cell=j*nx+i,v=vertical?ys[j]:xs[i];
          if(v<lo||v>hi)free[cell]=0;
          else{
            forbidden[cell]|=vertical?2:1;
            if(vertical?i===cx:j===cy)fees[cell]=1;
          }
        }
      }
      continue;
    }
    for(let j=axes[1].get(y1)+1;j<b;j++)free.fill(0,j*nx+l,j*nx+r);
  }
  function stub(p,d,v){
    const a=Math.min(p[d],v),b=Math.max(p[d],v),q=p[1-d];
    for(let i=0;i<last;i++){
      const r=rects[i];
      if(q>r[1-d]&&q<r[3-d]&&a<r[d+2]&&b>r[d])return false;
    }
    return true;
  }
  const prefs={stub,axis,side:preferredSide};
  const starts=ports(s,t,coords,axes,margin,free,prefs),ends=ports(t,s,coords,axes,margin,free,prefs);
  if(!starts.length||!ends.length)return;
  const targets=new Map();
  for(const v of ends){
    if(!targets.has(v.cell))targets.set(v.cell,[]);
    targets.get(v.cell).push(v);
  }
  const dist=new Float64Array(2*N).fill(Infinity),prev=new Int32Array(2*N);
  const heap=[],costs=[];
  function push(id,g,from){
    if(dist[id]<=g)return;
    dist[id]=g;prev[id]=from;
    const p=id>>1,x=xs[p%nx],y=ys[(p/nx)|0];
    const f=g+Math.max(0,t.x-x-margin,x-t.x-t.width-margin)+Math.max(0,t.y-y-margin,y-t.y-t.height-margin);
    let i=heap.length;
    while(i>0){
      const parent=(i-1)>>1;
      if(costs[parent]<=f)break;
      heap[i]=heap[parent];costs[i]=costs[parent];i=parent;
    }
    heap[i]=id;costs[i]=f;
  }
  starts.forEach((v,i)=>push(v.cell*2+v.d,v.cost,-1-i));
  const done=new Uint8Array(2*N);
  let best=Infinity,goal,end;
  while(heap.length&&costs[0]<best){
    const id=heap[0],tail=heap.pop(),f=costs.pop();
    if(heap.length){
      let h=0;
      while(h*2+1<heap.length){
        let next=h*2+1;
        if(next+1<heap.length&&costs[next+1]<costs[next])next++;
        if(f<=costs[next])break;
        heap[h]=heap[next];costs[h]=costs[next];h=next;
      }
      heap[h]=tail;costs[h]=f;
    }
    if(done[id])continue;
    done[id]=1;
    const p=id>>1,d=id&1,g=dist[id],x=p%nx,y=(p/nx)|0;
    const finish=targets.get(p);
    if(finish)for(const v of finish){
      const score=g+v.cost+(v.d===d?0:bend);
      if(score<best){best=score;goal=id;end=v}
    }
    const horizontal=g+(d?bend:0),vertical=g+(d?0:bend);
    const mask=forbidden?.[p]||0;
    if(!(mask&1)){
      if(x&&free[p-1]&&!(forbidden?.[p-1]&1))
        push(2*(p-1),horizontal+(xs[x]-xs[x-1])+(fees?.[p-1]?crossingCost:0),id);
      if(x+1<nx&&free[p+1]&&!(forbidden?.[p+1]&1))
        push(2*(p+1),horizontal+(xs[x+1]-xs[x])+(fees?.[p+1]?crossingCost:0),id);
    }
    if(!(mask&2)){
      if(y&&free[p-nx]&&!(forbidden?.[p-nx]&2))
        push(2*(p-nx)+1,vertical+(ys[y]-ys[y-1])+(fees?.[p-nx]?crossingCost:0),id);
      if(y+1<ny&&free[p+nx]&&!(forbidden?.[p+nx]&2))
        push(2*(p+nx)+1,vertical+(ys[y+1]-ys[y])+(fees?.[p+nx]?crossingCost:0),id);
    }
  }
  if(!end)return;
  const reversed=[end.point];
  while(goal>=0){
    const p=goal>>1;
    reversed.push([xs[p%nx],ys[(p/nx)|0]]);
    goal=prev[goal];
  }
  const start=starts[-1-goal];
  reversed.push(start.point);
  const points=simplify(reversed.reverse());
  return {sourceSide:start.side,targetSide:end.side,points};
}
