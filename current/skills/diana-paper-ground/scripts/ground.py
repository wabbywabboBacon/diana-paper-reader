"""Embedding candidate generation and declaration-driven Ground compilation.

Similarity is exposed as a review aid only.  This module never merges local
meanings or invents definitions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def load(path: Path) -> Any:
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle)


def dump(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def file_hash(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stable_hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def fail(message: str) -> None:
    raise ValueError(message)


def local_entries(local: dict[str, Any]) -> list[dict[str, Any]]:
    entries = local.get("entries")
    if not isinstance(entries, list):
        fail("local JSON entries must be an array")
    seen: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("entry_id"), str):
            fail("each local entry must have a qualified entry_id")
        if entry["entry_id"] in seen:
            fail(f"duplicate local entry id: {entry['entry_id']}")
        seen.add(entry["entry_id"])
    return entries


def context_text(entry: dict[str, Any]) -> str:
    return "\n".join((entry.get("label", ""), entry.get("meaning", ""),
                     json.dumps(entry.get("context", {}), ensure_ascii=False, sort_keys=True, separators=(",", ":"))))


def embed(args: argparse.Namespace) -> None:
    local_path, setup_path, out_dir = Path(args.local_json), Path(args.model_setup), Path(args.out_dir)
    if out_dir.exists():
        fail(f"output directory already exists: {out_dir}")
    local, setup = load(local_path), load(setup_path)
    entries = local_entries(local)
    top_k = int(args.top_k)
    if top_k < 1:
        fail("--top-k must be positive")
    name, revision = setup.get("model"), setup.get("revision")
    if not isinstance(name, str) or not isinstance(revision, str):
        fail("model setup requires model and pinned revision")
    cache_folder = setup.get("cache_folder")
    device = setup.get("device", "cpu")
    if not isinstance(cache_folder, str):
        fail("model setup requires cache_folder")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    try:
        import numpy as np
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        fail(f"embedding environment requires sentence-transformers and numpy: {exc}")
    out_dir.mkdir(parents=True)
    if not entries:
        vector_path = out_dir / "vectors.npy"
        vectors = np.empty((0, 0), dtype=np.float32)
        np.save(vector_path, vectors)
        metadata = {"format": "diana-ground-embeddings/v1", "created_utc": utc(), "model": name,
                    "revision": revision, "device": device, "cache_folder": cache_folder, "top_k": top_k,
                    "local_json_sha256": file_hash(local_path), "model_setup_sha256": file_hash(setup_path),
                    "source_sha256": local.get("source_sha256"), "forest_sha256": local.get("forest_sha256"),
                    "vector_shape": [0, 0], "vector_sha256": file_hash(vector_path), "entries": []}
        dump(out_dir / "metadata.json", metadata)
        dump(out_dir / "candidates.json", {"format": "diana-ground-candidates/v1",
                                            "metadata_sha256": file_hash(out_dir / "metadata.json"),
                                            "neighbours": {}, "exact_label_candidates": {}})
        print("embedded 0 local meaning(s)")
        return
    try:
        model = SentenceTransformer(name, revision=revision, cache_folder=cache_folder,
                                    device=device, model_kwargs={"local_files_only": True})
    except TypeError:
        # Older Sentence Transformers versions pass local_files_only directly.
        model = SentenceTransformer(name, revision=revision, cache_folder=cache_folder,
                                    device=device, local_files_only=True)
    texts = [context_text(entry) for entry in entries]
    vectors = model.encode(texts, convert_to_numpy=True, normalize_embeddings=False,
                           show_progress_bar=False, batch_size=32)
    vectors = np.asarray(vectors, dtype=np.float32)
    if vectors.ndim != 2 or vectors.shape[0] != len(entries):
        fail(f"embedding shape {vectors.shape} does not match {len(entries)} entries")
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    if np.any(norms == 0) or not np.isfinite(vectors).all():
        fail("embedding produced zero or non-finite vectors")
    vectors = vectors / norms
    vector_path = out_dir / "vectors.npy"
    np.save(vector_path, vectors)
    labels: dict[str, list[str]] = {}
    for entry in entries:
        labels.setdefault(entry["label"], []).append(entry["entry_id"])
    matrix = vectors @ vectors.T
    neighbours: dict[str, list[dict[str, Any]]] = {}
    ids = [entry["entry_id"] for entry in entries]
    for i, entry_id in enumerate(ids):
        order = sorted((j for j in range(len(ids)) if j != i), key=lambda j: (-float(matrix[i, j]), ids[j]))[:top_k]
        neighbours[entry_id] = [{"id": ids[j], "score": float(matrix[i, j])} for j in order]
    metadata = {
        "format": "diana-ground-embeddings/v1", "created_utc": utc(), "model": name, "revision": revision,
        "device": device, "cache_folder": cache_folder, "top_k": top_k,
        "local_json_sha256": file_hash(local_path), "model_setup_sha256": file_hash(setup_path),
        "source_sha256": local.get("source_sha256"), "forest_sha256": local.get("forest_sha256"),
        "vector_shape": list(vectors.shape), "vector_sha256": file_hash(vector_path),
        "entries": [{"id": e["entry_id"], "index": i, "content_sha256": hashlib.sha256(texts[i].encode()).hexdigest()}
                    for i, e in enumerate(entries)],
    }
    dump(out_dir / "metadata.json", metadata)
    dump(out_dir / "candidates.json", {"format": "diana-ground-candidates/v1", "metadata_sha256": file_hash(out_dir / "metadata.json"),
                                        "neighbours": neighbours, "exact_label_candidates": labels})
    print(f"embedded {len(entries)} local meaning(s), dimension {vectors.shape[1]}")


def calculation_refs(value: Any) -> list[str]:
    refs: list[str] = []
    if isinstance(value, dict):
        for name, child in value.items():
            if name.endswith("_ground"):
                if isinstance(child, str):
                    refs.append(child)
                elif isinstance(child, list):
                    if any(not isinstance(x, str) for x in child):
                        fail(f"{name} must contain only Ground IDs")
                    refs.extend(child)
                elif child is not None:
                    fail(f"{name} must be a Ground ID, array of IDs, or null")
            else:
                refs.extend(calculation_refs(child))
    elif isinstance(value, list):
        for child in value:
            refs.extend(calculation_refs(child))
    return refs


def compile_text_refs(value: Any, prose: str, known: set[str], owner: str) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        fail(f"{owner} must be an array of exact-text selectors")
    result: list[dict[str, Any]] = []
    for index, selector in enumerate(value):
        where = f"{owner}[{index}]"
        if not isinstance(selector, dict) or set(selector) - {"text", "ground_id", "occurrence"}:
            fail(f"{where} must contain only text, ground_id, and optional occurrence")
        word, target = selector.get("text"), selector.get("ground_id")
        if not isinstance(word, str) or not word or not isinstance(target, str) or target not in known:
            fail(f"{where} requires non-empty text and known ground_id")
        positions: list[int] = []
        cursor = 0
        while (start := prose.find(word, cursor)) >= 0:
            end = start + len(word)
            if (start == 0 or not prose[start - 1].isalnum()) and (end == len(prose) or not prose[end].isalnum()):
                positions.append(start)
            cursor = start + 1
        occurrence = selector.get("occurrence")
        if occurrence is not None and (not isinstance(occurrence, int) or isinstance(occurrence, bool) or occurrence < 1):
            fail(f"{where}.occurrence must be a positive 1-based integer")
        if not positions:
            fail(f"{where} text is absent or violates alphanumeric boundaries: {word!r}")
        if occurrence is None and len(positions) != 1:
            fail(f"{where} text is ambiguous; specify occurrence: {word!r}")
        chosen = occurrence or 1
        if chosen > len(positions):
            fail(f"{where} occurrence exceeds {len(positions)} exact matches")
        start = positions[chosen - 1]
        result.append({"text": word, "ground_id": target, "occurrence": chosen,
                       "start": start, "end": start + len(word)})
    return result


def normalize_exclusions(value: Any) -> dict[str, str]:
    if value is None:
        return {}
    if isinstance(value, dict):
        if any(not isinstance(k, str) or not isinstance(v, str) or not v.strip() for k, v in value.items()):
            fail("draft exclusions require local ID keys and non-empty reasons")
        return dict(value)
    if isinstance(value, list):
        out: dict[str, str] = {}
        for item in value:
            if not isinstance(item, dict) or not isinstance(item.get("entry_id"), str) or not isinstance(item.get("reason"), str) or not item["reason"].strip():
                fail("draft exclusions require entry_id and non-empty reason")
            if item["entry_id"] in out:
                fail(f"duplicate exclusion: {item['entry_id']}")
            out[item["entry_id"]] = item["reason"]
        return out
    fail("draft exclusions must be an object or array")


def original_texts(source_path: Path, forest_path: Path) -> tuple[dict[str, str], dict[str, str]]:
    source, forest = load(source_path), load(forest_path)
    blocks: dict[str, str] = {}
    for block in source.get("blocks", []) if isinstance(source, dict) else []:
        if isinstance(block, dict):
            bid = block.get("id", block.get("block_id"))
            text = block.get("text", block.get("paragraph", block.get("content")))
            if isinstance(bid, str) and isinstance(text, str):
                blocks[bid] = text
    claims: dict[str, str] = {}
    def walk(value: Any) -> None:
        if isinstance(value, dict):
            cid = value.get("id")
            text = value.get("natural", value.get("text"))
            if isinstance(cid, str) and isinstance(text, str) and "evidence" in value:
                claims[cid] = text
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)
    walk(forest.get("claims", forest) if isinstance(forest, dict) else forest)
    return blocks, claims


def reviewed_operand_span(local: dict[str, Any], entry: dict[str, Any],
                          mention: dict[str, Any], target: str) -> bool:
    """Recognize one exact exception recorded by the local compiler's review."""
    review = local.get("review", {})
    if (not isinstance(review, dict) or review.get("ok") is not True or
            not local.get("source_sha256") or not local.get("forest_sha256")):
        return False
    matching = []
    for block in review.get("block_counts", []):
        if block.get("block_id") != entry.get("block_id"):
            continue
        if mention.get("from") == "source" and mention.get("block_id") != block["block_id"]:
            continue
        for row in block.get("reviewed_spans", []):
            if (row.get("entry_id") == entry.get("entry_id") and
                    all(row.get(key) == mention.get(key) for key in ("from", "text", "occurrence", "start", "end"))):
                matching.append(row)
    if len(matching) != 1:
        return False
    row = matching[0]
    if (not isinstance(row.get("reason"), str) or not row["reason"].strip() or
            any(type(row.get(key)) is not int for key in ("start", "end", "occurrence")) or
            row["occurrence"] < 1):
        return False
    # Recheck the literal occurrence ordinal independently against bound text.
    pos, ordinal = 0, 0
    while True:
        start = target.find(mention["text"], pos)
        if start < 0 or start > mention["start"]:
            return False
        ordinal += 1
        if start == mention["start"]:
            return ordinal == row["occurrence"]
        pos = start + 1


def check_bound_spans(local: dict[str, Any]) -> None:
    source_path, forest_path = local.get("source_json"), local.get("forest_json")
    if not isinstance(source_path, str) or not isinstance(forest_path, str):
        fail("local JSON must preserve source_json and forest_json paths")
    source_file, forest_file = Path(source_path), Path(forest_path)
    if not source_file.exists() or not forest_file.exists():
        fail("local source_json/forest_json path is unavailable")
    if local.get("source_sha256") and file_hash(source_file) != local["source_sha256"]:
        fail("bound source JSON bytes changed since local integration")
    if local.get("forest_sha256") and file_hash(forest_file) != local["forest_sha256"]:
        fail("bound forest JSON bytes changed since local integration")
    blocks, claims = original_texts(source_file, forest_file)
    for entry in local_entries(local):
        for mention in entry.get("mentions", []):
            origin, text = mention.get("from"), mention.get("text")
            target = blocks.get(mention.get("block_id")) if origin == "source" else claims.get(origin)
            start, end = mention.get("start"), mention.get("end")
            if not isinstance(target, str) or not isinstance(text, str) or not isinstance(start, int) or not isinstance(end, int):
                fail(f"{entry['entry_id']}: malformed bound mention")
            if start < 0 or end != start + len(text) or target[start:end] != text:
                fail(f"{entry['entry_id']}: mention span no longer matches bound source")
            before = target[start - 1] if start else ""
            after = target[end] if end < len(target) else ""
            if (before.isalnum() or after.isalnum()) and not reviewed_operand_span(local, entry, mention, target):
                fail(f"{entry['entry_id']}: mention span violates alphanumeric boundary")


def all_claim_ids(local: dict[str, Any]) -> set[str]:
    result: set[str] = set()
    review = local.get("review", {})
    for report in review.get("block_counts", []) if isinstance(review, dict) else []:
        result.update(report.get("claim_ids", []))
    return result


def apply_mention_bindings(draft: dict[str, Any], by_local: dict[str, dict[str, Any]],
                          ground_by_id: dict[str, dict[str, Any]],
                          mentions: list[dict[str, Any]]) -> int:
    """Apply exact, mention-scoped target/context overrides to expanded mentions.

    These overrides deliberately do not alter resolution, guess state, reason,
    atom anchors, or definition membership.  Local definitions remain the
    default provenance; an overridden mention record is authoritative for that
    exact occurrence.
    """
    overrides = draft.get("mention_bindings", [])
    if not isinstance(overrides, list):
        fail("draft mention_bindings must be an array")

    allowed_fields = {"entry_id", "from", "text", "occurrence", "ground_ids", "binding", "context",
                      "category", "meaning", "meaning_refs", "surface_refs"}
    pending: list[tuple[int, dict[str, Any]]] = []
    claimed_mentions: set[int] = set()
    for index, override in enumerate(overrides):
        if not isinstance(override, dict):
            fail(f"mention_bindings[{index}] must be an object")
        extra = set(override) - allowed_fields
        if extra:
            fail(f"mention_bindings[{index}] has unknown field(s): " + ", ".join(sorted(extra)))
        for field in ("entry_id", "from", "text"):
            if not isinstance(override.get(field), str) or not override[field]:
                fail(f"mention_bindings[{index}] requires non-empty {field}")
        entry_id = override["entry_id"]
        if entry_id not in by_local:
            fail(f"mention_bindings[{index}] has unknown local entry {entry_id}")
        origin, text = override["from"], override["text"]
        if "occurrence" in override:
            occurrence = override["occurrence"]
            if not isinstance(occurrence, int) or isinstance(occurrence, bool) or occurrence < 1:
                fail(f"mention_bindings[{index}].occurrence must be a positive 1-based integer")
        targets = override.get("ground_ids")
        if not isinstance(targets, list) or any(not isinstance(gid, str) or gid not in ground_by_id for gid in targets):
            fail(f"mention_bindings[{index}] has unknown ground_ids")
        if len(set(targets)) != len(targets):
            fail(f"mention_bindings[{index}] contains duplicate ground_ids")
        mode = override.get("binding")
        if not isinstance(mode, str) or mode not in {"single", "collection", "local_only"}:
            fail(f"mention_bindings[{index}].binding must be single, collection, or local_only")
        if mode == "single" and len(targets) != 1:
            fail(f"single mention binding at index {index} must have exactly one Ground target")
        if mode == "collection" and not targets:
            fail(f"collection mention binding at index {index} needs Ground targets")
        if mode == "local_only" and targets:
            fail(f"local_only mention binding at index {index} must have empty ground_ids")
        if mode != "local_only" and any(field in override for field in ("category", "meaning", "meaning_refs", "surface_refs")):
            fail(f"mention_bindings[{index}] local meaning and surface fields require local_only binding")
        category = override.get("category")
        meaning = override.get("meaning")
        if category is not None and category not in {"ordinary", "compositional", "reference"}:
            fail(f"mention_bindings[{index}].category is invalid")
        if meaning is not None and (not isinstance(meaning, str) or not meaning.strip()):
            fail(f"mention_bindings[{index}].meaning must be non-empty text")
        if "meaning_refs" in override and meaning is None:
            fail(f"mention_bindings[{index}].meaning_refs require meaning")
        local_refs = (compile_text_refs(override.get("meaning_refs", []), meaning or "", set(ground_by_id),
                                        f"mention_bindings[{index}].meaning_refs") if mode == "local_only" else [])
        surface_refs = (compile_text_refs(override.get("surface_refs", []), text, set(ground_by_id),
                                          f"mention_bindings[{index}].surface_refs") if mode == "local_only" else [])
        if "context" in override and not isinstance(override["context"], dict):
            fail(f"mention_bindings[{index}].context must be an object")
        context = override.get("context", {})
        if any(not isinstance(key, str) or not key for key in context):
            fail(f"mention_bindings[{index}].context keys must be non-empty strings")
        if 'local_referent_ids' in context or 'local_binding' in context:
            referents = context.get('local_referent_ids')
            local_mode = context.get('local_binding')
            if (not isinstance(referents, list) or not referents
                    or any(not isinstance(ref, str) or ref not in by_local for ref in referents)):
                fail(f"mention_bindings[{index}].context has unknown or empty local_referent_ids")
            if len(set(referents)) != len(referents):
                fail(f"mention_bindings[{index}].context has duplicate local_referent_ids")
            if local_mode not in {'single', 'collection'} or (local_mode == 'single' and len(referents) != 1):
                fail(f"mention_bindings[{index}].context has invalid local_binding cardinality")

        matched = [i for i, mention in enumerate(mentions)
                   if mention.get("entry_id") == entry_id and mention.get("from") == origin
                   and mention.get("text") == text
                   and ("occurrence" not in override or mention.get("occurrence") == override["occurrence"])]
        if not matched:
            selector = f"{entry_id} from={origin!r} text={text!r}"
            if "occurrence" in override:
                selector += f" occurrence={override['occurrence']}"
            fail(f"mention_bindings[{index}] selector matched no expanded mention: {selector}")
        if mode == "local_only" and category is None and any(mentions[i].get("binding") != "local_only" for i in matched):
            fail(f"mention_bindings[{index}] Ground-to-local_only override requires category")
        overlap = claimed_mentions.intersection(matched)
        if overlap:
            fail(f"mention_bindings[{index}] overlaps an earlier override for expanded mention index {min(overlap)}")
        claimed_mentions.update(matched)
        for mention_index in matched:
            pending.append((mention_index, {"ground_ids": list(targets), "binding": mode, "context": context,
                                            "category": category, "meaning": meaning, "meaning_refs": local_refs,
                                            "surface_refs": surface_refs}))

    for mention_index, update in pending:
        mention = mentions[mention_index]
        mention["ground_ids"] = update["ground_ids"]
        mention["binding"] = update["binding"]
        if update["binding"] != "local_only":
            for field in ("local_category", "local_meaning", "local_meaning_refs", "surface_refs"):
                mention.pop(field, None)
        else:
            if update["category"] is not None:
                mention["local_category"] = update["category"]
            if update["meaning"] is not None:
                mention["local_meaning"] = update["meaning"]
                mention.pop("local_meaning_refs", None)
            if update["meaning_refs"]:
                mention["local_meaning_refs"] = update["meaning_refs"]
            if update["surface_refs"]:
                mention["surface_refs"] = update["surface_refs"]
        if "context" in update and update["context"]:
            mention["context"] = {**mention.get("context", {}), **update["context"]}
    return len(pending)


def integrate(args: argparse.Namespace) -> None:
    local_path, draft_path, output_path = Path(args.local_json), Path(args.draft_json), Path(args.out_json)
    audit_path = output_path.with_name(output_path.stem + ".audit.json")
    compact_draft_path = output_path.with_name(output_path.stem + ".draft.compact.json")
    if any(p.exists() for p in (output_path, audit_path, compact_draft_path)):
        fail(f"output or companion file already exists: {output_path}, {audit_path}, {compact_draft_path}")
    local, draft = load(local_path), load(draft_path)
    check_bound_spans(local)
    entries = local_entries(local)
    by_local = {e["entry_id"]: e for e in entries}
    grounds = draft.get("ground")
    if not isinstance(grounds, list):
        fail("draft ground must be an array")
    ground_by_id: dict[str, dict[str, Any]] = {}
    memberships: dict[str, list[str]] = {}
    for index, ground in enumerate(grounds):
        if not isinstance(ground, dict) or not isinstance(ground.get("id"), str) or not ground["id"]:
            fail(f"ground[{index}] requires a non-empty id")
        gid = ground["id"]
        if gid in ground_by_id:
            fail(f"duplicate ground id: {gid}")
        for field in ("name", "definition", "definition_basis"):
            if not isinstance(ground.get(field), str) or not ground[field].strip():
                fail(f"{gid}: {field} is required")
        ground_by_id[gid] = ground
        local_ids = ground.get("local_ids", [])
        if not isinstance(local_ids, list) or any(not isinstance(x, str) for x in local_ids):
            fail(f"{gid}: local_ids must be an array of qualified local IDs")
        if len(set(local_ids)) != len(local_ids):
            fail(f"{gid}: duplicate local_ids")
        for local_id in local_ids:
            if local_id not in by_local:
                fail(f"{gid}: unknown local id {local_id}")
            memberships.setdefault(local_id, []).append(gid)
    compiled_refs: dict[str, list[dict[str, Any]]] = {}
    dependencies: dict[str, list[str]] = {}
    for gid, ground in ground_by_id.items():
        compiled_refs[gid] = compile_text_refs(ground.get("definition_refs", []), ground["definition"],
                                               set(ground_by_id), f"{gid}.definition_refs")
        dependencies[gid] = [ref["ground_id"] for ref in compiled_refs[gid]] + calculation_refs(ground.get("calculation"))
        for ref in dependencies[gid]:
            if ref not in ground_by_id:
                fail(f"{gid}: unknown Ground reference {ref}")
    visiting: set[str] = set(); visited: set[str] = set(); dependency_cycles: list[list[str]] = []

    def visit(gid: str) -> None:
        if gid in visiting:
            dependency_cycles.append(sorted(visiting | {gid}))
            return
        if gid in visited:
            return
        visiting.add(gid)
        for ref in dependencies[gid]:
            visit(ref)
        visiting.remove(gid); visited.add(gid)

    for gid in ground_by_id:
        visit(gid)
    bindings = draft.get("bindings", {})
    if not isinstance(bindings, dict):
        fail("draft bindings must be an object")
    unknown_bindings = sorted(set(bindings) - set(by_local))
    if unknown_bindings:
        fail("bindings contain unknown local IDs: " + ", ".join(unknown_bindings))
    exclusions = normalize_exclusions(draft.get("exclusions"))
    unknown_exclusions = sorted(set(exclusions) - set(by_local))
    if unknown_exclusions:
        fail("exclusions contain unknown local IDs: " + ", ".join(unknown_exclusions))
    local_only = draft.get("local_only", {})
    if not isinstance(local_only, dict):
        fail("draft local_only must be an object")
    unknown_local_only = sorted(set(local_only) - set(by_local))
    if unknown_local_only:
        fail("local_only contains unknown local IDs: " + ", ".join(unknown_local_only))
    compiled_local_only: dict[str, dict[str, Any]] = {}
    for local_id, declaration in local_only.items():
        if not isinstance(declaration, dict) or set(declaration) - {"category", "meaning", "meaning_refs"}:
            fail(f"local_only {local_id} must contain category, optional meaning and meaning_refs")
        if declaration.get("category") not in {"ordinary", "compositional", "reference"}:
            fail(f"local_only {local_id} has invalid category")
        meaning = declaration.get("meaning")
        if meaning is not None and (not isinstance(meaning, str) or not meaning.strip()):
            fail(f"local_only {local_id} meaning must be non-empty text")
        if "meaning_refs" in declaration and meaning is None:
            fail(f"local_only {local_id} meaning_refs require meaning")
        refs = compile_text_refs(declaration.get("meaning_refs", []), meaning or "", set(ground_by_id),
                                 f"local_only {local_id}.meaning_refs")
        compiled_local_only[local_id] = {"category": declaration["category"],
                                         **({"meaning": meaning} if meaning is not None else {}),
                                         **({"meaning_refs": refs} if refs else {})}
    resolutions: dict[str, dict[str, Any]] = {}
    for local_id in by_local:
        binding = bindings.get(local_id)
        declared = memberships.get(local_id, [])
        if local_id in exclusions and (declared or local_id in bindings or local_id in local_only):
            fail(f"local entry has colliding dispositions: {local_id}")
        if local_id in local_only:
            if declared or local_id in bindings:
                fail(f"local entry has colliding local_only and Ground disposition: {local_id}")
            resolutions[local_id] = {"ground_ids": [], "binding": "local_only", "resolution": "confirmed"}
            continue
        if local_id in bindings and binding is None:
            fail(f"binding for {local_id} must be an object")
        if binding is None:
            if len(declared) == 0:
                if local_id not in exclusions:
                    fail(f"local entry has no Ground disposition: {local_id}")
                continue
            if len(declared) != 1:
                fail(f"local entry has multiple Ground memberships without binding override: {local_id}")
            resolutions[local_id] = {"ground_ids": declared, "binding": "single", "resolution": "confirmed"}
            continue
        if not isinstance(binding, dict):
            fail(f"binding for {local_id} must be an object")
        targets = binding.get("ground_ids")
        mode, resolution = binding.get("binding", "single"), binding.get("resolution", "confirmed")
        if not isinstance(targets, list) or not targets or any(not isinstance(t, str) or t not in ground_by_id for t in targets):
            fail(f"binding for {local_id} has unknown or empty ground_ids")
        if len(set(targets)) != len(targets):
            fail(f"binding for {local_id} has duplicate ground_ids")
        if mode not in {"single", "collection"} or resolution not in {"confirmed", "guessed"}:
            fail(f"binding for {local_id} has invalid binding/resolution")
        if mode == "single" and len(targets) != 1:
            fail(f"single binding for {local_id} must have exactly one Ground target")
        if "affected_atom_ids" in binding and (not isinstance(binding["affected_atom_ids"], list) or
                                                any(not isinstance(atom, str) for atom in binding["affected_atom_ids"])):
            fail(f"binding affected_atom_ids must be an array of strings: {local_id}")
        if resolution == "guessed" and not isinstance(binding.get("reason"), str):
            fail(f"guessed binding for {local_id} requires reason")
        resolutions[local_id] = {"ground_ids": targets, "binding": mode, "resolution": resolution,
                                 **({"reason": binding["reason"]} if resolution == "guessed" else {}),
                                 **({"affected_atom_ids": binding["affected_atom_ids"]} if "affected_atom_ids" in binding else {})}
    flags = draft.get("atom_flags", {})
    if not isinstance(flags, dict):
        fail("draft atom_flags must be an object")
    atom_flags: dict[str, list[str]] = {}
    for atom, values in flags.items():
        if not isinstance(atom, str) or not isinstance(values, list) or any(not isinstance(v, str) for v in values):
            fail("atom_flags values must be arrays of strings")
        atom_flags[atom] = list(dict.fromkeys(values))
    known_claims = all_claim_ids(local)
    if known_claims:
        unknown_flags = sorted(set(atom_flags) - known_claims)
        if unknown_flags:
            fail("atom_flags contain unknown packet claim IDs: " + ", ".join(unknown_flags))
    mentions: list[dict[str, Any]] = []
    for local_id, entry in by_local.items():
        if local_id not in resolutions:
            continue
        resolution = resolutions[local_id]
        explicit_atoms = sorted(set(entry.get("atom_ids", [])))
        context_atoms = sorted(set(entry.get("context_atom_ids", [])))
        is_guessed = bool(entry.get("guessed", False)) or resolution["resolution"] == "guessed"
        affected = set(entry.get("affected_atom_ids", explicit_atoms))
        if resolution["resolution"] == "guessed":
            if "affected_atom_ids" in resolution:
                declared_affected = resolution["affected_atom_ids"]
                if not isinstance(declared_affected, list):
                    fail(f"guessed binding affected_atom_ids must be an array: {local_id}")
                affected.update(declared_affected)
        if not affected.issubset(known_claims) and known_claims:
            fail(f"affected atoms for {local_id} are outside reviewed packet claims")
        if is_guessed:
            for atom in affected:
                atom_flags.setdefault(atom, [])
                if "not understandable" not in atom_flags[atom]:
                    atom_flags[atom].append("not understandable")
        source_associated = set(entry.get("affected_atom_ids", []))
        source_associated.update(resolution.get("affected_atom_ids", []))
        for mention in entry.get("mentions", []):
            mention_atoms = [mention["from"]] if mention.get("from") != "source" else sorted(source_associated)
            item = {"entry_id": local_id, "ground_ids": resolution["ground_ids"],
                    "binding": resolution["binding"], "resolution": "guessed" if is_guessed else resolution["resolution"],
                    "from": mention.get("from"), "text": mention.get("text"),
                    "occurrence": mention.get("occurrence"), "start": mention.get("start"), "end": mention.get("end"),
                    "atom_ids": mention_atoms, "context": entry.get("context", {})}
            if mention.get("block_id") is not None:
                item["block_id"] = mention["block_id"]
            if context_atoms:
                item["context_atom_ids"] = context_atoms
            if local_id in compiled_local_only:
                item["local_category"] = compiled_local_only[local_id]["category"]
                if "meaning" in compiled_local_only[local_id]:
                    item["local_meaning"] = compiled_local_only[local_id]["meaning"]
                if "meaning_refs" in compiled_local_only[local_id]:
                    item["local_meaning_refs"] = compiled_local_only[local_id]["meaning_refs"]
            if is_guessed:
                item["guessed"] = True
                item["reason"] = entry.get("reason") or resolution.get("reason") or "ambiguous local Ground binding"
            mentions.append(item)
    applied_mention_binding_count = apply_mention_bindings(draft, by_local, ground_by_id, mentions)
    final_ground: list[dict[str, Any]] = []
    for ground in grounds:
        compact = {key: ground[key] for key in ("id", "name", "definition")}
        compact["definition_refs"] = compiled_refs[ground["id"]]
        if "calculation" in ground:
            compact["calculation"] = ground["calculation"]
        final_ground.append(compact)
    output = {"format": "diana-paper-ground/v2", "ground": final_ground,
              "mentions": mentions, "atom_flags": atom_flags}
    audit = {"format": "diana-paper-ground-audit/v2", "created_utc": utc(),
             "source_json": local.get("source_json"), "forest_json": local.get("forest_json"),
             "source_sha256": local.get("source_sha256"), "forest_sha256": local.get("forest_sha256"),
             "local_json": str(local_path), "ground_draft_json": str(draft_path), "output_json": str(output_path),
             "local_json_sha256": file_hash(local_path), "ground_draft_sha256": file_hash(draft_path),
             "local_entry_count": len(entries), "ground_count": len(final_ground), "mention_count": len(mentions),
             "applied_mention_binding_count": applied_mention_binding_count,
             "excluded_local_ids": exclusions, "local_only": compiled_local_only,
             "dependency_cycles": dependency_cycles,
             "ground_provenance": {g["id"]: {k: v for k, v in g.items()
                                            if k not in {"id", "name", "definition", "definition_refs", "calculation"}}
                                   for g in grounds},
             "review": draft.get("review", {}), "source_issues": draft.get("source_issues", []),
             "flags": ["declaration_driven", "similarity_is_not_equivalence"]}
    dump(output_path, output)
    compact_draft_path.write_text(json.dumps(draft, ensure_ascii=False, sort_keys=True, separators=(",", ":")), encoding="utf-8")
    audit["output_sha256"] = file_hash(output_path)
    audit["compact_draft_json"] = str(compact_draft_path)
    audit["compact_draft_sha256"] = file_hash(compact_draft_path)
    dump(audit_path, audit)
    print(f"integrated {len(final_ground)} Ground definition(s), {len(mentions)} mention(s)")


def main() -> None:
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="command", required=True)
    p = subs.add_parser("embed"); p.add_argument("--local-json", required=True); p.add_argument("--model-setup", required=True); p.add_argument("--out-dir", required=True); p.add_argument("--top-k", type=int, default=8); p.set_defaults(fn=embed)
    p = subs.add_parser("integrate"); p.add_argument("--local-json", required=True); p.add_argument("--draft-json", required=True); p.add_argument("--out-json", required=True); p.set_defaults(fn=integrate)
    args = parser.parse_args()
    try:
        args.fn(args)
    except (ValueError, FileNotFoundError, json.JSONDecodeError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
