#!/usr/bin/env python3
"""Deterministic structural validator for Diana Stage 04 links."""
import argparse
import hashlib
import json
import sys
from collections import defaultdict, deque
from pathlib import Path

ARRANGEMENTS = {"sequence", "simultaneous", "either", "independent"}
PARTS = {"background", "methods", "results", "discussion"}
ROLES = {"group", "background", "question", "prediction", "method", "finding", "interpretation"}
ISSUE_STATUSES = {"review_incomplete", "supplement_needed", "checked_unresolved"}
GRAPH_VERSIONS = ("0.1.0", "0.2.0", "0.3.0")
REVIEW_CANDIDATES = {"unattached_node", "disconnected_fragment", "scientific_cycle",
                     "disjoint_derivation_scope"}


def _load(value):
    if isinstance(value, (dict, list)):
        return value
    return json.loads(Path(value).read_text(encoding="utf-8"))


def _packet_files(packets):
    p = Path(packets)
    if p.is_dir():
        return sorted(p.glob("*.json"))
    if p.is_file():
        data = _load(p)
        return [Path(x) for x in data.get("packet_files", [])]
    raise ValueError(f"packets path does not exist: {p}")


def _qualified_ref(ref):
    return isinstance(ref, list) and len(ref) == 2 and all(isinstance(value, str) for value in ref)


def _content_digest(value):
    content = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _validate_frame_scope(link, key, endpoint, frames, required, err):
    prefix = f"link {link.get('id')}: {key}"
    if key not in link:
        if required:
            err(f"{prefix} is required")
        return
    selected = link[key]
    if not isinstance(selected, list):
        err(f"{prefix} must be an array")
        return
    endpoint_refs = endpoint.get("semantic_refs", [])
    if endpoint_refs and not selected:
        err(f"{prefix} must be nonempty for an endpoint with semantic refs")
    for ref in selected:
        if not _qualified_ref(ref) or ref[1] not in frames.get(ref[0], set()):
            err(f"{prefix} has invalid semantic ref {ref!r}")
        elif ref not in endpoint_refs:
            err(f"{prefix} ref {ref!r} is not in the endpoint's semantic_refs")


def _finding_origins(findings, direct_origins, inputs):
    """Ground each finding only after every declared derivation input is grounded."""
    dependents = defaultdict(list)
    remaining = {}
    for finding, branches in inputs.items():
        remaining[finding] = len(branches)
        for source, _ in branches:
            dependents[source].append(finding)

    ready = deque(finding for finding in findings if direct_origins.get(finding) and not inputs.get(finding))
    origins = {}
    while ready:
        finding = ready.popleft()
        branches = sorted({source for source, _ in inputs.get(finding, [])})
        direct = sorted(direct_origins.get(finding, []))
        methods = {source for source, _ in direct}
        for source in branches:
            methods.update(origins[source]["method_ids"])
        origins[finding] = {
            "method_ids": sorted(methods),
            "input_node_ids": branches,
            "direct_origins": [{"node_id": source, "edge_id": edge} for source, edge in direct],
        }
        for target in dependents[finding]:
            remaining[target] -= 1
            if remaining[target] == 0:
                ready.append(target)
    return {finding: origins[finding] for finding in sorted(origins)}


def _method_paths(methods, direct_origins, procedures):
    # Reverse breadth-first search gives one shortest stable output path per method.
    previous = defaultdict(list)
    for finding, producers in direct_origins.items():
        previous[finding].extend(producers)
    for source, targets in procedures.items():
        for target, edge in targets:
            previous[target].append((source, edge))
    ready = deque(sorted(direct_origins))
    next_hop = {}
    while ready:
        target = ready.popleft()
        for source, edge in sorted(previous[target]):
            if source not in next_hop:
                next_hop[source] = (target, edge)
                ready.append(source)

    paths = {}
    for method in methods:
        if method not in next_hop:
            continue
        node_ids, edge_ids = [method], []
        while node_ids[-1] in next_hop:
            target, edge = next_hop[node_ids[-1]]
            node_ids.append(target)
            edge_ids.append(edge)
        paths[method] = {"node_ids": node_ids, "edge_ids": edge_ids}
    return paths


def _validated_run_scope(graph, claims, blocks, root, err):
    """Bind scoped coverage exceptions to the complete original source inventory."""
    scope = graph.get("run_scope")
    if not isinstance(scope, dict):
        err("invalid run_scope object")
        return None
    records = graph.get("inputs", {})
    source_record = records.get("source") if isinstance(records, dict) else None
    if (not isinstance(source_record, dict) or not isinstance(source_record.get("path"), str)
            or not isinstance(source_record.get("sha256"), str)):
        err("run_scope requires a named hash-bound source input")
        return None
    try:
        path = Path(root) / source_record["path"]
        source_sha = hashlib.sha256(path.read_bytes()).hexdigest()
        source = _load(path)
    except (OSError, ValueError) as exc:
        err(f"run_scope source input cannot be read: {exc}")
        return None
    problems = []
    if source_sha != source_record["sha256"] or scope.get("source_sha256") != source_sha:
        problems.append("run_scope source SHA-256 is stale or mismatched")
    rows = source.get("blocks") if isinstance(source, dict) else None
    if (not isinstance(rows, list) or any(not isinstance(row, dict) or not isinstance(row.get("id"), str)
                                         or not row["id"] for row in rows)):
        err("run_scope source input lacks the complete block inventory")
        return None
    ids = [row["id"] for row in rows]
    tags = scope.get("blocks")
    if (len(set(ids)) != len(ids) or not isinstance(tags, dict) or set(tags) != set(ids)
            or any(type(value) is not int or value not in (0, 1) for value in tags.values())):
        problems.append("run_scope must explicitly tag every original source block with integer 0/1")
    elif not any(tags.values()) or scope.get("mode") == "full" and not all(tags.values()):
        problems.append("run_scope must select blocks; full mode requires every block")
    elif not blocks <= {key for key, value in tags.items() if value == 1}:
        problems.append("semantic blocks occur outside the declared run scope")
    if (scope.get("format") != "diana.pipeline.scope" or scope.get("mode") not in {"full", "methods", "results", "claim"}
            or not isinstance(scope.get("goal"), str) or not scope["goal"].strip()):
        problems.append("run_scope requires its format, valid mode and concrete goal")
    def exact_ids(value, expected):
        return (isinstance(value, list) and all(isinstance(item, str) for item in value)
                and len(value) == len(set(value)) and set(value) == expected)
    if not exact_ids(scope.get("selected_claim_ids"), claims):
        problems.append("run_scope selected claims differ from semantic claim inventory")
    if isinstance(tags, dict):
        for key, selected in (("selected_block_ids", 1), ("excluded_block_ids", 0)):
            if not exact_ids(scope.get(key), {bid for bid, flag in tags.items() if flag == selected}):
                problems.append(f"run_scope {key} differs from explicit block decisions")
    if scope.get("whole_selected_paragraphs") is not True:
        problems.append("run_scope requires whole_selected_paragraphs")
    derived = {"scope_sha256", "selected_block_ids", "excluded_block_ids", "selected_claim_ids", "whole_selected_paragraphs"}
    declaration = {key: value for key, value in scope.items() if key not in derived}
    encoded = (json.dumps(declaration, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
    if scope.get("scope_sha256") != hashlib.sha256(encoded).hexdigest():
        problems.append("run_scope declaration SHA-256 is stale or mismatched")
    for problem in problems:
        err(problem)
    return None if problems else scope


def _scoped_method_paths(graph, nodes, claims, blocks, procedures, err, root="."):
    """Reviewed method outputs are scope boundaries, never invented findings."""
    scope = graph.get("run_scope")
    boundaries = graph.get("scope_boundaries", [])
    if "run_scope" not in graph:
        if boundaries:
            err("scope boundaries require run_scope")
        return {}
    scope = _validated_run_scope(graph, claims, blocks, root, err)
    if scope is None:
        return {}
    if not isinstance(boundaries, list) or any(not isinstance(row, dict) for row in boundaries):
        err("scope_boundaries must be records")
        return {}
    endpoints = {}
    for row in boundaries:
        nid = row.get("node_id")
        node = nodes.get(nid, {})
        valid = (scope["mode"] == "methods" and row.get("kind") == "method_output"
                 and node.get("role") == "method" and node.get("performed")
                 and nid not in endpoints
                 and all(isinstance(row.get(k), str) and row[k].strip() for k in ("output", "basis"))
                 and isinstance(row.get("claim_ids"), list) and bool(row["claim_ids"])
                 and set(row["claim_ids"]) <= set(node.get("claim_ids", []))
                 and isinstance(row.get("source_refs"), list) and bool(row["source_refs"])
                 and set(row["source_refs"]) <= blocks)
        if not valid:
            err(f"invalid source-bound method output boundary: {nid}")
        else:
            endpoints[nid] = {"node_ids": [nid], "edge_ids": [], "scope_boundary": dict(row)}
    incoming = defaultdict(list)
    for source, targets in procedures.items():
        for target, edge in targets:
            incoming[target].append((source, edge))
    ready = deque(sorted(endpoints))
    while ready:
        target = ready.popleft()
        for source, edge in sorted(incoming[target]):
            if source not in endpoints:
                after = endpoints[target]
                endpoints[source] = {"node_ids": [source, *after["node_ids"]],
                                     "edge_ids": [edge, *after["edge_ids"]],
                                     "scope_boundary": after["scope_boundary"]}
                ready.append(source)
    return endpoints


def _walk(start, adjacent, seen):
    seen.add(start)
    pending, component = [start], []
    while pending:
        node = pending.pop()
        component.append(node)
        for neighbor in adjacent.get(node, ()):
            if neighbor not in seen:
                seen.add(neighbor)
                pending.append(neighbor)
    return component


def _directed_components(nodes, outgoing, incoming):
    """Find strongly connected components with iterative depth-first traversals."""
    seen, finish_order = set(), []
    for node in nodes:
        if node in seen:
            continue
        seen.add(node)
        stack = [(node, iter(outgoing.get(node, ())))]
        while stack:
            source, neighbors = stack[-1]
            neighbor = next(neighbors, None)
            if neighbor is None:
                finish_order.append(source)
                stack.pop()
            elif neighbor not in seen:
                seen.add(neighbor)
                stack.append((neighbor, iter(outgoing.get(neighbor, ()))))
    seen.clear()
    for node in reversed(finish_order):
        if node not in seen:
            yield _walk(node, incoming, seen)


def _graph_diagnostics(nodes, containment, links, scopes, findings, methods, origins, paths,
                       derivation_inputs, evidence):
    """Keep exact scientific connectivity separate from containment attachment."""
    neighbors, outgoing, incoming = defaultdict(set), defaultdict(set), defaultdict(set)
    attachments, incident_links, incident_scopes = defaultdict(set), defaultdict(set), defaultdict(set)
    origin_links = defaultdict(list)
    scoped_findings = set()
    link_records = {link["id"]: link for link in links}
    scope_records = {scope["id"]: scope for scope in scopes}
    for parent, children in containment.items():
        for child in children:
            attachments[parent].add(child)
            attachments[child].add(parent)

    def connect(source, target, directed):
        neighbors[source].add(target)
        neighbors[target].add(source)
        if directed:
            outgoing[source].add(target)
            incoming[target].add(source)

    for link in links:
        source, target = link["source"], link["target"]
        connect(source, target, link["direction"] == "directed")
        incident_links[source].add(link["id"])
        incident_links[target].add(link["id"])
        if link.get("coverage") in ("produces", "derives"):
            origin_links[target].append(link)
    for scope in scopes:
        source = scope["method_id"]
        for target in scope["finding_ids"]:
            connect(source, target, True)
            incident_scopes[source].add(scope["id"])
            incident_scopes[target].add(scope["id"])
            scoped_findings.add(target)

    def diagnostic(code, members, *, directed_internal=False, **extra):
        affected = set(members)
        link_ids = set().union(*(incident_links[node] for node in affected))
        scope_ids = set().union(*(incident_scopes[node] for node in affected))
        adjacent_nodes = affected.union(*(attachments[node] | neighbors[node] for node in affected))
        context = {
            "code": code,
            "affected": sorted(affected),
            "nodes": [nodes[node] for node in sorted(adjacent_nodes)],
            "links": [link_records[edge] for edge in sorted(link_ids)],
            "scopes": [scope_records[edge] for edge in sorted(scope_ids)],
            **extra,
        }
        evidence_ids = set()
        for record in context["nodes"] + context["links"] + context["scopes"]:
            evidence_ids.update(record.get("source_refs", []))
            for key in ("semantic_refs", "source_semantic_refs", "target_semantic_refs"):
                refs = record.get(key)
                if isinstance(refs, list):
                    evidence_ids.update(ref[0] for ref in refs if _qualified_ref(ref))
        context["evidence"] = {ref: sorted(evidence[ref]) for ref in evidence_ids if ref in evidence}
        digest = _content_digest(context)
        if directed_internal:
            link_ids = {edge for edge in link_ids
                        if link_records[edge]["direction"] == "directed"
                        and {link_records[edge]["source"], link_records[edge]["target"]} <= affected}
            scope_ids = {edge for edge in scope_ids if scope_records[edge]["method_id"] in affected
                         and affected.intersection(scope_records[edge]["finding_ids"])}
        return {
            "id": f"{code}:{digest}",
            "code": code,
            "node_ids": sorted(affected),
            "link_ids": sorted(link_ids),
            "scope_ids": sorted(scope_ids),
            **extra,
        }

    diagnostics = []
    seen, fragments = set(), []
    for node in sorted(nodes):
        if node in neighbors and node not in seen:
            fragments.append(_walk(node, neighbors, seen))
        record = nodes[node]
        organizational = record.get("role") == "group" and not (
            record["claim_ids"] or record["source_refs"] or record["semantic_refs"]
        )
        if node not in neighbors and not attachments[node] and not organizational:
            diagnostics.append(diagnostic("unattached_node", [node]))
    if len(fragments) > 1:
        diagnostics.extend(diagnostic("disconnected_fragment", group) for group in fragments)
    for group in _directed_components(sorted(neighbors), outgoing, incoming):
        if len(group) > 1 or group[0] in outgoing.get(group[0], ()):
            diagnostics.append(diagnostic("scientific_cycle", group, directed_internal=True))

    known_scope = {
        target: {tuple(ref) for origin in records for ref in origin["target_semantic_refs"]}
        for target, records in origin_links.items()
        if target not in scoped_findings and all(origin.get("target_semantic_refs") for origin in records)
    }
    for link in links:
        source = link["source"]
        if link.get("coverage") != "derives" or not link.get("source_semantic_refs") or source not in known_scope:
            continue
        supplied = known_scope[source]
        if supplied.isdisjoint(map(tuple, link["source_semantic_refs"])):
            diagnostics.append(diagnostic("disjoint_derivation_scope", [source, link["target"]],
                                          derivation_link_id=link["id"],
                                          origin_link_ids=sorted(origin["id"] for origin in origin_links[source])))

    for finding in findings:
        if finding not in origins:
            blocked = [{"node_id": source, "link_id": edge}
                       for source, edge in sorted(derivation_inputs.get(finding, [])) if source not in origins]
            diagnostics.append(diagnostic("uncovered_finding", [finding], blocked_inputs=blocked))
    for method in methods:
        if method not in paths:
            diagnostics.append(diagnostic("uncovered_performed_method", [method]))
    return sorted(diagnostics, key=lambda item: (item["code"], item["node_ids"], item["id"]))


def _review_diagnostics(review, diagnostics, documented, blocks, err, warnings):
    if not isinstance(review, dict):
        err("graph review must be an object")
        review = {}
    checks = review.get("graph_checks", [])
    if not isinstance(checks, list) or any(not isinstance(check, dict) for check in checks):
        err("review.graph_checks must be an array of objects")
        checks = []
    seen, retained = set(), set()
    by_id = {item["id"]: item for item in diagnostics}
    for check in checks:
        identifier = check.get("diagnostic_id")
        if not isinstance(identifier, str) or not identifier.strip():
            err("review.graph_checks: missing diagnostic_id")
            continue
        if identifier in seen:
            err(f"review.graph_checks: duplicate diagnostic_id {identifier}")
        seen.add(identifier)
        basis, refs = check.get("basis"), check.get("source_refs")
        if (check.get("decision") != "retain" or not isinstance(basis, str) or not basis.strip()
                or not isinstance(refs, list) or not refs
                or any(not isinstance(ref, str) or ref not in blocks for ref in refs)):
            err(f"review.graph_checks {identifier}: retain decision, basis and valid source_refs required")
        elif identifier not in by_id:
            warnings.append(f"review.graph_checks: stale or unknown diagnostic_id {identifier}")
        elif by_id[identifier]["code"] not in REVIEW_CANDIDATES:
            warnings.append(f"review.graph_checks: diagnostic {identifier} requires correction or an affected-node issue")
        else:
            retained.add(identifier)

    for item in diagnostics:
        if item["code"] in REVIEW_CANDIDATES:
            item["status"] = "retained" if item["id"] in retained else "pending"
            continue
        # Required-path diagnostics each name one exact finding or performed method.
        issue_statuses = documented.get(item["node_ids"][0], set())
        item["status"] = next(
            (status for status in ("review_incomplete", "supplement_needed", "checked_unresolved")
             if status in issue_statuses),
            "unacknowledged",
        )
    return (str(review.get("status", "")).lower() == "review_incomplete"
            or any(item["status"] in {"pending", "review_incomplete"} for item in diagnostics))


def validate(graph, semantic, packets, root):
    """Return deterministic validation report; inputs may be objects or paths."""
    graph, semantic = _load(graph), _load(semantic)
    if not isinstance(graph, dict) or not isinstance(semantic, dict): raise ValueError("graph and semantic inputs must be JSON objects")
    root = Path(root)
    errors, warnings = [], []
    def err(msg): errors.append(msg)

    nodes = graph.get("nodes", [])
    if not isinstance(nodes,list) or not isinstance(graph.get("links",[]),list): raise ValueError("graph nodes and links must be arrays")
    graph_version = graph.get("version")
    if graph.get("format") != "diana.paper-links" or graph_version not in GRAPH_VERSIONS: err("unsupported graph format/version")
    if semantic.get("format") != "diana.semantic-groups.local-semantic-collection": err("unsupported semantic format")
    for key in ("aliases", "issues", "shared_scopes", "links"):
        if not isinstance(graph.get(key, []), list) or any(not isinstance(x, dict) for x in graph.get(key, [])):
            raise ValueError(f"graph {key} must be an array of objects")
    if not isinstance(graph.get("roots"), dict): raise ValueError("graph roots must be an object")
    if any(not isinstance(n,dict) for n in nodes): raise ValueError("every graph node must be an object")
    ids = [n.get("id") for n in nodes]
    if any(not isinstance(i, str) or not i for i in ids): raise ValueError("node IDs must be nonempty strings")
    if None in ids or len(set(ids)) != len(ids): err("nodes contain missing or duplicate IDs")
    nd = {n.get("id"): n for n in nodes if n.get("id")}
    claims = set(); frames = {}; frame_claims = {}; blocks = set()
    semantic_digests, evidence = defaultdict(set), defaultdict(set)
    for b in semantic.get("blocks", []):
        bid = b.get("block_id")
        if bid:
            blocks.add(bid)
            semantic_digests[bid].add("semantic:" + _content_digest(b))
        for c in b.get("claims", []):
            if c.get("id"): claims.add(c["id"])
        for f in b.get("frames", []) + [x for x in b.get("nodes",[]) if x.get("kind")=="F"]:
            if f.get("id"):
                frames.setdefault(bid, set()).add(f["id"])
                frame_claims[(bid,f["id"])]=set(f.get("claim_ids",[]))
    evidence.update({bid: digests.copy() for bid, digests in semantic_digests.items()})
    packet_ids = set(); packet_claims = {}; packet_source_ids=set(); source_claims={}
    for pf in _packet_files(packets):
        packet = _load(pf)
        if packet.get("block_id"):
            pid = packet["block_id"]
            packet_ids.add(pid)
            packet_claims[pid] = {c.get("id") for c in packet.get("claims", []) if c.get("id")}
            packet_evidence = semantic_digests.get(pid, set()) | {"packet:" + _content_digest(packet)}
            evidence[pid].update(packet_evidence)
            packet_source_ids.update(x if isinstance(x,str) else x.get("id") for x in packet.get("blocks",[]) if isinstance(x,str) or isinstance(x,dict) and x.get("id"))
            for src in packet.get("blocks",[]):
                sid=src if isinstance(src,str) else src.get("id") if isinstance(src,dict) else None
                if sid:
                    source_claims.setdefault(sid,set()).update(packet_claims[pid])
                    evidence[sid].update(packet_evidence)
    blocks = blocks | packet_ids | packet_source_ids
    claim_homes = set()
    containment = {k: [] for k in nd}
    for n in nodes:
        nid=n.get("id"); part=n.get("part"); role=n.get("role")
        for key in ("claim_ids", "source_refs", "semantic_refs", "children"):
            if not isinstance(n.get(key), list): raise ValueError(f"node {nid}: {key} must be an array")
        if len(set(n['children'])) != len(n['children']): err(f"node {nid}: duplicate children")
        if part not in PARTS: err(f"node {nid}: invalid part {part!r}")
        if role not in ROLES: err(f"node {nid}: invalid role {role!r}")
        if not isinstance(n.get("performed"),bool):err(f"node {nid}: performed must be boolean")
        if n.get('performed') and role != 'method':err(f"node {nid}: only methods can be performed")
        if not isinstance(n.get("label"), str) or not n["label"].strip(): err(f"node {nid}: missing label")
        for cid in n.get("claim_ids", []):
            if cid not in claims: err(f"node {nid}: unknown claim {cid}")
            claim_homes.add(cid)
        if n.get("claim_ids") and (not n.get("source_refs") or not n.get("semantic_refs")):
            err(f"node {nid}: claim-bearing node requires source_refs and semantic_refs")
        for b in n.get("source_refs", []):
            if b not in blocks: err(f"node {nid}: unknown source block {b}")
            elif source_claims and b in source_claims and n.get("claim_ids") and not (set(n["claim_ids"]) & source_claims[b]):
                err(f"node {nid}: source block {b} has no cited claim correspondence")
        for ref in n.get("semantic_refs", []):
            if not _qualified_ref(ref) or ref[1] not in frames.get(ref[0], set()):
                err(f"node {nid}: invalid semantic ref {ref!r}")
            elif n.get("claim_ids") and frame_claims.get((ref[0],ref[1])) and not (set(n["claim_ids"]) & frame_claims[(ref[0],ref[1])]):
                err(f"node {nid}: semantic ref {ref!r} has no cited claim correspondence")
        ch=n.get("children", [])
        if ch and n.get("arrangement") not in ARRANGEMENTS:
            if not (n.get("arrangement") is None and graph.get("rank_review_version") == "1.0.0"):
                err(f"node {nid}: invalid arrangement")
        if not ch and n.get("arrangement") not in (None, ""): err(f"node {nid}: leaf has arrangement")
        for child in ch:
            if child not in nd: err(f"node {nid}: dangling child {child}")
            elif part != nd[child].get("part"): err(f"containment {nid}->{child} crosses parts")
            else: containment[nid].append(child)
    missing=claims-claim_homes
    if missing: err("claims without a canonical home: "+", ".join(sorted(missing)))
    roots=graph.get("roots", {})
    parents = defaultdict(set)
    for parent, children in containment.items():
        for child in children:
            parents[child].add(parent)
    expected={p: sorted(nid for nid,n in nd.items() if nid not in parents and n.get("part")==p) for p in PARTS}
    for p in PARTS:
        if sorted(roots.get(p, [])) != expected[p]: err(f"roots inaccurate for {p}")
    for group in _directed_components(sorted(nd), containment, parents):
        if len(group) > 1 or group[0] in containment[group[0]]:
            err("containment cycle at " + ", ".join(sorted(group)))
    aliases=graph.get("aliases", []); amap={}
    for a in aliases:
        old=a.get("from", a.get("id", a.get("alias"))); target=a.get("to",a.get("canonical_id",a.get("target")))
        if not old or old in amap:err("aliases contain missing or duplicate alias IDs")
        elif target not in nd:err(f"alias {old}: invalid canonical target {target}")
        else:amap[old]=target
        if not a.get('reason') or not a.get('claim_ids'):err(f"alias {old}: reason and claim evidence required")
        for cid in a.get('claim_ids',[]):
            if cid not in claims:err(f"alias {old}: unknown claim {cid}")
    for alias in amap:
        if alias in nd:err(f"alias {alias}: retired ID is still canonical")
        seen=set(); x=alias
        while x in amap:
            if x in seen:err(f"alias cycle at {x}");break
            seen.add(x);x=amap[x]
    links=graph.get("links", [])
    lids=[link.get("id") for link in links]
    valid_lids = {lid for lid in lids if isinstance(lid, str) and lid.strip()}
    if len(valid_lids) != len(lids):err("links contain missing or duplicate IDs")
    direct_origins, procedures, derivation_inputs = defaultdict(list), defaultdict(list), defaultdict(list)
    scientific_links, scientific_scopes = [], []
    for l in links:
        before = len(errors)
        lid = l.get("id")
        s,t=l.get("source"),l.get("target")
        if s not in nd or t not in nd:err(f"link {l.get('id')}: dangling endpoint")
        if s in amap or t in amap:err(f"link {l.get('id')}: alias endpoint is not canonical")
        if l.get("kind") not in {"study","reasoning","procedure"}:err(f"link {l.get('id')}: invalid kind")
        if l.get("direction") not in {"directed","symmetric"}:err(f"link {l.get('id')}: invalid direction")
        if not l.get("relation") or not l.get("basis") or not l.get("claim_ids") or not l.get('source_refs'):err(f"link {l.get('id')}: missing relation/basis/claim_ids/source_refs")
        for c in l.get("claim_ids",[]):
            if c not in claims:err(f"link {l.get('id')}: unknown claim {c}")
        for b in l.get("source_refs",[]):
            if b not in blocks:err(f"link {l.get('id')}: unknown source block {b}")
            elif packet_claims and b in packet_claims and l.get("claim_ids") and not (set(l["claim_ids"]) & packet_claims[b]):err(f"link {l.get('id')}: source block {b} has no cited claim correspondence")
        for side, endpoint in (("source", s), ("target", t)):
            _validate_frame_scope(l, f"{side}_semantic_refs", nd.get(endpoint, {}), frames,
                                  graph_version == "0.3.0", err)
        cov = l.get("coverage")
        roles = (nd.get(s, {}).get("role"), nd.get(t, {}).get("role"))
        if cov not in (None, "produces", "procedure", "derives") or (cov == "derives" and graph_version != "0.3.0"):
            err(f"link {lid}: invalid coverage for graph version {graph_version!r}")
        if cov and l.get("direction") != "directed":
            err(f"link {lid}: coverage edges must be directed")
        if cov == "produces" and roles != ("method", "finding"):
            err(f"link {lid}: produces must connect method to finding")
        elif cov == "procedure" and roles != ("method", "method"):
            err(f"link {lid}: procedure coverage must connect methods")
        elif cov == "derives" and roles != ("finding", "finding"):
            err(f"link {lid}: derives must connect finding to finding")
        if len(errors) != before or not isinstance(lid, str) or lid not in valid_lids:
            continue
        scientific_links.append(l)
        if cov == "produces":
            direct_origins[t].append((s, lid))
        elif cov == "procedure":
            procedures[s].append((t, lid))
        elif cov == "derives":
            derivation_inputs[t].append((s, lid))
    scopes=graph.get("shared_scopes", [])
    scope_ids=[scope.get("id") for scope in scopes]
    valid_scope_ids = {sid for sid in scope_ids if isinstance(sid, str) and sid.strip()}
    if len(valid_scope_ids) != len(scope_ids):err("shared scopes contain missing or duplicate IDs")
    for sc in scopes:
        before = len(errors)
        sid = sc.get("id")
        m=sc.get("method_id"); fs=sc.get("finding_ids",[])
        if not isinstance(fs, list) or not fs:
            err(f"shared scope {sid}: finding_ids must be a nonempty array")
            continue
        if not sc.get("id") or not sc.get("basis") or not sc.get("claim_ids") or not sc.get("source_refs"):err(f"shared scope {sc.get('id')}: missing id/basis/claim_ids/source_refs")
        for c in sc.get("claim_ids",[]):
            if c not in claims:err(f"shared scope {sc.get('id')}: unknown claim {c}")
        for b in sc.get("source_refs",[]):
            if b not in blocks:err(f"shared scope {sc.get('id')}: unknown source block {b}")
        if m not in nd or nd[m].get("role")!="method":err(f"shared scope {sc.get('id')}: invalid method")
        for f in fs:
            if f not in nd or nd[f].get("role")!="finding":err(f"shared scope {sc.get('id')}: invalid finding {f}")
        if len(errors) == before and isinstance(sid, str) and sid in valid_scope_ids:
            scientific_scopes.append(sc)
            for f in fs:
                direct_origins[f].append((m, sid))
    issues=graph.get("issues", [])
    issue_ids = [issue.get("id") for issue in issues]
    valid_issue_ids = {issue_id for issue_id in issue_ids if isinstance(issue_id, str) and issue_id.strip()}
    if len(valid_issue_ids) != len(issue_ids):err("issues contain missing or duplicate IDs")
    documented = defaultdict(set)
    valid_issue_statuses = set()
    for i in issues:
        before = len(errors)
        status = i.get("status")
        reason = i.get("reason")
        if (not isinstance(reason, str) or not reason.strip()
                or not isinstance(i.get("claim_ids"), list) or not i["claim_ids"]
                or not isinstance(i.get("node_ids"), list) or not i["node_ids"]):
            err(f"issue {i.get('id')}: missing or malformed reason/node_ids/claim_ids")
            continue
        if not isinstance(status, str) or status not in ISSUE_STATUSES:
            err(f"issue {i.get('id')}: invalid status")
        for x in i.get("node_ids",[]):
            if x not in nd:err(f"issue {i.get('id')}: unknown node {x}")
        for x in i.get("claim_ids",[]):
            if x not in claims:err(f"issue {i.get('id')}: unknown claim {x}")
        if "source_refs" in i:
            refs = i["source_refs"]
            if not isinstance(refs, list) or any(not isinstance(ref, str) or ref not in blocks for ref in refs):
                err(f"issue {i.get('id')}: invalid source_refs")
        if len(errors) == before and isinstance(i.get("id"), str) and i["id"] in valid_issue_ids:
            valid_issue_statuses.add(status)
            for node in i["node_ids"]:
                documented[node].add(status)

    findings = sorted(nid for nid, node in nd.items() if node.get("role") == "finding")
    methods = sorted(nid for nid, node in nd.items() if node.get("role") == "method" and node.get("performed"))
    origins = _finding_origins(findings, direct_origins, derivation_inputs)
    paths = _method_paths(methods, direct_origins, procedures)
    boundary_paths = _scoped_method_paths(graph, nd, claims, blocks, procedures, err, root)
    paths.update({nid: path for nid, path in boundary_paths.items() if nid in methods and nid not in paths})
    diagnostics = _graph_diagnostics(nd, containment, scientific_links, scientific_scopes,
                                     findings, methods, origins, paths, derivation_inputs, evidence)
    pending = _review_diagnostics(graph.get("review", {}), diagnostics, documented, blocks, err, warnings)
    uncovered_findings = sorted(set(findings) - origins.keys())
    uncovered_methods = sorted(set(methods) - paths.keys())
    for nid in uncovered_findings:
        if nid not in documented:
            err(f"finding {nid}: no grounded producing method or acknowledged issue")
    for nid in uncovered_methods:
        if nid not in documented:
            err(f"performed method {nid}: no path to finding or acknowledged issue")
    input_records=graph.get("inputs",{})
    if isinstance(input_records,list): input_records=[(str(i),x) for i,x in enumerate(input_records)]
    elif isinstance(input_records,dict):input_records=list(input_records.items())
    else:raise ValueError("graph inputs must be an object or array")
    for _key,inp in input_records:
        if not isinstance(inp,dict) or not inp.get("path") or not inp.get("sha256"):err("malformed input hash record");continue
        f=root/inp["path"]
        if not f.is_file():err(f"input missing: {inp['path']}")
        elif hashlib.sha256(f.read_bytes()).hexdigest()!=inp["sha256"]:err(f"input hash mismatch: {inp['path']}")
    if errors:
        status = "FAIL"
    elif pending or "review_incomplete" in valid_issue_statuses:
        status = "REVIEW_REQUIRED"
    elif valid_issue_statuses:
        status = "PASS_WITH_UNRESOLVED"
    else:
        status = "PASS"
    return {
        "status": status,
        "errors": sorted(set(errors)),
        "warnings": sorted(set(warnings)),
        "uncovered_findings": {
            "acknowledged": sorted(set(uncovered_findings) & documented.keys()),
            "unacknowledged": sorted(set(uncovered_findings) - documented.keys()),
        },
        "uncovered_performed_methods": {
            "acknowledged": sorted(set(uncovered_methods) & documented.keys()),
            "unacknowledged": sorted(set(uncovered_methods) - documented.keys()),
        },
        "diagnostics": diagnostics,
        "finding_origins": origins,
        "performed_method_paths": paths,
        "scope_boundary_paths": boundary_paths,
        "counts": {"nodes": len(nodes), "links": len(links), "claims": len(claims), "issues": len(issues)},
    }


def main(argv=None):
    ap=argparse.ArgumentParser()
    for arg in ("graph","semantic","packets","root"):ap.add_argument("--"+arg,required=True)
    ap.add_argument("--output")
    a=ap.parse_args(argv)
    try: result=validate(a.graph,a.semantic,a.packets,a.root)
    except (OSError,ValueError,TypeError,AttributeError,json.JSONDecodeError) as exc: result={"status":"FAIL","errors":[str(exc)],"warnings":[],"counts":{}}
    rendered=json.dumps(result,ensure_ascii=False,indent=2)+"\n"
    if a.output:Path(a.output).write_text(rendered,encoding="utf-8")
    print(rendered,end="")
    return {"FAIL": 1, "REVIEW_REQUIRED": 2}.get(result["status"], 0)

if __name__=="__main__":sys.exit(main())
