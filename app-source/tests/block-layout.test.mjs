import test from 'node:test';
import assert from 'node:assert/strict';
import {arrangeBlocks,blockGeometry,repairBlocks,placeExpandedFamily} from '../src/block-layout.js';
const node=(id,x=0,y=0,width=100,height=60)=>({id,position:{x,y},width,height});
const row=async items=>items.map((n,i)=>({...n,position:{x:items.slice(0,i).reduce((s,v)=>s+v.width+80,0),y:0}}));
const overlap=(a,b)=>a.x < b.x+b.width && a.x+a.width > b.x && a.y < b.y+b.height && a.y+a.height > b.y;

test('nested layout reserves headers and separates sibling containers',async()=>{
 const nodes=['a','b','c','d'].map(id=>node(id));
 const blocks=[{id:'outer',cardIds:['a','b','c']},{id:'family',parentId:'outer',cardIds:['a','b']},{id:'other',cardIds:['d']}];
 const laid=await arrangeBlocks(nodes,[{id:'e',source:'b',target:'d'}],blocks,row);
 const boxes=blockGeometry(blocks,laid), outer=boxes.find(x=>x.id==='outer'), inner=boxes.find(x=>x.id==='family'), other=boxes.find(x=>x.id==='other');
 assert.ok(inner.x>outer.x && inner.y>outer.y);
 assert.ok(inner.x+inner.width<=outer.x+outer.width && inner.y+inner.height<=outer.y+outer.height);
 assert.equal(overlap(outer,other),false);
 assert.equal(new Set(laid.map(n=>n.id)).size,4);
});

test('expansion repair fixes anchor and moves neighbors as whole groups right or down',()=>{
 const nodes=[node('a',0,0,180,100),node('b',150,0),node('c',270,0),node('d',400,0)];
 const blocks=[{id:'anchor',cardIds:['a']},{id:'pair',cardIds:['b','c']},{id:'last',cardIds:['d']}];
 const repaired=repairBlocks(nodes,blocks,'a');
 assert.deepEqual(repaired[0].position,nodes[0].position);
 const delta=id=>{const i=nodes.findIndex(n=>n.id===id);return {x:repaired[i].position.x-nodes[i].position.x,y:repaired[i].position.y-nodes[i].position.y}};
 assert.deepEqual(delta('b'),delta('c'));
 for(const n of repaired){const d=delta(n.id);assert.ok(d.x>=0 && d.y>=0)}
 const boxes=blockGeometry(blocks,repaired);
 for(let i=0;i<boxes.length;i++) for(let j=i+1;j<boxes.length;j++)assert.equal(overlap(boxes[i],boxes[j]),false);
});

test('nested expansion repairs inside family and pushes enclosing neighbor intact',()=>{
 const nodes=[node('a',50,100,100,160),node('b',50,220),node('c',190,220),node('d',350,100),node('e',470,100)];
 const blocks=[{id:'focus',cardIds:['a','b','c']},{id:'family',parentId:'focus',cardIds:['a','b']},{id:'neighbor',cardIds:['d','e']}];
 const repaired=repairBlocks(nodes,blocks,'a');
 const get=id=>repaired.find(n=>n.id===id);
 const delta=id=>{const old=nodes.find(n=>n.id===id),n=get(id);return {x:n.position.x-old.position.x,y:n.position.y-old.position.y}};
 assert.deepEqual(delta('a'),{x:0,y:0});
 assert.deepEqual(delta('d'),delta('e'));
 for(const n of repaired){const d=delta(n.id);assert.ok(d.x>=0&&d.y>=0)}
 const boxes=blockGeometry(blocks,repaired);
 assert.equal(overlap(boxes.find(b=>b.id==='focus'),boxes.find(b=>b.id==='neighbor')),false);
 const card=n=>({...n.position,width:n.width,height:n.height});
 assert.equal(overlap(card(get('a')),card(get('b'))),false);
 assert.equal(overlap(boxes.find(b=>b.id==='family'),card(get('c'))),false);
});

test('root lays out downward while block interiors use rightward direction',async()=>{
 const calls=[];const arrange=async(items,edges,kind,options)=>{calls.push(options.direction);return row(items)};
 await arrangeBlocks([node('a'),node('b'),node('c')],[],[{id:'outer',cardIds:['a','b']}],arrange);
 assert.deepEqual(calls,['RIGHT','DOWN']);
});

test('independent family wraps compactly while retaining parent anchor and identities',()=>{
 const nodes=[node('p',100,100),node('a',600,100),node('b',600,250),node('c',600,400),node('other',1000,100)];
 const blocks=[{id:'family:p',anchorId:'p',arrangement:'independent',cardIds:['p','a','b','c']}];
 const out=placeExpandedFamily(nodes,blocks,'p'),get=id=>out.find(n=>n.id===id);
 assert.deepEqual(get('p').position,{x:100,y:100});
 assert.equal(get('a').position.y,get('b').position.y);assert(get('c').position.y>get('a').position.y);
 assert.deepEqual(new Set(out.map(n=>n.id)),new Set(nodes.map(n=>n.id)));
});

test('sequence family stays in a single ordered row',()=>{
 const nodes=['p','a','b','c'].map(id=>node(id));
 const out=placeExpandedFamily(nodes,[{id:'family:p',anchorId:'p',arrangement:'sequence',cardIds:['p','a','b','c']}],'p');
 const child=out.slice(1);assert(child.every(n=>n.position.y===child[0].position.y));assert(child[0].position.x<child[1].position.x&&child[1].position.x<child[2].position.x);
});


test('one directed pair stays ordered while independent siblings wrap',()=>{
 const nodes=['p','a','b','c','d'].map(id=>node(id));
 const blocks=[{id:'family:p',anchorId:'p',arrangement:'independent',cardIds:['p','a','b','c','d']}];
 const out=placeExpandedFamily(nodes,blocks,'p',[{source:'b',target:'a',direction:'directed'}]);
 const get=id=>out.find(n=>n.id===id).position;
 assert.equal(get('a').y,get('b').y);assert(get('b').x<get('a').x);
 assert.equal(get('c').y,get('d').y);assert.notEqual(get('a').y,get('c').y);
});
