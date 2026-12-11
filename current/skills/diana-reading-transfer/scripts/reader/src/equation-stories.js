// Portable validation compares source text exactly. Source block hashes are
// verified by the compiler; portable sources intentionally omit block metadata.
const require = (value, message) => {if (!value) throw new Error(message);};
const text = (obj, key, where) => {
  require(typeof obj?.[key] === 'string' && obj[key].trim(), `${where}: missing ${key}`);
  return obj[key];
};
const array = (value, where) => {require(Array.isArray(value), `${where}: expected array`); return value;};
const key = ref => JSON.stringify(ref);
function refs(value, where) {
  array(value, where);
  require(value.length && value.every(ref => Array.isArray(ref) && ref.length === 2 && ref.every(x => typeof x === 'string' && x.trim())), `${where}: invalid semantic_refs`);
  const keys = value.map(key);
  require(new Set(keys).size === keys.length, `${where}: duplicate semantic_refs`);
  return keys;
}

export function getEquationStep(stories, ref) {
  const story = stories?.get(ref?.story_id);
  const step = story?.steps.find(item => item.id === ref?.step_id);
  return step ? {story, step} : null;
}

export function prepareEquationStories(raw, sources, grounds) {
  const registry = new Map(), used = new Set();
  const semanticIds = new Set();
  const collect = value => {
    if (Array.isArray(value)) value.forEach(collect);
    else if (value && typeof value === 'object') {
      for (const field of ['semantic_refs','semantic_owner','title_semantic_refs','detail_semantic_refs'])
        for (const ref of value[field] ?? []) semanticIds.add(key(ref));
      Object.values(value).forEach(collect);
    }
  };
  collect(raw.cards);
  for (const story of array(raw.equation_stories === undefined ? [] : raw.equation_stories, 'equation_stories')) {
    const sid = text(story, 'id', 'Equation story');
    require(!registry.has(sid), `Duplicate equation story ${sid}`);
    text(story, 'title', sid); text(story, 'purpose', sid);
    require(array(story.steps, sid).length, `${sid}: missing steps`);
    const ids = new Set();
    for (const step of story.steps) {
      const tid = text(step, 'id', sid), where = `${sid}/${tid}`;
      require(!ids.has(tid), `${where}: duplicate step`); ids.add(tid);
      for (const field of ['inputs','operation','output_meaning','expression','source_ref','source_sha256']) text(step, field, where);
      require(/^[a-f0-9]{64}$/.test(step.source_sha256), `${where}: invalid source_sha256`);
      if ('example' in step) text(step, 'example', where);
      for (const ref of refs(step.semantic_refs, where)) require(semanticIds.has(ref), `${where}: unknown semantic ref`);
      const source = sources.get(step.source_ref);
      require(source, `${where}: unknown source_ref`);
      const points = Array.from(text(source, 'text', where));
      let expected = source.text;
      if ('span' in step) {
        const span = step.span;
        require(Array.isArray(span) && span.length === 2 && span.every(Number.isInteger) && 0 <= span[0] && span[0] < span[1] && span[1] <= points.length, `${where}: invalid span`);
        expected = points.slice(...span).join('');
      }
      require(step.expression === expected, `${where}: expression differs from exact source`);
      if ('display_math' in step) {
        const display=step.display_math, review=display?.review;
        text(display,'latex',where);
        require(['inline','detail'].includes(display.placement), `${where}: invalid math placement`);
        require(review?.status==='accepted', `${where}: display math needs accepted source-equivalence review`);
        require(review.source_sha256===step.source_sha256, `${where}: stale display math source`);
        require(/^[a-f0-9]{64}$/.test(review.expression_sha256), `${where}: invalid display math expression hash`);
        text(review,'note',where);
      }
      require(array(step.symbols, where).length, `${where}: missing symbols`);
      const symbols = new Set();
      for (const symbol of step.symbols) {
        const name = text(symbol, 'symbol', where);
        require(!symbols.has(name), `${where}: duplicate symbol`); symbols.add(name);
        text(symbol, 'meaning', where);
        if ('ground_id' in symbol) require(grounds.has(text(symbol, 'ground_id', where)), `${where}: unknown Ground`);
      }
    }
    registry.set(sid, story);
  }
  const inspected = new WeakSet();
  const inspect = (obj, allowedRefs, where) => {
    inspected.add(obj);
    const seen = new Set();
    for (const ref of array(obj.equation_refs === undefined ? [] : obj.equation_refs, `${where}.equation_refs`)) {
      const found = getEquationStep(registry, ref);
      require(found, `${where}: unknown equation reference`);
      const identity = key([ref.story_id, ref.step_id]);
      require(!seen.has(identity), `${where}: duplicate equation reference`); seen.add(identity);
      require(found.step.semantic_refs.some(r => allowedRefs.some(a => key(a) === key(r))), `${where}: equation reference has no matching semantic placement`);
      used.add(identity);
    }
  };
  const walk = group => {
    inspect(group, [...(group.semantic_owner ?? []), ...(group.semantic_refs ?? [])], group.id);
    for (const row of [...(group.rows ?? []), ...(group.shared_settings ?? [])]) {
      inspect(row, row.semantic_refs ?? [], row.id);
      (row.reading_groups ?? []).forEach(walk);
    }
    (group.children ?? []).forEach(walk);
  };
  for (const card of raw.cards) {
    inspect(card, card.title_semantic_refs ?? [], card.id);
    (card.details ?? []).forEach(walk);
  }
  const checkAttachments = value => {
    if (Array.isArray(value)) value.forEach(checkAttachments);
    else if (value && typeof value === 'object') {
      require(!('equation_refs' in value) || inspected.has(value), 'Equation reference outside a real reading placement');
      Object.values(value).forEach(checkAttachments);
    }
  };
  checkAttachments(raw);
  for (const story of registry.values()) for (const step of story.steps)
    require(used.has(key([story.id, step.id])), `${story.id}/${step.id}: no real reading placement`);
  return registry;
}
