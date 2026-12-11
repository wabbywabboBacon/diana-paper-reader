"""Compact authoring interface for Diana's Stage-02 forest engine (stdlib)."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

import diana_forest as engine


AUTO_KINDS = {"reference", "bibliography_entry"}
AUTO_REASON = "Bibliographic entry; no scientific assertion extracted."
ROLES = {
    "research": {"background_fact", "hypothesis", "method", "result", "interpretation", "discussion"},
    "review": {"evidence", "hypothesis", "method", "interpretation", "discussion"},
}


def require(condition, message):
    if not condition:
        raise engine.ForestError(message)


def object_keys(value, allowed, where):
    require(isinstance(value, dict), f"{where}: expected an object")
    require(not set(value) - set(allowed), f"{where}: unknown fields {sorted(set(value) - set(allowed))}")


def load_source(path):
    source = engine._read_json(path, "source map")
    errors = engine._source_errors(source)
    require(not errors, "source map: " + "; ".join(errors))
    return source, engine._sha256(path)


def is_furniture(source, block):
    if block["kind"] in AUTO_KINDS:
        return True
    section = next((s for s in source["sections"] if s["id"] == block["section_id"]), {})
    if section.get("title", "").strip().casefold() not in {"references", "bibliography"}:
        return False
    if block["kind"] != "paragraph" or any(block.get(f) for f in ("uncertainty", "citations", "figure_refs", "table_refs", "supplement_refs")):
        return False
    normalized = " ".join(block["text"].split())
    return bool(normalized) and any(isinstance(r.get("raw"), str) and " ".join(r["raw"].split()) == normalized for r in source["references"])


def prepare(source_path, workdir, max_chars):
    source, digest = load_source(source_path)
    require(max_chars > 0, "--max-chars must be positive")
    require(not workdir.exists() or not any(workdir.iterdir()), "prepare needs a new or empty work directory")
    blocks = sorted(source["blocks"], key=lambda b: (b["order"], b["id"]))
    batches, current, current_key, size, auto_zero = [], [], None, 0, []
    for block in blocks:
        if is_furniture(source, block):
            auto_zero.append({"block_id": block["id"], "zero": AUTO_REASON})
            continue
        context = engine._source_context(source, block["id"])
        key = (context["section_id"], context["heading"])
        entry = {"block_id": block["id"], "kind": block["kind"], "text": block["text"], "context": context, "pages": block["pages"]}
        for field in ("citations", "figure_refs", "table_refs", "supplement_refs", "uncertainty"):
            if block.get(field):
                entry[field] = block[field]
        entry_size = len(json.dumps(entry, ensure_ascii=False))
        if current and (key != current_key or size + entry_size > max_chars):
            batches.append(current)
            current, size = [], 0
        current.append(entry)
        current_key, size = key, size + entry_size
    if current:
        batches.append(current)
    files = []
    for index, batch in enumerate(batches, 1):
        name = f"batch-{index:03d}.json"
        engine._write_json(workdir / name, {"source_sha256": digest, "blocks": batch})
        files.append(name)
    engine._write_json(workdir / "manifest.json", {"source_sha256": digest, "batches": files, "auto_zero": auto_zero})
    print(f"Prepared {len(batches)} batches; {len(auto_zero)} explicit bibliography blocks accounted for. A single long block remains intact.")
    return 0


def expand(source, digest, fragment_paths, paper_type, manifest_path=None):
    source_blocks = {b["id"]: b for b in source["blocks"]}
    claims, entries, reviewed = [], [], set()
    sequence = 0

    def claim(value, where):
        nonlocal sequence
        object_keys(value, {"natural", "role", "status", "evidence", "children"}, where)
        require(isinstance(value.get("natural"), str) and value["natural"].strip(), f"{where}: natural must be nonempty text")
        require(isinstance(value.get("role"), str) and value["role"] in ROLES[paper_type], f"{where}: invalid {paper_type} role")
        require(isinstance(value.get("status", "claim"), str) and value.get("status", "claim") in {"claim", "tentative"}, f"{where}: invalid status")
        evidence = value.get("evidence")
        require(isinstance(evidence, list) and evidence, f"{where}: explicit nonempty evidence is required")
        locators = []
        for index, locator in enumerate(evidence):
            location = f"{where}.evidence[{index}]"
            object_keys(locator, {"block_id", "pages", "cite", "figures", "tables", "equations"}, location)
            block_id = locator.get("block_id")
            require(isinstance(block_id, str) and block_id in source_blocks, f"{location}: unknown block_id")
            block = source_blocks[block_id]
            expanded = {"block_id": block_id, "section_id": block["section_id"], "pages": locator.get("pages", block["pages"])}
            for field in ("cite", "figures", "tables", "equations"):
                expanded[field] = locator.get(field, [])
                require(isinstance(expanded[field], list) and all(isinstance(v, str) for v in expanded[field]), f"{location}.{field}: expected string array")
            require(isinstance(expanded["pages"], list) and expanded["pages"] and all(isinstance(p, int) and not isinstance(p, bool) for p in expanded["pages"]), f"{location}.pages: expected nonempty integer array")
            locators.append(expanded)
        children = value.get("children", [])
        require(isinstance(children, list), f"{where}.children: expected array")
        sequence += 1
        result = {"id": f"draft-{sequence}", "natural": value["natural"], "role": value["role"], "status": value.get("status", "claim"), "evidence": locators, "children": []}
        result["children"] = [claim(child, f"{where}.children[{i}]") for i, child in enumerate(children)]
        return result

    def add_block(value, where):
        object_keys(value, {"block_id", "roots", "zero"}, where)
        block_id = value.get("block_id")
        require(isinstance(block_id, str) and block_id in source_blocks, f"{where}: unknown block_id")
        require(block_id not in reviewed, f"{where}: duplicate block {block_id}")
        roots = value.get("roots", [])
        require(isinstance(roots, list), f"{where}.roots: expected array")
        zero = value.get("zero")
        require((bool(roots) and zero is None) or (not roots and isinstance(zero, str) and bool(zero.strip())), f"{where}: provide roots OR a nonempty zero reason")
        expanded_roots = [claim(root, f"{where}.roots[{i}]") for i, root in enumerate(roots)]
        for root in expanded_roots:
            require(any(e["block_id"] == block_id for e in root["evidence"]), f"{where}: each root must explicitly cite its own block")
        claims.extend(expanded_roots)
        entries.append({"block_id": block_id, "context": engine._source_context(source, block_id), "root_ids": [r["id"] for r in expanded_roots], "zero_claim_reason": zero})
        reviewed.add(block_id)

    for path in fragment_paths:
        fragment = engine._read_json(path, "compact fragment")
        object_keys(fragment, {"source_sha256", "blocks"}, str(path))
        require(fragment.get("source_sha256") == digest, f"{path}: source_sha256 mismatch")
        require(isinstance(fragment.get("blocks"), list), f"{path}: blocks must be an array")
        for i, block in enumerate(fragment["blocks"]):
            add_block(block, f"{path}.blocks[{i}]")
    if manifest_path:
        manifest = engine._read_json(manifest_path, "manifest")
        require(isinstance(manifest, dict) and manifest.get("source_sha256") == digest, "manifest: source_sha256 mismatch")
        auto_zero = manifest.get("auto_zero")
        require(isinstance(auto_zero, list), "manifest: auto_zero must be an array")
        for i, block in enumerate(auto_zero):
            require(isinstance(block, dict) and isinstance(block.get("block_id"), str), "manifest: invalid auto_zero entry")
            block_id = block["block_id"]
            require(block_id in source_blocks and is_furniture(source, source_blocks[block_id]), f"manifest: {block_id} is not proven bibliography furniture")
            if block_id not in reviewed:
                add_block({"block_id": block_id, "zero": AUTO_REASON}, f"manifest.auto_zero[{i}]")
    return {"claims": claims, "source_blocks": entries}


def integrate(source_path, output, fragments, paper_type, manifest=None, force=False):
    inputs = [source_path, *fragments] + ([manifest] if manifest else [])
    require(all(output.resolve() != path.resolve() for path in inputs), "output must not overwrite an input")
    require(force or not output.exists(), "output exists; choose a new path or use --force")
    source, digest = load_source(source_path)
    expanded = expand(source, digest, fragments, paper_type, manifest)
    with tempfile.TemporaryDirectory(prefix="diana-compact-") as directory:
        temp = Path(directory)
        draft, candidate = temp / "expanded.json", temp / "candidate.json"
        engine._write_json(draft, expanded)
        with contextlib.redirect_stdout(io.StringIO()):
            result = engine.integrate(source_path, candidate, [draft])
        require(result == 0, "forest integration failed")
        errors = engine.validate_paths(source_path, candidate)
        require(not errors, "validation failed; output untouched:\n" + "\n".join(errors))
        # Recheck before writing: a failed integration never changes the destination.
        require(force or not output.exists(), "output appeared during integration; use a new path")
        engine._write_json(output, engine._read_json(candidate, "validated forest"))
    print(f"PASS: wrote validated forest to {output}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_parser = commands.add_parser("prepare", help="create source batches and a manifest")
    prepare_parser.add_argument("source", type=Path)
    prepare_parser.add_argument("workdir", type=Path)
    prepare_parser.add_argument("--max-chars", type=int, default=12000)
    integration = commands.add_parser("integrate", help="expand compact drafts and publish only after validation")
    integration.add_argument("source", type=Path)
    integration.add_argument("output", type=Path)
    integration.add_argument("fragments", nargs="+", type=Path)
    integration.add_argument("--paper-type", choices=sorted(ROLES), required=True)
    integration.add_argument("--manifest", type=Path)
    integration.add_argument("--force", action="store_true")
    validation = commands.add_parser("validate")
    validation.add_argument("source", type=Path)
    validation.add_argument("forest", type=Path)
    statistics = commands.add_parser("stats")
    statistics.add_argument("forest", type=Path)
    statistics.add_argument("--source", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            return prepare(args.source, args.workdir, args.max_chars)
        if args.command == "integrate":
            return integrate(args.source, args.output, args.fragments, args.paper_type, args.manifest, args.force)
        if args.command == "validate":
            return engine.validate_command(args.source, args.forest, None)
        return engine.stats(args.forest, args.source)
    except (engine.ForestError, OSError, RecursionError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
