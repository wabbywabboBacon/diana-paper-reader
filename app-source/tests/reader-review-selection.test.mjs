import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);
const {selectFocus}=require('../../current/skills/diana-reading-transfer/scripts/reader/review-paper.cjs');

test('standard six-view review finds a source equation in the sidebar and its opening path',()=>{
 const ref={story_id:'story',step_id:'step'};
 const data={cards:[{id:'plain',details:[]},{id:'equation',details:[{id:'g',rows:[{id:'r',expression:'Combine',equation_refs:[ref]}]}]}],equation_stories:[{id:'story',steps:[{id:'step',expression:'x = a + b'}]}]};
 const before=structuredClone(data),selected=selectFocus(data);
 assert.equal(selected.card.id,'equation');assert.deepEqual(selected.groups,['g']);
 assert.deepEqual(selected.equationRef,ref);assert.equal(selected.expression,'x = a + b');assert.deepEqual(data,before);
 assert.equal(selectFocus(data,'plain').card.id,'plain');
});

test('standard review still detects legacy literal formula details',()=>{
 const data={cards:[{id:'legacy',details:[{id:'g',calculation:{expression:'x = a + b'},rows:[{expression:'x = a + b'}]}]}]};
 const selected=selectFocus(data);assert.equal(selected.expression,'x = a + b');assert.equal(selected.hasDisplay,true);assert.equal(selected.equationRef,undefined);
});
