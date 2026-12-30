import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';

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
  entryPoints: ['src/App.jsx'],
  bundle: true,
  loader: { '.css': 'empty' },
  write: false,
  jsx: 'automatic',
  format: 'esm',
  platform: 'node',
  plugins: [{
    name: 'shared-react-test-context',
    setup(builder) {
      builder.onResolve({filter: /^(react(\/jsx-runtime)?|react-dom|@xyflow\/react)$/}, ({path}) => ({
        path: pathToFileURL(require.resolve(path)).href,
        external: true,
      }));
    },
  }],
});
const {Preview,ReadingBlock} = await import(
  `data:text/javascript;base64,${Buffer.from(component.contents).toString('base64')}`
);


const ground={name:'Concept',definition:'Exact accepted definition.',reading_help:{explanation:'Plain explanation.',example:'A small imagined example.'}};
const model={grounds:new Map([['g',ground]]),cards:new Map()};
function render(item){return renderToStaticMarkup(createElement(Preview,{item,model,focus:()=>{},showGround:()=>{}}));}
test('Ground popup preserves definition and labels the optional illustration',()=>{
 const html=render({type:'ground',ground});
 for(const text of [ground.definition,ground.reading_help.explanation,ground.reading_help.example,'Example (illustration):'])assert.ok(html.includes(text),text);
 assert.equal((html.match(/Exact accepted definition/g)||[]).length,1);
});
test('collection Ground preview exposes the same help and full definition action',()=>{
 const html=render({ref:{label:'Collection',ground_ids:['g']}});
 assert.match(html,/Plain explanation/);assert.match(html,/Example \(illustration\)/);assert.match(html,/Full definition/);
});
test('Ground without help retains its existing presentation',()=>{
 const html=render({type:'ground',ground:{name:'Simple',definition:'Simple definition.'}});
 assert.match(html,/Simple definition/);assert.doesNotMatch(html,/Example|undefined/);
});

test('Ground popup omits generic local duplicates and shows only an explicit paper note',()=>{
 const html=render({ref:{label:'Concept',ground_ids:['g','g'],local_refs:[{id:'local',label:'Local duplicate',meaning:'Repeated glossary text.'},{id:'authors',label:'Investigators',meaning:'The authors.'}],local_note:'The paper uses two regions.'}});
 assert.equal((html.match(/Exact accepted definition/g)||[]).length,1);
 assert.match(html,/In this paper: /);assert.match(html,/The paper uses two regions/);
 assert.doesNotMatch(html,/Local duplicate|Repeated glossary|Investigators|The authors/);
});

test('useful local navigation opens method content once rather than local glossary entries',()=>{
 const method={id:'M1',title:'Measure participants',natural:'Participants complete the task.'};
 const enriched={...model,cards:new Map([['M1',method]])};
 const item={ref:{label:'Experiment 1',local_refs:[{id:'a',target:'M1',meaning:'Local glossary.'},{id:'b',target:'M1',meaning:'Another local glossary.'}]}};
 const html=renderToStaticMarkup(createElement(Preview,{item,model:enriched,focus:()=>{},showGround:()=>{}}));
 assert.match(html,/Participants complete the task/);assert.doesNotMatch(html,/glossary/);
 assert.equal((html.match(/Focus here/g)||[]).length,1);
});

test('equation sidebar shows the story, exact expression and distinct Ground access',()=>{
 const step={id:'sum',inputs:'Two regional activity values.',operation:'Add the values.',output_meaning:'The number of active regions.',expression:'σ₁ + σ₂ < 3',source_ref:'P1',symbols:[{symbol:'σ',meaning:'Regional activity',ground_id:'g'}],example:'One plus zero is one.'};
 const story={id:'pair',title:'Combine two regions',purpose:'Compare larger groups.',steps:[step,{...step,id:'repeat',expression:'K = 2^k',example:undefined}]};
 const enriched={...model,equationStories:new Map([['pair',story]])};
 const html=renderToStaticMarkup(createElement(Preview,{item:{type:'equation',story_id:'pair',step_id:'repeat'},model:enriched,showGround:()=>{},showSource:()=>{}}));
 for(const text of [story.purpose,step.inputs,step.operation,step.output_meaning,'σ₁ + σ₂ &lt; 3','K = 2^k','Source equation','Example (illustration):'])assert.ok(html.includes(text),text);
 assert.ok(html.indexOf('Step 1')<html.indexOf('Step 2'));
 assert.match(html,/class="term"[^>]*>Regional activity/);
 assert.match(html,/selected-equation" data-equation-step="repeat"/);
});

test('missing equation story reports an unavailable explanation instead of a wrong reference',()=>{
 const html=render({type:'equation',story_id:'missing',step_id:'missing'});
 assert.match(html,/Equation explanation unavailable/);
});


test('sequence block badge follows actual visible direct steps without removing the heading',()=>{
 const block={id:'b',label:'Model workflow',arrangement:'sequence',cardIds:['parent','child']};
 const renderBlock=visibleStepCount=>renderToStaticMarkup(createElement(ReactFlowProvider,null,createElement(ReadingBlock,{data:{block,visibleStepCount}})));
 for(const count of [0,1]){const html=renderBlock(count);assert.match(html,/Model workflow/);assert.doesNotMatch(html,/In order/);}
 assert.match(renderBlock(2),/In order/);
});
