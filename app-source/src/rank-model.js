const PARTS = ['background','methods','results','discussion'];

// New exports carry an explicit reviewed inventory. Old reading files continue
// using navigation 1.0.0 without this additive completeness contract.
function completeAccounting(model, reachable) {
  const {raw,cards,parents}=model;
  if(raw.rank_review===undefined&&raw.rank_accounting===undefined)return null;
  const require=(ok,message)=>{if(!ok)throw new Error(message)};
  const named=(rows,key,label)=>{require(Array.isArray(rows),`${label}: expected an array`);const map=new Map();for(const row of rows){require(row&&typeof row[key]==='string'&&row[key]&&!map.has(row[key]),`${label}: missing or duplicate ${key}`);map.set(row[key],row)}return map};
  const coverage=(actual,expected,label)=>require(actual.size===expected.size&&[...expected.keys()].every(id=>actual.has(id)),`${label}: missing or unknown review/accounting entries`);
  const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const review=raw.rank_review,accounting=raw.rank_accounting;
  require(review?.version==='1.0.0'&&accounting?.version==='1.0.0','Complete ranking requires rank_review and rank_accounting version 1.0.0');
  require(Array.isArray(review.cards),'rank card review: expected an array');
  const reviewed=named(review.cards.map(row=>typeof row==='string'?{card_id:row}:row),'card_id','rank card review');
  const accounts=named(accounting.cards,'card_id','rank accounting');
  coverage(reviewed,cards,'rank card review');coverage(accounts,cards,'rank accounting');
  const scientific=named(raw.links.filter(edge=>edge.kind!=='containment'),'id','rank links');
  require(Array.isArray(review.links),'rank link review: expected an array');
  const expanded=review.links.flatMap(row=>{
    require(row&&!(row.link_id!==undefined&&row.link_ids!==undefined),'rank link review: use link_id or link_ids');
    const ids=row.link_ids??[row.link_id];require(Array.isArray(ids)&&ids.length,'rank link review: nonempty link_ids required');
    return ids.map(link_id=>({...row,link_id}));
  });
  const linkReviews=named(expanded,'link_id','rank link review');coverage(linkReviews,scientific,'rank link review');
  const pair=(source,target)=>JSON.stringify([source,target]);
  const explicit=new Set((raw.logical_order||[]).map(e=>pair(e.source,e.target)));
  for(const [id,row] of linkReviews){
    require(['order','reference','return'].includes(row.disposition),`${id}: explicit order/reference/return disposition required`);
    require(typeof row.basis==='string'&&row.basis.trim(),`${id}: rank review basis required`);
    require(Array.isArray(row.source_refs)&&row.source_refs.length&&row.source_refs.every(id=>raw.sources.some(s=>s.block_id===id)),`${id}: rank review source_refs required`);
    const edge=scientific.get(id);
    if(row.disposition==='order')require(edge.direction==='directed'&&explicit.has(pair(edge.source,edge.target)),`${id}: missing reviewed prerequisite ${edge.source} -> ${edge.target}`);
  }
  for(const edge of raw.logical_order||[])if(edge.link_id!==undefined){
    const link=scientific.get(edge.link_id);
    require(link&&link.source===edge.source&&link.target===edge.target,`${edge.link_id}: logical_order must preserve exact directed endpoints`);
    require(linkReviews.get(edge.link_id)?.disposition==='order',`${edge.link_id}: non-order link used for precedence`);
  }
  const blocks=new Map(raw.view_blocks.map(b=>[b.id,b])),blockOwner=new Map(raw.view_blocks.flatMap(b=>b.members.map(id=>[id,b.id])));
  const families=new Map();
  const family=id=>{if(!families.has(id))families.set(id,new Set([id,...cards.get(id).children.flatMap(c=>[...family(c)])]));return families.get(id)};
  for(const [id,ps] of parents){require(ps.length<=1,`${id}: multiple containment parents`);for(const p of ps)require(blockOwner.get(id)===blockOwner.get(p),`${id}: family crosses blocks`)}
  const scopes=named(accounting.scopes,'id','rank scopes'),seen=new Set();
  const inspect=(ids,owner,blockId,path)=>{
    require(scopes.has(owner),`${owner}: missing rank scope`);seen.add(owner);
    const unit=new Map(ids.flatMap(id=>[...family(id)].map(child=>[child,id])));
    const incoming=new Map(ids.map(id=>[id,new Set()])),outgoing=new Map(ids.map(id=>[id,new Set()]));
    for(const [source,targets] of reachable)for(const target of targets){const a=unit.get(source),b=unit.get(target);if(a&&b&&a!==b){incoming.get(b).add(a);outgoing.get(a).add(b)}}
    const degree=new Map(ids.map(id=>[id,incoming.get(id).size])),rank=new Map(ids.map(id=>[id,1]));
    const queue=ids.filter(id=>!degree.get(id)).sort(),ordered=[];
    while(queue.length){const id=queue.shift();ordered.push(id);for(const next of [...outgoing.get(id)].sort()){rank.set(next,Math.max(rank.get(next),rank.get(id)+1));degree.set(next,degree.get(next)-1);if(!degree.get(next)){queue.push(next);queue.sort()}}}
    require(ordered.length===ids.length,`${owner}: collapsed projection conflict (exact scientific graph is acyclic)`);
    if(owner.startsWith('family:')){
      const container=cards.get(owner.slice(7));
      require(!(container.arrangement==='independent'&&ids.some(id=>outgoing.get(id).size)),`${owner}: independent metadata conflicts with reviewed prerequisites`);
      if(container.arrangement==='sequence')for(let i=1;i<ids.length;i++)require(outgoing.get(ids[i-1]).has(ids[i]),`${owner}: sequence has no reviewed prerequisite path`);
    }
    const rows=[];for(const id of ordered)(rows[rank.get(id)-1]??=[]).push(id);
    require(equal(scopes.get(owner).rows,rows)&&scopes.get(owner).block_id===blockId,`${owner}: stale rank scope`);
    for(const id of ordered){
      const role=cards.get(id).children.length?'container':incoming.get(id).size||outgoing.get(id).size?'ordered':'peer';
      const expected={block_id:blockId,owner,role,family_path:path,sibling_rank:rank.get(id),peer_ids:ids.filter(other=>other!==id&&rank.get(other)===rank.get(id)).sort(),predecessor_units:[...incoming.get(id)].sort(),successor_units:[...outgoing.get(id)].sort(),reviewed:true};
      for(const [key,value] of Object.entries(expected))require(equal(accounts.get(id)[key],value),`${id}: stale rank accounting ${key}`);
      for(const key of ['owner','role'])if(reviewed.get(id)[key]!==undefined)require(reviewed.get(id)[key]===expected[key],`${id}: conflicting reviewed ${key}`);
      if(cards.get(id).children.length)inspect(cards.get(id).children,'family:'+id,blockId,[...path,id]);
    }
  };
  for(const [bid,block] of blocks)inspect(block.members.filter(id=>!(parents.get(id)||[]).length).sort(),'block:'+bid,bid,[]);
  coverage(seen,scopes,'rank scopes');
  return {accounts,dispositions:new Map([...linkReviews].map(([id,row])=>[id,row.disposition]))};
}

export function compileRanks(model) {
  const {raw,cards,parents}=model;
  if(raw.navigation?.version!=='1.0.0') throw new Error('Unsupported navigation version');
  const owner=new Map();
  for(const block of raw.view_blocks ?? []) {
    if(block.order !== undefined && !Number.isFinite(block.order)) throw new Error(`${block.id}: invalid block order`);
    for(const id of block.members) owner.set(id,block);
  }
  for(const id of cards.keys()) if(!owner.has(id)) throw new Error(`Missing block membership: ${id}`);
  const adj=new Map([...cards.keys()].map(id=>[id,new Set()]));
  const degree=new Map([...cards.keys()].map(id=>[id,0]));
  for(const edge of raw.logical_order ?? []) {
    if(PARTS.indexOf(cards.get(edge.source).part)>PARTS.indexOf(cards.get(edge.target).part)) throw new Error('Logical precedence reverses part order');
    if(!adj.get(edge.source).has(edge.target)){adj.get(edge.source).add(edge.target);degree.set(edge.target,degree.get(edge.target)+1)}
  }
  const sources=new Map(raw.sources.map((s,i)=>[s.block_id,i])), claims=new Map();
  raw.claims.forEach((claim,i)=>claim.card_ids.forEach(id=>{if(!claims.has(id))claims.set(id,i)}));
  const sourcePositions=new Map();
  const sourcePosition=id=>{if(sourcePositions.has(id))return sourcePositions.get(id);const c=cards.get(id),own=c.source_refs.map(x=>sources.get(x)??Infinity);const value=own.length?Math.min(...own):Math.min(...c.children.map(sourcePosition));sourcePositions.set(id,value);return value;};
  const key=id=>{const c=cards.get(id),b=owner.get(id);return [PARTS.indexOf(c.part),Number.isFinite(b.order)?b.order:Infinity,sourcePosition(id),claims.get(id)??Infinity,id]};
  const cmp=(a,b)=>{const x=key(a),y=key(b);for(let i=0;i<x.length;i++){if(x[i]<y[i])return -1;if(x[i]>y[i])return 1}return 0};
  const queue=[...cards.keys()].filter(id=>degree.get(id)===0).sort(cmp),sorted=[];
  while(queue.length){const id=queue.shift();sorted.push(id);for(const next of adj.get(id)){degree.set(next,degree.get(next)-1);if(degree.get(next)===0){queue.push(next);queue.sort(cmp)}}}
  if(sorted.length!==cards.size)throw new Error('Logical precedence cycle');
  const reachable=new Map();
  for(const id of [...sorted].reverse()){const set=new Set();for(const next of adj.get(id)){set.add(next);for(const v of reachable.get(next))set.add(v)}reachable.set(id,set)}
  const complete=completeAccounting(model,reachable),accounting=complete?.accounts;
  const coordinate=new Map();
  const blockCounts=new Map();
  sorted.forEach((id,i)=>{const path=[],seen=new Set([id]);let current=id;while((parents.get(current)??[]).length){const p=[...parents.get(current)].sort(cmp)[0];if(seen.has(p))break;path.unshift(p);seen.add(p);current=p}const block=owner.get(id),blockPosition=(blockCounts.get(block.id)??0)+1;blockCounts.set(block.id,blockPosition);coordinate.set(id,{part:cards.get(id).part,blockId:block.id,order:i,blockPosition,address:[cards.get(id).part,block.id,...path,id]})});
  const compare=(a,b)=>{if(!cards.has(a)||!cards.has(b))throw new Error('Unknown card');const d=PARTS.indexOf(cards.get(a).part)-PARTS.indexOf(cards.get(b).part);if(d)return Math.sign(d);return reachable.get(a).has(b)?-1:reachable.get(b).has(a)?1:0};
  if(accounting)for(const [id,row] of accounting)Object.assign(coordinate.get(id),{siblingRank:row.sibling_rank,owner:row.owner,role:row.role,peerIds:row.peer_ids});
  return {coordinate,coordinates:coordinate,compare,sorted,accounting,linkDispositions:complete?.dispositions};
}

export function rankedFocus(model,focusId) {
  if(!model.cards.has(focusId))throw new Error('Select a card to focus');
  const family=new Set(),collect=id=>{if(family.has(id))return;family.add(id);model.cards.get(id).children.forEach(collect)};collect(focusId);
  const links=model.raw.links.filter(l=>l.kind!=='containment'&&l.v2?.role!=='answer'),selected=new Set([focusId]),visited=new Set(),queue=[...family];
  while(queue.length){
    const current=queue.shift();
    if(visited.has(current))continue;
    visited.add(current);
    for(const link of links){
      const other=link.source===current?link.target:link.target===current?link.source:null;
      if(!other||family.has(other))continue;
      const type=link.v2?.type;
      // Traverse earlier Process endpoints. An explanatory neighbor has its
      // own Focus and cannot import its methods into this one.
      const process=type==='Process'||(!type&&model.raw.diana_version!==2);
      if(!process&&(!family.has(current)||!['Supports','Challenges','Motivates','Explains'].includes(type)))continue;
      const c=model.ranks.compare(other,current);
      if(c<0){
        selected.add(other);
        if(process&&!visited.has(other))queue.push(other);
      }else if(c>0&&family.has(current))selected.add(other);
    }
  }
  return [...selected].sort((a,b)=>model.ranks.sorted.indexOf(a)-model.ranks.sorted.indexOf(b));
}

// Traverse exact paths first. Collapsing beforehand would allow an unrelated
// sibling to pull its own entire upstream chain into the focus.
export function focusFamilyPlan(model,focusId) {
  if(model.raw.diana_version!==2)return {ids:rankedFocus(model,focusId),paths:{}};
  const ids=new Set(), paths=new Map();
  const focusPath=new Set(model.ranks.coordinate.get(focusId).address.slice(2));
  for(const id of rankedFocus(model,focusId)){
    const c=model.cards.get(id);
    let top=id;
    if(['background','methods'].includes(c.part)&&model.ranks.compare(id,focusId)<0){
      while(model.parents.get(top)?.length===1){
        const parent=model.parents.get(top)[0];
        if(focusPath.has(parent))break;
        if(!paths.has(parent))paths.set(parent,new Set());
        paths.get(parent).add(top);
        top=parent;
      }
    }
    ids.add(top);
  }
  return {ids:[...ids],paths:Object.fromEntries([...paths].map(([parent,path])=>
    [parent,model.cards.get(parent).children.filter(child=>path.has(child))]))};
}
