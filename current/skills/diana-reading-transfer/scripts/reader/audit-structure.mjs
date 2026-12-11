import {createHash} from 'node:crypto';
import {readFileSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {prepareData, scopeFor} from './src/map-model.js';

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
