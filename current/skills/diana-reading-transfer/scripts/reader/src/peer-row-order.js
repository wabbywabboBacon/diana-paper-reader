// Keep targets of a shared calculation together. A partial input set can
// branch off at the edge of the full set, without cutting across its bar.
function processInputs(edges,ids){
  const inputs=new Map();
  for(const e of edges||[]){
    if(!e.process || !(ids.get(e.source)?.ri < ids.get(e.target)?.ri))continue;
    if(!inputs.has(e.target))inputs.set(e.target,new Set());
    inputs.get(e.target).add(e.source);
  }
  return inputs;
}

function inputNeighborhoods(rows,edges,ids){
  const inputs=processInputs(edges,ids), neighborhoods=[];
  for(const [r,row] of rows.entries()){
    const groups=new Map();
    for(const {id} of row){
      if(!inputs.has(id))continue;
      const key=JSON.stringify([...inputs.get(id)].sort());
      if(!groups.has(key))groups.set(key,[]);
      groups.get(key).push(id);
    }
    for(const group of groups.values()){
      if(group.length>1)neighborhoods.push([r,new Set(group),true]);
      const a=inputs.get(group[0]);
      const supersets=[...groups.values()].filter(g=>{
        const b=inputs.get(g[0]);
        return b.size>a.size&&[...a].every(id=>b.has(id));
      });
      if(supersets.length){
        const min=Math.min(...supersets.map(g=>inputs.get(g[0]).size));
        const next=supersets.filter(g=>inputs.get(g[0]).size===min);
        if(next.length===1)neighborhoods.push([r,new Set([...group,...next[0]])]);
      }
    }
  }
  return neighborhoods;
}

// After choosing peer order, move whole boxes in the spare width of the
// widest row. Subtracting the packed offsets turns the clearance constraint
// into monotone offsets. Pool adjacent conflicts, keeping wider gaps where
// there is room for exact alignment. No row can increase the canvas width.
function fitCenters(row,desired,centers,gap,width){
  const pools=[];
  let x=0;
  for(const item of row){
    const base=x+item.width/2;
    const aim=desired.get(item.id)??centers.get(item.id);
    pools.push({weight:1,shift:aim-base,items:[{id:item.id,base}]});
    while(pools.length>1&&pools.at(-2).shift>pools.at(-1).shift){
      const b=pools.pop(),a=pools.at(-1);
      a.shift=(a.shift*a.weight+b.shift*b.weight)/(a.weight+b.weight);
      a.weight+=b.weight;
      a.items.push(...b.items);
    }
    x+=item.width+gap;
  }
  for(const pool of pools){
    const shift=Math.max(0,Math.min(width-x+gap,pool.shift));
    for(const {id,base} of pool.items)centers.set(id,base+shift);
  }
}

// Work from destinations back to their immediate parents. A single-input
// branch gets a straight drop. When two parents also share a calculation,
// place the other parent across that calculation's centerline if possible.
export function alignProcessRows(rows,edges,{gap,baseGap,width,align=true}){
  const ids=new Map(),centers=new Map(),gaps=rows.map(()=>baseGap);
  for(const [ri,row] of rows.entries()){
    let x=(width-row.reduce((sum,b)=>sum+b.width,0)-gap*(row.length-1))/2;
    for(const b of row){
      ids.set(b.id,{ri});
      centers.set(b.id,x+b.width/2);
      x+=b.width+gap;
    }
  }
  const inputs=processInputs(edges,ids);
  const middle=items=>{
    const xs=items.map(id=>centers.get(id));
    return (Math.min(...xs)+Math.max(...xs))/2;
  };
  for(let i=rows.length-2;i>=0;i--){
    const groups=new Map(),desired=new Map();
    for(const {id} of rows[i+1]){
      const all=inputs.get(id);
      if(!all||![...all].some(s=>ids.get(s).ri===i))continue;
      const key=JSON.stringify([...all].sort());
      if(!groups.has(key))groups.set(key,{sources:[...all],targets:[]});
      groups.get(key).targets.push(id);
    }
    const sets=[...groups.values()].sort((a,b)=>a.sources.length-b.sources.length);
    // A join, transfer, then fork need four clear intervals. Identical
    // many-to-many groups need two rails. Ordinary forks use one.
    for(const group of sets){
      if(group.sources.length<2)continue;
      const nested=sets.some(b=>b.sources.length===group.sources.length+1&&
        group.sources.every(id=>b.sources.includes(id)));
      const rails=nested?3:group.targets.length>1?2:1;
      if(rails>1)gaps[i]=Math.max(gaps[i],(rails+1)*60);
    }
    if(!align||rows[i].length<2)continue;
    for(const {sources,targets} of sets){
      if(sources.length===1)desired.set(sources[0],middle(targets));
      if(sources.length!==2||sources.some(s=>ids.get(s).ri!==i))continue;
      const fixed=sources.find(s=>desired.has(s)),free=sources.find(s=>!desired.has(s));
      if(fixed!==undefined&&free!==undefined)desired.set(free,2*middle(targets)-desired.get(fixed));
    }
    if(desired.size)fitCenters(rows[i],desired,centers,gap,width);
  }
  return {centers,gaps};
}

// Estimate crossings before choosing any ports or lanes. The final router
// checks the actual strokes, including the ones that share a junction.
function straightCrossings(segments){
  const orient=(p1,p2,p3)=>(p2.x-p1.x)*(p3.y-p1.y)-(p2.y-p1.y)*(p3.x-p1.x);
  let crossings=0;
  for(let i=0;i<segments.length;i++)for(let j=i+1;j<segments.length;j++){
    const [a,b]=segments[i],[c,d]=segments[j];
    if(orient(a,b,c)*orient(a,b,d)<0&&orient(c,d,a)*orient(c,d,b)<0)crossings++;
  }
  return crossings;
}

/** Reorder peers within their existing rows. Never change logical ranks. */
export function optimizePeerRows(rows, edges, { gap = 48, width, fixedPositions = new Map(), uncrossOnly = false } = {}) {
  const original = rows.map(row => row.slice());
  const rowWidth = r => r.reduce((sum, item) => sum + Math.max(0, item.width || 0), 0) + Math.max(0, r.length - 1) * gap;
  const canvasWidth = width ?? Math.max(0, ...rows.map(rowWidth));
  const ys = []; let y = 0;
  for (const row of rows) { ys.push(y); y += Math.max(0, ...row.map(item => item.height || 0)) + 64; }
  const ids = new Map();
  rows.forEach((row, ri) => row.forEach((item, ii) => ids.set(item.id, { ri, ii })));
  const pairs = new Set();
  for (const e of edges || []) {
    const known = id => ids.has(id) || fixedPositions?.has?.(id);
    if (e.source === e.target || !known(e.source) || !known(e.target)) continue;
    pairs.add(JSON.stringify([e.source, e.target].sort()));
  }
  if (!pairs.size) return original;
  const links = [...pairs].map(p => JSON.parse(p));
  const neighborhoods=inputNeighborhoods(rows,edges,ids);
  const centers = order => {
    const pos = new Map();
    for (const [id, point] of fixedPositions || []) pos.set(id, { x: point.x, y: point.y });
    order.forEach((row, ri) => {
      const total = rowWidth(row); let x = (canvasWidth - total) / 2;
      row.forEach(item => {
        pos.set(item.id, { x: x + (item.width || 0) / 2, y: ys[ri] + (item.height || 0) / 2 });
        x += (item.width || 0) + gap;
      });
    });
    return pos;
  };
  const score = order => {
    const p = centers(order); let distance = 0;
    const segs = links.map(([a,b]) => { const A=p.get(a), B=p.get(b); distance += Math.abs(A.x-B.x); return [A,B]; });
    const crossings=straightCrossings(segs);
    const lexical = order.flatMap(row => row.map(item => ids.get(item.id).ii));
    let splits=0;
    for(const [r,group] of neighborhoods){
      const row=order[r];
      const first=row.findIndex(n=>group.has(n.id)),last=row.findLastIndex(n=>group.has(n.id));
      splits+=last-first+1-group.size;
    }
    // Leave equal-cost peers in reading order. Route resource links afterwards.
    return [splits,crossings,distance,lexical];
  };
  const better = (a,b) => {
    for(let i=0;i<3;i++)if(a[i]!==b[i])return a[i]<b[i];
    const first=a[3].findIndex((v,i)=>v!==b[3][i]);
    return first>=0&&a[3][first]<b[3][first];
  };
  const initial=score(original);
  let best=initial;
  // Try small dense peer rows exactly. Bound the work on large papers.
  for(const r of new Set(neighborhoods.map(([r])=>r).reverse())){
    if(original[r].length>6||links.length>48)continue;
    const row=original[r];
    let selected=row.slice();
    function visit(i){
      if(i===row.length){
        const cost=score(original);
        if(better(cost,best)){selected=row.slice();best=cost}
        return;
      }
      for(let j=i;j<row.length;j++){
        [row[i],row[j]]=[row[j],row[i]];
        visit(i+1);
        [row[i],row[j]]=[row[j],row[i]];
      }
    }
    visit(0);
    original[r]=selected;
  }
  for(let sweep=0;sweep<8;sweep++) {
    let changed=false;
    for(let r=0;r<original.length;r++) for(let i=0;i<original[r].length;i++) for(let j=i+1;j<original[r].length;j++) {
      [original[r][i],original[r][j]]=[original[r][j],original[r][i]];
      const next=score(original);
      if(better(next,best)) { best=next; changed=true; }
      else [original[r][i],original[r][j]]=[original[r][j],original[r][i]];
    }
    // An entire ladder can be mirrored at one rank boundary. Swapping a
    // single row merely moves the crossings up or down, so the greedy
    // pass stalls. Reflect adjacent tied rows together and score every
    // visible connection again, including those outside the interval.
    if(!changed&&links.length<=64&&original.length<=20){
      let picked;
      for(let lo=0;lo<original.length;lo++){
        const count=original[lo].length;
        if(count<2)continue;
        const moves=[null];
        if(count>=3&&count<=6)for(let i=0;i<count;i++)for(let j=i+1;j<count;j++)
          moves.push([i,j]);
        for(const move of moves){
          const probe=original.slice();
          for(let hi=lo;hi<probe.length;hi++){
            if(probe[hi].length<2)break;
            if(move&&probe[hi].length!==count)break;
            const row=probe[hi]=original[hi].slice();
            if(move){
              const [i,j]=move;
              [row[i],row[j]]=[row[j],row[i]];
            }else row.reverse();
            if(hi===lo)continue;
            const next=score(probe);
            if(next[1]<=best[1]&&better(next,best)){
              picked=probe.slice();best=next;
            }
          }
        }
      }
      if(picked){
        for(const [r,row] of picked.entries())original[r]=row;
        changed=true;
      }
    }
    if(!changed) break;
  }
  if(uncrossOnly&&(best[1]>=initial[1]||best[2]>initial[2]))return rows.map(row=>row.slice());
  return original;
}

const peerLink=({source,target,members})=>({source,target,process:members?.some(m=>m.v2?.type==='Process')});

// Within a family, dependency ranks run to the right. Rotate the rectangle
// measurements for the same peer search, then restore the original items.
// Hold outlets for a distinct external dependency in their slots. Peers
// feeding the same outside block can still exchange places.
export function orderFamilyColumns(columns,displayEdges,gap){
  if(!displayEdges?.length||columns.length<2||!columns.some(col=>col.length>1))return columns.slice();
  const items=new Map(columns.flat().map(b=>[b.id,b]));
  if(items.size>24)return columns.slice();
  const links=[],external=new Map();
  for(const e of displayEdges){
    if(e.answerOnly||e.containment||e.source===e.target)continue;
    if(items.has(e.source)!==items.has(e.target)){
      const outgoing=items.has(e.source),id=outgoing?e.source:e.target;
      if(!external.has(id))external.set(id,[]);
      external.get(id).push([outgoing,outgoing?e.target:e.source]);
      continue;
    }
    if(items.has(e.source))links.push(peerLink(e));
  }
  if(!links.length||links.length>48)return columns.slice();
  const rotated=columns.map(col=>col.map(b=>({id:b.id,width:b.height,height:b.width})));
  const ordered=optimizePeerRows(rotated,links,{gap,uncrossOnly:true});
  const key=id=>JSON.stringify((external.get(id)||[]).sort());
  return ordered.map((col,i)=>(!external.size||col.some(b=>external.has(b.id)))&&
    col.every((b,j)=>key(b.id)===key(columns[i][j].id))?
    col.map(b=>items.get(b.id)):columns[i]);
}

// Part-local ordering cannot see which Methods feed which Results. Give
// small maps one extra pass over the links actually displayed in this view.
// Move whole root blocks horizontally, leaving their internal layout intact.
export function refineLinkedRows(rows,displayEdges,targets,width,gap){
  if(rows.length<2||!rows.some(row=>row.length>1))return;
  const ranks=new Map(rows.flatMap((row,i)=>row.map(b=>[b.id,i])));
  if(ranks.size>24)return;
  // Extra room between peers can position a shared stem over a later join.
  // Preserve that placement instead of packing those blocks together again.
  for(const row of rows)for(let i=1;i<row.length;i++){
    const a=row[i-1],b=row[i];
    if(targets.get(b.id).x-targets.get(a.id).x-a.width>gap+.01)return;
  }
  const edges=displayEdges.filter(e=>ranks.has(e.source)&&ranks.has(e.target)&&e.source!==e.target&&!e.answerOnly);
  if(!edges.length||edges.length>48)return;
  const centers=new Map(),ys=new Map(),pairs=new Map(),neighbors=new Map();
  for(const row of rows)for(const b of row){
    const p=targets.get(b.id);
    centers.set(b.id,p.x+b.width/2);
    ys.set(b.id,p.y+b.height/2);
  }
  for(const {source:a,target:b,members} of edges){
    pairs.set(JSON.stringify([a,b].sort()),[a,b]);
    if(Math.abs(ranks.get(a)-ranks.get(b))!==1||!members?.some(m=>m.v2&&m.v2.type!=='Reference'))continue;
    if(!neighbors.has(a))neighbors.set(a,new Set());
    if(!neighbors.has(b))neighbors.set(b,new Set());
    neighbors.get(a).add(b);
    neighbors.get(b).add(a);
  }
  const crossings=xs=>straightCrossings([...pairs.values()].map(pair=>pair.map(id=>({x:xs.get(id),y:ys.get(id)}))));
  function improve(candidate){
    let saved=0;
    for(const [a,b] of pairs.values()){
      const old=Math.abs(centers.get(a)-centers.get(b)),next=Math.abs(candidate.get(a)-candidate.get(b));
      if(old===0&&next>0&&neighbors.get(a)?.has(b))return false;
      saved+=old-next;
    }
    if(saved<=0||crossings(candidate)>crossings(centers))return false;
    for(const [id,x] of candidate)centers.set(id,x);
    return true;
  }
  const ordered=optimizePeerRows(rows,edges.map(peerLink),{width,gap});
  const proposal=new Map(centers);
  for(const [i,row] of rows.entries()){
    if(row.every((n,j)=>n===ordered[i][j]))continue;
    let x=targets.get(row[0].id).x;
    for(const item of ordered[i]){
      proposal.set(item.id,x+item.width/2);
      x+=item.width+gap;
    }
  }
  const layout=improve(proposal)?ordered:rows;
  // The median minimizes total horizontal travel. For an even number of
  // neighbors, keep the block where it is if it lies between the two medians.
  for(let i=layout.length-1;i>=0;i--){
    const row=layout[i],desired=new Map();
    for(const {id} of row){
      if(!neighbors.has(id))continue;
      const xs=[...neighbors.get(id)].map(n=>centers.get(n)).sort((a,b)=>a-b);
      const x=centers.get(id),a=xs[Math.floor((xs.length-1)/2)],b=xs[Math.floor(xs.length/2)];
      if(x<a||x>b)desired.set(id,Math.max(a,Math.min(x,b)));
    }
    if(!desired.size)continue;
    const candidate=new Map(centers);
    fitCenters(row,desired,candidate,gap,width);
    if(row.some(({id})=>desired.get(id)===candidate.get(id)))improve(candidate);
  }
  for(const row of rows)for(const b of row)targets.get(b.id).x=centers.get(b.id)-b.width/2;
}
