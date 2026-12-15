"""Complete, reviewed rank accounting shared by Stage 04 and Stage 05.

No relation label implies precedence here. Authors classify every scientific
link and explicitly account for every card; only those decisions feed the
existing logical_order navigation graph. IDs may be Stage 04 nodes or Stage 05
cards, but a caller must supply one consistent inventory after projection.
"""
from __future__ import annotations

from copy import deepcopy
from graphlib import CycleError, TopologicalSorter

VERSION = "1.0.0"
PARTS = ("background", "methods", "results", "discussion")


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _index(rows, key, where):
    _require(isinstance(rows, list), f"{where}: expected an array")
    result = {}
    for row in rows:
        _require(isinstance(row, dict) and isinstance(row.get(key), str) and row[key],
                 f"{where}: missing {key}")
        _require(row[key] not in result, f"{where}: duplicate {row[key]}")
        result[row[key]] = row
    return result


def _coverage(actual, expected, where):
    actual, expected = set(actual), set(expected)
    _require(actual == expected,
             f"{where}: missing {sorted(expected - actual)}; unknown {sorted(actual - expected)}")


def _basis(row, where):
    _require(isinstance(row.get("basis"), str) and row["basis"].strip(), f"{where}: basis required")


def _levels(ids, pairs, where):
    """Stable longest-path levels; ordering the queue never implies an edge."""
    incoming = {key: set() for key in ids}
    outgoing = {key: set() for key in ids}
    for source, target in pairs:
        incoming[target].add(source)
        outgoing[source].add(target)
    try:
        # Use the same stdlib DAG check as the Stage 04 structure compiler.
        TopologicalSorter(incoming).prepare()
    except CycleError as exc:
        raise ValueError(f"{where}: {' -> '.join(exc.args[1])}") from exc
    pending = {key: len(value) for key, value in incoming.items()}
    ranks = {key: 1 for key in ids}
    queue = sorted(key for key in ids if not pending[key])
    ordered = []
    while queue:
        key = queue.pop(0)
        ordered.append(key)
        for target in sorted(outgoing[key]):
            ranks[target] = max(ranks[target], ranks[key] + 1)
            pending[target] -= 1
            if not pending[target]:
                queue.append(target)
                queue.sort()
    return ranks, incoming, outgoing, ordered


def compile_ranking(nodes, links, view_blocks, logical_order, rank_review):
    """Return derived logical_order and rank_accounting, without mutating input.

    rank_review = {version: '1.0.0', links: [{link_id (or link_ids), disposition:
      'order'|'reference'|'return', basis, source_refs}], cards: [reviewed card IDs],
      scope_notes: optional {'block:<id>' or 'family:<id>': review note}}
    Existing independently reviewed logical_order entries remain authoritative;
    their link_id, when present, must agree with the link review and endpoints.
    Missing precedence is added from reviewed 'order' links, never inferred from
    scientific relation names. The returned accounting is derived, not authored.
    """
    cards = _index(nodes, "id", "rank cards")
    scientific = _index([row for row in links if row.get("kind") != "containment"], "id", "rank links")
    blocks = _index(view_blocks, "id", "rank blocks")
    _require(isinstance(rank_review, dict) and rank_review.get("version") == VERSION,
             "rank_review: version 1.0.0 required")
    link_rows = rank_review.get("links")
    _require(isinstance(link_rows, list), "rank link review: expected an array")
    expanded = []
    for row in link_rows:
        _require(isinstance(row, dict), "rank link review: expected a record")
        _require(not ("link_id" in row and "link_ids" in row), "rank link review: use link_id or link_ids")
        ids = row.get("link_ids", [row.get("link_id")])
        _require(isinstance(ids, list) and ids, "rank link review: nonempty link_ids required")
        expanded.extend({**row, "link_id": lid} for lid in ids)
    reviews = _index(expanded, "link_id", "rank link review")
    card_rows = rank_review.get("cards")
    _require(isinstance(card_rows, list), "rank card review: expected an array")
    decisions = _index([{"card_id": row} if isinstance(row, str) else row for row in card_rows],
                       "card_id", "rank card review")
    _coverage(reviews, scientific, "rank link review")
    _coverage(decisions, cards, "rank card review")
    parent, block_owner = {}, {}
    for bid, block in blocks.items():
        for cid in block.get("members", []):
            _require(cid in cards, f"{bid}: unknown rank card {cid}")
            _require(cid not in block_owner, f"{cid}: repeated block membership")
            block_owner[cid] = bid
    _coverage(block_owner, cards, "rank block membership")
    for cid, card in cards.items():
        _require(card.get("part") in PARTS, f"{cid}: invalid part")
        children = card.get("children", [])
        _require(isinstance(children, list), f"{cid}: children must be an array")
        for child in children:
            _require(child in cards, f"{cid}: unknown child {child}")
            _require(child not in parent, f"{child}: multiple or repeated containment parents")
            _require(block_owner[child] == block_owner[cid], f"{child}: family crosses blocks")
            parent[child] = cid
    _levels(cards, [(p, c) for c, p in parent.items()], "Containment cycle")
    order = deepcopy(logical_order)
    _require(isinstance(order, list), "logical_order: expected an array")
    for lid, review in reviews.items():
        _basis(review, f"{lid} rank review")
        if scientific[lid].get("v2", {}).get("role") == "answer":
            _require(review.get("disposition") != "order", f"{lid}: answer links cannot set rank")
        _require(review.get("disposition") in ("order", "reference", "return"),
                 f"{lid}: explicit order/reference/return disposition required")
        refs = review.get("source_refs")
        _require(isinstance(refs, list) and refs and all(isinstance(x, str) and x for x in refs),
                 f"{lid}: rank review source_refs required")
        edge = scientific[lid]
        _require(edge.get("source") in cards and edge.get("target") in cards, f"{lid}: unknown endpoints")
        if review["disposition"] == "order":
            _require(edge.get("direction") == "directed", f"{lid}: ordering link must be directed")
    for edge in order:
        _basis(edge, "logical_order")
        source, target = edge.get("source"), edge.get("target")
        _require(source in cards and target in cards, "logical_order: unknown endpoint")
        if edge.get("link_id") is not None:
            lid = edge["link_id"]
            _require(lid in scientific, f"logical_order: unknown scientific link {lid}")
            link = scientific[lid]
            _require((source, target) == (link["source"], link["target"]),
                     f"{lid}: logical_order must preserve exact directed endpoints")
            _require(reviews[lid]["disposition"] == "order", f"{lid}: non-order link used for precedence")
    pairs = {(edge["source"], edge["target"]) for edge in order}
    for lid in sorted(reviews):
        review, edge = reviews[lid], scientific[lid]
        pair = edge["source"], edge["target"]
        if review["disposition"] == "order" and pair not in pairs:
            order.append({"source": pair[0], "target": pair[1], "link_id": lid,
                          "basis": review["basis"], "source_refs": deepcopy(review["source_refs"])})
            pairs.add(pair)
    for source, target in pairs:
        _require(PARTS.index(cards[source]["part"]) <= PARTS.index(cards[target]["part"]),
                 f"{source} -> {target}: logical precedence reverses part order")
    _, _, outgoing, sorted_ids = _levels(cards, pairs, "Logical precedence cycle")
    reachable = {}
    for cid in reversed(sorted_ids):
        reachable[cid] = set(outgoing[cid])
        for target in outgoing[cid]:
            reachable[cid].update(reachable[target])

    families = {}
    def family(cid):
        if cid not in families:
            families[cid] = {cid}.union(*(family(c) for c in cards[cid].get("children", [])))
        return families[cid]
    for cid in cards:
        family(cid)
    scopes, accounts = [], []
    def scope(ids, owner, bid, path):
        unit = {descendant: cid for cid in ids for descendant in families[cid]}
        projected = {(unit[a], unit[b]) for a, targets in reachable.items() for b in targets
                     if a in unit and b in unit and unit[a] != unit[b]}
        ranks, incoming, outgoing, ordered = _levels(
            ids, projected, f"{owner}: collapsed projection conflict (exact scientific graph is acyclic)")
        if owner.startswith("family:"):
            container = cards[owner[7:]]
            _require(not (container.get("arrangement") == "independent" and projected),
                     f"{owner}: independent metadata conflicts with reviewed prerequisites {sorted(projected)}")
            if container.get("arrangement") == "sequence":
                # Sequence is already reviewed scientific structure; it must be
                # covered by explicit ordering decisions, never silently added.
                for a, b in zip(ids, ids[1:]):
                    _require((a, b) in projected,
                             f"{owner}: sequence {a} -> {b} has no reviewed prerequisite path")
        rows = [[cid for cid in ordered if ranks[cid] == rank] for rank in range(1, max(ranks.values(), default=0) + 1)]
        scopes.append({"id": owner, "block_id": bid, "rows": rows})
        for cid in ordered:
            card, review = cards[cid], decisions[cid]
            role = "container" if card.get("children") else "ordered" if incoming[cid] or outgoing[cid] else "peer"
            if "owner" in review:
                _require(review["owner"] == owner, f"{cid}: rank owner must be {owner}")
            if "role" in review:
                _require(review["role"] == role, f"{cid}: reviewed rank role must be {role}")
            accounts.append({"card_id": cid, "block_id": bid, "owner": owner, "role": role,
                             "family_path": path, "sibling_rank": ranks[cid],
                             "peer_ids": sorted(x for x in ids if x != cid and ranks[x] == ranks[cid]),
                             "predecessor_units": sorted(incoming[cid]), "successor_units": sorted(outgoing[cid]),
                             "reviewed": True})
            if card.get("children"):
                scope(card["children"], "family:" + cid, bid, path + [cid])
    # Detect a quotient-layout conflict separately from a scientific cycle.
    projected_blocks = {(block_owner[a], block_owner[b]) for a, b in pairs if block_owner[a] != block_owner[b]}
    _levels(blocks, projected_blocks, "Collapsed block projection conflict (exact scientific graph is acyclic)")
    for bid in sorted(blocks):
        scope(sorted(cid for cid in blocks[bid]["members"] if cid not in parent), "block:" + bid, bid, [])
    _coverage((row["card_id"] for row in accounts), cards, "derived rank accounting")
    notes = rank_review.get("scope_notes", {})
    _require(isinstance(notes, dict), "rank scope_notes: expected an object")
    _require(set(notes) <= {row["id"] for row in scopes}, "rank scope_notes: unknown scope")
    for row in scopes:
        if row["id"] in notes:
            note = notes[row["id"]]
            _require(isinstance(note, str) and note.strip(), f"{row['id']}: empty scope note")
            row["review_note"] = note
    return {"logical_order": sorted(order, key=lambda e: (e["source"], e["target"], e.get("link_id", ""))),
            "rank_accounting": {"version": VERSION, "scopes": sorted(scopes, key=lambda x: x["id"]),
                                "cards": sorted(accounts, key=lambda x: x["card_id"])}}


def validate_ranking(nodes, links, view_blocks, logical_order, rank_review, rank_accounting):
    """Reject stale/missing exported prerequisites and accounting after compilation."""
    result = compile_ranking(nodes, links, view_blocks, logical_order, rank_review)
    expected = {(e["source"], e["target"]) for e in result["logical_order"]}
    actual = {(e["source"], e["target"]) for e in logical_order}
    _require(actual == expected, f"logical_order: missing reviewed prerequisites {sorted(expected - actual)}")
    _require(rank_accounting == result["rank_accounting"], "rank_accounting: missing or stale derived ranks")
    return result
