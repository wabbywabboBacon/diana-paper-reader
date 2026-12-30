import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {operandTargets} from '../src/grouped-operands.js';

const readerDirectory = fileURLToPath(new URL('../', import.meta.url));
const dependencyDirectory = process.env.DIANA_BUILD_DEPS || readerDirectory;
const require = createRequire(resolve(dependencyDirectory, 'package.json'));
const {build} = require('esbuild');
const {createElement} = require('react');
const {renderToStaticMarkup} = require('react-dom/server');
const {ReactFlowProvider} = require('@xyflow/react');

const {outputFiles: [component]} = await build({
  absWorkingDir: readerDirectory,
  nodePaths: [resolve(dependencyDirectory, 'node_modules')],
  stdin: {
    contents: "export {default} from './src/ReadingCard.jsx'; export {panelsForTargets} from './src/DetailConnections.jsx';",
    resolveDir: readerDirectory,
  },
  bundle: true,
  loader: { '.css': 'empty' },
  write: false,
  jsx: 'automatic',
  format: 'esm',
  platform: 'node',
  plugins: [{
    name: 'shared-react-test-context',
    setup(builder) {
      builder.onResolve({filter: /^(react(\/jsx-runtime)?|@xyflow\/react)$/}, ({path}) => ({
        path: pathToFileURL(require.resolve(path)).href,
        external: true,
      }));
    },
  }],
});
const {default: ReadingCard, panelsForTargets} = await import(
  `data:text/javascript;base64,${Buffer.from(component.contents).toString('base64')}`
);

const card = {
  id: 'claim',
  semantic_front: 'Semantic statement',
  natural: 'Natural wording',
  children: ['first', 'second'],
  details: [{
    id: 'methods',
    label: 'Measurement protocol',
    rows: [{id: 'protocol', expression: 'Measurement protocol', qualifier: 'At the second time point'}],
  }],
};

function renderCard(overrides = {}) {
  const data = {card, compact: true, model: {grounds: new Map()}, ...overrides};
  return renderToStaticMarkup(createElement(ReactFlowProvider, null, createElement(ReadingCard, {data})));
}

function detailsButton(markup) {
  return markup.match(/<button\b([^>]*)>Details<\/button>/)?.[1];
}

test('a link between children does not restore a shared paragraph heading',()=>{
 const group={id:'root',semantic_refs:[['P','G']],label:'Whole paragraph',
  semantic_group:{id:'G',label:'Whole paragraph'},children:[{id:'specific',label:'Earlier evidence',
  connections:[{source:'a',target:'b',relation:'supports'}],
  rows:[{id:'a',expression:'First'},{id:'b',expression:'Second'}]}]};
 const here={...card,details:[group]},other={...here,id:'other'};
 const model={cards:new Map([[here.id,here],[other.id,other]]),grounds:new Map()};
 const markup=renderCard({model,card:here,panels:{details:true}});
 assert.match(markup,/Earlier evidence/);
 assert.doesNotMatch(markup,/Whole paragraph/);
});

function strictCard(rows,type='interpretation',overrides={}){
 const model={raw:{statement_grammar:2},cards:new Map(),grounds:new Map([['g',{name:'Height'}]])};
 return renderCard({model,card:{...card,details:[],v2:{type,rows,terms:[{text:'Height',ground_id:'g'}]},...overrides.card},panels:overrides.panels});
}

test('strict arrows keep the question on the verb, and preserve an unknown operand',()=>{
 const html=strictCard([{a:'Height',op:'predicts',b:'B'},{a:'A',op:'reflect',b:'?'}],'question');
 assert.equal((html.match(/class="relation-arrow"/g)||[]).length,2);
 const visible=html.replace(/<[^>]+>/g,'');
 assert.match(visible,/Height —predict\?→ B/);
 assert.match(visible,/A —reflect→ \?/);
 assert.match(html,/data-ground-id="g"/);
});

test('a scope in the card header is not printed again under a row',()=>{
 const v2={type:'finding',condition:'Grown in shade',rows:[{a:'Height',op:'gt',b:'10 cm',qual:'Grown in shade'}]};
 const html=strictCard([], 'finding', {card:{v2}});
 assert.equal(html.split('Grown in shade').length,2);
});

test('a shared subject appears once, with both predicates and the negation intact',()=>{
 const rows=[{a:'Height',op:'predicts',b:'A'},{a:'Height',op:'predicts',b:'B',negated:true}];
 const html=strictCard(rows,'finding');
 assert.equal((html.match(/data-ground-id="g"/g)||[]).length,1);
 assert.equal((html.match(/class="relation-arrow"/g)||[]).length,2);
 assert.match(html,/relation-negation/);
 const distinct=strictCard([rows[0],{...rows[1],terms:[]}],'finding');
 assert.doesNotMatch(distinct,/shared-subject/);
});

test('retained frame hides the assertion, keeps subordinate evidence and leaves raw data unchanged',()=>{
 const ref=['P1','F1'],expression='Already summarized';
 const item={id:'r',expression,semantic_expression:{},semantic_refs:[ref],
   reading_groups:[{id:'numbers',label:'Measurement',rows:[{id:'v',expression:'Duration 20 s'}]}]};
 const source={...card,retained_front_refs:[ref],details:[{id:'detail',label:expression,rows:[item]}]};
 const html=renderCard({card:source,panels:{details:true,'detail/r/numbers':true}});
 assert.doesNotMatch(html,/Already summarized/);
 assert.match(html,/Duration 20 s/);
 assert.equal(source.details[0].rows[0].expression,expression);
 const bare={...source,details:[{...source.details[0],rows:[{...item,reading_groups:[]}]}]};
 assert.equal(detailsButton(renderCard({card:bare})),undefined);
});

test('a copied paragraph heading is absent on split projections while local details survive',()=>{
 const label='Multiple topics';
 const detail={id:'first',label,semantic_refs:[['P1','G1']],semantic_group:{id:'G1',label},
  children:[{id:'one',label:'Only this result',rows:[{id:'row',expression:'Only this result'}]}]};
 const a={...card,details:[detail]},b={...card,id:'other',details:[{...detail,id:'second'}]};
 const model={grounds:new Map(),cards:new Map([[a.id,a],[b.id,b]])};
 const html=renderCard({card:a,model,panels:{details:true}});
 assert.doesNotMatch(html,/Multiple topics/);
 assert.match(html,/Only this result/);
 const standalone=renderCard({card:a,model:{...model,cards:new Map([[a.id,a]])},panels:{details:true}});
 assert.match(standalone,/Multiple topics/);
});

test('strict grouped expressions separate negation, qualifications and significance',()=>{
 const html=strictCard([{a:{items:['X','Y'],qual:'alone'},op:'explain',negated:true,
   b:{expr:{a:'Height',op:'pos',b:'Z'}},qual:'ns'}]);
 assert.equal((html.match(/class="operand-group"/g)||[]).length,2);
 assert.match(html,/X &amp; Y/);
 assert.match(html,/alone/);
 assert.match(html,/✕ /);
 assert.match(html,/statement-stat quiet">ns/);
 assert.match(html,/↔/);
 assert.match(html,/data-ground-id="g"/);
 assert.doesNotMatch(html,/operand-action/);
});

test('the third nested relation keeps a short name on the front and exact content in Details',()=>{
 const row={a:'A',op:'affects',b:{expr:{a:'B',op:'affects',
   b:{expr:{a:'C',op:'affects',b:{expr:{a:'Height',op:'gt',b:'D'},label:'Size difference'}}}}}};
 const closed=strictCard([row]);
 assert.equal((closed.match(/class="operand-group"/g)||[]).length,2);
 assert.match(closed,/Size difference/);
 assert.doesNotMatch(closed,/data-ground-id="g"/);
 assert.match(closed,/details-toggle/);
 const opened=strictCard([row],'interpretation',{panels:{details:true}});
 assert.match(opened,/data-ground-id="g"/);
 assert.match(opened,/&gt;/);
});

test('grouped statements resolve exact frame addresses in local panels or on a different card',()=>{
 const local=['block','F1'],remote=['other','F1'],v2={type:'finding',a:'Height',op:'up'};
 const current={id:'A',details:[{id:'root',rows:[{id:'item',reading_groups:[{id:'step',
     rows:[{id:'measure',v2,semantic_refs:[local]}]}]}]}]};
 const target={id:'B',v2:{rows:[{...v2,refs:[remote]}]}};
 const model={cards:new Map([[current.id,current],[target.id,target]])};
 assert.deepEqual(operandTargets(model,current,[local,remote]),{panels:['details','root','root/item/step'],local:[local],remote:[{target:'B',refs:[remote]}]});
 assert.equal(operandTargets(model,current,[local,['absent','F1']]),null);
 assert.equal(operandTargets(model,current,[]),null);
});

test('typed Details replace their original sentence and preserve the parameter and Ground',()=>{
 const raw='Old description';
 const methods={id:'methods',label:raw,rows:[{id:'method',expression:raw,v2:{type:'method',a:'Height',op:'measure',b:'cm'},
   terms:[{text:'Height',ground_id:'g'}]},{id:'parameter',expression:'Duration · 20 s'}]};
 const html=strictCard([{a:'X',op:'down'}],'finding',{card:{details:[methods]},panels:{details:true,methods:true}});
 assert.doesNotMatch(html,/Old description/);
 assert.match(html,/Measure /);
 assert.match(html,/data-ground-id="g"/);
 assert.match(html,/Duration · 20 s/);
});

test('connected statements have their own control rather than a sentence-wide definition link',()=>{
 const text='This study tests the method';
 const link={id:'link',label:'Earlier procedure',target:'M1',semantic_connection:{relation:'supports'}};
 const html=renderCard({card:{...card,semantic_front:text,front_terms:[{text:'the method',ground_ids:['g']},{text,binding_role:'components',local_refs:[link]}]},model:{grounds:new Map([['g',{name:'method'}]])}});
 assert.match(html,/class="term nodrag nopan"[^>]*>the method<\/button>/);
 assert.match(html,/class="statement-connection nodrag nopan"[^>]*>Connection<\/button>/);
 assert.doesNotMatch(html,/>This study tests the method<\/button>/);
});

test('Equation controls remain distinct on both card faces and collapsed group headings',()=>{
 const ref={story_id:'story',step_id:'sum'},model={grounds:new Map(),equationStories:new Map([['story',{id:'story',title:'Combine signals',steps:[{id:'sum'}]}]])};
 const example={...card,equation_refs:[ref],details:[{id:'group',label:'Combine signals',equation_refs:[ref],rows:[{id:'r',expression:'An input'}]}]};
 for(const flipped of [false,true]){
  const html=renderCard({model,card:example,flipped,panels:{details:true}});
  assert.equal((html.match(/data-equation-ref="story\/sum"/g)||[]).length,2);
  assert.match(html,/aria-label="Equation: Combine signals"/);
 }
});

test('Overview offers closed Details by default and renders the associated content when open', () => {
  const closed = renderCard();
  assert.match(detailsButton(closed), /aria-expanded="false"/);
  assert.match(detailsButton(closed), /aria-controls="details-claim"/);
  assert.doesNotMatch(closed, /id="details-claim"|At the second time point/);
  assert.match(closed, /<button>Focus<\/button><button>Source<\/button>/);

  const open = renderCard({panels: {details: true}});
  assert.match(detailsButton(open), /aria-expanded="true"/);
  assert.match(open, /<div id="details-claim" class="card-details nodrag nopan">/);
  assert.match(open, /At the second time point/);
  assert.equal(detailsButton(open), detailsButton(renderCard({compact: false, panels: {details: true}})));
  assert.equal(detailsButton(renderCard({card: {...card, details: []}})), undefined);
});

test('the Overview child control reflects visibility and expansion independently of Details', () => {
  assert.match(renderCard(), /Show children \(2\)/);
  assert.match(renderCard({expanded: true, childrenVisible: true}), /Hide children/);

  const visible = renderCard({childrenVisible: true, panels: {details: true}});
  assert.doesNotMatch(visible, /Show children|Hide children/);
  assert.match(detailsButton(visible), /aria-expanded="true"/);
  assert.doesNotMatch(renderCard({card: {...card, children: []}}), /Show children|Hide children/);
});


test('explicit front coverage suppresses a whole detail while retaining distinct sibling and front anchor',()=>{
 const projected={...card,details:[{id:'root',label:'Details',rows:[{id:'repeated',expression:'Covered detail'},{id:'distinct',expression:'Distinct condition'}]}],display_coverage:[{hidden_id:'repeated',target_id:'front',kind:'parent_statement'}]};
 const markup=renderCard({card:projected,panels:{details:true,root:true}});
 assert.doesNotMatch(markup,/Covered detail/);assert.match(markup,/Distinct condition/);assert.match(markup,/data-detail-front="front"/);
});

test('sequences are numbered lists, independent siblings unnumbered, and alternatives retain their meaning',()=>{
 const structure={...card,details:['sequence','independent','either','simultaneous'].map(arrangement=>({id:arrangement,label:arrangement,arrangement,rows:[{id:arrangement+'1',expression:'First'},{id:arrangement+'2',expression:'Second'}]}))};
 const markup=renderCard({card:structure,panels:{details:true,sequence:true,independent:true,either:true,simultaneous:true}});
 assert.equal((markup.match(/<ol class="detail-entries">/g)||[]).length,1);
 assert.equal((markup.match(/<ul class="detail-entries">/g)||[]).length,3);
 assert.match(markup,/>In order<\/small>/);assert.match(markup,/>Either<\/small>/);assert.match(markup,/>Together<\/small>/);assert.match(markup,/>OR<\/div>/);
 assert.doesNotMatch(markup,/rank-separator">↓/);
});

test('a folded endpoint reveals only the direct target path, including nested settings',()=>{
 const groups=[{id:'root',children:[
  {id:'evidence',rows:[{id:'test',reading_groups:[{id:'stats',rows:[{id:'value'}]}]}]},
  {id:'sibling',rows:[{id:'other'}]},
 ],shared_settings:[{id:'condition',reading_groups:[{id:'timing',rows:[{id:'time'}]}]}]}];
 assert.deepEqual([...panelsForTargets(groups,new Set(['value']))],['root','root/evidence','root/evidence/test/stats']);
 assert.deepEqual([...panelsForTargets(groups,new Set(['time']))],['root','root/settings/condition/timing']);
 assert.deepEqual([...panelsForTargets(groups,new Set(['sibling']))],['root']);
 assert.deepEqual([...panelsForTargets(groups,new Set(['front','missing']))],[]);
});

test('detail selection is a separate accessible control and arrows are absent before selection',()=>{
 const withConnection={...card,details:[{id:'group',label:'Protocol',rows:[{id:'a',expression:'Measure signal',terms:[{text:'signal',ground_id:'signal'}]},{id:'b',expression:'Compare groups'}],connections:[{source:'a',target:'b',relation:'precedes'}]}]};
 const markup=renderCard({card:withConnection,panels:{details:true,group:true},model:{grounds:new Map([['signal',{}]])}});
 assert.match(markup,/data-detail-select="a" aria-label="Show connections for Measure signal" aria-pressed="false"/);
 assert.match(markup,/data-ground-id="signal"/);
 assert.doesNotMatch(markup,/class="detail-connections"/);
 assert.doesNotMatch(markup,/class="detail-front-anchor"/);
 assert.doesNotMatch(renderCard({panels:{details:true,methods:true}}),/data-detail-select=/);
 assert.doesNotMatch(markup,/>Connections<\/button>/);
 assert.match(markup,/title="Show direct connections"><svg[^>]+aria-hidden="true"/);
 assert.doesNotMatch(markup,/>↔<\/button>/);
 assert.match(markup,/Compare groups<\/span><\/span><button[^>]+data-detail-select="b"/);
});

test('a singleton sequence after coverage keeps its heading and controls without sequence styling',()=>{
 const original={...card,details:[{id:'workflow',label:'Model workflow',arrangement:'sequence',rows:[
  {id:'first',expression:'Already stated'},{id:'last',expression:'Estimate the parameters'}]}],
  display_coverage:[{hidden_id:'first',target_id:'front',kind:'parent_statement'}]};
 const before=structuredClone(original);
 const html=renderCard({card:original,panels:{details:true,workflow:true}});
 assert.match(html,/Model workflow/);
 assert.match(html,/Estimate the parameters/);
 assert.match(html,/data-arrangement="sequence"/);
 assert.doesNotMatch(html,/<ol|>In order</);
 assert.deepEqual(original,before);
});

test('the heading row is not counted as a second visible sequence step',()=>{
 const html=renderCard({card:{...card,details:[{id:'workflow',label:'Model workflow',arrangement:'sequence',rows:[
  {id:'heading',expression:'Model workflow'},{id:'only',expression:'Estimate parameters'}]}]},panels:{details:true,workflow:true}});
 assert.match(html,/Model workflow/);
 assert.doesNotMatch(html,/<ol|>In order</);
});
