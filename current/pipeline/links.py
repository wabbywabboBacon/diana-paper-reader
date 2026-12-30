"""Assemble Stage 04 from authored scientific links and reading structure."""
from __future__ import annotations

from copy import deepcopy
from graphlib import CycleError, TopologicalSorter
from importlib.util import module_from_spec, spec_from_file_location
from math import isfinite
from pathlib import Path

from .common import digest
from . import grammar
from .ranking import compile_ranking


PARTS = ("background", "methods", "results", "discussion")
ROLES = ("group", "background", "question", "prediction", "method", "finding", "interpretation")
ARRANGEMENTS = ("sequence", "simultaneous", "either", "independent")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _rows(value, where):
    _require(isinstance(value, list) and all(isinstance(item, dict) for item in value),
             f"{where}: expected an array of records")
    return value


def _ids(value, where):
    _require(isinstance(value, list) and all(_text(item) for item in value),
             f"{where}: expected an array of IDs")
    _require(len(set(value)) == len(value), f"{where}: duplicate IDs")
    return value


def _index(value, where, key="id"):
    rows = _rows(value, where)
    return dict(zip(_ids([row.get(key) for row in rows], where), rows))


def _acyclic(edges, where):
    order = TopologicalSorter()
    for source, target in edges:
        order.add(target, source)
    try:
        order.prepare()
    except CycleError as exc:
        raise ValueError(f"{where} cycle: {' -> '.join(exc.args[1])}") from exc


class _Provenance:
    def __init__(self, inputs):
        self.sources = _index(inputs["source"]["blocks"], "01 blocks")
        forest = _index(inputs["claims"]["claims"], "02 claims")
        semantic = inputs["semantic"]
        _require(semantic.get("format") == "diana.semantic-groups.local-semantic-collection",
                 "expected a Stage 03B semantic collection")
        self.claim_sources = {}
        self.frames = {}
        self.claims = set()
        references = set()
        verbs = grammar.validate_verbs(semantic.get("verbs", {})) if semantic.get("diana_version") == 2 else {}
        for packet_id, block in _index(semantic["blocks"], "03B packets", "block_id").items():
            packet_claims = _index(block["claims"], f"{packet_id} claims")
            self.claims.update(packet_claims)
            frames = block.get("frames", []) + [
                node for node in block.get("nodes", []) if node.get("kind") == "F"
            ]
            for frame_id, frame in _index(frames, f"{packet_id} frames").items():
                where = f"{packet_id}/{frame_id} claim_ids"
                if semantic.get("diana_version") == 2:
                    grammar.validate_statement(frame.get("v2"), f"{packet_id}:{frame_id}", verbs, references)
                claim_ids = _ids(frame.get("claim_ids", []), where)
                _require(set(claim_ids) <= packet_claims.keys(), f"{where}: unknown packet claim")
                self.frames[packet_id, frame_id] = claim_ids
        _require(references <= self.frames.keys(), f"Unknown grouped statement references {sorted(references - self.frames.keys())}")
        _require(self.claims == forest.keys(),
                 "01/02/03B input mismatch: "
                 f"02 claims absent from 03B {sorted(forest.keys() - self.claims)}; "
                 f"unknown 03B claims {sorted(self.claims - forest.keys())}")
        for claim_id, claim in forest.items():
            evidence = _rows(claim["evidence"], f"{claim_id} evidence")
            source_ids = list(dict.fromkeys(item.get("block_id") for item in evidence))
            _require(source_ids and all(sid in self.sources for sid in source_ids),
                     f"{claim_id}: missing or unknown original source block")
            self.claim_sources[claim_id] = source_ids

    def refs(self, value, where):
        _require(isinstance(value, list), f"{where}: expected an array of qualified frame refs")
        refs = []
        for ref in value:
            _require(isinstance(ref, list) and len(ref) == 2 and all(_text(item) for item in ref),
                     f"{where}: invalid qualified frame ref {ref!r}")
            _require(tuple(ref) in self.frames, f"{where}: unknown qualified frame {ref!r}")
            refs.append(tuple(ref))
        _require(len(set(refs)) == len(refs), f"{where}: duplicate qualified frame refs")
        return refs

    def expand(self, record, where, frames=(), *, require_evidence=False):
        claim_ids = _ids(record.get("claim_ids", []), f"{where} claim_ids")
        ids = list(dict.fromkeys(claim_ids + [cid for ref in frames for cid in self.frames[ref]]))
        _require(set(ids) <= self.claims, f"{where}: unknown claims {sorted(set(ids) - self.claims)}")
        source_refs = _ids(record.get("source_refs", []), f"{where} source_refs")
        _require(set(source_refs) <= self.sources.keys(), f"{where}: unknown source block")
        derived_refs = [source_id for cid in ids for source_id in self.claim_sources[cid]]
        _require(not require_evidence or ids, f"{where}: select claim or frame evidence")
        record["claim_ids"] = ids
        record["source_refs"] = list(dict.fromkeys(derived_refs + source_refs))


def _endpoints(ids, index, where):
    _require(all(_text(nid) for nid in ids), f"{where}: expected canonical IDs")
    missing = set(ids) - index.keys()
    _require(not missing, f"{where}: unknown canonical IDs {sorted(missing)}")


def _nodes(draft, provenance):
    nodes = _index(draft.get("nodes"), "nodes")
    edges = []
    for nid, node in nodes.items():
        _require(_text(node.get("label")), f"node {nid}: label is required")
        _require(node.get("part") in PARTS and node.get("role") in ROLES,
                 f"node {nid}: explicit part and role are required")
        _require(isinstance(node.get("performed"), bool) and
                 (not node["performed"] or node["role"] == "method"),
                 f"node {nid}: explicit performed boolean is required; only methods can be performed")
        node.setdefault("semantic_refs", [])
        frames = provenance.refs(node["semantic_refs"], f"node {nid} semantic_refs")
        provenance.expand(node, nid, frames)
        if "motivation" in node:
            cue = node["motivation"]
            _require(isinstance(cue, dict) and _text(cue.get("question"))
                     and cue["question"].strip().endswith("?"),
                     f"{nid}: branch motivation needs a question")
            refs = _ids(cue.get("source_refs"), f"{nid}: motivation source_refs")
            _require(refs and set(refs) <= provenance.sources.keys(),
                     f"{nid}: supply the paper passage motivating this branch")
        _require(not node["claim_ids"] or frames, f"node {nid}: claim-bearing node requires semantic refs")
        children = _ids(node.setdefault("children", []), f"node {nid} children")
        _endpoints(children, nodes, f"node {nid} children")
        arrangement = node.setdefault("arrangement", None)
        reviewed_mixed = (children and arrangement is None and
                          isinstance(draft.get("structure", {}).get("rank_review"), dict))
        _require((children and arrangement in ARRANGEMENTS) or reviewed_mixed or (not children and arrangement is None),
                 f"node {nid}: explicit arrangement required for children and null for a leaf")
        for child in children:
            _require(nodes[child].get("part") == node["part"],
                     f"containment {nid} -> {child} crosses parts")
            edges.append((nid, child))
    _acyclic(edges, "containment")
    covered = {cid for node in nodes.values() for cid in node["claim_ids"]}
    _require(provenance.claims <= covered,
             f"claims without a canonical home: {sorted(provenance.claims - covered)}")
    children = {child for _, child in edges}
    roots = {part: [nid for nid, node in nodes.items() if node["part"] == part and nid not in children]
             for part in PARTS}
    return nodes, roots


def _ownership(draft, provenance, nodes):
    aliases = _index(draft.get("aliases", []), "aliases", "from")
    for old, alias in aliases.items():
        target = alias.get("to")
        _require(old not in nodes and target in nodes and _text(alias.get("reason")),
                 f"alias {old}: retired ID, canonical target and reason required")
        claims = _ids(alias.get("claim_ids"), f"alias {old} claim_ids")
        _require(claims and set(claims) <= set(nodes[target]["claim_ids"]),
                 f"alias {old}: canonical target must retain all alias claim evidence")
    changes = _rows(draft.get("ownership_changes", []), "ownership_changes")
    for change in changes:
        _require(_text(change.get("action")) and _text(change.get("reason")),
                 "ownership change: action and reason are required")
        if "claim_ids" in change:
            claims = _ids(change["claim_ids"], "ownership change claim_ids")
            _require(set(claims) <= provenance.claims, "ownership change: unknown claim")
    return list(aliases.values()), changes


def _links(draft, nodes, provenance):
    links = _index(draft.get("links"), "links")
    coverage_roles = {"produces": ("method", "finding"), "procedure": ("method", "method"),
                      "derives": ("finding", "finding")}
    for lid, link in links.items():
        endpoints = [link.get(side) for side in ("source", "target")]
        _endpoints(endpoints, nodes, f"link {lid}")
        _require(link.get("kind") in ("study", "reasoning", "procedure"),
                 f"link {lid}: explicit kind is required")
        _require(link.get("direction") in ("directed", "symmetric"),
                 f"link {lid}: explicit direction is required")
        _require(_text(link.get("relation")) and _text(link.get("basis")),
                 f"link {lid}: relation and source-grounded basis are required")
        coverage = link.get("coverage")
        _require("coverage" in link and
                 (coverage is None or isinstance(coverage, str) and coverage in coverage_roles),
                 f"link {lid}: explicit coverage marker or null is required")
        if coverage is not None:
            roles = tuple(nodes[nid]["role"] for nid in endpoints)
            _require(roles == coverage_roles[coverage] and link["direction"] == "directed",
                     f"link {lid}: invalid endpoints or direction for {coverage} coverage")
        for side, nid in zip(("source", "target"), endpoints):
            field = f"{side}_semantic_refs"
            refs = provenance.refs(link.get(field), f"link {lid} {field}")
            owned = {tuple(ref) for ref in nodes[nid]["semantic_refs"]}
            _require(bool(refs) == bool(owned) and set(refs) <= owned,
                     f"link {lid}: {field} must select frames owned by endpoint {nid}")
        evidence = provenance.refs(link.pop("evidence_semantic_refs", []), f"link {lid} evidence")
        provenance.expand(link, f"link {lid}", evidence, require_evidence=True)
    return links


def _reading_structure(structure, graph, nodes, links, provenance, require_rank_review=False):
    blocks = _index(structure.get("view_blocks"), "view_blocks")
    owner = {}
    for bid, block in blocks.items():
        _require(bid not in nodes, f"block {bid}: ID conflicts with a canonical node")
        _require(_text(block.get("label")) and _text(block.get("purpose")),
                 f"block {bid}: label and purpose are required")
        _require(block.get("part") in PARTS, f"block {bid}: invalid part")
        order = block.get("order")
        _require(type(order) in (int, float) and isfinite(order), f"block {bid}: explicit finite order required")
        members = _ids(block.get("members"), f"block {bid} members")
        roots = _ids(block.get("roots"), f"block {bid} roots")
        _require(roots and set(roots) <= set(members), f"block {bid}: roots must be representative members")
        _endpoints(members, nodes, f"block {bid}")
        for nid in members:
            _require(nid not in owner, f"node {nid}: duplicate block membership")
            _require(nodes[nid]["part"] == block["part"], f"block {bid}: cross-part member {nid}")
            owner[nid] = bid
        refs = _ids(block.get("source_refs", []), f"block {bid} source_refs")
        _require(set(refs) <= provenance.sources.keys(), f"block {bid}: unknown source block")
        block["source_refs"] = list(dict.fromkeys(
            [source for nid in members for source in nodes[nid]["source_refs"]] + refs
        ))
    _require(owner.keys() == nodes.keys(), f"missing block membership: {sorted(nodes.keys() - owner.keys())}")
    logical_order = _rows(structure.get("logical_order"), "logical_order")
    edges, projected = [], []
    for entry in logical_order:
        source, target = entry.get("source"), entry.get("target")
        _endpoints([source, target], nodes, "logical order")
        where = f"logical order {source} -> {target}"
        _require(PARTS.index(nodes[source]["part"]) <= PARTS.index(nodes[target]["part"]),
                 f"{where}: reverses part order")
        _require(_text(entry.get("basis")), f"{where}: basis is required")
        provenance.expand(entry, where)
        entry.pop("claim_ids")
        _require(entry["source_refs"], f"{where}: select claim or original source evidence")
        if "link_id" in entry:
            link = links.get(entry["link_id"])
            _require(link and {source, target} == {link["source"], link["target"]},
                     f"{where}: link_id must identify a scientific link between these endpoints")
            _require(link.get("v2", {}).get("role") != "answer", f"{where}: answer links cannot set rank")
        edges.append((source, target))
        if owner[source] != owner[target]:
            projected.append((owner[source], owner[target]))
    _acyclic(edges, "logical precedence")
    _acyclic(projected, "projected block precedence")
    if "overview" in structure:
        _endpoints(_ids(structure["overview"], "overview"), nodes, "overview")
    rank_fields = {}
    if require_rank_review or "rank_review" in structure:
        review = structure.get("rank_review")
        _require(isinstance(review, dict), "structure.rank_review is required for complete card ranking")
        for row in review.get("links", []):
            _require(isinstance(row, dict), "rank review links must be records")
            _require(set(row.get("source_refs", [])) <= provenance.sources.keys(),
                     "rank review has unknown source references")
        ranked = compile_ranking(list(nodes.values()), list(links.values()),
                                 list(blocks.values()), logical_order, review)
        logical_order = ranked["logical_order"]
        rank_fields = {"rank_review": review, "rank_accounting": ranked["rank_accounting"]}
    return {
        **structure, "format": "diana.reviewed-reading-structure", "version": "0.2.0",
        "navigation": {"version": "1.0.0"}, "source_graph_sha256": digest(graph),
        "logical_order": logical_order, **rank_fields,
    }


def compile_stage(draft: dict, inputs: dict, input_records: dict | None = None, *, require_rank_review=False) -> dict:
    """Expand authored Stage 04 declarations without modifying inputs or doing I/O.

    The runner uses validate_graph after binding the saved 03B packet directory
    and immutable input hashes. Scientific acceptance remains a review decision.
    """
    draft = deepcopy(draft)
    v2 = grammar.enabled(draft, inputs["semantic"])
    provenance = _Provenance(inputs)
    nodes, roots = _nodes(draft, provenance)
    aliases, ownership_changes = _ownership(draft, provenance, nodes)
    links = _links(draft, nodes, provenance)
    for lid, link in links.items():
        if v2:
            link["v2"] = grammar.link_record(link.get("v2"), link["basis"], lid)
        else:
            _require("v2" not in link, f"{lid}: v2 connection requires diana_version 2")
    scopes = _index(draft.get("shared_scopes", []), "shared_scopes")
    for sid, scope in scopes.items():
        _require(scope.get("method_id") in nodes, f"shared scope {sid}: invalid method ID")
        findings = _ids(scope.get("finding_ids"), f"shared scope {sid} findings")
        _endpoints(findings, nodes, f"shared scope {sid} findings")
        provenance.expand(scope, f"shared scope {sid}", require_evidence=True)
    issues = _index(draft.get("issues", []), "issues")
    for iid, issue in issues.items():
        _endpoints(_ids(issue.get("node_ids"), f"issue {iid} nodes"), nodes, f"issue {iid}")
        provenance.expand(issue, f"issue {iid}", require_evidence=True)
    review = draft.get("review")
    _require(isinstance(review, dict), "an authored review object is required")
    graph = {
        **({"diana_version": 2, "statement_grammar": 2} if v2 else {}),
        "format": "diana.paper-links", "version": "0.3.0",
        "inputs": deepcopy(input_records or {}), "review": review,
        "nodes": list(nodes.values()), "roots": roots, "links": list(links.values()),
        "aliases": aliases, "ownership_changes": ownership_changes,
        "shared_scopes": list(scopes.values()), "issues": list(issues.values()),
    }
    if "rank_review" in draft.get("structure", {}):
        graph["rank_review_version"] = "1.0.0"
    if inputs.get("scope"):
        graph["run_scope"] = deepcopy(inputs["scope"])
        _require(set(inputs["scope"].get("selected_claim_ids", [])) == provenance.claims,
                 "Run scope must account for the exact selected claim inventory")
        boundaries = _rows(draft.get("scope_boundaries", []), "scope_boundaries")
        seen = set()
        for boundary in boundaries:
            nid = boundary.get("node_id")
            _require(nid in nodes and nid not in seen, "scope boundary has unknown or duplicate node")
            seen.add(nid)
            _require(inputs["scope"]["mode"] == "methods" and boundary.get("kind") == "method_output",
                     "Only a methods run may declare a method_output boundary")
            _require(nodes[nid]["role"] == "method" and nodes[nid].get("performed"),
                     f"{nid}: method output boundary requires a performed method")
            _require(_text(boundary.get("output")) and _text(boundary.get("basis")),
                     f"{nid}: name the method output and its source-supported boundary")
            provenance.expand(boundary, f"scope boundary {nid}", require_evidence=True)
            _require(set(boundary["claim_ids"]) <= set(nodes[nid]["claim_ids"]),
                     f"{nid}: output boundary evidence must belong to that method")
        graph["scope_boundaries"] = boundaries
    else:
        _require(not draft.get("scope_boundaries"), "scope boundaries require a declared scoped run")
    structure = draft.get("structure")
    _require(isinstance(structure, dict), "an authored reading structure is required")
    return {
        "paper.links.json": graph,
        "paper.structure.json": _reading_structure(structure, graph, nodes, links, provenance, require_rank_review),
    }


def validate_graph(graph, semantic, packets, root, skills=None):
    """Run the current Stage 04 validator on compiled records and saved inputs."""
    skills = Path(skills) if skills is not None else Path(__file__).resolve().parents[1] / "skills"
    script = skills / "diana-paper-links/scripts/validate_links.py"
    spec = spec_from_file_location("diana_current_validate_links", script)
    validator = module_from_spec(spec)
    spec.loader.exec_module(validator)
    return validator.validate(graph, semantic, packets, root)
