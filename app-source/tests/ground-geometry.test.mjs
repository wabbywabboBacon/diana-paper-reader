import test from 'node:test';
import assert from 'node:assert/strict';
import {tree} from './ground-fixture.mjs';
import {
  projectGrounds, layoutBranch, layoutGrounds, nodeWidth, nodeHeight
} from '../src/ground-browser.js';

const both = {related:true, usedBy:true};

test('compact modes show unique prerequisites and optional one-hop neighbors of the target', () => {
  const direct = layoutBranch(tree, 'difference', 'direct');
  assert.deepEqual(direct.ids, new Set(['difference', 'batch1', 'batch2']));
  assert.equal(direct.paths.length, 2);
  const all = layoutBranch(tree, 'difference', 'all');
  assert.equal(all.ids.size, 31);
  const related = projectGrounds(tree, 'difference', 'all', {related:true});
  assert.equal(related.ids.size, 33);
  assert.deepEqual(related.related, new Set(['sample2_1', 'oven', 'flour']));
  assert.ok(all.ids.has('sample2_1')); // already a prerequisite via batch2
  const expanded = layoutBranch(tree, 'difference', 'all', both);
  assert.equal(expanded.ids.size, 35);
  assert.deepEqual(expanded.usedBy, new Set(['minimum', 'maximum']));
  assert.ok(!expanded.ids.has('tolerance')); // no recursive optional branches
  assert.equal(expanded.paths.filter(p => p.kind === 'related').length, 3);
  assert.equal(expanded.paths.filter(p => p.kind === 'usedBy').length, 2);
  assert.equal(layoutBranch(tree, 'combined', 'all').nodes.size, 35);
  assert.deepEqual(layoutBranch(tree, 'difference', 'all', both), expanded);
});

test('tag selection only limits optional additions and references work in both directions', () => {
  const base = projectGrounds(tree, 'difference', 'all');
  const filtered = projectGrounds(tree, 'difference', 'all', {...both, matches:new Set(['minimum'])});
  assert.deepEqual(filtered.ids, new Set([...base.ids, 'minimum']));
  assert.ok(filtered.ids.has('batch1') && filtered.ids.has('sample2_1'));
  assert.ok(projectGrounds(tree, 'sample2_1', 'direct', {related:true}).related.has('difference'));
  assert.equal(layoutBranch(tree, null, 'all').nodes.size, 0);
});

// Check the actual SVG runs, including long connections across intervening
// columns. All nodes are stored by their left edge and vertical center.
function checkDrawing({nodes, paths}) {
  for (const {source, target, kind, d} of paths) {
    const from = nodes.get(source), to = nodes.get(target);
    const forward = from.x < to.x;
    if (kind !== 'related') assert.ok(forward);
    assert.match(d, /^M[-.\d]+,[-.\d]+(?: [HV][-.\d]+)+$/);
    const [start, ...segments] = d.split(' ');
    let [x,y] = start.slice(1).split(',').map(Number);
    assert.equal(x, from.x + (forward ? nodeWidth : 0));
    assert.ok(Math.abs(y-from.y) < nodeHeight/2);
    for (const segment of segments) {
      const horizontal = segment[0] === 'H';
      const value = Number(segment.slice(1));
      const nextX = horizontal ? value : x, nextY = horizontal ? y : value;
      for (const point of nodes.values()) {
        const inside = Math.min(x,nextX) < point.x + nodeWidth && Math.max(x,nextX) > point.x &&
          Math.min(y,nextY) < point.y + nodeHeight/2 && Math.max(y,nextY) > point.y - nodeHeight/2;
        assert.ok(!inside, source + ' to ' + target + ' intersects a label');
      }
      x = nextX;
      y = nextY;
    }
    assert.equal(x, to.x + (forward ? -3 : nodeWidth));
    assert.ok(Math.abs(y-to.y) < nodeHeight/2);
  }
}

test('whole map and every branch retain individual endpoints and clear all labels', () => {
  const full = layoutGrounds(tree);
  assert.equal(full.paths.length, 368);
  checkDrawing(full);
  const p = tree.axes.prerequisites;
  for (const target of Object.keys(tree.nodes)) {
    for (const mode of ['all', 'direct']) {
      const needed = new Set([target]);
      const expected = [];
      for (const id of needed) {
        if (mode === 'direct' && id !== target) continue;
        for (const input of p[id]) {
          needed.add(input);
          expected.push(input + '/' + id);
        }
      }
      for (const options of [{}, both]) {
        const branch = layoutBranch(tree, target, mode, options);
        assert.deepEqual(new Set(branch.nodes.keys()), branch.ids);
        if (!options.related) assert.deepEqual(branch.ids, needed);
        const actual = branch.paths.filter(e => e.kind === 'prerequisite').map(e => e.source + '/' + e.target);
        assert.deepEqual(actual.sort(), expected.sort());
        checkDrawing(branch);
      }
    }
  }
});
