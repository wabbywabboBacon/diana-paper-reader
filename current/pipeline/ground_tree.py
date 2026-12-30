"""Compile one reviewed 03A inventory into two indexes outside the accepted revision."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from pipeline import common, ground_axes, ground_binding
else:
    from . import common, ground_axes, ground_binding


VERSION = "diana.ground-tree/v1"
TAGS = ("Concept", "Quantity", "Method")
TREE = "paper.ground.tree.json"
READING = "paper.ground.reading.json"
READ_FIELDS = ("explanation", "example", "why")


def _text(value, where):
    if not isinstance(value, str) or not value.strip() or value.strip().casefold() in {
        "unknown", "pending", "todo", "tbd", "?", "...", "n/a"
    }:
        raise ValueError(f"{where}: missing or unfinished text")
    return value


def _fields(obj, required, optional, where):
    if not isinstance(obj, dict):
        raise ValueError(f"{where}: expected object")
    missing = set(required) - obj.keys()
    extra = obj.keys() - set(required) - set(optional)
    if missing or extra:
        raise ValueError(f"{where}: missing {sorted(missing)}, unexpected {sorted(extra)}")


def starter(binding, originals):
    return {"format": VERSION, "binding_sha256": common.digest(binding),
            "entries": {key: {"tag": "", "topic": "", "links": [],
                              "reading": dict.fromkeys(READ_FIELDS, "")}
                        for key in sorted(originals)}}


def _entry(key, row, paper, binding):
    required = {"tag", "topic", "links"}
    if paper is None:
        required.update(("name", "definition", "basis"))
    _fields(row, required, ("reading", "aliases", "operation", "reuse", "external", "paths",
                            "definition_roles"), key)
    if row["tag"] not in TAGS:
        raise ValueError(f"{key}: choose a Tag from {TAGS}")
    node = {"id": key, "tag": row["tag"], "topic": _text(row["topic"], key + ".topic"),
            "original": paper is not None}
    if paper is None:
        for field in ("name", "definition", "basis"):
            node[field] = _text(row[field], f"{key}.{field}")
    else:
        # Keep the accepted record authoritative. Its text is used only in memory for indexing.
        node.update(name=paper["name"], definition=paper["definition"],
                    record_sha256=paper["record_sha256"], provenance=paper["provenance"])
    aliases = row.get("aliases", [])
    if not isinstance(aliases, list):
        raise ValueError(f"{key}: aliases must be a list")
    node["aliases"] = sorted({_text(a, key + ".alias") for a in aliases})
    if "paths" in row:
        if not isinstance(row["paths"], list):
            raise ValueError(f"{key}: paths must be a list")
        for path in row["paths"]:
            _fields(path, ("vocabulary", "version", "id", "path"), (), key + ".paths")
            for field, value in path.items():
                _text(value, f"{key}.paths.{field}")
        node["paths"] = row["paths"]
    if "external" in row:
        # An out-of-scope evidence pointer never becomes a synthetic dependency.
        if not isinstance(row["external"], dict) or not paper:
            raise ValueError(f"{key}: external requires paper block IDs and reasons")
        excluded = set(binding["scope"]["excluded_block_ids"])
        for block, reason in row["external"].items():
            if block not in excluded:
                raise ValueError(f"{key}: external block {block} is not outside the selected scope")
            _text(reason, f"{key}.external.{block}")
        node["external"] = row["external"]
    if "operation" in row:
        op = row["operation"]
        _fields(op, ("inputs", "action", "output"), ("formula", "units", "condition"), key + ".operation")
        for field in op.keys() - {"inputs"}:
            _text(op[field], f"{key}.operation.{field}")
        if not isinstance(op["inputs"], list) or any(not isinstance(x, str) for x in op["inputs"]):
            raise ValueError(f"{key}: operation inputs must be a list of Ground IDs")
        node["operation"] = op
    if "definition_roles" in row:
        roles = row["definition_roles"]
        if not isinstance(roles, dict) or any(
                not isinstance(target, str) or role not in ("class", "feature")
                for target, role in roles.items()):
            raise ValueError(f"{key}: definition_roles must map Ground IDs to class or feature")
        node["definition_roles"] = roles
    if not isinstance(row["links"], list) or not isinstance(row.get("reuse", {}), dict):
        raise ValueError(f"{key}: expected links list and optional reuse object")
    return node


def _link(source, link, original, entries):
    if not isinstance(link, list) or len(link) not in (5, 6):
        raise ValueError(f"{source}: expected [target, type, scope, basis, reason, optional condition]")
    target, kind, scope, basis, reason = link[:5]
    where = f"{source} -> {target}"
    if not isinstance(target, str) or target not in entries or target == source:
        raise ValueError(f"{where}: missing target or self-link")
    if kind not in ("prerequisite", "related") or scope not in ("local", "general"):
        raise ValueError(f"{where}: invalid relationship or scope")
    if basis not in ("paper", "background") or (not original and basis == "paper"):
        raise ValueError(f"{where}: invalid basis for source")
    edge = dict(source=source, target=target, type=kind, scope=scope, basis=basis,
                reason=_text(reason, where + ".reason"))
    if len(link) == 6:
        edge["condition"] = _text(link[5], where + ".condition")
    return edge


def resolve(binding, originals, draft):
    """Resolve typed references and collect every missing column in one review packet."""
    _fields(draft, ("format", "binding_sha256", "entries"), (), "draft")
    if draft["format"] != VERSION or draft["binding_sha256"] != common.digest(binding):
        raise ValueError("stale tree draft: prepare against the current Ground revision and scope")
    rows = draft["entries"]
    if not isinstance(rows, dict):
        raise ValueError("entries must be keyed by Ground ID")
    errors, nodes, edges, gaps = [], {}, [], []
    if missing := originals.keys() - rows.keys():
        errors.append(f"missing original Grounds {sorted(missing)}")
    outgoing = {k: {} for k in rows}
    incoming = {k: {} for k in rows}
    identities = {}
    for key, row in sorted(rows.items()):
        try:
            _text(key, "Ground ID")
            node = nodes[key] = _entry(key, row, originals.get(key), binding)
            identity = tuple(" ".join(node[k].casefold().split()) for k in ("name", "definition"))
            existing = identities.setdefault(identity, key)
            if existing != key and (key not in originals or existing not in originals):
                errors.append(f"{key}: duplicate Ground {existing}, reuse the same ID")
            # Keep the scientific node available for column suggestions while writing the reading.
            read = row.get("reading")
            _fields(read, READ_FIELDS, (), key + ".reading")
            for field in READ_FIELDS:
                _text(read[field], f"{key}.reading.{field}")
        except ValueError as exc:
            errors.append(str(exc))
        if not isinstance(row, dict) or not isinstance(row.get("links"), list):
            continue
        for link in row["links"]:
            try:
                edge = _link(key, link, key in originals, rows)
                target = edge["target"]
                if target in outgoing[key]:
                    raise ValueError(f"{key} -> {target}: duplicate target")
                outgoing[key][target] = incoming[target][key] = edge
                edges.append(edge)
            except ValueError as exc:
                errors.append(str(exc))
    for key, node in nodes.items():
        columns = node["columns"] = {tag: [] for tag in TAGS}
        for target in sorted(outgoing[key]):
            if target in nodes:
                columns[nodes[target]["tag"]].append({"target": target})
        for source, reason in sorted(rows[key].get("reuse", {}).items()):
            if source not in incoming[key] or source in outgoing[key]:
                errors.append(f"{key}: reuse needs a distinct incoming link from {source}")
                continue
            try:
                _text(reason, f"{key}.reuse.{source}")
            except ValueError as exc:
                errors.append(str(exc))
                continue
            if source in nodes:
                columns[nodes[source]["tag"]].append({"target": source, "via": "incoming", "reason": reason})
        # The formula can mention intermediates owned by a linked definition.
        # Only reviewed links contribute to columns, reachability and learning rank.
        for target in node.get("operation", {}).get("inputs", []):
            if target not in nodes or target == key:
                errors.append(f"{key}: unknown or self-referential operation input {target}")
        if "definition_roles" in node:  # Legacy drafts carry links alone.
            selected = set(node["definition_roles"])
            direct = {target for target, edge in outgoing[key].items()
                      if edge["type"] == "prerequisite"}
            if selected != direct:
                errors.append(f"{key}: definition_roles must match direct prerequisites, "
                              f"missing roles {sorted(direct - selected)}, "
                              f"missing prerequisite links {sorted(selected - direct)}")
        if key in originals:
            for tag, selections in columns.items():
                if not selections:
                    candidates = [s for s in sorted(incoming[key]) if s in nodes and nodes[s]["tag"] == tag]
                    gaps.append({"id": key, "column": tag, "incoming": candidates})
    return nodes, sorted(edges, key=lambda e: (e["source"], e["target"])), errors, gaps


def _model_vectors(nodes, setup):
    """Use the existing offline Ground model. Embed only names and definitions."""
    model_id = _text(setup.get("model"), "model")
    revision = _text(setup.get("revision"), "revision")
    cache = _text(setup.get("cache_folder"), "cache_folder")
    os.environ["HF_HUB_OFFLINE"] = os.environ["TRANSFORMERS_OFFLINE"] = "1"
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(model_id, revision=revision, cache_folder=cache,
                                device="cpu", local_files_only=True)
    ids = sorted(nodes)
    texts = [nodes[k]["name"] + ". " + nodes[k]["definition"] for k in ids]
    values = model.encode(texts, batch_size=32, show_progress_bar=False, normalize_embeddings=True)
    return dict(zip(ids, values.tolist()))


def vectors_for(nodes, work, setup_file, *, verify=False):
    """Cache a reproducible snapshot. Validation can run without loading the model."""
    cache = work / "vectors.json"
    text_hash = common.digest({k: [v["name"], v["definition"]] for k, v in nodes.items()})
    previous = common.load(cache) if cache.is_file() else None
    if setup_file:
        setup = common.load(setup_file)
        info = {k: setup[k] for k in ("model", "revision")}
    elif verify and previous:
        info = previous["encoder"]
    else:
        raise ValueError("provide the pinned Ground --model-setup or explicitly select --lexical")
    if previous and previous["text_sha256"] == text_hash and previous["encoder"] == info:
        vectors = previous["vectors"]
        if common.digest(vectors) != previous["vectors_sha256"]:
            raise ValueError("corrupt vector cache")
    else:
        if verify:
            raise ValueError("missing or stale vector cache")
        vectors = _model_vectors(nodes, setup) if nodes else {}
        common.write(cache, {"text_sha256": text_hash, "encoder": info, "vectors": vectors,
                             "vectors_sha256": common.digest(vectors)})
    return vectors, {**info, "vectors_sha256": common.digest(vectors)}


def artifacts(binding, draft, nodes, edges, vectors=None, encoder=None):
    axes = ground_axes.build_axes(nodes, edges, vectors)
    science = {}
    reading = {}
    for key, node in nodes.items():
        item = dict(node)
        if item["original"]:
            item["definition_sha256"] = common.digest(item["definition"])
            del item["definition"]  # Link to the exact accepted record, never shadow its definition.
        science[key] = item
        reading[key] = {**draft["entries"][key]["reading"], "example_kind": "illustration",
                        "identity_sha256": common.digest(item)}
    tree = {"format": VERSION, "binding_sha256": common.digest(binding), "nodes": science,
            "edges": edges, "axes": axes, "encoder": encoder or {"model": "lexical_tf_idf"}}
    report = {"status": "PASS", "originals": sum(n["original"] for n in nodes.values()),
              "supplements": sum(not n["original"] for n in nodes.values()),
              "edges": len(edges), "topics": len(axes["topics"]), "reading": len(reading),
              "reused": sum(len(v.get("reuse", {})) for v in draft["entries"].values()),
              "external": sum(len(v.get("external", {})) for v in nodes.values()),
              "scope": binding["scope"]["mode"], "missing_columns": [], "errors": []}
    files = {TREE: tree, READING: {"format": VERSION, "tree_sha256": common.digest(tree),
                                  "entries": reading}, "validation.json": report}
    files["manifest.json"] = {"format": VERSION, "binding": binding, "draft_sha256": common.digest(draft),
                              "files": {k: common.digest(v) for k, v in files.items()}}
    return files


def publish(directory, files):
    if directory.exists():
        raise ValueError(f"choose a new output directory, already exists: {directory}")
    directory.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory.parent) as temp:
        stage = Path(temp) / "finished"
        for name, blob in files.items():
            common.write(stage / name, blob)
        stage.rename(directory)


def execute(args):
    source = args.run or args.delivery
    binding, originals = ground_binding.load_inventory(source, run=bool(args.run))
    if args.action == "prepare":
        publish(args.work, {"inventory.json": {"binding": binding, "originals": originals},
                            "decisions.json": starter(binding, originals)})
        return {"work": str(args.work), "originals": len(originals), "revision": binding["revision"]}
    if common.load(args.work / "inventory.json") != {"binding": binding, "originals": originals}:
        raise ValueError("stale or modified inventory: prepare a new work directory from this source")
    draft = common.load(args.work / "decisions.json")
    nodes, edges, errors, gaps = resolve(binding, originals, draft)
    if errors or gaps:
        return {"status": "REPAIR", "errors": errors, "missing_columns": gaps}
    ground_axes.check_graph(nodes, edges)
    if args.action == "inspect":
        return {"status": "READY", "entries": len(nodes), "links": len(edges)}
    verify = args.action == "validate"
    if args.lexical:
        vectors, encoder = None, None
    else:
        vectors, encoder = vectors_for(nodes, args.work, args.model_setup, verify=verify)
    files = artifacts(binding, draft, nodes, edges, vectors, encoder)
    if verify:
        for name, expected in files.items():
            if common.file_hash(args.out / name) != common.digest(expected):
                raise ValueError(f"stale or modified tree output: {name}")
    else:
        publish(args.out, files)
    return {**files["validation.json"], "tree_sha256": files["manifest.json"]["files"][TREE],
            "directory": str(args.out)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("prepare", "inspect", "compile", "validate"):
        cli = sub.add_parser(action)
        which = cli.add_mutually_exclusive_group(required=True)
        which.add_argument("--run", type=Path)
        which.add_argument("--delivery", type=Path)
        cli.add_argument("--work", type=Path, required=True)
        if action in ("compile", "validate"):
            cli.add_argument("--out", type=Path, required=True)
            config = cli.add_mutually_exclusive_group()
            config.add_argument("--model-setup", type=Path)
            config.add_argument("--lexical", action="store_true", help="explicit offline lexical alternative")
    try:
        result = execute(parser.parse_args(argv))
    except (ValueError, TypeError, KeyError, ImportError, OSError, RuntimeError) as exc:
        result = {"status": "FAIL", "error": str(exc)}
    failed = result.get("status") in ("FAIL", "REPAIR")
    print(json.dumps(result, ensure_ascii=False, indent=2), file=sys.stderr if failed else sys.stdout)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
