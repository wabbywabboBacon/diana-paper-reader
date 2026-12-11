/** Reorder peers within their existing rows to shorten connected center distances. */
export function optimizePeerRows(rows, edges, { gap = 48, width, fixedPositions = new Map() } = {}) {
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
    const p = centers(order); let distance = 0, crossings = 0;
    const segs = links.map(([a,b]) => { const A=p.get(a), B=p.get(b); distance += Math.abs(A.x-B.x); return [A,B]; });
    for (let i=0;i<segs.length;i++) for(let j=i+1;j<segs.length;j++) {
      const [a,b]=segs[i], [c,d]=segs[j];
      const orient=(p1,p2,p3)=>(p2.x-p1.x)*(p3.y-p1.y)-(p2.y-p1.y)*(p3.x-p1.x);
      if (orient(a,b,c)*orient(a,b,d)<0 && orient(c,d,a)*orient(c,d,b)<0) crossings++;
    }
    const lexical = order.flatMap(row => row.map(item => ids.get(item.id).ii));
    return [distance,crossings,lexical];
  };
  const better = (a,b) => {
    if(a[0]!==b[0])return a[0]<b[0];
    if(a[1]!==b[1])return a[1]<b[1];
    const first=a[2].findIndex((v,i)=>v!==b[2][i]);
    return first>=0&&a[2][first]<b[2][first];
  };
  let best=score(original);
  for(let sweep=0;sweep<8;sweep++) {
    let changed=false;
    for(let r=0;r<original.length;r++) for(let i=0;i<original[r].length;i++) for(let j=i+1;j<original[r].length;j++) {
      [original[r][i],original[r][j]]=[original[r][j],original[r][i]];
      const next=score(original);
      if(better(next,best)) { best=next; changed=true; }
      else [original[r][i],original[r][j]]=[original[r][j],original[r][i]];
    }
    if(!changed) break;
  }
  return original;
}
