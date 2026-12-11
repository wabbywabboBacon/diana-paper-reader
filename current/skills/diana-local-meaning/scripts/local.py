"""Deterministic preparation and compilation helpers for Diana local meanings.

The script deliberately does no noun or meaning extraction.  It only binds
reviewed JSON drafts to exact source and claim text.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


BODY_KINDS = {"paragraph", "body", "caption", "figure_caption", "table_caption",
              "equation", "display_equation", "formula"}
HEADING_KINDS = {"heading", "section", "subsection", "title"}
REFERENCE_WORDS = re.compile(r"\b(?:references?|bibliography|works\s+cited)\b", re.I)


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


def block_id(block: dict[str, Any]) -> str:
    value = block.get("id", block.get("block_id"))
    if not isinstance(value, str) or not value:
        fail("source block must have a non-empty id")
    if any(part in value for part in ("/", "\\", "..")):
        fail(f"unsafe source block id: {value!r}")
    return value


def block_text(block: dict[str, Any]) -> str:
    value = block.get("text", block.get("paragraph", block.get("content")))
    if not isinstance(value, str):
        fail(f"source block {block_id(block)} must have text")
    return value


def kind(block: dict[str, Any]) -> str:
    return str(block.get("kind", "paragraph")).strip().lower()


def section_text(block: dict[str, Any]) -> str:
    section = block.get("section_id", block.get("section", ""))
    return section if isinstance(section, str) else str(section)


def is_heading(block: dict[str, Any]) -> bool:
    return kind(block) in HEADING_KINDS


def is_reference_heading(block: dict[str, Any]) -> bool:
    return is_heading(block) and REFERENCE_WORDS.search(block_text(block)) is not None


def source_blocks(source: dict[str, Any]) -> list[dict[str, Any]]:
    blocks = source.get("blocks")
    if not isinstance(blocks, list):
        fail("source.blocks must be an array")
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in blocks:
        if not isinstance(raw, dict):
            fail("every source block must be an object")
        bid = block_id(raw)
        if bid in seen:
            fail(f"duplicate source block id: {bid}")
        block_text(raw)
        seen.add(bid)
        result.append(raw)
    return result


def iter_claims(forest: Any) -> Iterable[dict[str, Any]]:
    """Yield claim objects once, preserving forest order."""
    seen: set[str] = set()

    def walk(value: Any) -> Iterable[dict[str, Any]]:
        if isinstance(value, dict):
            cid = value.get("id")
            if isinstance(cid, str) and isinstance(value.get("natural", value.get("text")), str) and "evidence" in value:
                if cid not in seen:
                    seen.add(cid)
                    yield value
            for key, child in value.items():
                if key not in {"evidence", "natural", "text"}:
                    yield from walk(child)
        elif isinstance(value, list):
            for child in value:
                yield from walk(child)

    claims = forest.get("claims") if isinstance(forest, dict) else forest
    yield from walk(claims)


def evidence_blocks(value: Any) -> set[str]:
    found: set[str] = set()

    def walk(item: Any) -> None:
        if isinstance(item, dict):
            for key in ("block", "block_id", "source_block", "paragraph", "paragraph_id"):
                if isinstance(item.get(key), str):
                    found.add(item[key])
            for child in item.values():
                walk(child)
        elif isinstance(item, list):
            for child in item:
                walk(child)
        elif isinstance(item, str):
            found.add(item)

    walk(value)
    return found


def claim_text(claim: dict[str, Any]) -> str:
    value = claim.get("natural", claim.get("text"))
    return value if isinstance(value, str) else ""


def expected_source_binding(forest: dict[str, Any]) -> str | None:
    source = forest.get("source")
    if isinstance(source, dict) and isinstance(source.get("sha256"), str):
        return source["sha256"]
    value = forest.get("source_sha256")
    return value if isinstance(value, str) else None


def scope_blocks(blocks: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    included: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    reference_section = False
    for block in blocks:
        bid, text, bkind = block_id(block), block_text(block), kind(block)
        if is_heading(block):
            reference_section = is_reference_heading(block) or bool(REFERENCE_WORDS.search(section_text(block)))
            excluded.append({"block_id": bid, "kind": bkind, "reason": "heading_context_only"})
            continue
        if REFERENCE_WORDS.search(section_text(block)) or reference_section:
            excluded.append({"block_id": bid, "kind": bkind, "reason": "references_section"})
            continue
        if bkind in BODY_KINDS:
            included.append(block)
        else:
            excluded.append({"block_id": bid, "kind": bkind, "reason": "unsupported_block_kind"})
    return included, excluded


def context_for(index: int, blocks: list[dict[str, Any]], included_ids: set[str]) -> dict[str, Any]:
    heading = None
    for prior in reversed(blocks[:index]):
        if is_heading(prior):
            heading = prior
            break
    prev = next((blocks[j] for j in range(index - 1, -1, -1) if block_id(blocks[j]) in included_ids), None)
    nxt = next((blocks[j] for j in range(index + 1, len(blocks)) if block_id(blocks[j]) in included_ids), None)

    def compact(item: dict[str, Any] | None) -> dict[str, Any] | None:
        if item is None:
            return None
        return {"id": block_id(item), "kind": kind(item), "section_id": item.get("section_id"), "text": block_text(item)}

    return {"heading": compact(heading), "previous": compact(prev), "next": compact(nxt)}


def prepare(args: argparse.Namespace) -> None:
    run = Path(args.run_dir)
    if run.exists():
        fail(f"run directory already exists: {run}")
    source_path, forest_path = Path(args.source_json), Path(args.forest_json)
    source, forest = load(source_path), load(forest_path)
    blocks = source_blocks(source)
    source_sha = file_hash(source_path)
    forest_sha = file_hash(forest_path)
    bound = expected_source_binding(forest)
    if bound and bound != source_sha:
        fail("forest source.sha256 does not match --source-json bytes")
    included, excluded = scope_blocks(blocks)
    included_ids = {block_id(block) for block in included}
    claims_by_block = {bid: [] for bid in included_ids}
    all_claims = list(iter_claims(forest))
    for claim in all_claims:
        for bid in evidence_blocks(claim.get("evidence")) & included_ids:
            claims_by_block[bid].append(claim)

    run.mkdir(parents=True)
    shutil.copyfile(source_path, run / "source.json")
    shutil.copyfile(forest_path, run / "forest.json")
    packet_hashes: dict[str, str] = {}
    for index, block in enumerate(blocks):
        bid = block_id(block)
        if bid not in included_ids:
            continue
        packet = {"block": block, "claims": claims_by_block[bid], "context": context_for(index, blocks, included_ids)}
        packet_path = run / "packets" / f"{bid}.json"
        dump(packet_path, packet)
        packet_hashes[bid] = file_hash(packet_path)
        draft = {"block_id": bid, "reviewed_atom_ids": [c["id"] for c in claims_by_block[bid] if isinstance(c.get("id"), str)],
                 "entries": [], "exclusions": [], "review_note": ""}
        dump(run / "local" / f"{bid}.json", draft)
    manifest = {
        "format": "diana-local-meaning/v1", "created_utc": utc(),
        "source_json": str(source_path.resolve()), "forest_json": str(forest_path.resolve()),
        "source_sha256": source_sha, "forest_sha256": forest_sha,
        "source_copy": "source.json", "forest_copy": "forest.json", "packet_sha256": packet_hashes,
        "scope": {"included_block_ids": [block_id(b) for b in included], "excluded_blocks": excluded,
                   "body_kinds": sorted(BODY_KINDS), "references_excluded": True},
    }
    dump(run / "manifest.json", manifest)
    print(f"prepared {len(included)} block(s), {sum(len(v) for v in claims_by_block.values())} claim record(s)")


def occurrences(haystack: str, needle: str, *, word_boundaries: bool = True) -> list[tuple[int, int]]:
    if not needle:
        return []
    found: list[tuple[int, int]] = []
    pos = 0
    while True:
        start = haystack.find(needle, pos)
        if start < 0:
            return found
        end = start + len(needle)
        before = haystack[start - 1] if start else ""
        after = haystack[end] if end < len(haystack) else ""
        if not word_boundaries or not (before.isalnum() or after.isalnum()):
            found.append((start, end))
        pos = start + 1


def mention_parts(mention: Any, where: str) -> tuple[str, str, int | None, dict[str, Any] | None]:
    if not isinstance(mention, list) or len(mention) not in (2, 3, 4):
        fail(f"{where}: mention must be [from, text], [from, text, occurrence], or [from, text, occurrence, reviewed_span]")
    origin, text = mention[0], mention[1]
    if not isinstance(origin, str) or not origin or not isinstance(text, str) or not text:
        fail(f"{where}: mention from/text must be non-empty strings")
    occurrence = None
    if len(mention) >= 3:
        occurrence = mention[2]
        if not isinstance(occurrence, int) or isinstance(occurrence, bool) or occurrence < 1:
            fail(f"{where}: occurrence must be a positive integer")
    reviewed_span = mention[3] if len(mention) == 4 else None
    if len(mention) == 4:
        if not isinstance(reviewed_span, dict) or set(reviewed_span) != {"start", "end", "reason"}:
            fail(f"{where}: reviewed_span requires exactly start, end and reason")
        start, end = reviewed_span["start"], reviewed_span["end"]
        if (type(start) is not int or type(end) is not int or start < 0 or end <= start):
            fail(f"{where}: reviewed_span requires integer positions 0 <= start < end")
        if not isinstance(reviewed_span["reason"], str) or not reviewed_span["reason"].strip():
            fail(f"{where}: reviewed_span requires a non-empty review reason")
    return origin, text, occurrence, reviewed_span


def validate_run(run: Path, write_report: bool = True) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest = load(run / "manifest.json")
    source = load(run / manifest.get("source_copy", "source.json"))
    forest = load(run / manifest.get("forest_copy", "forest.json"))
    errors: list[str] = []
    if file_hash(run / manifest.get("source_copy", "source.json")) != manifest.get("source_sha256"):
        errors.append("source copy hash changed")
    if file_hash(run / manifest.get("forest_copy", "forest.json")) != manifest.get("forest_sha256"):
        errors.append("forest copy hash changed")
    if expected_source_binding(forest) and expected_source_binding(forest) != manifest.get("source_sha256"):
        errors.append("forest source.sha256 does not match prepared source")
    block_map = {block_id(b): b for b in source_blocks(source)}
    scope = manifest.get("scope", {})
    included = scope.get("included_block_ids", [])
    block_reports: list[dict[str, Any]] = []
    all_entries: dict[str, dict[str, Any]] = {}
    for bid in included:
        packet_path, local_path = run / "packets" / f"{bid}.json", run / "local" / f"{bid}.json"
        if not packet_path.exists() or not local_path.exists():
            errors.append(f"{bid}: packet and local draft are required")
            continue
        expected_packet_hash = manifest.get("packet_sha256", {}).get(bid)
        if expected_packet_hash and file_hash(packet_path) != expected_packet_hash:
            errors.append(f"{bid}: packet hash changed since prepare")
            continue
        packet, draft = load(packet_path), load(local_path)
        expected_claims = packet.get("claims", [])
        claim_map = {c.get("id"): c for c in expected_claims if isinstance(c, dict) and isinstance(c.get("id"), str)}
        if packet.get("block", {}).get("id", packet.get("block", {}).get("block_id")) != bid:
            errors.append(f"{bid}: packet block id mismatch")
        if draft.get("block_id") != bid:
            errors.append(f"{bid}: local block_id mismatch")
        reviewed = draft.get("reviewed_atom_ids")
        if not isinstance(reviewed, list) or len(reviewed) != len(set(reviewed)) or set(reviewed) != set(claim_map):
            errors.append(f"{bid}: reviewed_atom_ids must cover exactly every packet claim")
        source_text = block_text(block_map[bid]) if bid in block_map else ""
        local_entries = draft.get("entries", [])
        if not isinstance(local_entries, list):
            errors.append(f"{bid}: entries must be an array")
            local_entries = []
        block_entry_count, guessed_count = 0, 0
        valid_mention_selector_count, expanded_occurrence_count = 0, 0
        selectors_lacking_occurrence: list[dict[str, Any]] = []
        multiple_match_expansions: list[dict[str, Any]] = []
        reviewed_spans: list[dict[str, Any]] = []
        block_entry_ids: set[str] = set()
        for entry_index, entry in enumerate(local_entries):
            label = f"{bid}.entry[{entry_index}]"
            if not isinstance(entry, dict):
                errors.append(f"{label}: entry must be an object"); continue
            rid = entry.get("id")
            if not isinstance(rid, str) or not rid:
                errors.append(f"{label}: id must be non-empty"); continue
            if rid in block_entry_ids:
                errors.append(f"{bid}: duplicate local entry id {rid}")
            block_entry_ids.add(rid)
            all_entries[f"{bid}.{rid}"] = entry
            for required in ("label", "kind", "meaning", "mentions"):
                if not isinstance(entry.get(required), (str if required != "mentions" else list)) or (required != "mentions" and not entry[required]):
                    errors.append(f"{label}: missing/non-empty {required}")
            mentions = entry.get("mentions", [])
            if isinstance(mentions, list) and not mentions:
                errors.append(f"{label}: entries require at least one exact mention")
            direct_atoms: set[str] = set()
            ordinal_spans: dict[tuple[str, str, int], tuple[int, int]] = {}
            if isinstance(mentions, list):
                for mi, mention in enumerate(mentions):
                    try:
                        where = f"{label}.mentions[{mi}]"
                        origin, text, occurrence, reviewed_span = mention_parts(mention, where)
                        target = source_text if origin == "source" else claim_text(claim_map[origin]) if origin in claim_map else None
                        if target is None:
                            fail(f"{label}.mentions[{mi}]: unknown atom id {origin}")
                        hits = expand(text, target, occurrence, reviewed_span, where)
                        for hit in hits:
                            key = (origin, text, hit["occurrence"])
                            span = (hit["start"], hit["end"])
                            if key in ordinal_spans and ordinal_spans[key] != span:
                                fail(f"{where}: conflicting occurrence number; use explicit reviewed positions for every mention of this expression in this entry/text")
                            ordinal_spans[key] = span
                        valid_mention_selector_count += 1
                        expanded_occurrence_count += len(hits)
                        if reviewed_span is not None:
                            reviewed_spans.append({"entry_id": f"{bid}.{rid}", "from": origin,
                                                   "text": text, "occurrence": occurrence, **reviewed_span})
                        if occurrence is None:
                            detail = {"entry_id": f"{bid}.{rid}", "from": origin,
                                      "text": text, "match_count": len(hits)}
                            selectors_lacking_occurrence.append(detail)
                            if len(hits) > 1:
                                multiple_match_expansions.append(detail)
                        if origin != "source":
                            direct_atoms.add(origin)
                    except ValueError as exc:
                        errors.append(str(exc))
            guessed = entry.get("guessed", False)
            if not isinstance(guessed, bool):
                errors.append(f"{label}: guessed must be boolean")
                guessed = False
            if guessed:
                guessed_count += 1
                if not isinstance(entry.get("reason"), str) or not entry["reason"].strip():
                    errors.append(f"{label}: guessed entry requires reason")
                if not direct_atoms and "affected_atom_ids" not in entry:
                    errors.append(f"{label}: guessed source-only entry requires affected_atom_ids")
            affected = entry.get("affected_atom_ids", sorted(direct_atoms))
            context_atoms = entry.get("context_atom_ids", [])
            for field, values in (("affected_atom_ids", affected), ("context_atom_ids", context_atoms)):
                if not isinstance(values, list) or any(v not in claim_map for v in values):
                    errors.append(f"{label}: {field} must contain only packet claim IDs")
            if "context" in entry and not isinstance(entry.get("context"), dict):
                errors.append(f"{label}: context must be an object when present")
            block_entry_count += 1
        exclusions = draft.get("exclusions", [])
        if not isinstance(exclusions, list):
            errors.append(f"{bid}: exclusions must be an array")
            exclusions = []
        for xi, exclusion in enumerate(exclusions):
            try:
                origin, text, occurrence, _ = mention_parts([exclusion.get("from"), exclusion.get("text")], f"{bid}.exclusions[{xi}]")
                target = source_text if origin == "source" else claim_text(claim_map[origin]) if origin in claim_map else None
                if target is None or not occurrences(target, text) or (not isinstance(exclusion.get("reason"), str) or not exclusion["reason"].strip()):
                    fail(f"{bid}.exclusions[{xi}]: exact anchor and reason are required")
                if occurrence is not None:
                    pass
            except (AttributeError, ValueError) as exc:
                errors.append(str(exc))
        if block_entry_count == 0 and (not isinstance(draft.get("review_note"), str) or not draft["review_note"].strip()):
            errors.append(f"{bid}: an empty entry set requires an explicit review_note")
        block_reports.append({"block_id": bid, "claim_ids": sorted(claim_map), "claim_count": len(claim_map),
                              "reviewed_atom_count": len(reviewed) if isinstance(reviewed, list) else 0,
                              "entry_count": block_entry_count, "guessed_entry_count": guessed_count,
                              "valid_mention_selector_count": valid_mention_selector_count,
                              "expanded_occurrence_count": expanded_occurrence_count,
                              "selectors_lacking_occurrence": selectors_lacking_occurrence,
                              "multiple_match_expansions": multiple_match_expansions,
                              "reviewed_spans": reviewed_spans,
                              "review_note": draft.get("review_note", ""), "ok": True})
    mention_counts = {
        "valid_mention_selector_count": sum(b["valid_mention_selector_count"] for b in block_reports),
        "expanded_occurrence_count": sum(b["expanded_occurrence_count"] for b in block_reports),
        "selectors_lacking_occurrence": sum(len(b["selectors_lacking_occurrence"]) for b in block_reports),
        "multiple_match_expansions": sum(len(b["multiple_match_expansions"]) for b in block_reports),
        "reviewed_spans": sum(len(b["reviewed_spans"]) for b in block_reports),
    }
    report = {"validated_utc": utc(), "ok": not errors, "errors": errors, "block_counts": block_reports,
              "mention_counts": mention_counts,
              "conflicts": [], "flags": ["structural_coverage_only", "scientific_noun_completeness_not_proven"]}
    if write_report:
        dump(run / "validation.json", report)
    return manifest, {"report": report, "source": source, "forest": forest, "entries": all_entries}


def expand(text: str, target: str, occurrence: int | None,
           reviewed_span: dict[str, Any] | None = None, where: str = "mention") -> list[dict[str, Any]]:
    # Explicit positions select one reviewed literal occurrence, including an
    # operand adjoining other symbols. Ordinary selectors keep word boundaries.
    hits = occurrences(target, text, word_boundaries=reviewed_span is None)
    if not hits:
        fail(f"{where}: exact text is not anchored")
    if occurrence is not None and occurrence > len(hits):
        fail(f"{where}: occurrence {occurrence} exceeds {len(hits)}")
    if reviewed_span is not None:
        start, end = reviewed_span["start"], reviewed_span["end"]
        if end > len(target) or target[start:end] != text:
            fail(f"{where}: reviewed_span does not match exact text at start/end")
        if occurrence is None or hits[occurrence - 1] != (start, end):
            fail(f"{where}: reviewed_span disagrees with literal occurrence number")
    if occurrence is not None:
        start, end = hits[occurrence - 1]
        return [{"text": text, "occurrence": occurrence, "start": start, "end": end}]
    return [{"text": text, "occurrence": i + 1, "start": start, "end": end} for i, (start, end) in enumerate(hits)]


def integrate(args: argparse.Namespace) -> None:
    run = Path(args.run_dir)
    manifest, checked = validate_run(run)
    report = checked["report"]
    if not report["ok"]:
        fail("validation failed; see validation.json: " + "; ".join(report["errors"]))
    source = checked["source"]
    block_map = {block_id(b): b for b in source_blocks(source)}
    entries: list[dict[str, Any]] = []
    exclusions: list[dict[str, Any]] = []
    for bid in manifest["scope"]["included_block_ids"]:
        packet, draft = load(run / "packets" / f"{bid}.json"), load(run / "local" / f"{bid}.json")
        claims = {c["id"]: c for c in packet.get("claims", []) if isinstance(c, dict) and isinstance(c.get("id"), str)}
        source_target = block_text(block_map[bid])
        for entry in draft.get("entries", []):
            direct_atoms = sorted({m[0] for m in entry["mentions"] if isinstance(m, list) and m and m[0] != "source"})
            context_atoms = sorted(set(entry.get("context_atom_ids", [])))
            expanded: list[dict[str, Any]] = []
            for mention in entry["mentions"]:
                where = f"{bid}.{entry['id']}.mention"
                origin, text, occurrence, reviewed_span = mention_parts(mention, where)
                target = source_target if origin == "source" else claim_text(claims[origin])
                for span in expand(text, target, occurrence, reviewed_span, where):
                    item = {"from": origin, **span}
                    if origin == "source":
                        item["block_id"] = bid
                    expanded.append(item)
            item = {"entry_id": f"{bid}.{entry['id']}", "block_id": bid, "local_id": entry["id"],
                    "label": entry["label"], "kind": entry["kind"], "meaning": entry["meaning"],
                    "mentions": expanded, "atom_ids": direct_atoms, "context": entry.get("context", {})}
            if context_atoms:
                item["context_atom_ids"] = context_atoms
            if entry.get("guessed", False):
                item["guessed"] = True
                item["reason"] = entry["reason"]
            if "affected_atom_ids" in entry:
                item["affected_atom_ids"] = sorted(set(entry["affected_atom_ids"]))
            entries.append(item)
        for exclusion in draft.get("exclusions", []):
            exclusions.append({"block_id": bid, **exclusion})
    output = {"format": "diana-local-meanings/v1", "created_utc": utc(),
              "source_sha256": manifest["source_sha256"], "forest_sha256": manifest["forest_sha256"],
              "source_json": manifest.get("source_json"), "forest_json": manifest.get("forest_json"),
              "entries": entries, "exclusions": exclusions, "review": report}
    dump(run / "local.meanings.json", output)
    drafts = [load(run / "local" / f"{bid}.json") for bid in manifest["scope"]["included_block_ids"]]
    drafts.sort(key=lambda draft: draft["block_id"])
    compact_path = run / "local.meanings.compact.json"
    compact_path.write_text(json.dumps(drafts, ensure_ascii=False, sort_keys=True, separators=(",", ":")), encoding="utf-8")
    draft_sha256 = {
        bid: file_hash(run / "local" / f"{bid}.json")
        for bid in sorted(manifest["scope"]["included_block_ids"])
    }
    audit = {
        "format": "diana-local-compact-audit/v1",
        "compact_sha256": file_hash(compact_path),
        "expanded_sha256": file_hash(run / "local.meanings.json"),
        "source_sha256": manifest["source_sha256"],
        "forest_sha256": manifest["forest_sha256"],
        "drafts": draft_sha256,
    }
    dump(run / "local.meanings.compact.audit.json", audit)
    print(f"integrated {len(entries)} local meaning(s) across {len(report['block_counts'])} block(s)")


def main() -> None:
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="command", required=True)
    p = subs.add_parser("prepare"); p.add_argument("--source-json", required=True); p.add_argument("--forest-json", required=True); p.add_argument("--run-dir", required=True); p.set_defaults(fn=prepare)
    p = subs.add_parser("validate"); p.add_argument("--run-dir", required=True); p.set_defaults(fn=lambda a: validate_command(a))
    p = subs.add_parser("integrate"); p.add_argument("--run-dir", required=True); p.set_defaults(fn=integrate)
    args = parser.parse_args()
    try:
        args.fn(args)
    except (ValueError, FileNotFoundError, json.JSONDecodeError, KeyError) as exc:
        parser.error(str(exc))


def validate_command(args: argparse.Namespace) -> None:
    _, checked = validate_run(Path(args.run_dir))
    report = checked["report"]
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
