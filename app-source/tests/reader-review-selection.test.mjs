import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);
const {selectFocus,reviewFocus,reviewSections}=require('../../current/skills/diana-reading-transfer/scripts/reader/review-paper.cjs');

test('standard Focus review finds a source equation in the sidebar and its opening path',()=>{
 const ref={story_id:'story',step_id:'step'};
 const data={cards:[{id:'plain',details:[]},{id:'equation',details:[{id:'g',rows:[{id:'r',expression:'Combine',equation_refs:[ref]}]}]}],equation_stories:[{id:'story',steps:[{id:'step',expression:'x = a + b'}]}]};
 const before=structuredClone(data),selected=selectFocus(data);
 assert.equal(selected.card.id,'equation');assert.deepEqual(selected.groups,['g']);
 assert.deepEqual(selected.equationRef,ref);assert.equal(selected.expression,'x = a + b');assert.deepEqual(data,before);
 assert.equal(selectFocus(data,'plain').card.id,'plain');
});

test('sections are opt-in and omit empty parts',()=>{
 const data={roots:{background:[],methods:['m'],results:['r'],discussion:[]}};
 assert.deepEqual(reviewSections(data,{}),[]);
 assert.deepEqual(reviewSections(data,{sections:true}),['methods','results']);
});

test('review favors a complex projected detail card and a displayed calculation over inline notation',async()=>{
 const refs=['symbol','calculation'].map(step_id=>({story_id:'example',step_id}));
 const data={cards:[
   {id:'front-only',equation_refs:refs,details:[{id:'a',rows:Array.from({length:8},(_,i)=>({id:'row'+i}))}],
    detail_plan:{groups:[],onFront:[]}},
   {id:'simple',details:[{id:'b',rows:[{id:'r',equation_refs:refs}]}]},
   {id:'complex',details:[{id:'c',rows:[{id:'s',equation_refs:refs},{id:'t'}]}]},
   {id:'plain',details:[{id:'d',rows:[{id:'x'},{id:'y'},{id:'z'}]}]},
 ],equation_stories:[{id:'example',steps:[
   {id:'symbol',expression:'i = 1',display_math:{placement:'inline'}},
   {id:'calculation',expression:'x = a + b',display_math:{placement:'detail'},source_ref:'P2'},
 ]}]};
 const before=structuredClone(data),selected=await reviewFocus(data);
 assert.equal(selected.card.id,'complex');
 assert.equal(selected.rows,2);
 assert.deepEqual(selected.equationRef,refs[1]);
 assert.equal(selected.equationSource,'P2');
 assert.deepEqual((await reviewFocus(data,'front-only')).card.details,[]);
 assert.deepEqual(data,before);
});

test('without equations, prefer the most detailed card and allow a paper without details',async()=>{
 const data={cards:[{id:'a',details:[]},{id:'b',details:[{id:'g',rows:[{id:'r'}]}]}]};
 assert.equal((await reviewFocus(data)).card.id,'b');
 data.cards.pop();
 assert.equal((await reviewFocus(data)).card.id,'a');
 await assert.rejects(reviewFocus(data,'absent'),/Unknown Focus card/);
});

test('standard review still detects legacy literal formula details',()=>{
 const data={cards:[{id:'legacy',details:[{id:'g',calculation:{expression:'x = a + b'},rows:[{expression:'x = a + b'}]}]}]};
 const selected=selectFocus(data);assert.equal(selected.expression,'x = a + b');assert.equal(selected.hasDisplay,true);assert.equal(selected.equationRef,undefined);
});
