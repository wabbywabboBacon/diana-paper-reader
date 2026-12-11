import test from 'node:test';
import assert from 'node:assert/strict';
import { optimizePeerRows } from '../src/peer-row-order.js';

test('equal-length symmetric connections keep the original paper order',()=>{
 const rows=[[{id:'a',width:100,height:50},{id:'b',width:100,height:50},{id:'c',width:100,height:50}]];
 const fixedPositions=new Map([['h',{x:198,y:-100}]]);
 const edges=rows[0].map(n=>({source:n.id,target:'h'}));
 assert.deepEqual(optimizePeerRows(rows,edges,{fixedPositions}),rows);
});

test('improves crossed two-row peer ordering',()=>{
 const rows=[[{id:'a',width:40,height:20},{id:'b',width:40,height:20}],[{id:'c',width:40,height:20},{id:'d',width:40,height:20}]];
 const edges=[{source:'a',target:'d'},{source:'b',target:'c'}];
 const out=optimizePeerRows(rows,edges,{width:200});
 const center=(row,id)=>{let x=(200-row.reduce((s,n)=>s+n.width,0)-(row.length-1)*48)/2;for(const n of row){if(n.id===id)return x+n.width/2;x+=n.width+48;}};
 const before=Math.abs(center(rows[0],'a')-center(rows[1],'d'))+Math.abs(center(rows[0],'b')-center(rows[1],'c'));
 const after=Math.abs(center(out[0],'a')-center(out[1],'d'))+Math.abs(center(out[0],'b')-center(out[1],'c'));
 assert.ok(after<before);
});
test('handles unequal widths deterministically without mutation',()=>{
 const rows=[[{id:'a',width:20,height:10},{id:'b',width:80,height:20}],[{id:'c',width:30,height:15}]];
 const before=structuredClone(rows),edges=[{source:'a',target:'c'}];
 const out=optimizePeerRows(rows,edges);
 assert.deepEqual(out,optimizePeerRows(rows,edges));
 const cx=(row,id)=>{let x=(Math.max(0,...rows.map(r=>r.reduce((s,n)=>s+n.width,0)+(r.length-1)*48))-row.reduce((s,n)=>s+n.width,0)-(row.length-1)*48)/2;for(const n of row){if(n.id===id)return x+n.width/2;x+=n.width+48;}};
 assert.ok(Math.abs(cx(out[0],'a')-cx(out[1],'c'))<=Math.abs(cx(rows[0],'a')-cx(rows[1],'c')));
 assert.deepEqual(rows,before);
});
test('preserves order without edges and honors fixed heading center',()=>{
 const rows=[[{id:'a',width:20,height:20},{id:'b',width:20,height:20},{id:'c',width:20,height:20}]];
 assert.deepEqual(optimizePeerRows(rows,[]).map(r=>r.map(x=>x.id)),[['a','b','c']]);
 const fixed=new Map([['h',{x:0,y:0}]]);
 const out=optimizePeerRows(rows,[{source:'h',target:'b'},{source:'missing',target:'b'},{source:'b',target:'b'}],{width:300,fixedPositions:fixed});
 assert.equal(out[0][0].id,'b');
});
