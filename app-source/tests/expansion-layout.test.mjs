import test from 'node:test';
import assert from 'node:assert/strict';
import {collapseExpansion,expansionBounds,placeRankedExpansion,recordExpansion} from '../src/expansion-layout.js';

const node=(id,x=0,y=0,height=100)=>({id,width:200,height,position:{x,y}});
const section=(id,...cardIds)=>({id,kind:'section',cardIds});
const family=(id,anchorId,...children)=>({id,anchorId,kind:'family',cardIds:[anchorId,...children]});
const positions=nodes=>Object.fromEntries(nodes.map(n=>[n.id,n.position]));
function expand(old,prior,added,blocks,id,order=[]){
 const nodes=[...old,...added],sorted=nodes.map(n=>n.id);
 const model={raw:{diana_version:2,logical_order:order},ranks:{sorted,coordinates:new Map()}};
 return placeRankedExpansion(nodes,blocks,id,model,expansionBounds(old,prior));
}

test('expansion uses free space, pushing only the obstructing peer as a unit',()=>{
 const prior=[section('first','a'),section('near','b','c'),section('far','d')];
 const old=[node('a',100,200),node('b',412,200),node('c',412,364),node('d',1400,200)];
 const blocks=[family('first','a','child'),...prior.slice(1)];
 const next=expand(old,prior,[node('child')],blocks,'a');
 const p=positions(next);
 assert.deepEqual(p.a,old[0].position);
 assert.deepEqual(p.child,{x:364,y:200});
 assert.deepEqual(p.b,{x:676,y:200});
 assert.deepEqual(p.c,{x:676,y:364});
 assert.deepEqual(p.d,old.at(-1).position);
 assert.deepEqual(old[1].position,{x:412,y:200});
});

test('new column keeps the parent, earlier siblings and unrelated ranks stable',()=>{
 const old=[node('a',100,200),node('b',364,200),node('c',628,200),node('d',1900,550)];
 const prior=[family('home','a','b','c'),section('other','d')];
 const blocks=[family('home','a','b','nested','c'),{...family('sub','b','nested'),parentId:'home'},prior[1]];
 const next=expand(old,prior,[node('nested',0,0,450)],blocks,'b');
 const p=positions(next);
 for(const id of ['a','b','d'])assert.deepEqual(p[id],positions(old)[id]);
 assert.equal(p.c.x,p.nested.x+200+24+64);
 assert.equal(p.c.y,200);
});

test('only the ranks reached by a growing column move, with room for routing',()=>{
 const prior=[section('first','a'),section('near','b'),section('far','c')];
 const old=[node('a',0,0),node('b',0,292),node('c',0,1700)];
 const blocks=[family('first','a','child','second'),...prior.slice(1)];
 const next=expand(old,prior,[node('child'),node('second')],blocks,'a');
 const p=positions(next);
 assert.deepEqual(p.a,{x:0,y:0});
 assert.equal(p.b.y,p.second.y+100+24+120+48);
 assert.deepEqual(p.c,old.at(-1).position);
});

test('reverse collapse restores each exact layout, including Show more',()=>{
 const initial={a:{x:30,y:100},b:{x:450,y:100}};
 const first={...initial,b:{x:800,y:100},child:{x:400,y:100}};
 const more={...first,b:{x:900,y:100},extra:{x:600,y:100}};
 const last={...more,next:{x:1200,y:100}};
 let trail=recordExpansion([],'a',initial,first);
 trail=recordExpansion(trail,'a',first,more);
 trail=recordExpansion(trail,'b',more,last);
 const previous=collapseExpansion({positions:last,expansionTrail:trail},'b');
 assert.deepEqual(previous.positions,more);
 assert.deepEqual(collapseExpansion(previous,'a'),{positions:initial,expansionTrail:[]});
 assert.deepEqual(collapseExpansion({positions:last,expansionTrail:trail},'a'),{positions:last,expansionTrail:[]});
});
