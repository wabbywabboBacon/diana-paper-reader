import test from 'node:test';
import assert from 'node:assert/strict';
import {statementText,referencesSelected,frontText} from '../src/statements.js';
test('render scientific meanings independently of typography and evidence',()=>{
 const s=(a,op,b,type='finding')=>statementText({a,op,b},type);
 assert.equal(s('A','neg','B'),'A ↔ B [−]');
 assert.equal(s('Change in A','pos','B'),'Change in A ↔ B [+]');
 assert.equal(s('A','define','B'),'A := B');
 assert.equal(s('A','equals','B'),'A = B');
 assert.equal(s('A','predicts','B','question'),'A —predicts→ B?');
 assert.equal(s('A','equals','?','question'),'A = ?');
 assert.equal(s('edges','swap','','method'),'Swap edges');
 assert.equal(s('density','score on','a scale','method'),'Score density on a scale');
 assert.equal(s('weight','divide','average','method'),'weight ÷ average');
 assert.equal(s('A','association','B','method'),'Test association · A ↔ B');
 assert.equal(frontText({semantic_front:'legacy'}),'legacy');
 assert.equal(frontText({v2:{condition:'In water',type:'finding',rows:[{a:'A',op:'down',qual:'ns'}]}}),'In water · A ↓ · ns');
});
test('selected statements match on block and frame',()=>{
 const refs=[['B1','F2'],['B2','F3']];
 assert.ok(referencesSelected(refs,[['B2','F3']]));
 assert.ok(!referencesSelected(refs,[['B3','F3']]));
 assert.ok(!referencesSelected(refs,[]));
});
