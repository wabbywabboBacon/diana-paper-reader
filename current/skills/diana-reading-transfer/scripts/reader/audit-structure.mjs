import {createHash} from 'node:crypto';
import {readFileSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {prepareData, scopeFor} from './src/map-model.js';

import {omitHeading} from './src/reading-ownership.js';
import {projectCardDetails} from './src/detail-reading.js';

// A scope (e.g. "Unadjusted · 196 networks") belongs with its data.
const purposes=new Set(['definition','supporting evidence','measurement','calculation','conditions',
  'explanation','limitation','method','statistics','earlier work','research gap','research goal',
  'figure key','table key','assumption','prediction','interpretation','data source','code availability']);

// Check the actual projection, including groups whose original title was
// removed because its paragraph is shared with other cards.
function detailCoverage(model,issues){
  if(model.raw.statement_grammar!==2)return null;
  const counts={planned:0,front_only:0,no_details:0,inherited:0,heading_overrides:0};
  const cards=[];
  for(const raw of model.cards.values()){
    const c=projectCardDetails(raw,model.grounds);
    const missing=[],headings=new Set(),titles=new Map();
    const mode=c.detail_plan?(c.details.length?'planned':'front_only'):
       !c.details.length?'no_details':c.detail_headings?'heading_overrides':'inherited';
    counts[mode]++;
    const clean=s=>String(s||'').trim().toLowerCase().replace(/\s+/g,' ');
    function visit(g,ancestor){
      const rows=[...(g.rows||[]),...(g.shared_settings||[])];
      const label=clean(g.label);
      const isStatement=rows.some(r=>clean(r.expression)===label);
      const named=label&&!['details','objects','value or extent'].includes(label)&&!isStatement&&
        !g.frontOnly&&!omitHeading(g,model,c);
      const purpose=named?g.id:ancestor;
      if(named)titles.set(g.id,g.label.trim());
      for(const r of rows){
        if(r.v2&&!g.frontOnly){
          if(purpose)headings.add(purpose);
          else missing.push(r.id);
        }
        for(const child of r.reading_groups||[])visit(child,purpose);
      }
      for(const child of g.children||[])visit(child,purpose);
    }
    for(const g of c.details)visit(g,null);
    if(missing.length)issues.push({id:'detail-purpose:'+c.id,kind:'detail-purpose',
        card_id:c.id,rows:missing});
    const labels=[...headings].map(id=>titles.get(id));
    const exceptions=labels.filter((s,i)=>!purposes.has(clean(s))||
      (labels.indexOf(s)!==i&&!(c.detail_plan&&labels[i-1]===s&&c.details[i].scope&&
       !c.details.slice(0,i).some(g=>g.label===s&&g.scope===c.details[i].scope))));
    if(exceptions.length)issues.push({id:'detail-heading:'+c.id,kind:'detail-heading',
        card_id:c.id,review:exceptions});
    cards.push({card_id:c.id,mode,headings:headings.size,unheaded:missing.length,heading_exceptions:exceptions.length});
  }
  return {counts,cards};
}

const PARTS = ['background', 'methods', 'results', 'discussion'];
const OVERVIEW_ROLES = ['question', 'approach', 'answer'];
const SECTION_LIMIT = 10;
const SIBLING_REVIEW_COUNT = 8;

function check(condition, message) {
  if (!condition) throw new Error(message);
}

function list(value, label) {
  check(Array.isArray(value), `${label} must be an array`);
  return value;
}

function record(value, label) {
  check(value && typeof value === 'object' && !Array.isArray(value), `${label} must be an object`);
  return value;
}

function nonempty(value) {
  return typeof value === 'string' && value.trim().length > 0;
}

function ids(value, label) {
  const result = list(value, label);
  check(result.every(nonempty), `${label} must contain nonempty string IDs`);
  check(new Set(result).size === result.length, `${label} contains duplicate IDs`);
  return result;
}

function claimIndex(model) {
  const claims = new Map();
  for (const claim of model.raw.claims) {
    check(nonempty(claim.id), 'claims contains a missing or invalid claim ID');
    check(!claims.has(claim.id), `Duplicate claim ID ${claim.id}`);
    claims.set(claim.id, new Set(ids(claim.card_ids, `${claim.id}.card_ids`)));
  }
  const memberships = new Map();
  for (const card of model.cards.values()) {
    const claimIds = new Set(ids(card.claim_ids, `${card.id}.claim_ids`));
    for (const claimId of claimIds) {
      check(claims.get(claimId)?.has(card.id), `${card.id}.claim_ids includes ${claimId} without a matching claims.card_ids entry`);
    }
    memberships.set(card.id, claimIds);
  }
  for (const [claimId, cardIds] of claims) {
    for (const cardId of cardIds) {
      check(memberships.get(cardId)?.has(claimId), `${claimId}.card_ids includes ${cardId} without a matching cards.claim_ids entry`);
    }
  }
  return {claims, memberships};
}

function detailIds(card) {
  const found = new Set();
  function visit(items, group) {
    for (const item of list(items ?? [], `${card.id} details`)) {
      record(item, `${card.id} detail item`);
      if (nonempty(item.id)) found.add(item.id);
      if (group) {
        visit(item.rows, false);
        visit(item.shared_settings, false);
        visit(item.children, true);
      } else {
        visit(item.reading_groups, true);
      }
    }
  }
  visit(card.details, true);
  return found;
}

function placementCoverage(value, model, {claims, memberships}) {
  const placements = list(value, 'placements');
  const seen = new Set();
  const details = new Map();
  const coveredClaims = new Set();
  const coveredMemberships = new Map();
  for (const [index, item] of placements.entries()) {
    const label = `placements[${index}]`;
    const {claim_id, card_id, kind, detail_id} = record(item, label);
    check(claims.has(claim_id), `${label}: unknown claim ${claim_id}`);
    check(model.cards.has(card_id), `${label}: unknown card ${card_id}`);
    check(memberships.get(card_id).has(claim_id) && claims.get(claim_id).has(card_id),
      `${label}: claim ${claim_id} and card ${card_id} are not linked in the reading input`);
    check(['main_card', 'child_card', 'detail'].includes(kind), `${label}: invalid kind ${kind}`);
    if (kind === 'detail') {
      if (!details.has(card_id)) details.set(card_id, detailIds(model.cards.get(card_id)));
      check(details.get(card_id).has(detail_id), `${label}: unknown detail ${detail_id} on card ${card_id}`);
    } else {
      check(detail_id === undefined, `${label}: detail_id is only valid for a detail placement`);
      const isChild = model.parents.get(card_id).length > 0;
      check(isChild === (kind === 'child_card'), `${label}: ${kind} conflicts with containment for ${card_id}`);
    }
    const key = JSON.stringify([claim_id, card_id, kind, detail_id]);
    check(!seen.has(key), `${label}: duplicate placement for ${claim_id} on ${card_id}`);
    seen.add(key);
    coveredClaims.add(claim_id);
    if (!coveredMemberships.has(card_id)) coveredMemberships.set(card_id, new Set());
    coveredMemberships.get(card_id).add(claim_id);
  }
  for (const claimId of claims.keys()) {
    check(coveredClaims.has(claimId), `Missing placement for claim ${claimId}`);
  }
  for (const [cardId, claimIds] of memberships) {
    for (const claimId of claimIds) {
      check(coveredMemberships.get(cardId)?.has(claimId), `Missing placement for claim ${claimId} on card ${cardId}`);
    }
  }
  return {
    placement_count: placements.length,
    claim_count: coveredClaims.size,
    card_claim_membership_count: [...coveredMemberships.values()].reduce((count, claims) => count + claims.size, 0),
  };
}

function sectionScopes(model) {
  return PARTS.map(part => {
    const scope = scopeFor(model, {mode: 'section', section: part});
    const visible = new Set(scope.ids);
    const firstLevel = scope.ids.filter(id => !model.parents.get(id).some(parent => visible.has(parent)));
    return {
      part,
      visible_card_count: scope.ids.length,
      visible_card_ids: scope.ids,
      first_level_card_count: firstLevel.length,
      first_level_card_ids: firstLevel,
      projection_expansion_ids: scope.projection_expansions,
    };
  });
}

function cardGroup(owner_id, part, cards) {
  const card_ids = [...new Set(cards)];
  return {owner_id, part, card_count: card_ids.length, card_ids};
}

function overviewScope(model) {
  const scope = scopeFor(model, {mode: 'overview'});
  const lines = [];
  for (const edge of scope.edges) {
    if (edge.containment) continue;
    const exact_links = edge.members
      .filter(link => link.kind !== 'containment')
      .map(({id, source, target, kind, relation, direction}) => ({id, source, target, kind, relation, direction}));
    if (!exact_links.length) continue;
    const {id, source, target, direction} = edge;
    const projected = exact_links.some(link => {
      const exact = link.source === source && link.target === target;
      const reversed = direction === 'undirected' && link.source === target && link.target === source;
      return !exact && !reversed;
    });
    lines.push({id, source, target, direction, projected, exact_links});
  }
  const linked = new Set(lines.flatMap(({source, target}) => [source, target]));
  const selectedIds = [...new Set(model.raw.overview)];
  const projectedCount = lines.filter(line => line.projected).length;
  return {
    selected_card_ids: selectedIds,
    selected_card_count: selectedIds.length,
    visible_card_ids: scope.ids,
    visible_card_count: scope.ids.length,
    projection_expansion_ids: scope.projection_expansions,
    line_count: lines.length,
    exact_line_count: lines.length - projectedCount,
    projected_line_count: projectedCount,
    lines,
    isolated_card_ids: scope.ids.filter(id => !linked.has(id)),
    part_coverage: PARTS.map(part => {
      const card_ids = scope.ids.filter(id => model.cards.get(id).part === part);
      return {part, card_count: card_ids.length, card_ids};
    }),
  };
}

function structuralIssues(sections, groups, overview) {
  const issues = [];
  for (const section of sections) {
    if (section.first_level_card_count <= SECTION_LIMIT) continue;
    issues.push({
      id: `section-roots:${section.part}`, kind: 'section-roots', part: section.part,
      card_count: section.first_level_card_count, card_ids: section.first_level_card_ids,
    });
  }
  for (const group of groups) {
    if (group.card_count >= SIBLING_REVIEW_COUNT) {
      issues.push({id: `card-children:${group.owner_id}`, kind: 'card-children', ...group});
    }
  }
  if (overview.visible_card_count > 1 && overview.line_count === 0) {
    issues.push({
      id: 'overview:no-scientific-lines', kind: 'overview-no-scientific-lines',
      card_count: overview.visible_card_count, card_ids: overview.visible_card_ids,
    });
  } else if (overview.line_count > 0 && overview.isolated_card_ids.length) {
    issues.push({
      id: 'overview:isolated-cards', kind: 'overview-isolated-cards',
      card_count: overview.isolated_card_ids.length, card_ids: overview.isolated_card_ids,
    });
  }
  return issues;
}

function reviewOverview(value, selectedIds, issues) {
  const overview = record(value, 'overview');
  check(nonempty(overview.basis), 'overview.basis must be nonempty');
  const selected = new Set(selectedIds);
  function selectedCards(value, label) {
    const cardIds = ids(value, label);
    for (const id of cardIds) check(selected.has(id), `${label}: card ${id} is not selected in the overview`);
    return cardIds;
  }
  const roles = {};
  for (const role of OVERVIEW_ROLES) {
    roles[role] = selectedCards(overview[role], `overview.${role}`);
    if (!roles[role].length) issues.push({id: `overview:empty-role:${role}`, kind: 'overview-empty-role', role});
  }
  const branches = list(overview.independent_branches, 'overview.independent_branches')
    .map((branch, index) => {
      const label = `overview.independent_branches[${index}]`;
      const {card_ids, reason} = record(branch, label);
      const branchIds = selectedCards(card_ids, `${label}.card_ids`);
      check(branchIds.length > 0 && nonempty(reason), `${label} requires card IDs and a reason`);
      return {card_ids: branchIds, reason};
    });
  return {...roles, basis: overview.basis, independent_branches: branches};
}

function reviewDispositions(value, issues) {
  const dispositions = new Map();
  const validIds = new Set(issues.map(issue => issue.id));
  for (const [index, item] of list(value, 'dispositions').entries()) {
    const label = `dispositions[${index}]`;
    const {issue_id, reason} = record(item, label);
    check(validIds.has(issue_id), `${label}: unknown issue ID ${issue_id}`);
    check(!dispositions.has(issue_id), `${label}: duplicate disposition for ${issue_id}`);
    check(nonempty(reason), `${label} requires a reason for ${issue_id}`);
    dispositions.set(issue_id, {issue_id, reason});
  }
  return [...dispositions.values()];
}

// A repeated assertion is a review candidate. Only the author can distinguish
// shared wording from independent observations or a change of scientific scope.
function repeatedStatements(model) {
  if(model.raw.statement_grammar!==2)return [];
  const index=new Map(),overlaps=[];
  const clean=value=>typeof value==='string'?value.trim().replace(/\s+/g,' '):value;
  const operand=v=>v?.expr?['expr',key(v.expr)]:v?.items?['items',v.items.map(clean),clean(v.qual)]:clean(v);
  function key(row,face={}) {
    return [row.type||face.type||'finding',clean(row.condition||face.condition||''),clean(row.aspect||''),
      operand(row.a),row.op,!!row.negated,operand(row.b||''),clean(row.qual||''),clean(row.strength||'')];
  }
  for(const card of model.cards.values()){
    const cores=new Map();
    const hidden=new Set((card.display_coverage||[]).map(x=>x.hidden_id));
    const retained=new Set((card.retained_front_refs||[]).map(r=>JSON.stringify(r)));
    function add(row,location,face){
      // A bare test value belongs to its comparison. Equal p-values across
      // unrelated comparisons do not identify a repeated scientific claim.
      const statistic=typeof row.a==='string'&&/^(?:p(?:-value)?|(?:Pearson |Spearman )?r|ρ|K|F|t|n)$/i.test(row.a.trim());
      const signature=JSON.stringify(statistic?[card.id,...key(row,face)]:key(row,face));
      if(!index.has(signature))index.set(signature,[]);
      index.get(signature).push({card_id:card.id,location});
      // A correlation can be written in either direction. Keep the sign,
      // negation and directed operations distinct. This is a review key only.
      const sides=[operand(row.a),operand(row.b||'')].map(x=>JSON.stringify(x).toLowerCase());
      const symmetric=['pos','neg','corr','association'].includes(row.op);
      if(symmetric)sides.sort();
      const core=JSON.stringify([sides,row.op,!!row.negated]);
      if(!cores.has(core))cores.set(core,[]);
      cores.get(core).push({location,signature,definition:row.op==='define',symmetric});
    }
    card.v2?.rows.forEach((row,i)=>add(row,'front/'+i,card.v2));
    function visit(groups){
      for(const g of groups||[]){
        if(hidden.has(g.id))continue;
        for(const r of [...(g.rows||[]),...(g.shared_settings||[])]){
          if(hidden.has(r.id))continue;
          if(r.v2&&!(r.semantic_refs?.length&&r.semantic_refs.every(ref=>retained.has(JSON.stringify(ref)))))
            add(r.v2,r.id);
          visit(r.reading_groups);
        }
        visit(g.children);
      }
    }
    if(card.detail_plan){
      card.detail_plan.groups.forEach((g,i)=>g.rows.forEach((r,j)=>add(r,'purpose/'+i+'/'+j)));
    }else visit(card.details);
    // Catch a composite restating a definition with extra scope, or a detail
    // echoing the front. Distinct controls, values and qualifications need judgment.
    for(const [core,rows] of cores){
      if(new Set(rows.map(r=>r.signature)).size<2||!rows.some(r=>!r.location.startsWith('front/'))||
         !rows.some(r=>r.symmetric||r.definition||r.location.startsWith('front/')))continue;
      overlaps.push({kind:'possible-overlap',
        id:'possible-overlap:'+createHash('sha256').update(JSON.stringify([card.id,core])).digest('hex').slice(0,16),
        locations:rows.map(({location})=>({card_id:card.id,location}))});
    }
  }
  return [...index].filter(([,locations])=>locations.length>1).map(([signature,locations])=>({
    id:'repeated-statement:'+createHash('sha256').update(signature).digest('hex').slice(0,16),
    kind:'repeated-statement',locations,
  })).concat(overlaps);
}

function audit(inputBytes, reviewBytes) {
  const model = prepareData(JSON.parse(inputBytes));
  const index = claimIndex(model);
  const inputHash = createHash('sha256').update(inputBytes).digest('hex');
  const sections = sectionScopes(model);
  const groups = [...model.cards.values()]
    .filter(card => card.children.length)
    .map(card => cardGroup(card.id, card.part, card.children));
  const blockRoots = (model.raw.view_blocks ?? [])
    .map(block => cardGroup(block.id, block.part, block.roots));
  const overview = overviewScope(model);
  const issues = structuralIssues(sections, groups, overview);
  const detail_coverage=detailCoverage(model,issues);
  issues.push(...repeatedStatements(model));
  let review = null;
  if (reviewBytes) {
    const sidecar = record(JSON.parse(reviewBytes), 'review sidecar');
    check(sidecar.input_sha256 === inputHash, 'Review input_sha256 does not match the reading input');
    const coverage = placementCoverage(sidecar.placements, model, index);
    const overviewReview = reviewOverview(sidecar.overview, overview.selected_card_ids, issues);
    const dispositions = reviewDispositions(sidecar.dispositions, issues);
    const {status, basis} = record(sidecar.primary_review, 'primary_review');
    check(status === 'PASS' && nonempty(basis), 'primary_review requires status PASS and a nonempty basis');
    review = {coverage, overview: overviewReview, dispositions, primary_review: {status, basis}};
  }
  const dispositionIds = new Set(review?.dispositions.map(item => item.issue_id));
  const unresolvedIssueIds = issues.map(issue => issue.id).filter(id => !dispositionIds.has(id));
  return {
    format: 'diana.structure-audit',
    version: '1.0.0',
    status: review && !unresolvedIssueIds.length ? 'REVIEWED' : 'REVIEW_REQUIRED',
    input_sha256: inputHash,
    paper_id: model.raw.paper.id,
    detail_coverage,
    card_count: model.cards.size,
    claim_count: index.claims.size,
    sections,
    sibling_groups: groups,
    block_roots: blockRoots,
    overview,
    issues,
    unresolved_issue_ids: unresolvedIssueIds,
    review,
  };
}

try {
  const args = process.argv.slice(2);
  check(args.length === 2 || (args.length === 4 && args[2] === '--review'),
    'Usage: node audit-structure.mjs INPUT OUTPUT [--review FILE]');
  const [input, output, , reviewFile] = args;
  check(resolve(input) !== resolve(output) && (!reviewFile || resolve(reviewFile) !== resolve(output)),
    'Audit output must be separate from the input and review files');
  const report = audit(readFileSync(input), reviewFile ? readFileSync(reviewFile) : null);
  writeFileSync(output, JSON.stringify(report, null, 2) + '\n');
  console.log(report.status);
} catch (error) {
  console.error(`Structure audit failed: ${error.message}`);
  process.exitCode = 1;
}
