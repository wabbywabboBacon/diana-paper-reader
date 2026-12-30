// A width change is a local space request. Keep the user's existing positions,
// including any drags, until two siblings need room. No rank layout is involved.
const extent = {x:'width',y:'height'};
const end = (box,axis) => box[axis] + box[extent[axis]];
const box = n => ({...n.position,width:n.measured?.width || n.width || 360,
  height:n.measured?.height || n.height || 300});

function separate(items, anchorId) {
  // Each new collision adds one constraint in the original left-to-right or
  // top-to-bottom order. Both orders are acyclic. Every pass adds a pair or
  // finishes, even when a whole row of cards changes size simultaneously.
  const axes=['x','y'];
  const orders=axes.map(axis=>[...items].sort((a,b)=>a.before[axis]-b.before[axis]));
  const pairs=[];
  for(const a of items){
    a.shift={x:0,y:0};
    a.links={x:[],y:[]};
    for(const b of items){
      if(a===b)break;
      const choices=[];
      for(const axis of axes){
        const [left,right]=a.before[axis]<b.before[axis]?[a,b]:[b,a];
        const gap=right.before[axis]-end(left.before,axis);
        if(gap<0)continue;
        const distance=end(left.now,axis)+Math.min(32,gap)-right.now[axis];
        choices.push({left,right,axis,distance});
      }
      // An existing manual overlap supplies no ordering constraint.
      if(choices.length)pairs.push({a,b,choices});
    }
  }
  for(;;){
    let changed=false;
    for(const {a,b,choices} of pairs){
      if(!choices.length)continue;
      // Reflow can narrow one dimension while the other grows. If this
      // opens a clear new gap, no original ordering needs to be enforced.
      if(axes.some(axis=>end(a.now,axis)+a.shift[axis]+32<=b.now[axis]+b.shift[axis]||
          end(b.now,axis)+b.shift[axis]+32<=a.now[axis]+a.shift[axis]))continue;
      let best=null,cost=Infinity;
      for(const choice of choices){
        const {left,right,axis,distance}=choice;
        const needed=distance+left.shift[axis]-right.shift[axis];
        if(needed<cost){cost=needed;best=choice;}
      }
      if(cost<=1e-6)continue;
      best.left.links[best.axis].push(best);
      choices.length=0;
      changed=true;
    }
    if(!changed)return;
    for(const [i,axis] of axes.entries()){
      const order=orders[i];
      // Push predecessors back only where the pinned card requires it.
      for(let k=order.length-1;k>=0;k--){
        const a=order[k];
        a.limit=a.ids.includes(anchorId)?0:Infinity;
        for(const {right,distance} of a.links[axis])a.limit=Math.min(a.limit,right.limit-distance);
        a.shift[axis]=Math.min(0,a.limit);
      }
      for(const a of order)for(const {right,distance} of a.links[axis]){
        right.shift[axis]=Math.max(right.shift[axis],a.shift[axis]+distance);
      }
    }
  }
}

export function preserveResize(oldNodes,nextNodes,blocks,anchorId,blockGeometry) {
  const old=new Map(oldNodes.map(n=>[n.id,box(n)]));
  if(nextNodes.some(n=>!old.has(n.id)))return nextNodes; // scope change
  const output=nextNodes.map(n=>({...n,position:{...n.position}}));
  const nodes=new Map(output.map(n=>[n.id,n]));
  const bounds=items=>new Map(blockGeometry(blocks,items).map(b=>[b.id,b]));
  const original=bounds(oldNodes);
  const children=new Map();
  for(const b of blocks){
    if(!original.has(b.id))continue;
    const parent=original.has(b.parentId)?b.parentId:null;
    if(!children.has(parent))children.set(parent,[]);
    children.get(parent).push(b);
  }
  function repair(parent,ids){
    const nested=children.get(parent) || [];
    for(const b of nested)repair(b.id,b.cardIds);
    const current=nested.length?bounds(output):null;
    const items=nested.map(b=>({ids:b.cardIds,before:original.get(b.id),now:current.get(b.id)}));
    const claimed=new Set(nested.flatMap(b=>b.cardIds));
    for(const id of ids)if(nodes.has(id)&&!claimed.has(id)){
      items.push({ids:[id],before:old.get(id),now:box(nodes.get(id))});
    }
    if(items.length<2)return;
    separate(items,anchorId);
    for(const {ids,shift} of items)for(const id of ids){
      const p=nodes.get(id)?.position;
      if(p){p.x+=shift.x;p.y+=shift.y;}
    }
  }
  repair(null,[...nodes.keys()]);
  return output;
}
