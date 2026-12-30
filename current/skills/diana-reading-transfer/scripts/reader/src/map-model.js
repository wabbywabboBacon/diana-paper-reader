import {validateStatements} from './statements.js';
import {prepareGroundAccess} from './ground-access.js';
import {compileRanks, focusFamilyPlan} from './rank-model.js';
import {prepareEquationStories} from './equation-stories.js';
const PARTS = ['background', 'methods', 'results', 'discussion'];
export const isFrameReference=m=>!m.v2&&m.origin==='stage03b'&&(m.kind==='frame_argument'||(m.kind==='frame_modifier'&&m.semantic_relation==='ARGM-CND'));
const require = (value, message) => { if (!value) throw new Error(message); };
const array = (value, label) => { require(Array.isArray(value), `${label} must be an array`); return value; };
const named = (items, key, label) => {
  const map = new Map();
  for (const item of array(items, label)) {
    require(item && typeof item[key] === 'string' && item[key], `${label}: missing ${key}`);
    require(!map.has(item[key]), `${label}: duplicate ${item[key]}`);
    map.set(item[key], item);
  }
  return map;
};

export function prepareData(raw) {
  require(raw?.format === 'diana.reading-map' && raw.version === '0.1.0', 'Unsupported reading file; expected Diana reading-map 0.1.0');
  require(raw.paper?.id && typeof raw.paper.title === 'string', 'Missing paper identity or title');
  const cards = named(raw.cards, 'id', 'cards');
  validateStatements(raw);
  require(cards.size > 0, 'The reading file has no cards');
  const grounds = named(raw.grounds, 'ground_id', 'grounds');
  const sources = named(raw.sources, 'block_id', 'sources');
  const parents = new Map([...cards.keys()].map(id=>[id,[]]));
  const exists = (id, where) => require(cards.has(id), `${where}: unknown card ${id}`);
  for (const card of cards.values()) {
    require(typeof card.title === 'string' && typeof card.natural === 'string', `${card.id}: missing reading faces`);
    require(typeof card.semantic_front === 'string' && card.semantic_front.trim(), `${card.id}: missing semantic front`);
    require(PARTS.includes(card.part), `${card.id}: invalid part`);
    for (const child of array(card.children, `${card.id}.children`)) {
      exists(child, card.id);
      require(cards.get(child).part === card.part, `${card.id}: cross-part containment`);
      parents.get(child).push(card.id);
    }
    for (const ref of array(card.source_refs, `${card.id}.source_refs`)) require(sources.has(ref), `${card.id}: missing source ${ref}`);
    const inspect = value => {
      if (Array.isArray(value)) value.forEach(inspect);
      else if (value && typeof value === 'object') {
        for (const gid of value.ground_ids ?? []) require(grounds.has(gid), `${card.id}: missing Ground ${gid}`);
        for (const ref of value.local_refs ?? []) if (ref.target) exists(ref.target, card.id);
        Object.values(value).forEach(inspect);
      }
    };
    inspect(card);
  }
  const state = new Map();
  const visit = id => {
    require(state.get(id) !== 1, `Containment cycle at ${id}`);
    if (state.get(id) === 2) return;
    state.set(id,1); cards.get(id).children.forEach(visit); state.set(id,2);
  };
  cards.forEach((_,id)=>visit(id));
  named(raw.links, 'id', 'links');
  for (const link of raw.links) {
    exists(link.source, link.id); exists(link.target, link.id);
    require(['directed','undirected','symmetric'].includes(link.direction), `${link.id}: invalid direction`);
  }
  for (const part of PARTS) for (const id of array(raw.roots?.[part], `roots.${part}`)) exists(id, part);
  for (const id of array(raw.overview, 'overview')) exists(id, 'overview');
  for (const claim of array(raw.claims, 'claims')) for (const id of array(claim.card_ids, `${claim.id}.card_ids`)) exists(id, claim.id);
  const blocks = named(raw.view_blocks ?? [], 'id', 'view_blocks');
  const assigned = new Set();
  for (const block of blocks.values()) {
    require(!cards.has(block.id), `${block.id}: block ID conflicts with card`);
    require(PARTS.includes(block.part), `${block.id}: invalid part`);
    require(typeof block.label === 'string', `${block.id}: missing label`);
    if (block.introduction !== undefined) {
      const intro=block.introduction;
      require(intro && typeof intro === 'object' && !Array.isArray(intro), `${block.id}: invalid introduction`);
      require(typeof intro.text === 'string' && intro.text.trim(), `${block.id}: missing introduction text`);
      for (const id of array(intro.card_ids, `${block.id}.introduction.card_ids`)) exists(id, block.id);
      for (const ref of array(intro.source_refs, `${block.id}.introduction.source_refs`)) require(sources.has(ref), `${block.id}: missing source ${ref}`);
    }
    for (const id of array(block.members, `${block.id}.members`)) {
      exists(id, block.id);
      require(cards.get(id).part === block.part, `${block.id}: cross-part membership`);
      require(!assigned.has(id), `${block.id}: duplicate block membership ${id}`);
      assigned.add(id);
    }
    for (const id of array(block.roots, `${block.id}.roots`)) {
      exists(id, block.id);
      require(cards.get(id).part === block.part, `${block.id}: cross-part root`);
      require(block.members.includes(id), `${block.id}: root is not a member ${id}`);
    }
  }
  for (const order of array(raw.logical_order ?? [], 'logical_order')) {
    exists(order.source, 'logical_order'); exists(order.target, 'logical_order');
    require(typeof order.basis === 'string' && order.basis.trim(), 'logical_order: missing basis');
    for (const ref of order.source_refs ?? []) require(sources.has(ref), `logical_order: missing source ${ref}`);
  }
  const pairedReferenceIds=new Set(raw.links.filter(m=>m.direction==='directed'&&isFrameReference(m)&&raw.links.some(e=>e.direction==='directed'&&!isFrameReference(e)&&e.source===m.target&&e.target===m.source)).map(m=>m.id));
  const equationStories = prepareEquationStories(raw, sources, grounds);
  const model = {raw,cards,grounds,sources,parents,pairedReferenceIds,equationStories};
  model.termIndex=prepareGroundAccess(raw,grounds);
  if (raw.navigation || raw.rank_review !== undefined || raw.rank_accounting !== undefined) model.ranks = compileRanks(model);
  return model;
}

export function familyIds(model, id) {
  const seen = new Set();
  const walk = key => {
    if (seen.has(key) || !model.cards.has(key)) return;
    seen.add(key); model.cards.get(key).children.forEach(walk);
  };
  walk(id); return [...seen];
}

export function nearestVisible(model, id, visible) {
  if (visible.has(id)) return id;
  let layer = [id]; const seen = new Set(layer);
  while (layer.length) {
    const next = [];
    for (const key of layer) for (const parent of model.parents.get(key) ?? []) {
      if (!seen.has(parent)) {seen.add(parent);next.push(parent);}
    }
    const found = next.filter(key=>visible.has(key));
    if (found.length) return found.length === 1 ? found[0] : null;
    layer = next;
  }
  return null;
}

export function projectLinks(model, ids) {
  const visible = new Set(ids), grouped = new Map(), external = [], internal = [];
  for (const link of model.raw.links) {
    let source = nearestVisible(model,link.source,visible);
    let target = nearestVisible(model,link.target,visible);
    if (source && target && source === target) {internal.push({card:source,link});continue;}
    if (!source || !target) {
      if (source || target) external.push({card:source || target,target:source ? link.target : link.source,link});
      continue;
    }
    const symmetric = link.direction !== 'directed';
    if (symmetric && source > target) [source,target] = [target,source];
    const key = JSON.stringify([source,target,symmetric]);
    let edge = grouped.get(key);
    if (!edge) {
      edge = {id:`projected:${key}`,source,target,direction:symmetric?'undirected':'directed',
        kind:link.kind,relation:link.relation,members:[],containment:false,projected:false};
      grouped.set(key,edge);
    }
    edge.members.push(link);
    edge.projected ||= source !== link.source || target !== link.target;
  }
  const edges = [...grouped.values()];
  // Containment has its own visual language and never supplies scientific evidence.
  for (const parent of ids) for (const child of model.cards.get(parent).children) if (visible.has(child)) {
    edges.push({id:`contains:${parent}:${child}`,source:parent,target:child,kind:'containment',
      direction:'undirected',relation:'contains',members:[],containment:true,projected:false});
  }
  return {edges,external,internal};
}

// Strong components of directed scientific links, excluding containment.
function components(edges) {
  const adj=new Map(), index=new Map(), low=new Map(), stack=[], on=new Set(), result=[];
  for(const [a,b] of edges){if(!adj.has(a))adj.set(a,[]);if(!adj.has(b))adj.set(b,[]);adj.get(a).push(b)}
  let n=0;
  const visit=v=>{
    index.set(v,n);low.set(v,n++);stack.push(v);on.add(v);
    for(const w of adj.get(v)){
      if(!index.has(w)){visit(w);low.set(v,Math.min(low.get(v),low.get(w)))}
      else if(on.has(w))low.set(v,Math.min(low.get(v),index.get(w)));
    }
    if(low.get(v)===index.get(v)){const c=[];let w;do{w=stack.pop();on.delete(w);c.push(w)}while(w!==v);result.push(c)}
  };
  for(const v of adj.keys())if(!index.has(v))visit(v);
  return result;
}

function artificialCycleEdges(model, ids) {
  const projection=projectLinks(model,ids);
  // These exact back-references share their forward connection in ranked
  // display, so they cannot require an extra card to resolve a feedback loop.
  const relevant=m=>m.v2?.type!=='Reference'&&(!model.ranks||!model.pairedReferenceIds.has(m.id));
  const projected=projection.edges.filter(e=>!e.containment&&e.direction==='directed').map(e=>({...e,members:e.members.filter(relevant)})).filter(e=>e.members.length);
  const bad=[];
  for(const component of components(projected.map(e=>[e.source,e.target]))) {
    if(component.length<2)continue;
    const group=new Set(component), edges=projected.filter(e=>group.has(e.source)&&group.has(e.target));
    const exact=[...edges.flatMap(e=>e.members.map(m=>[m.source,m.target])),
      ...projection.internal.filter(x=>group.has(x.card)&&x.link.direction==='directed'&&relevant(x.link)).map(x=>[x.link.source,x.link.target])];
    const visible=new Set(ids);
    const exactComponents=components(exact), membership=new Map();
    exactComponents.forEach((c,i)=>c.forEach(id=>membership.set(id,i)));
    // Each displayed edge must be backed by exact endpoints in the same
    // cyclic component. A real cycle elsewhere in this projected component
    // cannot justify unrelated edges that only became cyclic after collapse.
    const witness=membership.get(edges[0].members[0].source);
    const witnessed=exactComponents[witness]?.length>1 &&
      new Set(exactComponents[witness].map(id=>nearestVisible(model,id,visible))).size>1 &&
      edges.every(e=>e.members.every(m=>membership.get(m.source)===witness&&membership.get(m.target)===witness));
    if(!witnessed)bad.push(...edges);
  }
  return bad;
}

function revealArtificialCycles(model, ids) {
  const expansions=[];
  while(true) {
    // The reviewed order can include a prerequisite without a matching visible
    // scientific edge. A partial family may fold both ends of an ordered chain
    // onto its header, creating a false return. Reveal just its hidden endpoint
    // and project again; never discard or reverse a reviewed prerequisite.
    if(model.raw.diana_version===2&&model.ranks){
      const projected=(model.raw.logical_order||[]).map(e=>({
        a:nearestVisible(model,e.source,ids),b:nearestVisible(model,e.target,ids),e
      })).filter(({a,b})=>a&&b&&a!==b);
      const cycles=components(projected.map(({a,b})=>[a,b])).filter(c=>c.length>1);
      const candidates=new Map();
      for(const {a,b,e} of projected)if(cycles.some(s=>s.includes(a)&&s.includes(b))){
        for(const id of [e.source,e.target])if(!ids.has(id))candidates.set(id,(candidates.get(id)||0)+1);
      }
      if(candidates.size){
        const [id]=[...candidates].sort(([a,n],[b,m])=>m-n||a.localeCompare(b))[0];
        ids.add(id);expansions.push(id);continue;
      }
    }
    const bad=artificialCycleEdges(model,[...ids]);
    if(!bad.length)break;
    const candidates=[...new Set(bad.flatMap(e=>e.members.flatMap(m=>[m.source,m.target])).filter(id=>!ids.has(id)))].sort();
    if(!candidates.length)break; // Exact endpoints cannot create an artificial cycle.
    let best=candidates[0], score=Infinity;
    for(const id of candidates){const trial=new Set(ids);trial.add(id);const s=artificialCycleEdges(model,[...trial]).length;if(s<score){score=s;best=id}}
    ids.add(best);expansions.push(best);
  }
  return expansions;
}

export function scopeFor(model, view = {}) {
  const {mode = 'overview', section = 'results', focusId, expanded = []} = view;
  const ids = new Set();
  let title,focusPaths={};
  if (mode === 'focus' || mode === 'branch') {
    require(model.cards.has(focusId), 'Select a card to focus');
    const family = new Set(familyIds(model,focusId));
    ids.add(focusId);
    if (mode === 'branch' || !model.ranks) model.cards.get(focusId).children.forEach(id=>ids.add(id));
    if (mode === 'focus' && model.ranks) {
      const plan=focusFamilyPlan(model,focusId);
      plan.ids.forEach(id=>ids.add(id));
      focusPaths=plan.paths;
    }
    title = model.cards.get(focusId).title;
    if(mode==='focus' && !model.ranks)for (const link of model.raw.links) {
      if (link.kind === 'containment') continue;
      if (family.has(link.source) && !family.has(link.target)) ids.add(link.target);
      if (family.has(link.target) && !family.has(link.source)) ids.add(link.source);
    }
  } else if (mode === 'section') {
    require(PARTS.includes(section), 'Unknown paper section');
    const blocks=(model.raw.view_blocks ?? []).filter(block=>block.part===section);
    const covered=new Set(blocks.flatMap(block=>block.members));
    blocks.forEach(block=>block.roots.forEach(id=>ids.add(id)));
    model.raw.roots[section].filter(id=>!covered.has(id)).forEach(id=>ids.add(id));
    // A sole organizational root must expose its main structure at this scale.
    if (!blocks.length && ids.size === 1) model.cards.get([...ids][0]).children.forEach(id=>ids.add(id));
    title = section[0].toUpperCase() + section.slice(1);
  } else {
    require(mode === 'overview', 'Unknown map view');
    model.raw.overview.forEach(id=>ids.add(id));
    title = 'Paper overview';
  }
  // Expand one level at a time in the current view. A collapsed ancestor hides
  // descendants even when their own expansion state is remembered.
  const open=new Set(expanded),pending=[...ids],all=new Set(view.fullFamilies||[]);
  for(let i=0;i<pending.length;i++)if(open.has(pending[i])){
    const id=pending[i], children=!all.has(id)&&Object.hasOwn(focusPaths,id)?focusPaths[id]:model.cards.get(id).children;
    for(const child of children)if(!ids.has(child)){ids.add(child);pending.push(child)}
  }
  for(const id of view.revealed||[])if(model.cards.has(id))ids.add(id);
  const projection_expansions=revealArtificialCycles(model,ids);
  return {ids:[...ids],title,focusPaths,projection_expansions,...projectLinks(model,[...ids])};
}

export function dataIdentity(raw) {
  // UI state only, not a scientific integrity hash. Include every exported byte.
  const text = JSON.stringify(raw); let hash = 2166136261;
  for (let i=0;i<text.length;i++) {hash ^= text.charCodeAt(i); hash = Math.imul(hash,16777619);}
  return `${raw.paper.id}:${(hash>>>0).toString(16)}`;
}
