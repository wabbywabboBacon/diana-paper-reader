import React, {useEffect, useLayoutEffect, useMemo, useRef, useState} from 'react';
import {createPortal} from 'react-dom';
import {
  filterGrounds, findGrounds, frameGrounds, layoutGrounds, layoutBranch,
  nodeHeight, nodeWidth, tags, topicsFor, visibleBranch
} from './ground-browser.js';
import './ground-browser.css';

function Links({tree, ids, label, onSelect}) {
  if (!ids?.length) return null;
  return <div className="ground-links">
    {label && <strong>{label}</strong>}
    {ids.map(id => <button key={id} onClick={() => onSelect(id)}>{tree.nodes[id].name}</button>)}
  </div>;
}

export function GroundArticle({model, id, onSelect}) {
  const {tree, reading} = model.raw.ground_tree;
  const node = tree.nodes[id], entry = reading.entries[id], ground = model.grounds.get(id);
  const article = useRef(null);
  useLayoutEffect(() => {
    const panel = article.current?.closest('aside');
    if (panel) panel.scrollTop = 0;
  }, [id]);
  if (!node) return <p>Select a Ground to read its definition.</p>;
  const related = [...new Set([...tree.axes.reverse[id].related,
    ...tree.edges.filter(edge => edge.type === 'related' && edge.source === id).map(edge => edge.target)])];
  const {action, output, inputs, formula, units, condition} = node.operation || {};
  const references = [...new Set((ground?.definition_refs || []).map(ref => ref.ground_id)
    .filter(ref => tree.nodes[ref] && !tree.axes.prerequisites[id].includes(ref)))];
  return <article className="ground-article" key={id} ref={article} data-ground-id={id}>
    <div className="ground-kicker"><span data-tag={node.tag}>{node.tag}</span> · {node.original ? 'In this paper' : 'Background'}</div>
    <h2>{node.name}</h2>
    <div className="ground-copy"><strong>Definition</strong><p>{ground?.definition || node.definition}</p></div>
    {entry?.explanation && <div className="ground-copy"><strong>Explanation</strong><p>{entry.explanation}</p></div>}
    {entry?.example && <div className="ground-copy"><strong>Example{entry.example_kind === 'illustration' && ' · Illustration'}</strong><p>{entry.example}</p></div>}
    {entry?.why && <div className="ground-copy"><strong>Why</strong><p>{entry.why}</p></div>}
    <Links tree={tree} ids={tree.axes.prerequisites[id]} label="Direct prerequisites" onSelect={onSelect}/>
    <Links tree={tree} ids={tree.axes.reverse[id].prerequisite} label="Directly used by" onSelect={onSelect}/>
    <Links tree={tree} ids={references} label="In the definition" onSelect={onSelect}/>
    {action && <details><summary>Calculation</summary>
      {condition && <p>{condition}</p>}<p>{action}</p>
      {formula && <p>{formula}</p>}{units && <p>Units · {units}</p>}
      {output && <p>{output}</p>}<Links tree={tree} ids={inputs} label="Inputs" onSelect={onSelect}/>
    </details>}
    {!!related.length && <details><summary>Related · optional ({related.length})</summary>
      <Links tree={tree} ids={related} onSelect={onSelect}/>
    </details>}
  </article>;
}

function TopicBranch({branch, result}) {
  if (branch === null) return null;
  if (typeof branch === 'string') return result(branch);
  return <ul className="ground-fork">
    {branch.children.map((child, i) => <li key={i}>
      <TopicBranch branch={child} result={result}/>
    </li>)}
  </ul>;
}

function Graph({tree, layout, visible, matches, selected, target, onInspect, camera, setCamera, recenter, view, whole}) {
  const viewport = useRef(null), drag = useRef(null);
  const [size, setSize] = useState({width: 0, height: 0});
  const active = visible.has(selected) ? selected : target;
  const paths = useMemo(() => layout.paths.filter(p => visible.has(p.source) && visible.has(p.target)), [layout,visible]);
  const direct = p => p.source === active || p.target === active;
  const near = new Set(active ? [active] : []);
  for (const edge of paths) if (direct(edge)) {near.add(edge.source);near.add(edge.target);}
  const inspecting = active && (whole || active !== target);
  useLayoutEffect(() => {
    const box = viewport.current;
    const measure = () => setSize({width: box.clientWidth, height: box.clientHeight});
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(box);
    return () => observer.disconnect();
  }, []);
  useLayoutEffect(() => {
    if (!size.width || !size.height) return;
    // A portal remounts its children. Keep the same world center and zoom
    // after a manual pan, and keep a fitted overview fitted on either screen.
    const last = view.current;
    const sameView = last && (whole || (last.layout === layout && last.recenter === recenter));
    const mode = sameView ? last.mode : whole ? 'all' : 'branch';
    const ids = mode === 'links' ? last.ids : visible;
    view.current = {layout, recenter, mode, size, ids};
    setCamera(current => {
      if (mode === 'manual') return {...current,
        x:current.x + (size.width - last.size.width) / 2,
        y:current.y + (size.height - last.size.height) / 2};
      const fitted = frameGrounds(layout, ids, size, null, current);
      if (mode !== 'branch' || fitted.k >= .61) return fitted;
      // In a narrow dock, keep the target and its incoming lines readable.
      // Fit all is always available for an overview at a smaller scale.
      const end = layout.nodes.get(target);
      const right = Math.max(...Array.from(visible,id => layout.nodes.get(id).x)) - end.x;
      const k = Math.max(.65, Math.min(.9,(size.width - 28)/(nodeWidth + Math.max(216,right))));
      const margin = Math.max(14, Math.min(right*k + 14, size.width - nodeWidth*k - 14));
      return {k,x:size.width - margin - (end.x + nodeWidth) * k,
        y:size.height/2 - end.y * k};
    });
  }, [layout, visible, target, size, setCamera, recenter, view, whole]);
  function move(update) {
    if (view.current) view.current.mode = 'manual';
    setCamera(update);
  }
  function zoom(factor, x = size.width / 2, y = size.height / 2) {
    move(c => {
      const k = Math.max(.025, Math.min(2.6, c.k * factor));
      return {x: x - (x - c.x) * k / c.k, y: y - (y - c.y) * k / c.k, k};
    });
  }
  function fit(ids) {
    if (view.current) Object.assign(view.current, {mode:ids === visible ? 'all' : 'links', ids});
    setCamera(frameGrounds(layout, ids, size, null, camera));
  }
  function keyboard(e) {
    const shift = {ArrowUp: [0, 72], ArrowDown: [0, -72], ArrowLeft: [72, 0], ArrowRight: [-72, 0]}[e.key];
    if (shift) move(c => ({...c, x: c.x + shift[0], y: c.y + shift[1]}));
    else if (e.key === '+' || e.key === '=') zoom(1.25);
    else if (e.key === '-') zoom(.8);
    else if (e.key === 'Home') fit(visible);
    else return;
    e.preventDefault();
  }
  return <div className="ground-map">
    <div className="ground-tools">
      <button aria-label="Zoom out" onClick={() => zoom(.8)}>−</button>
      <output>{Math.round(camera.k * 100)}%</output>
      <button aria-label="Zoom in" onClick={() => zoom(1.25)}>+</button>
      <button onClick={() => fit(visible)}>Fit all</button>
      {near.size > 0 && <button onClick={() => fit(near)} title="Frame the inspected Ground and its visible connections">Fit links</button>}
      <span>{visible.size} {visible.size===1?'Ground':'Grounds'}</span>
    </div>
    <div ref={viewport} className="ground-viewport" tabIndex={0} onKeyDown={keyboard}
      role="group" aria-label="Prerequisites from left to right. Arrow keys pan, plus and minus zoom, Home fits all."
      onWheel={e => {
        const rect = e.currentTarget.getBoundingClientRect();
        zoom(Math.exp(-Math.sign(e.deltaY) * .16), e.clientX - rect.left, e.clientY - rect.top);
      }}
      onPointerDown={e => {
        if (e.button !== 0 || e.target.closest('button')) return;
        e.currentTarget.setPointerCapture(e.pointerId);
        drag.current = {x:e.clientX - camera.x, y:e.clientY - camera.y};
      }}
      onPointerMove={e => {
        if (drag.current && e.currentTarget.hasPointerCapture(e.pointerId)) {
          move({...camera, x:e.clientX - drag.current.x, y:e.clientY - drag.current.y});
        }
      }}
      onLostPointerCapture={() => {drag.current = null;}}>
      <div className="ground-plane" style={{transform: 'translate(' + camera.x + 'px,' + camera.y + 'px) scale(' + camera.k + ')'}}>
        <svg width="1" height="1" aria-hidden="true">
          <defs><marker id="ground-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L8 4L0 8Z" fill="context-stroke"/></marker></defs>
          {[false, true].map(lit => <g key={String(lit)} className={lit ? 'direct' : inspecting ? 'distant' : ''}>
            {paths.filter(p => direct(p) === lit).map(({source, target, d, kind}) =>
              <path key={JSON.stringify([source,target,kind])} data-kind={kind || 'prerequisite'} data-from={source} data-to={target} d={d}
                markerEnd={kind === 'related' ? undefined : 'url(#ground-arrow)'}/>)}
          </g>)}
        </svg>
        {[...visible].map(id => {
          const p = layout.nodes.get(id), node = tree.nodes[id];
          return <button key={id} className="ground-node" data-ground-id={id} data-tag={node.tag}
            data-context={!matches.has(id)} data-distant={!!inspecting && !near.has(id)}
            data-target={target === id}
            aria-current={id === selected} title={node.name + ' · ' + node.tag}
            style={{left:p.x, top:p.y - nodeHeight / 2, width:nodeWidth, height:nodeHeight}}
            onFocus={e => {
              if (e.target.matches(':focus-visible')) move(c => frameGrounds(layout, [id], size, id, c));
            }}
            onClick={() => onInspect(id)}>{node.name}</button>;
        })}
      </div>
    </div>
  </div>;
}

// Portal children share React state with the opener. Copy only presentation,
// never the reader script or the paper document, into the child window.
function openWindow() {
  const child = window.open('', '_blank', 'popup,width=1160,height=820,resizable=yes');
  if (!child || child.closed) return null;
  const doc = child.document;
  doc.title = 'Diana · Ground Tree';
  doc.documentElement.lang = 'en';
  document.querySelectorAll('style,link[rel="stylesheet"]').forEach(style => doc.head.append(style.cloneNode(true)));
  const syncTheme = () => {
    doc.documentElement.style.cssText = document.documentElement.style.cssText;
    doc.documentElement.dataset.appearance = document.documentElement.dataset.appearance;
  };
  syncTheme();
  const observer = new MutationObserver(syncTheme);
  observer.observe(document.documentElement, {attributes:true, attributeFilter:['style', 'data-appearance']});
  return {child, observer, body:doc.body};
}

export function GroundBrowser({model, selected, request, onSelect, onInspect=onSelect, onClose, onDetached, onAxisChange}) {
  const {tree} = model.raw.ground_tree;
  const topics = useMemo(() => topicsFor(tree), [tree]);
  const target = request === undefined ? selected : request?.id;
  const [mode, setMode] = useState('all');
  const [related, setRelated] = useState(false);
  const [usedBy, setUsedBy] = useState(false);
  const whole = !target || mode === 'whole';
  const [enabled, setEnabled] = useState(() => new Set(tags));
  const [expanded, setExpanded] = useState(false);
  const [axis, setAxis] = useState('Topics');
  useLayoutEffect(() => {onAxisChange?.(axis);}, [axis,onAxisChange]);
  const [open, setOpen] = useState(new Set());
  const [query, setQuery] = useState('');
  const [popup, setPopup] = useState(null);
  const [blocked, setBlocked] = useState(false);
  const branchCamera = useState({x:0, y:0, k:1});
  const mapCamera = useState({x:0, y:0, k:1});
  const [camera, setCamera] = whole ? mapCamera : branchCamera;
  const row = useRef(null), branchView = useRef(null), mapView = useRef(null), detached = useRef(onDetached);
  const view = whole ? mapView : branchView;
  detached.current = onDetached;
  const {matches, visible:baseIds} = useMemo(() => filterGrounds(tree, enabled, target), [tree,enabled,target]);
  const visible = useMemo(() => {
    if (!selected || baseIds.has(selected)) return baseIds;
    return new Set([...baseIds,...filterGrounds(tree,new Set(),selected).visible]);
  }, [baseIds, selected, tree]);
  const fullLayout = useMemo(() => layoutGrounds(tree), [tree]);
  const layout = useMemo(() => whole ? fullLayout :
    layoutBranch(tree, target, mode, {related, usedBy, matches}),
    [whole,fullLayout,tree,target,mode,related,usedBy,matches]);
  const graphIds = whole ? visible : layout.ids;
  const results = findGrounds(tree, topics, matches, query);
  const searching = !!query.trim();
  const topic = tree.nodes[selected]?.topic;
  useLayoutEffect(() => {
    if (request) setMode(prev => prev === 'whole' ? 'all' : prev);
  }, [request]);
  useLayoutEffect(() => {
    if (topic) setOpen(prev => new Set(prev).add(topic));
    setQuery('');
  }, [topic, selected, request]);
  useLayoutEffect(() => {
    if (!searching && open.has(topic)) row.current?.scrollIntoView({block:'nearest'});
  }, [selected, topic, axis, popup, searching, open.has(topic), request]);
  useEffect(() => {
    if (!popup) return;
    const {child, observer} = popup;
    function restore() {setPopup(null);}
    child.addEventListener('pagehide', restore);
    const timer = window.setInterval(() => {if (child.closed) restore();}, 500);
    return () => {
      child.removeEventListener('pagehide', restore);
      window.clearInterval(timer);
      observer.disconnect();
      if (!child.closed) child.close();
      detached.current(false);
    };
  }, [popup]);
  function popOut() {
    const next = openWindow();
    setBlocked(!next);
    if (!next) return;
    setExpanded(false);
    setPopup(next);
    detached.current(true);
  }
  function select(id) {
    setQuery('');
    onSelect(id);
  }
  function toggle(setter, value) {
    setter(previous => {
      const next = new Set(previous);
      if (next.has(value)) next.delete(value);
      else next.add(value);
      return next;
    });
  }
  function result(id) {
    const node = tree.nodes[id];
    return <button key={id} ref={id === selected ? row : null} className="ground-row"
      data-ground-id={id} aria-current={selected === id} data-context={!matches.has(id)}
      onClick={() => select(id)}><span>{node.name}</span><small data-tag={node.tag}>{node.tag}</small></button>;
  }
  const browser = <section className={'ground-browser' + (expanded && !popup ? ' expanded' : '')}
    aria-label="Ground Tree" onKeyDown={event => {
      if (event.key === 'Escape') {
        if (query) setQuery('');
        else if (popup) setPopup(null);
        else if (expanded) setExpanded(false);
        else onClose();
        event.stopPropagation();
      }
    }}>
    <div className="ground-bar">
      <h2>Ground Tree</h2>
      {popup ? <button onClick={() => setPopup(null)}>Dock</button> : <>
        <button onClick={() => setExpanded(!expanded)}>{expanded ? 'Restore' : 'Expand'}</button>
        <button onClick={popOut}>Pop out</button>
        <button aria-label="Close Ground Tree" onClick={onClose}>×</button>
      </>}
    </div>
    {blocked && <div role="status" className="ground-note">Pop-up blocked. Use Expand to browse here.</div>}
    <div className="ground-tabs">{['Topics', 'Prerequisites'].map(name =>
      <button key={name} aria-pressed={axis === name} onClick={() => setAxis(name)}>{name}</button>)}</div>
    <div className="ground-query">
      <input type="search" value={query} onChange={event => setQuery(event.target.value)}
        aria-label="Search Grounds" placeholder="Find a Ground or topic…"
        onKeyDown={event => {
          if (event.key === 'Enter' && results.length) select(results[0]);
        }}/>
      <div className="ground-filters" role="group" aria-label="Ground types">{tags.map(tag =>
        <label key={tag}><input type="checkbox" checked={enabled.has(tag)} onChange={() => toggle(setEnabled, tag)}/>{tag}</label>)}</div>
    </div>
    {!enabled.size && <div className="ground-note">Select a type to browse more Grounds.</div>}
    {searching ? <div className="ground-list"><div role="status" className="ground-note">{results.length} {results.length === 1 ? 'match' : 'matches'}</div>
      {results.map(result)}</div> : axis === 'Topics' ?
      <div className="ground-list">{topics.map(({name, ids}) => {
        const entries = ids.filter(id => visible.has(id));
        if (!entries.length) return null;
        return <div key={name} className="ground-topic">
          <button aria-expanded={open.has(name)} onClick={() => toggle(setOpen, name)}>
            <span aria-hidden="true">{open.has(name) ? '▾' : '▸'}</span>{name}<small>{entries.length}</small>
          </button>
          {open.has(name) && <TopicBranch branch={visibleBranch(tree.axes.topics[name], visible)} result={result}/>}
        </div>;
      })}</div> : <>
        <div className="ground-options">
          <div className="ground-modes" role="group" aria-label="Prerequisite views">
            {[['direct','Direct'],['all','All prerequisites'],['whole','Whole map']].map(([id,label]) =>
              <button key={id} disabled={!target && id!=='whole'} aria-pressed={(whole?'whole':mode)===id}
                onClick={() => setMode(id)}>{label}</button>)}
          </div>
          {!whole && <div className="ground-additions">
            <label title="One step of optional associations from the target"><input type="checkbox" checked={related}
              onChange={() => setRelated(!related)}/>Related</label>
            <label title="Grounds that need the target directly"><input type="checkbox" checked={usedBy}
              onChange={() => setUsedBy(!usedBy)}/>Used by</label>
          </div>}
        </div>
        {(target || selected) ? <div className="ground-target">
          {target && <button title="Read the target definition" onClick={() => onInspect(target)}>
            <span>Target</span>{tree.nodes[target].name}</button>}
          {selected && selected !== target && <button className="ground-retarget"
            title={tree.nodes[selected].name} onClick={() => select(selected)}>Make this the target</button>}
        </div> : <div className="ground-note">Choose a Ground to explore its prerequisites.</div>}
        <Graph {...{tree, layout, matches, selected, target, camera, setCamera, view, whole, onInspect}}
          visible={graphIds} recenter={request}/>
      </>}
  </section>;
  return popup ? createPortal(<div className="app ground-window">{browser}
    <aside aria-label="Ground definition"><GroundArticle model={model} id={selected} onSelect={axis==='Prerequisites'?onInspect:select}/></aside>
  </div>, popup.body) : browser;
}
