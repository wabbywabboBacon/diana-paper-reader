import test from 'node:test';
import assert from 'node:assert/strict';
import {arrangeRankedBlocks,repairRankedBlock} from '../src/ranked-layout.js';
import {blockGeometry,blockHeader} from '../src/block-layout.js';
import {overlappingPairs} from '../src/layout.js';
import {blocksFor} from '../src/block-model.js';
const model={ranks:{sorted:['a','b','c'],coordinates:new Map()},raw:{view_blocks:[{id:'one',label:'One',members:['a','b']},{id:'two',label:'Two',members:['c']}]},cards:new Map()};

function peerSections(){
 const sorted=['question','input','left','right','note','joint','other','finding','interpretation'];
 const parts=['background',...Array(6).fill('methods'),'results','discussion'];
 const coordinates=new Map(sorted.map((id,i)=>[id,{part:parts[i]}]));
 const blocks=sorted.map(id=>({id:'b-'+id,cardIds:[id]}));
 const nodes=sorted.map(id=>({id,width:330,height:id==='right'?275:150}));
 const raw={diana_version:2,
  view_blocks:blocks.map((b,i)=>({id:b.id,order:i,members:b.cardIds,part:parts[i]})),
  logical_order:[['question','input'],['input','left'],['input','right'],['left','joint'],['right','joint'],['left','other'],['joint','finding']]
   .map(([source,target])=>({source,target})),
  links:[{source:'note',target:'left',v2:{type:'Reference',role:'resource'}}]};
 const m={raw,ranks:{sorted,coordinates}};
 return {nodes,blocks,m};
}
const boxes=(nodes,blocks)=>Object.fromEntries(blockGeometry(blocks,nodes).map(b=>[b.cardIds[0],b]));

test('v2 peer blocks take dependency rows within each part and software occupies the flank',()=>{
 const {nodes,blocks,m}=peerSections();
 blocks.find(b=>b.id==='b-left').introduction={text:'Long introduction. '.repeat(8)};
 const laid=arrangeRankedBlocks(nodes,blocks,m);
 const b=boxes(laid,blocks);
 assert(b.question.y+b.question.height<b.input.y);
 assert(b.input.y+b.input.height<b.left.y);
 assert.equal(b.left.y,b.right.y);
 assert.equal(b.joint.y,b.other.y);
 assert(b.joint.y>Math.max(b.left.y+b.left.height,b.right.y+b.right.height));
 assert(b.finding.y>b.joint.y+b.joint.height);
 assert(b.interpretation.y>b.finding.y+b.finding.height);
 assert(b.note.x>b.input.x+b.input.width&&b.note.y>b.input.y&&b.note.y<b.left.y);
 assert.deepEqual(overlappingPairs(laid),[]);
 assert.deepEqual(laid,arrangeRankedBlocks(nodes,blocks,m));
});
test('resource detection checks hidden children, mixed links, missing labels and precedence',()=>{
 for(const kind of ['mixed','unknown','unlinked','ranked']){
  const {nodes,blocks,m}=peerSections();
  m.raw.view_blocks.find(b=>b.id==='b-note').members=['note','note-child'];
  if(kind==='mixed')m.raw.links.push({source:'other',target:'note-child',v2:{type:'Process',role:'input'}});
  if(kind==='unknown')m.raw.links.push({source:'note',target:'joint'});
  if(kind==='unlinked')m.raw.links=[];
  if(kind==='ranked')m.raw.logical_order.push({source:'note',target:'joint'});
  const b=boxes(arrangeRankedBlocks(nodes,blocks,m),blocks);
  assert.equal(b.note.y,b.input.y,kind);
 }
});
test('v2 inline expansion and subsequent resizing keep the anchor, peers, and distant manual offsets',()=>{
 const {nodes,blocks,m}=peerSections();
 const initial=arrangeRankedBlocks(nodes,blocks,m);
 const anchor=initial.find(n=>n.id==='left').position;
 const remote=initial.find(n=>n.id==='interpretation').position;
 remote.x+=600;remote.y+=1500;
 const withChild=[...initial,{id:'new',width:310,height:570,position:{x:0,y:0}}];
 Object.assign(blocks.find(b=>b.id==='b-left'),{kind:'family',anchorId:'left',cardIds:['left','new']});
 const expanded=repairRankedBlock(withChild,blocks,'left',m);
 const resized=repairRankedBlock(expanded.map(n=>n.id==='left'?{...n,width:600,height:700}:n),blocks,'left',m);
 for(const laid of [expanded,resized]){
  const b=boxes(laid,blocks);
  assert.deepEqual(laid.find(n=>n.id==='left').position,anchor);
  assert.deepEqual(laid.find(n=>n.id==='interpretation').position,remote);
  assert.equal(b.left.y,b.right.y);
  assert.equal(b.joint.y,b.other.y);
  assert(b.left.x+b.left.width<b.right.x||b.right.x+b.right.width<b.left.x);
  assert(b.left.y+b.left.height<b.joint.y);
  assert.deepEqual(overlappingPairs(laid),[]);
 }
});
test('forks share a row, joins wait for every prerequisite, and five peers do not wrap',()=>{
 const ids=['a','b','c','d','e','f','g','h'];
 const m={ranks:{sorted:ids,coordinates:new Map()},raw:{logical_order:[...['b','c','d','e','f'].map(target=>({source:'a',target})),{source:'b',target:'g'},{source:'g',target:'h'},{source:'f',target:'h'}]}};
 const p=Object.fromEntries(arrangeRankedBlocks(ids.map(id=>({id,width:100,height:50})),[{id:'block',cardIds:ids}],m).map(n=>[n.id,n.position]));
 assert(p.a.y<p.b.y);assert.equal(new Set(['b','c','d','e','f'].map(id=>p[id].y)).size,1);
 assert.equal(new Set(['b','c','d','e','f'].map(id=>p[id].x)).size,5);
 assert(p.g.y>p.b.y&&p.h.y>p.g.y&&p.h.y>p.f.y);
});
test('peer swaps shorten links without moving cards to a different dependency row',()=>{
 const ids=['a','b','c','d'];
 const m={ranks:{sorted:ids,coordinates:new Map()},raw:{logical_order:[{source:'a',target:'d'},{source:'b',target:'c'}]}};
 const nodes=ids.map(id=>({id,width:100,height:50})),blocks=[{id:'group',cardIds:ids}];
 const before=arrangeRankedBlocks(nodes,blocks,m,{optimizePeers:false}),after=arrangeRankedBlocks(nodes,blocks,m);
 const p=Object.fromEntries(before.map(n=>[n.id,n.position])),q=Object.fromEntries(after.map(n=>[n.id,n.position]));
 const length=ps=>m.raw.logical_order.reduce((s,e)=>s+Math.abs(ps[e.source].x-ps[e.target].x),0);
 assert(length(q)<length(p));for(const id of ids)assert.equal(p[id].y,q[id].y);
 assert.deepEqual(overlappingPairs(after),[]);assert.deepEqual(after,arrangeRankedBlocks(nodes,blocks,m));
});
test('scientific return arrows do not determine dependency rows',()=>{
 const ids=['a','b','c'],nodes=ids.map(id=>({id,width:100,height:50}));
 const m={ranks:{sorted:ids,coordinates:new Map()},raw:{logical_order:[{source:'a',target:'b'}],links:[{source:'b',target:'a',returnLink:true}]}};
 const p=Object.fromEntries(arrangeRankedBlocks(nodes,[{id:'block',cardIds:ids}],m).map(n=>[n.id,n.position]));
 assert(p.b.y>p.a.y);assert.equal(p.c.y,p.a.y);
});
test('inline expansion reuses dependency rows and holds the parent and distant context',()=>{
 const ids=['root','a','b','c','outside'];
 const m={ranks:{sorted:ids,coordinates:new Map()},raw:{logical_order:[{source:'a',target:'c'},{source:'b',target:'c'}]}};
 const nodes=ids.map(id=>({id,width:100,height:50,position:id==='outside'?{x:2000,y:2000}:{x:300,y:200}}));
 const blocks=[{id:'family',kind:'family',anchorId:'root',cardIds:ids.slice(0,4)},{id:'other',cardIds:['outside']}];
 const laid=repairRankedBlock(nodes,blocks,'root',m),p=Object.fromEntries(laid.map(n=>[n.id,n.position]));
 assert.deepEqual(p.root,{x:300,y:200});assert.deepEqual(p.outside,{x:2000,y:2000});assert.equal(p.a.y,p.b.y);assert(p.c.y>p.a.y);assert(p.a.y>p.root.y);assert.deepEqual(overlappingPairs(laid),[]);
});
test('detail growth keeps peer rows aligned and following dependencies below the grown card',()=>{
 const ids=['a','b','c','later'],m={ranks:{sorted:ids,coordinates:new Map()},raw:{logical_order:[{source:'a',target:'c'},{source:'b',target:'c'},{source:'c',target:'later'}]}};
 const blocks=[{id:'one',cardIds:['a','b','c']},{id:'two',cardIds:['later']}];
 const original=arrangeRankedBlocks(ids.map(id=>({id,width:100,height:50})),blocks,m);
 const grown=original.map(n=>n.id==='a'?{...n,height:450}:n),laid=repairRankedBlock(grown,blocks,'a',m),byId=new Map(laid.map(n=>[n.id,n]));
 assert.deepEqual(byId.get('a').position,original[0].position);assert.equal(byId.get('a').position.y,byId.get('b').position.y);
 assert(byId.get('c').position.y>byId.get('a').position.y+450);
 assert(byId.get('later').position.y>byId.get('c').position.y+50);assert.deepEqual(overlappingPairs(laid),[]);
});
test('anchored nested growth moves earlier blocks upward and preserves root order',()=>{
 const ids=['before','root','nested','leaf','after'];
 const m={ranks:{sorted:ids,coordinates:new Map(ids.map(id=>[id,{part:'results'}]))},raw:{view_blocks:[{id:'before-block',order:1},{id:'home',order:2},{id:'after-block',order:3}],logical_order:[{source:'nested',target:'leaf'}]}};
 const blocks=[{id:'before-block',cardIds:['before']},{id:'home',cardIds:['root','nested','leaf']},{id:'family',kind:'family',anchorId:'root',parentId:'home',cardIds:['root','nested','leaf']},{id:'after-block',cardIds:['after']}];
 const initial=arrangeRankedBlocks(ids.map(id=>({id,width:100,height:50})),blocks,m);
 const grown=initial.map(n=>n.id==='nested'?{...n,height:500}:n);
 const laid=repairRankedBlock(grown,blocks,'leaf',m),p=Object.fromEntries(laid.map(n=>[n.id,n.position]));
 assert.deepEqual(p.leaf,initial.find(n=>n.id==='leaf').position);
 assert(p.before.y<initial.find(n=>n.id==='before').position.y);
 assert(p.before.y+50<p.root.y);assert(p.after.y>p.leaf.y+50);assert.deepEqual(overlappingPairs(laid),[]);
});
test('family header centers over children without changing their reading order',()=>{
 const ids=['a','b','c'];const m={ranks:{sorted:ids,coordinates:new Map()},raw:{}};
 const nodes=ids.map(id=>({id,width:100,height:50}));
 const layout=arrangeRankedBlocks(nodes,[{id:'family',kind:'family',anchorId:'a',cardIds:ids}],m);
 const p=Object.fromEntries(layout.map(n=>[n.id,n.position]));
 assert.equal(p.a.x+50,(p.b.x+p.c.x+100)/2);assert(p.b.x<p.c.x);assert(p.a.y<p.b.y);
});
test('measured layout is deterministic and has no overlaps',()=>{const nodes=['a','b','c'].map((id,i)=>({id,measured:{width:200+i*30,height:100+i*20}}));const blocks=blocksFor(model,{mode:'focus',focusId:'a'},{ids:['a','b','c']});const a=arrangeRankedBlocks(nodes,blocks,model);assert.deepEqual(a,arrangeRankedBlocks(nodes,blocks,model));assert.deepEqual(overlappingPairs(a),[]);assert.ok(a[2].position.y>a[0].position.y);});
test('partial singleton keeps its label',()=>{const blocks=blocksFor(model,{mode:'section',section:'x'},{ids:['b']});assert.equal(blocks.length,1);assert.equal(blocks[0].label,'One');assert.deepEqual(blocks[0].cardIds,['b']);});
test('nested family reserves space against unrelated cards and blocks',()=>{const m={...model,ranks:{...model.ranks,sorted:['a','b','c','d']}};const nodes=['a','b','c','d'].map(id=>({id,width:200,height:120}));const blocks=[{id:'one',cardIds:['a','b','c']},{id:'family:a',cardIds:['a','b'],parentId:'one'},{id:'two',cardIds:['d']}];const result=arrangeRankedBlocks(nodes,blocks,m);assert.deepEqual(overlappingPairs(result),[]);const byId=new Map(result.map(n=>[n.id,n]));assert.ok(byId.get('c').position.x>=Math.max(byId.get('a').position.x,byId.get('b').position.x)+200);assert.ok(byId.get('d').position.y>Math.max(...['a','b','c'].map(id=>byId.get(id).position.y+120)));});
test('block dependency overrides interleaved card order',()=>{const ranks={sorted:['a','b','c'],coordinates:new Map(['a','b','c'].map(id=>[id,{part:'results'}]))};const m={ranks,raw:{view_blocks:[{id:'A',order:1},{id:'B',order:2}],logical_order:[{source:'b',target:'c'}]}};const nodes=['a','b','c'].map(id=>({id,width:100,height:50}));const blocks=[{id:'A',cardIds:['a','c']},{id:'B',cardIds:['b']}];const laid=arrangeRankedBlocks(nodes,blocks,m);const p=Object.fromEntries(laid.map(n=>[n.id,n.position]));assert.ok(p.b.y<p.a.y);});
test('block precedence cycle is reported',()=>{const ranks={sorted:['a','b'],coordinates:new Map(['a','b'].map(id=>[id,{part:'results'}]))};const m={ranks,raw:{logical_order:[{source:'a',target:'b'},{source:'b',target:'a'}]}};assert.throws(()=>arrangeRankedBlocks([{id:'a'},{id:'b'}],[{id:'A',cardIds:['a']},{id:'B',cardIds:['b']}],m),/block precedence cycle/);});
test('family anchor stays above an explicit sequence of dependency rows',()=>{const ids=['a','b','c','d','e'];const m={ranks:{sorted:['b','c','d','e','a'],coordinates:new Map(ids.map(id=>[id,{part:'results'}]))},raw:{}};const nodes=ids.map(id=>({id,width:100,height:50}));const laid=arrangeRankedBlocks(nodes,[{id:'block',cardIds:ids},{id:'family:a',kind:'family',anchorId:'a',arrangement:'sequence',cardIds:ids.slice(0,5)}],m);const p=Object.fromEntries(laid.map(n=>[n.id,n.position]));assert.ok(p.a.y<p.b.y);assert.ok(p.b.y<p.c.y&&p.c.y<p.d.y&&p.d.y<p.e.y);assert.equal(p.b.x,p.e.x);});
test('hidden child precedence orders collapsed visible families inside and across blocks',()=>{const ids=['task','training','analysis','stim'];const m={ranks:{sorted:ids,coordinates:new Map(ids.map(id=>[id,{part:'methods'}]))},parents:new Map([['training-child',['training']],['stim-child',['stim']],['analysis-child',['analysis']]]),raw:{logical_order:[{source:'training-child',target:'task'},{source:'stim-child',target:'analysis-child'}],view_blocks:[{id:'methods',order:1},{id:'analysis-block',order:2}]}};const nodes=ids.map(id=>({id,width:100,height:50}));const p=Object.fromEntries(arrangeRankedBlocks(nodes,[{id:'methods',cardIds:['task','training','stim']},{id:'analysis-block',cardIds:['analysis']}],m).map(n=>[n.id,n.position]));assert.ok(p.training.y<p.task.y);assert.ok(p.stim.y<p.analysis.y);});
test('expanded children impose order without displacing family header',()=>{const ids=['task','training','training-child'];const m={ranks:{sorted:ids,coordinates:new Map(ids.map(id=>[id,{part:'methods'}]))},parents:new Map([['training-child',['training']]]),raw:{logical_order:[{source:'training-child',target:'task'},{source:'training-child',target:'training'}]}};const nodes=ids.map(id=>({id,width:100,height:50}));const p=Object.fromEntries(arrangeRankedBlocks(nodes,[{id:'methods',cardIds:ids},{id:'family',kind:'family',anchorId:'training',cardIds:['training','training-child']}],m).map(n=>[n.id,n.position]));assert.ok(p.training.y<p['training-child'].y);assert.ok(p.training.y<p.task.y);});
test('aggregate-only group cycle is explicit',()=>{const ids=['a','b','c','d'];const m={ranks:{sorted:ids,coordinates:new Map(ids.map(id=>[id,{part:'methods'}]))},raw:{logical_order:[{source:'a',target:'c'},{source:'d',target:'b'}]}};const nodes=ids.map(id=>({id,width:100,height:50}));assert.throws(()=>arrangeRankedBlocks(nodes,[{id:'block',cardIds:ids},{id:'left',kind:'family',cardIds:['a','b']},{id:'right',kind:'family',cardIds:['c','d']}],m),/group block precedence cycle/);});
test('family matching the whole selected block retains label and places its anchor first',()=>{const ids=['child','root'];const m={ranks:{sorted:ids,coordinates:new Map(ids.map(id=>[id,{part:'results'}]))},raw:{view_blocks:[{id:'home',label:'Results',members:ids}],logical_order:[{source:'child',target:'root'}]},cards:new Map([['root',{children:['child'],arrangement:'sequence'}],['child',{children:[]}]])};const blocks=blocksFor(m,{mode:'branch',focusId:'root'},{ids});assert.equal(blocks.length,1);assert.equal(blocks[0].id,'home');assert.equal(blocks[0].label,'Results');assert.equal(blocks[0].kind,'family');assert.equal(blocks[0].anchorId,'root');const laid=arrangeRankedBlocks(ids.map(id=>({id,width:100,height:50})),blocks,m);const p=Object.fromEntries(laid.map(n=>[n.id,n.position]));assert.ok(p.root.y<p.child.y);});
test('nested expanded families use the smallest containing parent without overlap',()=>{const ids=['root','middle','inner','leaf','other'];const children={root:['middle','other'],middle:['inner'],inner:['leaf'],leaf:[],other:[]};const m={ranks:{sorted:ids,coordinates:new Map(ids.map(id=>[id,{part:'results'}]))},raw:{view_blocks:[{id:'home',label:'Home',members:ids}]},cards:new Map(ids.map(id=>[id,{children:children[id]}]))};const blocks=blocksFor(m,{mode:'branch',focusId:'root',expanded:['middle','inner']},{ids});assert.equal(blocks.find(b=>b.id==='family:middle').parentId,'home');assert.equal(blocks.find(b=>b.id==='family:inner').parentId,'family:middle');const laid=arrangeRankedBlocks(ids.map(id=>({id,width:100,height:50})),blocks,m);assert.deepEqual(overlappingPairs(laid),[]);});


test('partial Focus retains reviewed introduction and reserves a width-aware header',()=>{
 const introduction={text:'Participants performed a decision task and researchers arranged repeated sessions. '.repeat(3),card_ids:['c'],source_refs:['source']};
 const m={...model,raw:{view_blocks:[{id:'one',label:'One',members:['a','b'],introduction}]}};
 const blocks=blocksFor(m,{mode:'focus',focusId:'a'},{ids:['a']});
 assert.deepEqual(blocks[0].introduction,introduction);
 const nodes=arrangeRankedBlocks([{id:'a',width:300,height:50}],blocks,m);
 const box=blockGeometry(blocks,nodes)[0];
 assert.equal(nodes[0].position.y-box.y,blockHeader(blocks[0],box.width));
 assert(blockHeader(blocks[0],720)<blockHeader(blocks[0],340));
 assert.equal(blockHeader({},340),48);
 const legacy=arrangeRankedBlocks([{id:'a',width:300,height:50}],[{id:'one',cardIds:['a']}],m);
 assert.equal(nodes[0].position.y-legacy[0].position.y,blockHeader(blocks[0],box.width)-48);
});
