import test from 'node:test';
import assert from 'node:assert/strict';
import {prepareData} from '../src/map-model.js';
import {getEquationStep} from '../src/equation-stories.js';

function fixture() {
  const step = {id:'sum',semantic_refs:[['P','F']],source_ref:'P',source_sha256:'a'.repeat(64),span:[3,8],
    expression:'x=a+b',inputs:'Two activities',operation:'Add',output_meaning:'Group activity',symbols:[{symbol:'x',meaning:'Group activity',ground_id:'G'}]};
  const ref={story_id:'pairing',step_id:'sum'};
  return {format:'diana.reading-map',version:'0.1.0',paper:{id:'p',title:'Paper'},
    cards:[{id:'c',part:'methods',title:'Combine',natural:'Combine',semantic_front:'Combine',children:[],source_refs:['P'],
      title_semantic_refs:[['P','F']],equation_refs:[ref],details:[{id:'g',rows:[{id:'r',expression:'Add',semantic_refs:[['P','F']],equation_refs:[{...ref}]}],children:[]}]}],
    sources:[{block_id:'P',text:'😀: x=a+b end'}],grounds:[{ground_id:'G'}],links:[],claims:[],
    roots:{background:[],methods:['c'],results:[],discussion:[]},overview:['c'],
    equation_stories:[{id:'pairing',title:'Combine regions',purpose:'Compare larger groups',steps:[step]}]};
}

test('ordered shared stories preserve input, reuse refs and extract Unicode codepoints',()=>{
  const raw=fixture(), second=structuredClone(raw.equation_stories[0].steps[0]);second.id='repeat';
  raw.equation_stories[0].steps.push(second);raw.cards[0].equation_refs.push({story_id:'pairing',step_id:'repeat'});
  const before=structuredClone(raw), model=prepareData(raw);
  assert.deepEqual(raw,before);
  assert.deepEqual(model.equationStories.get('pairing').steps.map(s=>s.id),['sum','repeat']);
  assert.equal(getEquationStep(model.equationStories,raw.cards[0].equation_refs[0]).step.expression,'x=a+b');
  assert.equal(getEquationStep(model.equationStories,{story_id:'missing'}),null);
  assert.deepEqual(prepareData(raw).equationStories,model.equationStories);
});

test('rejects malformed stories, stale expressions, bad spans and dangling placements',()=>{
  const mutations=[
    d=>d.equation_stories.push(structuredClone(d.equation_stories[0])),
    d=>d.equation_stories[0].steps.push(structuredClone(d.equation_stories[0].steps[0])),
    d=>d.equation_stories[0].steps[0].expression='invented',
    d=>d.equation_stories[0].steps[0].span=[3,999],
    d=>d.equation_stories[0].steps[0].span=[true,8],
    d=>d.equation_stories[0].steps[0].source_ref='absent',
    d=>d.equation_stories[0].steps[0].source_sha256='malformed',
    d=>d.equation_stories[0].steps[0].symbols[0].ground_id='absent',
    d=>d.equation_stories[0].steps[0].semantic_refs=[['P','absent']],
    d=>d.equation_stories[0].steps[0].operation=' ',
    d=>d.cards[0].equation_refs[0].step_id='absent',
    d=>d.cards[0].equation_refs.push({...d.cards[0].equation_refs[0]}),
    d=>{d.cards[0].equation_refs=[];d.cards[0].details[0].rows[0].equation_refs=[];},
    d=>{delete d.equation_stories;},
    d=>{d.equation_stories=null;},
    d=>{d.cards[0].details[0].rows[0].terms=[{equation_refs:[{story_id:'pairing',step_id:'sum'}]}];},
  ];
  for(const mutate of mutations){const raw=fixture();mutate(raw);assert.throws(()=>prepareData(raw));}
});

test('accepts whole-block equations and legacy files without equation registry',()=>{
  const raw=fixture();delete raw.equation_stories[0].steps[0].span;
  raw.equation_stories[0].steps[0].expression=raw.sources[0].text;
  assert.equal(prepareData(raw).equationStories.size,1);
  delete raw.equation_stories;delete raw.cards[0].equation_refs;delete raw.cards[0].details[0].rows[0].equation_refs;
  assert.equal(prepareData(raw).equationStories.size,0);
});

test('display math requires an accepted source-bound review without replacing source notation',()=>{
 const raw=fixture(),step=raw.equation_stories[0].steps[0];
 step.display_math={latex:'x=a+b',placement:'inline',review:{status:'accepted',source_sha256:step.source_sha256,expression_sha256:'b'.repeat(64),note:'Checked each variable and addition.'}};
 assert.equal(prepareData(raw).equationStories.get('pairing').steps[0].expression,'x=a+b');
 for(const mutate of [d=>d.placement='auto',d=>d.latex='',d=>d.review.status='draft',d=>d.review.source_sha256='c'.repeat(64),d=>d.review.expression_sha256='bad',d=>d.review.note='']){
  const bad=structuredClone(raw);mutate(bad.equation_stories[0].steps[0].display_math);assert.throws(()=>prepareData(bad));
 }
});
