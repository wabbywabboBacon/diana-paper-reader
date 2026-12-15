import {test} from 'node:test';
import assert from 'node:assert/strict';
import {frontText,statementText,validateStatements} from '../src/statements.js';

function sample(row={},verbs={}){
  const refs=[['p','f']];
  return {statement_grammar:2,diana_version:2,verbs,cards:[{id:'a',semantic_refs:refs,
    v2:{type:'interpretation',condition:'',rows:[{a:'X',op:'reflect',b:'Y',refs,...row}]}}]};
}
test('paper verbs and front fields reject prose, aliases, malformed custom verbs and unknowns',()=>{
  for(const op of ['may reflect','reflects','could perhaps be interpreted as reflecting','can','greater than','>','depend','reflect on me']){
    assert.throws(()=>validateStatements(sample({op})));
  }
  for(const op of ['may reflect','may','perhaps','depend on','depends on','reflects','GT','exceed','can','relate to all','is caused by']){
    assert.throws(()=>validateStatements(sample({op},{[op]:'example'})),op);
  }
  validateStatements(sample({op:'vary with'},{'vary with':'Response varies with temperature'}));
  for(const row of [{a:'?'},{b:{items:['?','x']}},{negated:'yes'},{a:{items:[]}}, {a:'',op:'gt'}, {op:'gt',b:''}])
    assert.throws(()=>validateStatements(sample(row)));
});
test('grouped statements, negation, condition and qualifiers survive selection and loading',()=>{
  const data=sample({a:{items:['A','B'],qual:'alone'},op:'explain',negated:true,b:{expr:{a:'C',op:'association',b:'D'}}});
  const before=JSON.stringify(data);validateStatements(data);
  assert.equal(JSON.stringify(data),before);
  assert.equal(frontText(data.cards[0]),'[A & B] alone —✕ explain→ [C ↔ D]');
  assert.equal(statementText({a:'A',op:'predicts',b:'B'},'question',true),'A —predict?→ B');
  assert.equal(statementText({a:'A',op:'equals',b:'?'},'question',true),'A = ?');
  assert.equal(statementText({a:'A',op:'equals',b:'B'},'question',true),'A =? B');
  assert.equal(statementText({a:'samples',op:'fix in',b:'solution'},'method',true),'Fix samples in solution');
  assert.equal(statementText({a:'A',op:'multiply',b:'B'},'finding',true),'A × B');
  assert.equal(statementText({a:'A',op:'reflect',b:'B'},'interpretation'),'A reflect B');
});
test('exact targets and depth labels checked on both sides, including hidden detail settings',()=>{
  const group=b=>({expr:{a:'A',op:'explain',b}});
  for(const k of ['a','b']){
    validateStatements(sample({[k]:group(group('C'))}));
    assert.throws(()=>validateStatements(sample({[k]:group(group(group('D')))})),/short label/);
    validateStatements(sample({[k]:group(group({...group('D'),label:'signal'}))}));
    assert.throws(()=>validateStatements(sample({[k]:{...group('B'),refs:[['x','unknown']]}})),/missing grouped/);
  }
  const data=sample();
  const setting={semantic_refs:[['p','f']],v2:{type:'finding',a:'A',op:'may reflect',b:'B'}};
  data.cards[0].details=[{shared_settings:[setting]}];
  assert.throws(()=>validateStatements(data),/unknown operation/);
  setting.v2.op='reflect';
  validateStatements(data);
  setting.semantic_refs=[['p','missing']];
  assert.throws(()=>validateStatements(data),/unowned/);
});
