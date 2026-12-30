import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
import {prepareData,scopeFor,familyIds,nearestVisible} from './src/map-model.js';
import {blocksFor,projectBlockEdges} from './src/block-model.js';
import {arrangeRankedBlocks} from './src/ranked-layout.js';
import {compressRankedEdges} from './src/ranked-display.js';
import {blockGeometry} from './src/block-layout.js';

if(!process.argv[2]||!process.argv[3])throw new Error('Usage: node audit-ranked.mjs INPUT OUTPUT_DIRECTORY');
const input=resolve(process.argv[2]);
const output=resolve(process.argv[3]);
mkdirSync(output,{recursive:true});
const raw=JSON.parse(readFileSync(input,'utf8')),model=prepareData(raw);
assert(model.ranks,'This audit requires ranked navigation');
const views=[{mode:'overview'},...['background','methods','results','discussion'].map(section=>({mode:'section',section})),
 ...raw.cards.flatMap(c=>[{mode:'focus',focusId:c.id},...(c.children.length?[{mode:'focus',focusId:c.id,expanded:[c.id]},{mode:'branch',focusId:c.id}]:[])])];
const overlaps=(a,b)=>a.x<b.x+b.width-1&&a.x+a.width>b.x+1&&a.y<b.y+b.height-1&&a.y+a.height>b.y+1;
const results=[];
for(const view of views){
 const scope=scopeFor(model,view),blocks=blocksFor(model,view,scope);
 const display=compressRankedEdges(projectBlockEdges(scope,blocks),blocks,model);
 const nodes=scope.ids.map(id=>({id,width:330,height:240,position:{x:0,y:0}}));
 const laid=arrangeRankedBlocks(nodes,blocks,model);
 assert.deepEqual(laid,arrangeRankedBlocks(nodes,blocks,model),'Layout must be byte-deterministic');
 const sourceOrderLayout=arrangeRankedBlocks(nodes,blocks,model,{optimizePeers:false});
 for(let i=0;i<laid.length;i++)assert.equal(laid[i].position.y,sourceOrderLayout[i].position.y,'Peer optimization changed a vertical dependency level');
 const visible=new Set(scope.ids),byId=new Map(laid.map(n=>[n.id,n]));let checkedPrecedence=0,headingExceptions=0;
 for(const e of raw.logical_order||[]){
  const source=nearestVisible(model,e.source,visible),target=nearestVisible(model,e.target,visible);
  if(!source||!target||source===target)continue;
  if(blocks.some(b=>b.kind==='family'&&b.cardIds.includes(source)&&b.cardIds.includes(target)&&[source,target].includes(b.anchorId))){headingExceptions++;continue;}
  const a=byId.get(source),b=byId.get(target);
  const horizontal=raw.diana_version===2&&blocks.some(block=>
   block.kind==='family'&&block.cardIds.includes(source)&&block.cardIds.includes(target));
  const ahead=horizontal?a.position.x+a.width<=b.position.x:a.position.y+a.height<=b.position.y;
  assert(ahead,`Expected ${horizontal?'rightward':'downward'} precedence in ${JSON.stringify(view)}: ${source} -> ${target}`);checkedPrecedence++;
 }
 for(let i=0;i<laid.length;i++)for(let j=i+1;j<laid.length;j++)assert(!overlaps({...laid[i].position,...laid[i]},{...laid[j].position,...laid[j]}),`Overlapping cards: ${laid[i].id}/${laid[j].id}`);
 const geometry=blockGeometry(blocks,laid),roots=geometry.filter(b=>!b.parentId);
 for(let i=0;i<roots.length;i++)for(let j=i+1;j<roots.length;j++)assert(!overlaps(roots[i],roots[j]),`Overlapping blocks ${roots[i].id}/${roots[j].id}`);
 const expected=[...new Set(scope.edges.flatMap(e=>e.members.map(m=>m.id)))].sort();
 const actual=[...new Set(display.edges.flatMap(e=>e.members.map(m=>m.id)))].sort();
 assert.deepEqual(actual,expected,'Compression must retain every represented exact link');
 const endpointIds=new Set([...scope.ids,...blocks.map(b=>b.id)]);
 for(const e of display.edges)assert(endpointIds.has(e.source)&&endpointIds.has(e.target),'Missing display endpoint');
 if(view.expanded){const base=scopeFor(model,{...view,expanded:[]}),family=new Set(familyIds(model,view.focusId));
  assert.deepEqual(scope.ids.filter(id=>!family.has(id)).sort(),base.ids.filter(id=>!family.has(id)).sort(),'Expansion changed outside context');}
 results.push({view,cards:scope.ids.length,blocks:blocks.length,checkedPrecedence,headingExceptions,exactLinks:expected.length,projectedLines:scope.edges.filter(e=>!e.containment).length,displayLines:display.edges.filter(e=>!e.containment).length});
}
const index={format:'diana.navigation-index',version:'1.0.0',cards:Object.fromEntries(model.ranks.coordinates),order:model.ranks.sorted};
writeFileSync(resolve(output,'paper.navigation-index.json'),JSON.stringify(index,null,2)+'\n');
writeFileSync(resolve(output,'scope-audit.json'),JSON.stringify({passed:true,scopes:results.length,checks:'Deterministic measured packing; card/block overlap; exact edge preservation; valid endpoints; fixed expansion context.',results},null,2)+'\n');
console.log(JSON.stringify({passed:true,scopes:results.length,addresses:model.ranks.coordinates.size,examples:results.filter(r=>r.view.mode==='focus'&&!r.view.expanded&&['R5','R5c2','R3b'].includes(r.view.focusId))}));
