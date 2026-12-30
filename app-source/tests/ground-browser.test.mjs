import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {tree, reading} from './ground-fixture.mjs';
import {
  tags, topicsFor, findGrounds, filterGrounds, layoutGrounds, neighborhood,
  frameGrounds, nodeWidth, nodeHeight, visibleBranch
} from '../src/ground-browser.js';

const topics = topicsFor(tree);
const layout = layoutGrounds(tree);
const ids = Object.keys(tree.nodes);

test('Topics retain all saved forks and only compress empty or one-sided filtered branches', () => {
  const structure = b => typeof b === 'string' ? b : {children:b.children.map(structure)};
  for (const branch of Object.values(tree.axes.topics)) {
    assert.deepEqual(visibleBranch(branch, new Set(ids)), structure(branch));
    assert.equal(visibleBranch(branch, new Set()), null);
  }
  const pair = {children:['a', 'b']};
  const fork = {children:['x', {children:[pair, 'c']}]};
  assert.deepEqual(visibleBranch(fork, new Set(['a','b'])), pair);
  assert.equal(visibleBranch(fork, new Set(['c'])), 'c');
  assert.deepEqual(visibleBranch(fork, new Set(['a','b','c','x'])), fork);
});

test('topic traversal preserves supplied clustering order, singleton and alias search', () => {
  const small = {axes: {topics: {First: {children:['b', {children:['a', 'z']}]}, Next:'c'}},
    nodes: Object.fromEntries(['a', 'b', 'c', 'z'].map(id => [id, {name:id, aliases:id === 'z' ? ['Zeta'] : []}]))};
  const expected = [{name:'First', ids:['b', 'a', 'z']}, {name:'Next', ids:['c']}];
  assert.deepEqual(topicsFor(small), expected);
  assert.deepEqual(findGrounds(small, expected, new Set(['a', 'z']), 'First'), ['a', 'z']);
  assert.deepEqual(findGrounds(small, expected, new Set(['a', 'z']), ' ZETA '), ['z']);
  assert.equal(topics.length, 21);
  assert.deepEqual(topics.flatMap(t => t.ids).sort(), [...ids].sort());
});

test('shared filters keep excluded prerequisites and external selections, and do not mutate the checked tags', () => {
  const enabled = new Set(['Method']);
  const {matches, visible} = filterGrounds(tree, enabled, 'difference');
  assert.deepEqual(enabled, new Set(['Method']));
  assert.ok(!matches.has('difference') && visible.has('difference'));
  for (const id of visible) {
    for (const parent of tree.axes.prerequisites[id]) assert.ok(visible.has(parent));
  }
  assert.ok([...matches].every(id => tree.nodes[id].tag === 'Method'));
  assert.equal(filterGrounds(tree, new Set(), null).visible.size, 0);
  assert.equal(filterGrounds(tree, new Set(tags), null).matches.size, ids.length);
  assert.deepEqual(findGrounds(tree, topics, matches, 'height difference').filter(id => id === 'difference'), []);
});

test('every Ground has a unique fixed position and only direct dependencies get arrows', () => {
  assert.equal(layout.nodes.size, ids.length);
  const expected = tree.edges.filter(e => e.type === 'prerequisite').map(e => e.target + '/' + e.source);
  assert.deepEqual(layout.paths.map(p => p.source + '/' + p.target).sort(), expected.sort());
  for (const {source, target, d} of layout.paths) {
    assert.ok(layout.nodes.get(source).x + nodeWidth < layout.nodes.get(target).x);
    assert.doesNotMatch(d, /NaN|undefined/);
  }
  for (const [id, a] of layout.nodes) for (const [other, b] of layout.nodes) {
    if (id !== other && a.x === b.x) assert.ok(Math.abs(a.y - b.y) >= nodeHeight);
  }
  assert.deepEqual(layoutGrounds(tree), layout);
  for (const target of ['minimum', 'maximum']) {
    for (const source of ['difference', 'tolerance']) {
      assert.ok(layout.paths.some(p => p.source === source && p.target === target));
    }
  }
});

test('framing retains readable scale, existing nearby viewport and a complete Fit all', () => {
  const size = {width:335, height:390}, selected = 'difference', point = layout.nodes.get(selected);
  const near = neighborhood(tree, selected);
  assert.deepEqual(near, new Set([selected, ...tree.axes.prerequisites[selected], 'minimum', 'maximum']));
  const camera = frameGrounds(layout, near, size, selected);
  assert.ok(camera.k >= .85);
  assert.ok(camera.x + point.x * camera.k >= 0 && camera.x + (point.x + nodeWidth) * camera.k <= size.width);
  assert.equal(frameGrounds(layout, [selected], size, selected, camera), camera);
  const fit = frameGrounds(layout, ids, size);
  for (const {x, y} of layout.nodes.values()) {
    assert.ok(fit.x + x * fit.k >= 0 && fit.x + (x + nodeWidth) * fit.k <= size.width);
    assert.ok(fit.y + (y - nodeHeight / 2) * fit.k >= 0 && fit.y + (y + nodeHeight / 2) * fit.k <= size.height);
  }
});

test('the browser starts in Topics and the article keeps optional associations apart from inputs', async () => {
  const require = createRequire(process.env.DIANA_BUILD_DEPS
    ? resolve(process.env.DIANA_BUILD_DEPS, 'package.json') : import.meta.url);
  const {build} = require('esbuild');
  const {createElement} = require('react');
  const {renderToStaticMarkup} = require('react-dom/server');
  const {fileURLToPath} = await import('node:url');
  const {outputFiles: [component]} = await build({
    entryPoints: [fileURLToPath(new URL('../src/GroundBrowser.jsx', import.meta.url))],
    bundle:true, loader:{'.css':'empty'}, write:false, platform:'node', format:'esm',
    plugins:[{name:'share-react', setup(builder) {
      builder.onResolve({filter:/^react(-dom)?$/}, ({path}) => ({path: pathToFileURL(require.resolve(path)).href, external:true}));
    }}]
  });
  const {GroundArticle, GroundBrowser} = await import('data:text/javascript;base64,' + Buffer.from(component.contents).toString('base64'));
  const model = {raw:{ground_tree:{tree, reading}}, grounds:new Map([['difference', {definition:'Paper-specific wording.'}]])};
  const render = (component, props) => renderToStaticMarkup(createElement(component, {model, ...props}));
  const browser = render(GroundBrowser, {selected:null});
  assert.match(browser, /aria-pressed="true">Topics/);
  assert.equal((browser.match(/aria-expanded="false"/g) || []).length, topics.length);
  assert.equal((browser.match(/type="checkbox" checked/g) || []).length, tags.length);
  const article = render(GroundArticle, {id:'difference'});
  for (const text of ['Paper-specific wording.', 'Explanation', 'Example', 'Why', 'Direct prerequisites',
    'Directly used by', 'Minimum check', 'Maximum check', 'Calculation']) assert.ok(article.includes(text), text);
  const background = render(GroundArticle, {id:'oven'});
  assert.ok(background.includes(tree.nodes.oven.definition));
  assert.match(background, /<details><summary>Related · optional/);
});
