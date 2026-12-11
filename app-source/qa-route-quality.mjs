import fs from 'node:fs';
import path from 'node:path';
import {routeEdges} from './src/routing.js';
import {edgeAxis} from './src/block-model.js';

export function routeQuality(routes) {
 const overlaps=[],crossings=[];let length=0,sharedLength=0;
 const segments=r=>(r.points||[]).slice(1).map((b,i)=>[r.points[i],b]);
 for(const r of routes)for(const [a,b] of segments(r))length+=Math.abs(a[0]-b[0])+Math.abs(a[1]-b[1]);
 for(let i=0;i<routes.length;i++)for(let j=i+1;j<routes.length;j++){
  const r=routes[i],s=routes[j],shared=r.source===s.source||r.target===s.target;
  let overlap=0;const hits=new Set();
  for(const [a,b] of segments(r))for(const [c,d] of segments(s)){
   const ah=a[1]===b[1],ch=c[1]===d[1],axis=ah?0:1,fixed=1-axis;
   if(ah===ch&&a[fixed]===c[fixed]){
    const n=Math.max(0,Math.min(Math.max(a[axis],b[axis]),Math.max(c[axis],d[axis]))-Math.max(Math.min(a[axis],b[axis]),Math.min(c[axis],d[axis])));
    if(shared&&(b[axis]-a[axis])*(d[axis]-c[axis])>0)sharedLength+=n;else overlap+=n;
   }else if(ah!==ch){
    const h=ah?[a,b]:[c,d],v=ah?[c,d]:[a,b],x=v[0][0],y=h[0][1];
    if(x>Math.min(h[0][0],h[1][0])&&x<Math.max(h[0][0],h[1][0])&&y>Math.min(v[0][1],v[1][1])&&y<Math.max(v[0][1],v[1][1]))hits.add(`${x},${y}`);
   }
  }
  if(overlap>0)overlaps.push({a:r.id,b:s.id,length:overlap});
  if(hits.size)crossings.push({a:r.id,b:s.id,count:hits.size});
 }
 return {length,unrelatedOverlapLength:overlaps.reduce((s,o)=>s+o.length,0),overlapPairs:overlaps.length,sharedLength,crossings:crossings.reduce((s,c)=>s+c.count,0),blocked:routes.filter(r=>r.blocked).length,overlaps};
}
if(process.argv[1]&&path.resolve(process.argv[1])===path.resolve(import.meta.filename)){
 if(!process.argv[2]||!process.argv[3])throw new Error('Usage: node qa-route-quality.mjs SNAPSHOT_DIRECTORY REPORT.json [--reroute]');
 const input=process.argv[2],out=process.argv[3],reroute=process.argv.includes('--reroute');
 const reports=[];
 for(const file of fs.readdirSync(input).filter(f=>f.endsWith('.json')&&f!=='report.json')){
  const s=JSON.parse(fs.readFileSync(path.join(input,file),'utf8'));if(!s.routes)continue;
  let routes=s.routes,ms=0;
  if(reroute){const nodes=[...s.blocks.map(b=>({id:b.id,position:{x:b.x,y:b.y},measured:{width:b.width,height:b.height},members:b.cardIds})),...s.nodes];
   const start=performance.now();routes=routeEdges(nodes,s.displayEdges.map(e=>({...e,autoPorts:true,axis:edgeAxis(e,s.blocks)})),s.view.direction).map(e=>({id:e.id,source:e.source,target:e.target,...e.data.route}));ms=performance.now()-start;
  }
  reports.push({view:file.replace('.json',''),ms,...routeQuality(routes)});
 }
 fs.mkdirSync(path.dirname(out),{recursive:true});fs.writeFileSync(out,JSON.stringify(reports,null,2)+'\n');
 console.log(JSON.stringify(reports.map(({overlaps,...r})=>r),null,2));
}
