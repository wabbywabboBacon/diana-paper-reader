"""Build both indexes for one reviewed, applicable set of Ground relationships.

The caller owns identity, scope selection, evidence and column review. Stored
edges point from a dependent to its input. Clustering uses only the reviewed
topic, name and definition vectors, and neighborhoods. It conveys proximity,
never a scientific subtype or a new prerequisite.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from graphlib import CycleError, TopologicalSorter
import heapq
from itertools import combinations
import math
from operator import mul
import re
import unicodedata


def _reachable(starts, outgoing):
    seen = set(starts)
    pending = list(starts)
    while pending:
        for target in outgoing[pending.pop()]:
            if target not in seen:
                seen.add(target)
                pending.append(target)
    return seen


def _dependencies(originals, outgoing, reverse, nodes):
    all_links = {key: row["prerequisite"] | row["related"] for key, row in outgoing.items()}
    # A reviewed incoming selection makes the supplier discoverable without
    # turning its dependency around or adding it to the required path.
    for key, node in nodes.items():
        for selections in node.get("columns", {}).values():
            for item in selections:
                if item.get("via") == "incoming":
                    source = item["target"]
                    if key not in outgoing[source]["prerequisite"] | outgoing[source]["related"]:
                        raise ValueError(f"{key}: missing incoming relationship from {source}")
                    all_links[key].add(source)
    missing = set(outgoing) - _reachable(originals, all_links)
    if missing:
        raise ValueError(f"unreachable Ground supplements: {sorted(missing)}")

    inputs = {key: sorted(row["prerequisite"]) for key, row in outgoing.items()}
    required = _reachable(originals, inputs)
    ranks = {}
    try:
        for key in TopologicalSorter(inputs).static_order():
            ranks[key] = 1 + max((ranks[dep] for dep in inputs[key]), default=0)
    except CycleError as exc:
        # graphlib reports learning direction. Show the stored edges for repair.
        cycle = " -> ".join(reversed(exc.args[1]))
        raise ValueError(f"Ground prerequisite cycle: {cycle}") from exc

    order = sorted(required, key=lambda key: (ranks[key], key))
    return {
        "prerequisites": inputs,
        "reverse": {key: {kind: sorted(ids) for kind, ids in row.items()}
                    for key, row in reverse.items()},
        "ranks": ranks,
        "required": order,
        "learning_roots": [key for key in order if ranks[key] == 1],
        "related_only": sorted(set(inputs) - required),
    }


def _idf(total, count):
    return 1.0 + math.log((1.0 + total) / (1.0 + count))


def _lexical_vectors(nodes):
    """Offline fallback. Character trigrams also work without word boundaries."""
    counts = {}
    frequency = Counter()
    for key, node in nodes.items():
        text = unicodedata.normalize("NFKC", node["name"] + ". " + node["definition"])
        text = "  " + re.sub(r"\s+", " ", text.casefold()).strip() + "  "
        counts[key] = Counter(text[i:i + 3] for i in range(len(text) - 2))
        frequency.update(counts[key].keys())
    result = {}
    for key, row in counts.items():
        values = {t: n * _idf(len(nodes), frequency[t]) for t, n in row.items()}
        norm = math.hypot(*values.values())
        result[key] = {t: v / norm for t, v in values.items()}
    return result


def _vector_cosine(nodes, vectors):
    if vectors is None:
        sparse = _lexical_vectors(nodes)

        def cosine(a, b):
            x, y = sparse[a], sparse[b]
            if len(y) < len(x):
                x, y = y, x
            return math.fsum(v * y.get(t, 0.0) for t, v in x.items())

        return cosine, {"vector_source": "lexical_tf_idf", "features": "character_trigrams"}

    if not isinstance(vectors, dict) or set(vectors) != set(nodes):
        raise ValueError("Ground vectors must cover exactly the selected IDs")
    unit = {}
    dimension = None
    for key in sorted(nodes):
        row = vectors[key]
        if not isinstance(row, list) or not row or any(type(v) not in (float, int) for v in row):
            raise ValueError(f"{key}: expected a nonempty numeric vector")
        if dimension is None:
            dimension = len(row)
        if len(row) != dimension:
            raise ValueError(f"{key}: inconsistent vector dimension")
        try:
            norm = math.hypot(*row)
        except OverflowError as exc:
            raise ValueError(f"{key}: vector magnitude out of range") from exc
        if not math.isfinite(norm) or not norm:
            raise ValueError(f"{key}: vector must be finite and nonzero")
        unit[key] = [v / norm for v in row]
    return (lambda a, b: math.fsum(map(mul, unit[a], unit[b]))), {
        "vector_source": "provided", "dimension": dimension,
    }


def _neighborhood_jaccard(outgoing, reverse):
    features = {}
    for key, row in outgoing.items():
        features[key] = (
            {("up", v) for v in row["prerequisite"]}
            | {("down", v) for v in reverse[key]["prerequisite"]}
            | {("assoc", v) for v in row["related"] | reverse[key]["related"]}
        )
    freq = Counter(t for row in features.values() for t in row)
    weights = {t: (0.5 if t[0] == "assoc" else 1.0) * _idf(len(features), n)
               for t, n in freq.items()}
    totals = {key: math.fsum(weights[t] for t in row) for key, row in features.items()}

    def jaccard(a, b):
        shared = math.fsum(weights[t] for t in features[a] & features[b])
        return shared / (totals[a] + totals[b] - shared) if shared else 0.0

    return jaccard


def _cluster(members, distance):
    """Average-link HAC. Sorted leaf IDs and then merge serials break ties."""
    trees = dict(enumerate(sorted(members)))
    sizes = {i: 1 for i in trees}
    distances = {(i, j): distance(trees[i], trees[j]) for i, j in combinations(trees, 2)}
    heap = [(d, i, j) for (i, j), d in distances.items()]
    heapq.heapify(heap)
    serial = len(trees)
    while len(trees) > 1:
        d, left, right = heapq.heappop(heap)
        if left not in trees or right not in trees:
            continue
        children = [trees.pop(left), trees.pop(right)]
        n, m = sizes.pop(left), sizes.pop(right)
        del distances[left, right]
        for k in trees:
            x = distances.pop((min(k, left), max(k, left)))
            y = distances.pop((min(k, right), max(k, right)))
            # Weight by leaf counts so each pair contributes equally.
            value = x + (y - x) * (m / (n + m))
            distances[k, serial] = value
            heapq.heappush(heap, (value, k, serial))
        trees[serial] = {"distance": round(d, 5), "children": children}
        sizes[serial] = n + m
        serial += 1
    return next(iter(trees.values()))


def _graph(nodes, edges):
    if not isinstance(nodes, dict) or any(
            not isinstance(k, str) or not k.strip() for k in nodes):
        raise ValueError("expected a Ground ID map")
    groups = defaultdict(list)
    originals = set()
    for key in sorted(nodes):
        node = nodes[key]
        if (not isinstance(node, dict) or type(node.get("original")) is not bool
                or node.get("tag") not in ("Concept", "Quantity", "Method")
                or any(not isinstance(node.get(f), str) or not node[f].strip()
                       for f in ("name", "definition", "topic"))):
            raise ValueError(f"{key}: invalid Ground node, tag, topic, name, definition or origin")
        groups[node["topic"]].append(key)
        if node["original"]:
            originals.add(key)

    outgoing = {k: {"prerequisite": set(), "related": set()} for k in sorted(nodes)}
    reverse = {k: {"prerequisite": set(), "related": set()} for k in outgoing}
    if not isinstance(edges, list):
        raise ValueError("expected a list of Ground relationships")
    for i, edge in enumerate(edges):
        if not isinstance(edge, dict):
            raise ValueError(f"invalid Ground edge {i}")
        a, b, kind = edge.get("source"), edge.get("target"), edge.get("type")
        if not all(isinstance(k, str) and k in nodes for k in (a, b)):
            raise ValueError(f"Ground edge {i}: unknown endpoint {a} -> {b}")
        if kind not in ("prerequisite", "related") or edge.get("scope") not in ("general", "local"):
            raise ValueError(f"Ground edge {a} -> {b}: invalid type or scope")
        outgoing[a][kind].add(b)
        reverse[b][kind].add(a)

    return _dependencies(originals, outgoing, reverse, nodes), groups, outgoing, reverse


def check_graph(nodes, edges):
    """Check graph constraints before starting the local encoder."""
    return _graph(nodes, edges)[0]


def build_axes(nodes, edges, vectors=None):
    """Return JSON-ready indexes. Supplied vectors encode name + definition.

    All nodes get a rank, including optional subgraphs. Only 'required' and its
    rank-one subset 'learning_roots' describe mandatory study for this paper.
    Reverse lookup indexes source IDs. Edge reasons and local conditions remain
    on the caller's original records.
    """
    result, groups, outgoing, reverse = _graph(nodes, edges)
    cosine, metadata = _vector_cosine(nodes, vectors)
    jaccard = _neighborhood_jaccard(outgoing, reverse)

    def distance(a, b):
        return max(0.0, 1.0 - (0.75 * cosine(a, b) + 0.25 * jaccard(a, b)))

    result["similarity"] = {
        **metadata, "linkage": "average", "cosine_weight": 0.75,
        "neighborhood_weight": 0.25, "neighborhood": "directed_idf_jaccard",
        "related_weight": 0.5,
    }
    result["topics"] = {topic: _cluster(groups[topic], distance) for topic in sorted(groups)}
    return result
