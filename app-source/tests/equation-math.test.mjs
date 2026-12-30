import test from 'node:test';
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';

const require=createRequire(process.env.DIANA_BUILD_DEPS ? resolve(process.env.DIANA_BUILD_DEPS,'package.json') : import.meta.url);
const {build}=require('esbuild');
const {createElement}=require('react');
const {renderToStaticMarkup}=require('react-dom/server');
const result=await build({nodePaths:process.env.DIANA_BUILD_DEPS ? [resolve(process.env.DIANA_BUILD_DEPS,'node_modules')] : [],entryPoints:[new URL('../src/EquationStory.jsx',import.meta.url).pathname.replace(/^\/([A-Za-z]:)/,'$1')],bundle:true,write:false,jsx:'automatic',format:'esm',platform:'node',plugins:[{
 name:'shared-react',setup(builder){builder.onResolve({filter:/^react(\/jsx-runtime)?$/},({path})=>({path:pathToFileURL(require.resolve(path)).href,external:true}));}
}]});
const {default:EquationStory,EquationButtons}=await import(`data:text/javascript;base64,${Buffer.from(result.outputFiles[0].contents).toString('base64')}`);
const step={id:'sum',expression:'x = α + β',inputs:'Two values',operation:'Add',output_meaning:'Their sum',source_ref:'P',symbols:[{symbol:'x',meaning:'Sum',ground_id:'G'}],display_math:{latex:'x = \\alpha + \\beta',placement:'inline'}};
const story={id:'story',title:'Sum',purpose:'Combine values',steps:[step]};
const render=value=>renderToStaticMarkup(createElement(EquationStory,{story:{...story,steps:[value]}}));

test('reviewed display math renders, while original notation, Ground and source controls remain',()=>{
 const html=render(step);
 assert.match(html,/class="katex"/);
 assert.match(html,/Original source notation/);
 assert.match(html,/x = α \+ β/);
 assert.match(html,/>Sum<\/button>/);
 assert.match(html,/>Source equation<\/button>/);
});
test('bad markup falls back to readable exact source without exposing a render exception',()=>{
 const html=render({...step,display_math:{...step.display_math,latex:'\\frac{'}});
 assert.match(html,/Typesetting unavailable; showing source notation/);
 assert.match(html,/x = α \+ β/);
 assert.doesNotMatch(html,/class="katex"/);
});
test('only reviewed inline placement appears alongside the Equation control',()=>{
 const data={model:{equationStories:new Map([['story',story]])}};
 const renderButtons=()=>renderToStaticMarkup(createElement(EquationButtons,{data,refs:[{story_id:'story',step_id:'sum'}]}));
 assert.match(renderButtons(),/data-math-placement="inline"/);
 story.steps=[{...step,display_math:{...step.display_math,placement:'detail'}}];
 assert.doesNotMatch(renderButtons(),/data-math-placement="inline"/);
 assert.match(renderButtons(),/>Equation<\/button>/);
});
