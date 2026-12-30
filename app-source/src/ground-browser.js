export const tags = ['Concept', 'Quantity', 'Method'];
export const nodeWidth = 166, nodeHeight = 50;

// Use the leaf order for search and map placement. Topics render the
// nested clusters themselves, without inferring scientific parents.
function leaves(branch) {
  return typeof branch === 'string' ? [branch] : branch.children.flatMap(leaves);
}

export function visibleBranch(branch, visible) {
  if (typeof branch === 'string') return visible.has(branch) ? branch : null;
  const children = branch.children.map(child => visibleBranch(child, visible))
    .filter(child => child !== null);
  // A filter can leave just one side of a fork. Keep its descendants
  // without drawing a succession of empty connectors.
  return children.length > 1 ? {children} : children[0] ?? null;
}

export function topicsFor(tree) {
  return Object.entries(tree.axes.topics).map(([name, branch]) => ({name, ids: leaves(branch)}));
}

export function filterGrounds(tree, enabled, selected) {
  const matches = new Set(Object.keys(tree.nodes).filter(id => enabled.has(tree.nodes[id].tag)));
  const visible = new Set(matches);
  if (tree.nodes[selected]) visible.add(selected);
  // Set iteration includes newly encountered ancestors, once per identity.
  for (const id of visible) {
    for (const parent of tree.axes.prerequisites[id]) visible.add(parent);
  }
  return {matches, visible};
}

export function findGrounds(tree, topics, matches, query) {
  const text = query.trim().toLowerCase();
  if (!text) return [];
  const ids = topics.flatMap(topic => topic.ids.filter(id => {
    const node = tree.nodes[id];
    return matches.has(id) && [node.name, ...node.aliases, topic.name, id]
      .some(value => value.toLowerCase().includes(text));
  }));
  const exact = id => [id, tree.nodes[id].name, ...tree.nodes[id].aliases]
    .some(value => value.toLowerCase() === text);
  return ids.sort((a,b)=>Number(exact(b))-Number(exact(a)));
}

export function neighborhood(tree, selected) {
  if (!tree.nodes[selected]) return new Set();
  return new Set([selected, ...tree.axes.prerequisites[selected], ...tree.axes.reverse[selected].prerequisite]);
}

// Complete the required set before adding either optional one-hop set. A
// related Ground can itself be a required ancestor. Keep one node for both.
export function projectGrounds(tree, target, mode, {related = false, usedBy = false, matches} = {}) {
  const projection = {ids:new Set(), related:new Set(), usedBy:new Set()};
  if (!tree.nodes[target]) return projection;
  const {prerequisites, reverse} = tree.axes;
  const {ids} = projection;
  ids.add(target);
  for (const id of ids) {
    for (const parent of prerequisites[id]) ids.add(parent);
    if (mode === 'direct') break;
  }
  function include(set, id) {
    if (id !== target && (!matches || matches.has(id))) {
      set.add(id);
      ids.add(id);
    }
  }
  if (related) {
    for (const id of reverse[target].related) include(projection.related, id);
    for (const edge of tree.edges) {
      if (edge.type === 'related' && edge.source === target) include(projection.related, edge.target);
    }
  }
  if (usedBy) for (const id of reverse[target].prerequisite) include(projection.usedBy, id);
  return projection;
}

export function layoutBranch(tree, target, mode, options) {
  const projection = projectGrounds(tree, target, mode, options);
  if (!projection.ids.size) return {...projection, nodes:new Map(), paths:[]};
  const {prerequisites, ranks} = tree.axes;
  const required = projectGrounds(tree, target, mode).ids;
  const edges = [];
  // Place each ancestor as far right as its earliest consumer permits.
  // Walk the validated DAG in reverse rank order, independent of tag filters.
  const depth = new Map([[target, 0]]);
  for (const child of [...required].sort((a,b) => ranks[b] - ranks[a])) {
    if (mode === 'direct' && child !== target) continue;
    for (const source of prerequisites[child]) {
      depth.set(source, Math.max(depth.get(source) || 0, depth.get(child) + 1));
      edges.push({source, target:child, kind:'prerequisite'});
    }
  }
  const last = Math.max(...depth.values());
  const levels = new Map([...projection.ids].map(id => [id, last - (depth.get(id) ?? -1)]));
  for (const id of projection.usedBy) edges.push({source:target, target:id, kind:'usedBy'});
  for (const id of projection.related) edges.push({source:target, target:id, kind:'related'});
  return {...projection, ...placeGrounds(levels, edges, true)};
}

// Compute this layout before applying any tag filter, so the whole-map
// positions never move under an existing camera.
export function layoutGrounds(tree) {
  const {ranks, prerequisites} = tree.axes;
  const levels = new Map(topicsFor(tree).flatMap(({ids}) => ids.map(id => [id, ranks[id] - 1])));
  const edges = Object.entries(prerequisites).flatMap(([target, inputs]) =>
    inputs.map(source => ({source, target, kind:'prerequisite'})));
  return placeGrounds(levels, edges, false);
}

function placeGrounds(levels, edges, compact) {
  const columns = Array.from({length: Math.max(...levels.values()) + 1}, () => []);
  const points = new Map();
  function add(level, id) {
    const column = columns[level];
    const point = {id, level, y:0, before:[], after:[], size:id ? nodeHeight + (compact ? 14 : 8) : 8};
    column.push(point);
    return point;
  }
  for (const [id, level] of levels) points.set(id, add(level, id));
  // Long edges reserve a narrow horizontal corridor through each intervening
  // column. An undirected association to an ancestor can run backwards.
  const routes = edges.map(edge => {
    let from = points.get(edge.source), to = points.get(edge.target);
    const backwards = from.level > to.level;
    if (backwards) [from, to] = [to, from];
    const chain = [from];
    for (let i = from.level + 1; i < to.level; i++) chain.push(add(i));
    chain.push(to);
    for (let i = 1; i < chain.length; i++) {
      chain[i].before.push(chain[i-1]);
      chain[i-1].after.push(chain[i]);
    }
    return {edge, chain, backwards};
  });
  function pack(column, side) {
    for (const p of column) {
      const peers = p[side];
      if (peers?.length) p.y = peers.reduce((sum, other) => sum + other.y, 0) / peers.length;
    }
    column.sort((a, b) => a.y - b.y);
    // Pool adjacent collisions and center each group on its desired positions.
    const groups = [];
    let offset = 0;
    for (const p of column) {
      p.offset = offset + p.size / 2;
      offset += p.size;
      let group = {center: p.y - p.offset, count: 1};
      while (groups.length && groups.at(-1).center > group.center) {
        const prev = groups.pop(), count = prev.count + group.count;
        group = {center: (prev.center * prev.count + group.center * group.count) / count, count};
      }
      groups.push(group);
    }
    let i = 0;
    for (const {center, count} of groups) {
      for (let j = 0; j < count; j++, i++) column[i].y = column[i].offset + center;
    }
  }
  columns.forEach(column => pack(column));
  for (let sweep = 0; sweep < 4; sweep++) {
    for (const column of columns) pack(column, 'before');
    for (const column of [...columns].reverse()) pack(column, 'after');
  }
  // Give each edge its own port. Order ports by the opposite endpoint so
  // an arrow never has to cross a sibling just to enter its destination.
  const gaps = columns.map(() => []);
  for (const p of columns.flat()) {
    p.y = Math.round(p.y * 2) / 2;
    p.left = [];
    p.right = [];
  }
  for (const route of routes) {
    route.segments = route.chain.slice(1).map((b, i) => {
      const a = route.chain[i], segment = {a, b};
      a.right.push(segment);
      b.left.push(segment);
      gaps[a.level].push(segment);
      return segment;
    });
  }
  function ports(p, segments, opposite, key) {
    const step = Math.min(13, (nodeHeight-14) / Math.max(1, segments.length-1));
    segments.sort((a,b) => a[opposite].y - b[opposite].y);
    segments.forEach((s,i) => {
      s[key] = p.y + (i - (segments.length-1)/2) * step;
    });
  }
  for (const p of columns.flat()) {
    ports(p, p.right, 'b', 'start');
    ports(p, p.left, 'a', 'end');
  }
  let x = 0;
  for (const [i, column] of columns.entries()) {
    for (const p of column) p.x = x;
    x += nodeWidth + turnLanes(gaps[i], x + nodeWidth, compact);
  }
  const nodes = new Map([...points].map(([id, {x, y}]) => [id, {x, y}]));
  const paths = routes.map(({edge, segments, backwards}) => {
    const first = segments[0], last = segments.at(-1);
    let d = backwards ? 'M' + last.b.x + ',' + last.end : 'M' + (first.a.x+nodeWidth) + ',' + first.start;
    for (const s of backwards ? segments.reverse() : segments) {
      if (s.start !== s.end) d += ' H' + s.turn + ' V' + (backwards ? s.start : s.end);
      d += ' H' + (backwards ? s.a.x+nodeWidth : s.b.x-(s.b.id ? 3 : 0));
    }
    return {...edge, d};
  });
  return {nodes, paths};
}

// Vertical runs in each direction leave in opposite orders to avoid
// crossing their own siblings. Disjoint intervals can reuse a lane.
function turnLanes(segments, x, compact) {
  // Two unrelated turns can start and end on the same horizontal line.
  // Offset the outgoing port a few pixels to avoid a false junction.
  for (const s of segments) {
    if (!s.a.id || s.start === s.end) continue;
    const available = y => !segments.some(t => t !== s &&
      (Math.abs(t.end-y) < 2 || Math.abs(t.start-y) < 2));
    if (!available(s.start)) {
      const next = [3,-3,2,-2,4,-4,6,-6].map(d => s.start+d)
        .find(y => Math.abs(s.a.y-y) <= nodeHeight/2 - 3 && available(y));
      if (next !== undefined) s.start = next;
    }
  }
  const runs = segments.filter(s => s.start !== s.end);
  for (const s of runs) {
    s.low = Math.min(s.start,s.end);
    s.high = Math.max(s.start,s.end);
  }
  const lanes = [];
  for (const queue of [
    runs.filter(s => s.start < s.end).sort((a,b) => b.start - a.start),
    runs.filter(s => s.start > s.end).sort((a,b) => a.start - b.start)
  ]) {
    const previous = [];
    for (const s of queue) {
      const intersects = t => t.high + 4 > s.low && s.high + 4 > t.low;
      s.lane = 0;
      for (const t of previous) if (intersects(t)) s.lane = Math.max(s.lane, t.lane+1);
      while (lanes[s.lane]?.some(intersects)) s.lane++;
      (lanes[s.lane] ??= []).push(s);
      previous.push(s);
    }
  }
  const spacing = compact ? 10 : 5;
  const width = Math.max(compact ? 50 : 66, 34 + (lanes.length-1)*spacing);
  for (const s of runs) s.turn = x + width/2 + (s.lane - (lanes.length-1)/2)*spacing;
  return width;
}

export function frameGrounds(layout, ids, size, selected, current) {
  const {width, height} = size;
  const points = Array.from(ids, id => layout.nodes.get(id));
  if (!points.length || !width || !height) return current;
  const left = Math.min(...points.map(p => p.x)), right = Math.max(...points.map(p => p.x)) + nodeWidth;
  const top = Math.min(...points.map(p => p.y)) - nodeHeight / 2, bottom = Math.max(...points.map(p => p.y)) + nodeHeight / 2;
  const focus = layout.nodes.get(selected);
  if (focus && current && current.k >= .85 && current.x + left * current.k >= 8 &&
      current.x + right * current.k <= width - 8 && current.y + top * current.k >= 8 &&
      current.y + bottom * current.k <= height - 8) return current;
  const k = Math.max(focus ? .85 : .01, Math.min(1.15, (width - 34) / (right - left), (height - 34) / (bottom - top)));
  const cx = focus && (right - left) * k > width - 16 ? focus.x + nodeWidth / 2 : (left + right) / 2;
  const cy = focus && (bottom - top) * k > height - 16 ? focus.y : (top + bottom) / 2;
  return {x: width / 2 - cx * k, y: height / 2 - cy * k, k};
}
