"""Mechanical helpers for the Diana Stage-02 local claim forest.

The script deliberately stops at the boundary of scientific judgment.  It can
inspect a Stage-01 source map, prepare a source ledger, integrate reviewed
fragment JSON files, validate the resulting forest, and print statistics.  It
does not write or invent scientific claims during ``prepare``.

The command line interface is intentionally dependency-light.  Validation is
performed with the standard library; when the optional ``jsonschema`` package
is available, a supplied/reference schema is checked in addition to the
portable invariant checks.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_SCHEMA = SCRIPT_DIR.parent / "references" / "paper-claim-forest.schema.json"
SOURCE_FORMAT = "DianaSourceMap"
SOURCE_VERSION = "0.5"
FOREST_FORMAT = "DianaClaimForest"
FOREST_VERSION = "0.1"
LEDGER_FORMAT = "DianaSourceLedger"
LEDGER_VERSION = "0.1"

CLAIM_ROLES = {
    "background_fact",
    "evidence",
    "hypothesis",
    "method",
    "result",
    "interpretation",
    "discussion",
}
CLAIM_STATUSES = {"claim", "tentative"}
FOREST_STATUSES = {"complete", "incomplete"}
SOURCE_STATUSES = {"clean", "incomplete"}


class ForestError(ValueError):
    """An input or integration error suitable for a concise CLI diagnostic."""


def _read_json(path: Path, label: str) -> Any:
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError as exc:
        raise ForestError(f"{label} file does not exist: {path}") from exc
    except OSError as exc:
        raise ForestError(f"could not read {label} file {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ForestError(
            f"{label} is not valid JSON ({path}:{exc.lineno}:{exc.colno}): {exc.msg}"
        ) from exc


def _write_json(path: Path, value: Any) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        raise ForestError(f"could not write JSON file {path}: {exc}") from exc


def _sha256(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError as exc:
        raise ForestError(f"could not hash file {path}: {exc}") from exc


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _is_mapping(value: Any) -> bool:
    return isinstance(value, Mapping)


def _json_key(value: Any) -> str:
    """A stable key for JSON values, used for duplicate-locator checks."""

    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _unique(values: Iterable[Any]) -> bool:
    seen: set[str] = set()
    for value in values:
        key = _json_key(value)
        if key in seen:
            return False
        seen.add(key)
    return True


def _counter_dict(values: Iterable[str]) -> dict[str, int]:
    return dict(sorted(collections.Counter(values).items()))


def _path_file_matches(binding_file: str, source_path: Path, forest_path: Path | None = None) -> bool:
    """Accept portable basenames while still checking absolute bindings exactly."""

    try:
        bound = Path(binding_file)
    except (TypeError, ValueError):
        return False

    source_resolved = source_path.resolve()
    if bound.is_absolute():
        try:
            return bound.resolve() == source_resolved
        except OSError:
            return False

    candidates = []
    if forest_path is not None:
        candidates.append(forest_path.parent / bound)
    candidates.extend(
        [source_path.parent / bound, source_path.parent.parent / bound, Path.cwd() / bound]
    )
    for candidate in candidates:
        if candidate.exists():
            try:
                if candidate.resolve() == source_resolved:
                    return True
            except OSError:
                continue
    return bound.parent == Path(".") and bound.name == source_path.name


def _source_indexes(source: Mapping[str, Any]) -> tuple[
    dict[str, Mapping[str, Any]],
    dict[str, Mapping[str, Any]],
    dict[str, Mapping[str, Any]],
    dict[str, Mapping[str, Any]],
]:
    blocks = {
        block["id"]: block
        for block in _as_list(source.get("blocks"))
        if isinstance(block, Mapping) and isinstance(block.get("id"), str)
    }

    def indexed(field: str) -> dict[str, Mapping[str, Any]]:
        return {
            entry["id"]: entry
            for entry in _as_list(source.get(field))
            if isinstance(entry, Mapping) and isinstance(entry.get("id"), str)
        }

    references = indexed("references")
    figures = indexed("figures")
    tables = indexed("tables")
    return blocks, indexed("sections"), references, figures | tables


def _heading_by_block(blocks: Mapping[str, Mapping[str, Any]]) -> dict[str, str | None]:
    """Return the nearest preceding heading/title in each source section."""

    ordered = sorted(
        blocks.items(),
        key=lambda item: (
            item[1].get("order", float("inf"))
            if isinstance(item[1].get("order"), (int, float))
            else float("inf"),
            item[0],
        ),
    )
    current: dict[str, str | None] = {}
    result: dict[str, str | None] = {}
    for block_id, block in ordered:
        section_id = block.get("section_id")
        if not isinstance(section_id, str):
            result[block_id] = None
            continue
        if block.get("kind") in {"heading", "title"}:
            text = block.get("text")
            if isinstance(text, str) and text.strip():
                current[section_id] = text
        result[block_id] = current.get(section_id)
    return result


def _source_context(source: Mapping[str, Any], block_id: str) -> dict[str, Any]:
    blocks, sections, _, _ = _source_indexes(source)
    block = blocks.get(block_id)
    if block is None:
        raise ForestError(f"source block does not exist: {block_id}")
    section_id = block.get("section_id")
    section = sections.get(section_id) if isinstance(section_id, str) else None
    title = section.get("title") if isinstance(section, Mapping) else None
    headings = _heading_by_block(blocks)
    return {
        "section_id": section_id,
        "section": title if isinstance(title, str) and title else str(section_id or ""),
        "heading": headings.get(block_id),
    }


def _source_errors(source: Any) -> list[str]:
    """Validate the source-map shape needed by all commands."""

    errors: list[str] = []
    if not isinstance(source, Mapping):
        return ["source map: top-level value must be a JSON object"]
    if source.get("format") != SOURCE_FORMAT:
        errors.append(f"source map: format must be {SOURCE_FORMAT!r}")
    if source.get("schema_version") != SOURCE_VERSION:
        errors.append(f"source map: schema_version must be {SOURCE_VERSION!r}")
    if source.get("status") not in SOURCE_STATUSES:
        errors.append("source map: status must be 'clean' or 'incomplete'")
    warnings = source.get("warnings")
    if not isinstance(warnings, list) or any(not isinstance(item, str) or not item.strip() for item in warnings):
        errors.append("source map: warnings must be a list of non-empty strings")

    sections = source.get("sections")
    if not isinstance(sections, list):
        errors.append("source map: sections must be an array")
        sections = []
    section_ids: set[str] = set()
    for index, section in enumerate(sections):
        if not isinstance(section, Mapping):
            errors.append(f"source sections[{index}]: must be an object")
            continue
        section_id = section.get("id")
        if not isinstance(section_id, str) or not section_id:
            errors.append(f"source sections[{index}]: missing non-empty string id")
        elif section_id in section_ids:
            errors.append(f"source sections: duplicate id {section_id!r}")
        else:
            section_ids.add(section_id)
        if not isinstance(section.get("title"), str) or not section.get("title", "").strip():
            errors.append(f"source sections[{index}]: title must be a non-empty string")

    blocks = source.get("blocks")
    if not isinstance(blocks, list):
        errors.append("source map: blocks must be an array")
        blocks = []
    block_ids: set[str] = set()
    for index, block in enumerate(blocks):
        if not isinstance(block, Mapping):
            errors.append(f"source blocks[{index}]: must be an object")
            continue
        block_id = block.get("id")
        if not isinstance(block_id, str) or not block_id:
            errors.append(f"source blocks[{index}]: missing non-empty string id")
        elif block_id in block_ids:
            errors.append(f"source blocks: duplicate id {block_id!r}")
        else:
            block_ids.add(block_id)
        section_id = block.get("section_id")
        if not isinstance(section_id, str) or section_id not in section_ids:
            errors.append(f"source blocks[{index}]: section_id is not a known section")
        if not isinstance(block.get("kind"), str) or not block.get("kind", "").strip():
            errors.append(f"source blocks[{index}]: kind must be a non-empty string")
        if not isinstance(block.get("text"), str):
            errors.append(f"source blocks[{index}]: text must be a string")
        pages = block.get("pages")
        if not isinstance(pages, list) or not pages or any(
            not isinstance(page, int) or isinstance(page, bool) or page < 1 for page in pages
        ):
            errors.append(f"source blocks[{index}]: pages must be non-empty positive integers")
        for field in ("citations", "figure_refs", "table_refs", "supplement_refs"):
            values = block.get(field)
            if not isinstance(values, list) or any(not isinstance(item, str) for item in values):
                errors.append(f"source blocks[{index}]: {field} must be a string array")
        order = block.get("order")
        if not isinstance(order, (int, float)) or isinstance(order, bool):
            errors.append(f"source blocks[{index}]: order must be numeric")

    for field in ("references", "figures", "tables"):
        entries = source.get(field)
        if not isinstance(entries, list):
            errors.append(f"source map: {field} must be an array")
            continue
        ids: set[str] = set()
        for index, entry in enumerate(entries):
            if not isinstance(entry, Mapping) or not isinstance(entry.get("id"), str):
                errors.append(f"source {field}[{index}]: missing string id")
                continue
            entry_id = entry["id"]
            if entry_id in ids:
                errors.append(f"source {field}: duplicate id {entry_id!r}")
            ids.add(entry_id)
    return errors


def _source_binding(source_path: Path, source: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "file": source_path.name,
        "sha256": _sha256(source_path),
        "format": source.get("format"),
        "schema_version": source.get("schema_version"),
        "status": source.get("status"),
        "warnings": list(_as_list(source.get("warnings"))),
    }


def _source_summary(source_path: Path, source: Mapping[str, Any]) -> dict[str, Any]:
    blocks = [block for block in _as_list(source.get("blocks")) if isinstance(block, Mapping)]
    sections = [section for section in _as_list(source.get("sections")) if isinstance(section, Mapping)]
    by_kind = _counter_dict(str(block.get("kind")) for block in blocks)
    by_section = _counter_dict(str(block.get("section_id")) for block in blocks)
    attention = [
        str(block["id"])
        for block in blocks
        if block.get("kind") in {"caption", "equation"}
        or _as_list(block.get("citations"))
        or _as_list(block.get("figure_refs"))
        or _as_list(block.get("table_refs"))
        or _as_list(block.get("supplement_refs"))
        or block.get("uncertainty") is not None
    ]
    return {
        "source_file": str(source_path),
        "source_sha256": _sha256(source_path),
        "source_status": source.get("status"),
        "paper_title": source.get("paper", {}).get("title") if isinstance(source.get("paper"), Mapping) else None,
        "section_count": len(sections),
        "block_count": len(blocks),
        "paragraph_count": sum(block.get("kind") == "paragraph" for block in blocks),
        "heading_count": sum(block.get("kind") in {"heading", "title"} for block in blocks),
        "counts_by_kind": by_kind,
        "counts_by_section": by_section,
        "high_attention_block_ids": attention,
        "reference_count": len(_as_list(source.get("references"))),
        "figure_count": len(_as_list(source.get("figures"))),
        "table_count": len(_as_list(source.get("tables"))),
    }


def preflight(source_path: Path) -> int:
    source = _read_json(source_path, "source map")
    errors = _source_errors(source)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(f"FAIL ({len(errors)} error{'s' if len(errors) != 1 else ''})", file=sys.stderr)
        return 1
    print(json.dumps(_source_summary(source_path, source), ensure_ascii=False, indent=2))
    return 0


def prepare(source_path: Path, output_path: Path) -> int:
    source = _read_json(source_path, "source map")
    errors = _source_errors(source)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(f"FAIL ({len(errors)} error{'s' if len(errors) != 1 else ''})", file=sys.stderr)
        return 1

    blocks, sections, _, _ = _source_indexes(source)
    headings = _heading_by_block(blocks)
    ordered_blocks = sorted(
        blocks.values(),
        key=lambda block: (block.get("order", float("inf")), str(block.get("id"))),
    )
    ledger_blocks: list[dict[str, Any]] = []
    for block in ordered_blocks:
        section_id = block.get("section_id")
        section = sections.get(section_id) if isinstance(section_id, str) else None
        ledger_blocks.append(
            {
                "block_id": block.get("id"),
                "kind": block.get("kind"),
                "order": block.get("order"),
                "pages": list(_as_list(block.get("pages"))),
                "section_id": section_id,
                "section": section.get("title") if isinstance(section, Mapping) else None,
                "heading": headings.get(str(block.get("id"))),
                "text": block.get("text"),
                "citations": list(_as_list(block.get("citations"))),
                "figure_refs": list(_as_list(block.get("figure_refs"))),
                "table_refs": list(_as_list(block.get("table_refs"))),
                "supplement_refs": list(_as_list(block.get("supplement_refs"))),
                "uncertainty": block.get("uncertainty"),
            }
        )
    ledger = {
        "format": LEDGER_FORMAT,
        "schema_version": LEDGER_VERSION,
        "source": _source_binding(source_path, source),
        "paper": source.get("paper", {}),
        "blocks": ledger_blocks,
        "summary": _source_summary(source_path, source),
        "warnings": list(_as_list(source.get("warnings"))),
    }
    _write_json(output_path, ledger)
    print(f"Wrote {output_path}: {len(ledger_blocks)} source blocks; no claims generated")
    return 0


def _locator_key(locator: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        locator.get("block_id"),
        tuple(locator.get("pages", [])),
        locator.get("section_id"),
        tuple(locator.get("cite", [])),
        tuple(locator.get("figures", [])),
        tuple(locator.get("tables", [])),
        tuple(locator.get("equations", [])),
    )


def _validate_fragment_claim(
    claim: Mapping[str, Any], where: str, raw_claims: Mapping[str, Mapping[str, Any]]
) -> None:
    claim_id = claim.get("id")
    if not isinstance(claim_id, str) or not claim_id.strip():
        raise ForestError(f"{where}: id must be a non-empty string")
    natural = claim.get("natural")
    if not isinstance(natural, str) or not natural.strip():
        raise ForestError(f"{where} ({claim_id}): natural must be a non-empty string")
    if claim.get("role") not in CLAIM_ROLES:
        raise ForestError(f"{where} ({claim_id}): role is not supported")
    if claim.get("status") not in CLAIM_STATUSES:
        raise ForestError(f"{where} ({claim_id}): status must be claim or tentative")
    evidence = claim.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        raise ForestError(f"{where} ({claim_id}): evidence must be non-empty")
    for index, locator in enumerate(evidence):
        if not isinstance(locator, Mapping):
            raise ForestError(f"{where} ({claim_id}).evidence[{index}]: must be an object")
        missing = [
            field
            for field in ("block_id", "pages", "section_id", "cite", "figures", "tables", "equations")
            if field not in locator
        ]
        if missing:
            raise ForestError(
                f"{where} ({claim_id}).evidence[{index}]: missing {', '.join(missing)}"
            )
    children = claim.get("children", [])
    if not isinstance(children, list):
        raise ForestError(f"{where} ({claim_id}): children must be an array")
    for child in children:
        if isinstance(child, Mapping):
            child_id = child.get("id")
            if not isinstance(child_id, str) or not child_id.strip():
                raise ForestError(f"{where} ({claim_id}).children: embedded claim has no id")
        elif not isinstance(child, str) or not child.strip():
            raise ForestError(f"{where} ({claim_id}).children: child must be an id or object")


def _load_fragments(
    fragment_paths: Sequence[Path],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    raw_claims: dict[str, dict[str, Any]] = {}
    raw_blocks: list[dict[str, Any]] = []

    def register_claim(claim: Mapping[str, Any], where: str) -> str:
        _validate_fragment_claim(claim, where, raw_claims)
        claim_id = str(claim["id"])
        if claim_id in raw_claims:
            raise ForestError(f"duplicate temporary claim id: {claim_id!r}")
        # Register the parent before nested children so final numbering follows
        # the reviewed fragment order rather than recursion order.
        normalized = {key: value for key, value in claim.items() if key in {"id", "natural", "role", "status", "evidence", "children"}}
        normalized["children"] = []
        raw_claims[claim_id] = normalized
        for index, child in enumerate(_as_list(claim.get("children"))):
            if isinstance(child, Mapping):
                child_id = register_claim(child, f"{where} ({claim_id}).children[{index}]")
            else:
                child_id = str(child)
            normalized["children"].append(child_id)
        return claim_id

    for path in fragment_paths:
        fragment = _read_json(path, f"fragment {path}")
        if not isinstance(fragment, Mapping):
            raise ForestError(f"fragment {path}: top-level value must be an object")
        claims = fragment.get("claims")
        blocks = fragment.get("source_blocks")
        if not isinstance(claims, list) or not isinstance(blocks, list):
            raise ForestError(f"fragment {path}: requires claims and source_blocks arrays")
        for index, claim in enumerate(claims):
            if not isinstance(claim, Mapping):
                raise ForestError(f"fragment {path}.claims[{index}]: must be an object")
            register_claim(claim, f"fragment {path}.claims[{index}]")
        for index, entry in enumerate(blocks):
            if not isinstance(entry, Mapping):
                raise ForestError(f"fragment {path}.source_blocks[{index}]: must be an object")
            block_id = entry.get("block_id")
            if not isinstance(block_id, str) or not block_id.strip():
                raise ForestError(f"fragment {path}.source_blocks[{index}]: block_id is required")
            root_ids = entry.get("root_ids")
            if not isinstance(root_ids, list) or any(not isinstance(root_id, str) for root_id in root_ids):
                raise ForestError(f"fragment {path}.source_blocks[{index}]: root_ids must be a string array")
            reason = entry.get("zero_claim_reason")
            if reason is not None and (not isinstance(reason, str) or not reason.strip()):
                raise ForestError(f"fragment {path}.source_blocks[{index}]: invalid zero_claim_reason")
            if root_ids and reason is not None:
                raise ForestError(f"fragment {path}.source_blocks[{index}]: roots and zero reason conflict")
            raw_blocks.append(
                {
                    "block_id": block_id,
                    "context": dict(entry["context"]) if isinstance(entry.get("context"), Mapping) else None,
                    "root_ids": list(root_ids),
                    "zero_claim_reason": reason,
                }
            )

    # Child references are allowed to point forward in the fragment list, but
    # every reference must resolve before integration.
    for claim_id, claim in raw_claims.items():
        for child_id in claim["children"]:
            if child_id not in raw_claims:
                raise ForestError(f"claim {claim_id!r}: unknown child claim {child_id!r}")
    seen_blocks: set[str] = set()
    for entry in raw_blocks:
        block_id = entry["block_id"]
        if block_id in seen_blocks:
            raise ForestError(f"duplicate source_blocks entry: {block_id!r}")
        seen_blocks.add(block_id)
    return raw_claims, raw_blocks


def _canonical_groups(
    raw_claims: Mapping[str, Mapping[str, Any]], raw_blocks: Sequence[Mapping[str, Any]]
) -> tuple[dict[str, tuple[str, str, str]], dict[str, list[str]]]:
    """Group exact duplicate assertions without violating the single-parent forest.

    Most repeated assertions are roots in several paragraphs, or children of
    the same local parent.  If an exact assertion appears both as a root and a
    child (or under different parent assertions), merging it would make the
    v0.1 forest invalid.  Such occurrences are kept as local copies.
    """

    base_for: dict[str, tuple[str, str, str]] = {
        claim_id: (str(claim.get("natural")), str(claim.get("role")), str(claim.get("status")))
        for claim_id, claim in raw_claims.items()
    }
    parents: dict[str, list[str]] = collections.defaultdict(list)
    for parent_id, claim in raw_claims.items():
        for child_id in _as_list(claim.get("children")):
            if child_id in raw_claims:
                parents[child_id].append(parent_id)
    for child_id, parent_ids in parents.items():
        if len(parent_ids) > 1:
            raise ForestError(
                f"claim {child_id!r} has multiple temporary parents: {', '.join(parent_ids)}"
            )

    root_ids = {
        root_id
        for entry in raw_blocks
        for root_id in _as_list(entry.get("root_ids"))
        if root_id in raw_claims
    }
    groups: dict[tuple[Any, ...], list[str]] = collections.OrderedDict()
    for claim_id in raw_claims:
        base = base_for[claim_id]
        if claim_id in root_ids:
            relation: tuple[Any, ...] = ("root",)
        elif claim_id in parents:
            relation = ("child", base_for[parents[claim_id][0]])
        else:
            relation = ("orphan",)
        groups.setdefault((base, relation), []).append(claim_id)
    group_for: dict[str, tuple[str, str, str]] = {}
    # The value is a stable temporary group key represented by the first raw ID
    # in that group.  It is kept separate from final C/A numbering.
    group_members: dict[str, list[str]] = {}
    for members in groups.values():
        group_id = members[0]
        group_members[group_id] = members
        for claim_id in members:
            group_for[claim_id] = base_for[group_id]
    return group_for, group_members


def integrate(source_path: Path, output_path: Path, fragment_paths: Sequence[Path]) -> int:
    source = _read_json(source_path, "source map")
    source_errors = _source_errors(source)
    if source_errors:
        for error in source_errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(f"FAIL ({len(source_errors)} source-map error{'s' if len(source_errors) != 1 else ''})", file=sys.stderr)
        return 1
    if not fragment_paths:
        print("ERROR: integrate requires at least one fragment path", file=sys.stderr)
        return 2

    raw_claims, raw_blocks = _load_fragments(fragment_paths)
    blocks, _, _, _ = _source_indexes(source)
    source_order = {
        block_id: index
        for index, block_id in enumerate(
            sorted(blocks, key=lambda item: (blocks[item].get("order", float("inf")), item))
        )
    }
    unknown_blocks = sorted(set(entry["block_id"] for entry in raw_blocks) - set(blocks))
    if unknown_blocks:
        raise ForestError("fragment source_blocks reference unknown source blocks: " + ", ".join(unknown_blocks))

    group_for, group_members = _canonical_groups(raw_claims, raw_blocks)
    canonical_for: dict[str, str] = {
        claim_id: members[0]
        for members in group_members.values()
        for claim_id in members
    }
    canonical_claims: dict[str, dict[str, Any]] = {}
    for canonical_id, members in group_members.items():
        first = raw_claims[canonical_id]
        evidence: list[dict[str, Any]] = []
        evidence_keys: set[tuple[Any, ...]] = set()
        children: list[str] = []
        for member_id in members:
            member = raw_claims[member_id]
            for locator in _as_list(member.get("evidence")):
                if not isinstance(locator, Mapping):
                    raise ForestError(f"claim {member_id!r}: evidence entry must be an object")
                key = _locator_key(locator)
                if key not in evidence_keys:
                    evidence.append(dict(locator))
                    evidence_keys.add(key)
            for child_id in _as_list(member.get("children")):
                child_canonical = canonical_for.get(child_id)
                if child_canonical is None:
                    raise ForestError(f"claim {member_id!r}: child {child_id!r} did not canonicalize")
                if child_canonical != canonical_id and child_canonical not in children:
                    children.append(child_canonical)
        evidence.sort(
            key=lambda locator: (
                source_order.get(str(locator.get("block_id")), float("inf")),
                tuple(locator.get("pages", [])),
                str(locator.get("block_id")),
            )
        )
        canonical_claims[canonical_id] = {
            "natural": first.get("natural"),
            "role": first.get("role"),
            "status": first.get("status"),
            "evidence": evidence,
            "children": children,
        }

    final_for: dict[str, str] = {}
    c_index = 0
    a_index = 0
    for canonical_id, claim in canonical_claims.items():
        if claim["children"]:
            c_index += 1
            final_for[canonical_id] = f"C{c_index:03d}"
        else:
            a_index += 1
            final_for[canonical_id] = f"A{a_index:03d}"

    claims: list[dict[str, Any]] = []
    for canonical_id, claim in canonical_claims.items():
        claims.append(
            {
                "id": final_for[canonical_id],
                "natural": claim["natural"],
                "role": claim["role"],
                "status": claim["status"],
                "evidence": claim["evidence"],
                "children": [final_for[child] for child in claim["children"]],
            }
        )
    claims.sort(key=lambda claim: (claim["id"][0], int(claim["id"][1:])))

    source_block_map: dict[str, dict[str, Any]] = {}
    for entry in raw_blocks:
        block_id = str(entry["block_id"])
        context = _source_context(source, block_id)
        supplied_context = entry.get("context")
        if supplied_context is not None and supplied_context != context:
            raise ForestError(
                f"source block {block_id!r}: fragment context does not match Stage-01 context"
            )
        mapped_roots: list[str] = []
        for root_id in _as_list(entry.get("root_ids")):
            if root_id not in raw_claims:
                raise ForestError(f"source block {block_id!r}: unknown root claim {root_id!r}")
            root_final = final_for[canonical_for[root_id]]
            if root_final not in mapped_roots:
                mapped_roots.append(root_final)
        reason = entry.get("zero_claim_reason")
        if mapped_roots and reason is not None:
            raise ForestError(f"source block {block_id!r}: roots and zero_claim_reason are mutually exclusive")
        if not mapped_roots and (not isinstance(reason, str) or not reason.strip()):
            raise ForestError(f"source block {block_id!r}: empty roots require zero_claim_reason")
        source_block_map[block_id] = {
            "block_id": block_id,
            "context": context,
            "root_ids": mapped_roots,
            "zero_claim_reason": reason,
        }

    missing = sorted(set(blocks) - set(source_block_map), key=lambda item: source_order[item])
    warnings: list[str] = []
    status = "complete"
    if missing:
        status = "incomplete"
        warnings.append(f"integration incomplete: {len(missing)} source blocks have no fragment entry")
    ordered_source_blocks = [source_block_map[block_id] for block_id in sorted(source_block_map, key=lambda item: source_order[item])]
    forest = {
        "format": FOREST_FORMAT,
        "schema_version": FOREST_VERSION,
        "status": status,
        "source": _source_binding(source_path, source),
        "claims": claims,
        "source_blocks": ordered_source_blocks,
        "warnings": warnings,
    }
    _write_json(output_path, forest)
    print(
        f"Wrote {output_path}: {len(claims)} claims ({c_index} parents, {a_index} leaves), "
        f"{len(ordered_source_blocks)}/{len(blocks)} source blocks, status={status}"
    )
    return 0


def _schema_errors(forest: Any) -> list[str]:
    """Portable subset of the v0.1 JSON Schema used by ``validate``."""

    errors: list[str] = []
    if not isinstance(forest, Mapping):
        return ["claim forest: top-level value must be a JSON object"]
    allowed_top = {"format", "schema_version", "status", "source", "claims", "source_blocks", "warnings"}
    for key in sorted(set(forest) - allowed_top):
        errors.append(f"schema: unexpected top-level property {key!r}")
    for key in sorted(allowed_top - set(forest)):
        errors.append(f"schema: missing top-level property {key!r}")
    if forest.get("format") != FOREST_FORMAT:
        errors.append(f"schema: format must be {FOREST_FORMAT!r}")
    if forest.get("schema_version") != FOREST_VERSION:
        errors.append(f"schema: schema_version must be {FOREST_VERSION!r}")
    if forest.get("status") not in FOREST_STATUSES:
        errors.append("schema: status must be complete or incomplete")
    warnings = forest.get("warnings")
    if not isinstance(warnings, list) or any(not isinstance(item, str) or not item.strip() for item in warnings):
        errors.append("schema: warnings must be a list of non-empty strings")
    elif not _unique(warnings):
        errors.append("schema: warnings must contain unique strings")

    source = forest.get("source")
    if not isinstance(source, Mapping):
        errors.append("schema: source must be an object")
    else:
        required = {"file", "sha256", "format", "schema_version", "status", "warnings"}
        allowed = required
        for key in sorted(set(source) - allowed):
            errors.append(f"schema: source has unexpected property {key!r}")
        for key in sorted(required - set(source)):
            errors.append(f"schema: source missing property {key!r}")
        if not isinstance(source.get("file"), str) or not source.get("file", "").strip():
            errors.append("schema: source.file must be a non-empty string")
        if not isinstance(source.get("sha256"), str) or not re.fullmatch(r"[A-Fa-f0-9]{64}", source.get("sha256", "")):
            errors.append("schema: source.sha256 must be 64 hexadecimal characters")
        if source.get("format") != SOURCE_FORMAT:
            errors.append(f"schema: source.format must be {SOURCE_FORMAT!r}")
        if source.get("schema_version") != SOURCE_VERSION:
            errors.append(f"schema: source.schema_version must be {SOURCE_VERSION!r}")
        if source.get("status") not in SOURCE_STATUSES:
            errors.append("schema: source.status must be clean or incomplete")
        if not isinstance(source.get("warnings"), list) or any(
            not isinstance(item, str) or not item.strip() for item in _as_list(source.get("warnings"))
        ):
            errors.append("schema: source.warnings must be a list of non-empty strings")

    claims = forest.get("claims")
    if not isinstance(claims, list):
        errors.append("schema: claims must be an array")
        claims = []
    for index, claim in enumerate(claims):
        path = f"claims[{index}]"
        if not isinstance(claim, Mapping):
            errors.append(f"schema: {path} must be an object")
            continue
        allowed = {"id", "natural", "role", "status", "evidence", "children"}
        for key in sorted(set(claim) - allowed):
            errors.append(f"schema: {path} has unexpected property {key!r}")
        for key in sorted(allowed - set(claim)):
            errors.append(f"schema: {path} missing property {key!r}")
        claim_id = claim.get("id")
        if not isinstance(claim_id, str) or not re.fullmatch(r"[CA]\d{3}", claim_id):
            errors.append(f"schema: {path}.id must match C### or A###")
        if not isinstance(claim.get("natural"), str) or not claim.get("natural", "").strip():
            errors.append(f"schema: {path}.natural must be a non-empty string")
        if claim.get("role") not in CLAIM_ROLES:
            errors.append(f"schema: {path}.role is not supported")
        if claim.get("status") not in CLAIM_STATUSES:
            errors.append(f"schema: {path}.status must be claim or tentative")
        evidence = claim.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            errors.append(f"schema: {path}.evidence must be a non-empty array")
        elif not _unique(evidence):
            errors.append(f"schema: {path}.evidence must contain unique locators")
        else:
            for evidence_index, locator in enumerate(evidence):
                errors.extend(_evidence_shape_errors(locator, f"{path}.evidence[{evidence_index}]"))
        children = claim.get("children")
        if not isinstance(children, list):
            errors.append(f"schema: {path}.children must be an array")
        else:
            if not _unique(children):
                errors.append(f"schema: {path}.children must contain unique IDs")
            for child_index, child in enumerate(children):
                if not isinstance(child, str) or not re.fullmatch(r"[CA]\d{3}", child):
                    errors.append(f"schema: {path}.children[{child_index}] must match C### or A###")
            if isinstance(claim_id, str) and re.fullmatch(r"C\d{3}", claim_id) and not children:
                errors.append(f"schema: {path} parent claims require at least one child")
            if isinstance(claim_id, str) and re.fullmatch(r"A\d{3}", claim_id) and children:
                errors.append(f"schema: {path} leaf claims cannot have children")

    source_blocks = forest.get("source_blocks")
    if not isinstance(source_blocks, list):
        errors.append("schema: source_blocks must be an array")
        source_blocks = []
    if not _unique(source_blocks):
        errors.append("schema: source_blocks must contain unique entries")
    for index, entry in enumerate(source_blocks):
        path = f"source_blocks[{index}]"
        if not isinstance(entry, Mapping):
            errors.append(f"schema: {path} must be an object")
            continue
        allowed = {"block_id", "context", "root_ids", "zero_claim_reason"}
        for key in sorted(set(entry) - allowed):
            errors.append(f"schema: {path} has unexpected property {key!r}")
        for key in sorted(allowed - set(entry)):
            errors.append(f"schema: {path} missing property {key!r}")
        if not isinstance(entry.get("block_id"), str) or not entry.get("block_id", "").strip():
            errors.append(f"schema: {path}.block_id must be a non-empty string")
        context = entry.get("context")
        if not isinstance(context, Mapping):
            errors.append(f"schema: {path}.context must be an object")
        else:
            for key in sorted(set(context) - {"section_id", "section", "heading"}):
                errors.append(f"schema: {path}.context has unexpected property {key!r}")
            for key in ("section_id", "section", "heading"):
                if key not in context:
                    errors.append(f"schema: {path}.context missing property {key!r}")
            if not isinstance(context.get("section_id"), str) or not re.fullmatch(r"S\d+", context.get("section_id", "")):
                errors.append(f"schema: {path}.context.section_id must match S###")
            if not isinstance(context.get("section"), str) or not context.get("section", "").strip():
                errors.append(f"schema: {path}.context.section must be non-empty")
            if context.get("heading") is not None and (
                not isinstance(context.get("heading"), str) or not context.get("heading", "").strip()
            ):
                errors.append(f"schema: {path}.context.heading must be a non-empty string or null")
        roots = entry.get("root_ids")
        if not isinstance(roots, list):
            errors.append(f"schema: {path}.root_ids must be an array")
            roots = []
        elif not _unique(roots):
            errors.append(f"schema: {path}.root_ids must contain unique IDs")
        for root_index, root_id in enumerate(roots):
            if not isinstance(root_id, str) or not re.fullmatch(r"[CA]\d{3}", root_id):
                errors.append(f"schema: {path}.root_ids[{root_index}] must match C### or A###")
        reason = entry.get("zero_claim_reason")
        if reason is not None and (not isinstance(reason, str) or not reason.strip()):
            errors.append(f"schema: {path}.zero_claim_reason must be non-empty or null")
        if roots and reason is not None:
            errors.append(f"schema: {path}: root_ids and zero_claim_reason are mutually exclusive")
        if not roots and (not isinstance(reason, str) or not reason.strip()):
            errors.append(f"schema: {path}: empty root_ids require zero_claim_reason")
    return errors


def _evidence_shape_errors(locator: Any, path: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(locator, Mapping):
        return [f"schema: {path} must be an object"]
    required = {"block_id", "pages", "section_id", "cite", "figures", "tables", "equations"}
    for key in sorted(set(locator) - required):
        errors.append(f"schema: {path} has unexpected property {key!r}")
    for key in sorted(required - set(locator)):
        errors.append(f"schema: {path} missing property {key!r}")
    if not isinstance(locator.get("block_id"), str) or not locator.get("block_id", "").strip():
        errors.append(f"schema: {path}.block_id must be non-empty")
    pages = locator.get("pages")
    if not isinstance(pages, list) or not pages or any(
        not isinstance(page, int) or isinstance(page, bool) or page < 1 for page in pages
    ):
        errors.append(f"schema: {path}.pages must be non-empty positive integers")
    elif not _unique(pages):
        errors.append(f"schema: {path}.pages must contain unique values")
    section_id = locator.get("section_id")
    if not isinstance(section_id, str) or not re.fullmatch(r"S\d+", section_id):
        errors.append(f"schema: {path}.section_id must match S###")
    for field, pattern in (("cite", r"REF\d+"), ("figures", r"F\d+"), ("tables", r"T\d+")):
        values = locator.get(field)
        if not isinstance(values, list) or any(not isinstance(value, str) or not re.fullmatch(pattern, value) for value in values):
            errors.append(f"schema: {path}.{field} has invalid values")
        elif not _unique(values):
            errors.append(f"schema: {path}.{field} must contain unique values")
    equations = locator.get("equations")
    if not isinstance(equations, list) or any(not isinstance(value, str) or not value.strip() for value in equations):
        errors.append(f"schema: {path}.equations must be a string array")
    elif not _unique(equations):
        errors.append(f"schema: {path}.equations must contain unique values")
    return errors


def _jsonschema_errors(forest: Any, schema_path: Path) -> list[str]:
    """Use jsonschema when installed, but keep the CLI usable without it."""

    if not schema_path.exists():
        return []
    try:
        import jsonschema  # type: ignore
    except ImportError:
        return []
    schema = _read_json(schema_path, "claim-forest schema")
    if not isinstance(schema, Mapping):
        return [f"schema file is not a JSON object: {schema_path}"]
    validator = jsonschema.Draft202012Validator(schema)
    errors: list[str] = []
    for error in sorted(validator.iter_errors(forest), key=lambda item: list(item.absolute_path)):
        path = "".join(
            f"[{part}]" if isinstance(part, int) else f".{part}" for part in error.absolute_path
        ).lstrip(".")
        errors.append(f"schema: {path or '<root>'}: {error.message}")
    return errors


def _semantic_errors(
    source: Mapping[str, Any], forest: Mapping[str, Any], source_path: Path, forest_path: Path
) -> list[str]:
    errors: list[str] = []
    blocks, sections, references, figure_and_table_ids = _source_indexes(source)
    figure_ids = {
        entry_id
        for entry_id in figure_and_table_ids
        if entry_id in {
            entry.get("id")
            for entry in _as_list(source.get("figures"))
            if isinstance(entry, Mapping)
        }
    }
    table_ids = set(figure_and_table_ids) - figure_ids
    headings = _heading_by_block(blocks)

    binding = forest.get("source")
    if isinstance(binding, Mapping):
        actual_hash = _sha256(source_path)
        expected_hash = binding.get("sha256")
        if isinstance(expected_hash, str) and expected_hash.lower() != actual_hash:
            errors.append(
                "source binding: sha256 does not match source map bytes "
                f"(expected {expected_hash}, actual {actual_hash})"
            )
        binding_file = binding.get("file")
        if isinstance(binding_file, str) and not _path_file_matches(binding_file, source_path, forest_path):
            errors.append(
                "source binding: file does not identify supplied source map "
                f"({binding_file!r} != {source_path.name!r})"
            )
        for field in ("format", "schema_version", "status", "warnings"):
            if binding.get(field) != source.get(field):
                errors.append(f"source binding: {field} must equal source map {field}")

    claims = [claim for claim in _as_list(forest.get("claims")) if isinstance(claim, Mapping)]
    claim_by_id: dict[str, Mapping[str, Any]] = {}
    for index, claim in enumerate(claims):
        claim_id = claim.get("id")
        if isinstance(claim_id, str):
            if claim_id in claim_by_id:
                errors.append(f"claims: duplicate id {claim_id!r}")
            else:
                claim_by_id[claim_id] = claim
    for prefix in ("A", "C"):
        values = sorted(
            int(claim_id[1:])
            for claim_id in claim_by_id
            if claim_id.startswith(prefix) and claim_id[1:].isdigit()
        )
        expected = list(range(1, len(values) + 1))
        if values != expected:
            errors.append(
                f"claims: {prefix} IDs must be unique and sequential from {prefix}001"
            )

    parent_of: dict[str, str] = {}
    children_by_id: dict[str, list[str]] = {}
    for claim_id, claim in claim_by_id.items():
        children = [child for child in _as_list(claim.get("children")) if isinstance(child, str)]
        children_by_id[claim_id] = children
        for child in children:
            if child not in claim_by_id:
                errors.append(f"claims[{claim_id}].children: unknown claim {child!r}")
            elif child in parent_of:
                errors.append(
                    f"claims: child {child!r} has multiple parents ({parent_of[child]!r}, {claim_id!r})"
                )
            else:
                parent_of[child] = claim_id

    source_block_entries = [entry for entry in _as_list(forest.get("source_blocks")) if isinstance(entry, Mapping)]
    forest_blocks: dict[str, Mapping[str, Any]] = {}
    for index, entry in enumerate(source_block_entries):
        block_id = entry.get("block_id")
        if not isinstance(block_id, str):
            continue
        if block_id in forest_blocks:
            errors.append(f"source_blocks: duplicate block_id {block_id!r}")
        else:
            forest_blocks[block_id] = entry
        source_block = blocks.get(block_id)
        if source_block is None:
            errors.append(f"source_blocks[{index}]: unknown source block {block_id!r}")
            continue
        context = entry.get("context")
        if not isinstance(context, Mapping):
            continue
        if context.get("section_id") != source_block.get("section_id"):
            errors.append(f"source_blocks[{index}].context.section_id: mismatch for {block_id!r}")
        section_id = source_block.get("section_id")
        expected_section = sections.get(section_id, {}).get("title") if isinstance(section_id, str) else None
        if expected_section is not None and context.get("section") != expected_section:
            errors.append(f"source_blocks[{index}].context.section: mismatch for {block_id!r}")
        if context.get("heading") != headings.get(block_id):
            errors.append(f"source_blocks[{index}].context.heading: mismatch for {block_id!r}")

    missing_entries = sorted(set(blocks) - set(forest_blocks))
    extra_entries = sorted(set(forest_blocks) - set(blocks))
    for block_id in missing_entries:
        errors.append(f"coverage: source block {block_id!r} has no source_blocks entry")
    for block_id in extra_entries:
        errors.append(f"coverage: source_blocks entry {block_id!r} is not in source map")

    covered_roots: set[str] = set()
    for index, entry in enumerate(source_block_entries):
        block_id = entry.get("block_id")
        if not isinstance(block_id, str):
            continue
        roots = _as_list(entry.get("root_ids"))
        reason = entry.get("zero_claim_reason")
        if roots and reason is not None:
            errors.append(f"source_blocks[{index}]: roots and zero_claim_reason conflict")
        if not roots and (not isinstance(reason, str) or not reason.strip()):
            errors.append(f"source_blocks[{index}]: empty roots require zero_claim_reason")
        for root_id in roots:
            if not isinstance(root_id, str):
                continue
            covered_roots.add(root_id)
            if root_id not in claim_by_id:
                errors.append(f"source_blocks[{index}].root_ids: unknown claim {root_id!r}")
                continue
            if root_id in parent_of:
                errors.append(f"source_blocks[{index}].root_ids: {root_id!r} is a child and cannot be a root")
            if not any(
                isinstance(locator, Mapping) and locator.get("block_id") == block_id
                for locator in _as_list(claim_by_id[root_id].get("evidence"))
            ):
                errors.append(f"source_blocks[{index}].root_ids: {root_id!r} lacks evidence for {block_id!r}")

    evidenced_blocks: set[str] = set()
    for claim_index, claim in enumerate(claims):
        for evidence_index, locator in enumerate(_as_list(claim.get("evidence"))):
            if not isinstance(locator, Mapping):
                continue
            block_id = locator.get("block_id")
            if not isinstance(block_id, str):
                continue
            source_block = blocks.get(block_id)
            if source_block is None:
                errors.append(f"claims[{claim_index}].evidence[{evidence_index}]: unknown source block {block_id!r}")
                continue
            evidenced_blocks.add(block_id)
            if locator.get("section_id") != source_block.get("section_id"):
                errors.append(f"claims[{claim_index}].evidence[{evidence_index}].section_id: mismatch for {block_id!r}")
            pages = locator.get("pages")
            source_pages = source_block.get("pages")
            if isinstance(pages, list) and isinstance(source_pages, list):
                for page in pages:
                    if page not in source_pages:
                        errors.append(f"claims[{claim_index}].evidence[{evidence_index}]: page {page!r} not on {block_id!r}")
            for field, source_field, known_ids in (
                ("cite", "citations", set(references)),
                ("figures", "figure_refs", figure_ids),
                ("tables", "table_refs", table_ids),
            ):
                values = locator.get(field)
                source_values = source_block.get(source_field)
                if not isinstance(values, list):
                    continue
                source_value_set = set(source_values) if isinstance(source_values, list) else set()
                for value in values:
                    if value not in known_ids:
                        errors.append(f"claims[{claim_index}].evidence[{evidence_index}].{field}: unknown {value!r}")
                    if value not in source_value_set:
                        errors.append(f"claims[{claim_index}].evidence[{evidence_index}].{field}: {value!r} not attached to {block_id!r}")
            for equation_id in _as_list(locator.get("equations")):
                equation = blocks.get(equation_id)
                if equation is None:
                    errors.append(f"claims[{claim_index}].evidence[{evidence_index}].equations: unknown {equation_id!r}")
                elif equation.get("kind") != "equation":
                    errors.append(f"claims[{claim_index}].evidence[{evidence_index}].equations: {equation_id!r} is not an equation block")
                else:
                    evidenced_blocks.add(equation_id)

    zero_blocks = {
        entry.get("block_id")
        for entry in source_block_entries
        if isinstance(entry, Mapping) and not _as_list(entry.get("root_ids"))
    }
    for block_id in sorted(evidenced_blocks & zero_blocks):
        errors.append(f"coverage: zero-claim source block {block_id!r} has claim evidence")
    for block_id in sorted(set(blocks) - evidenced_blocks - zero_blocks):
        errors.append(f"coverage: source block {block_id!r} is neither evidenced nor zero-claim")

    reachable: set[str] = set()
    visiting: set[str] = set()

    def visit(claim_id: str) -> None:
        if claim_id in visiting:
            errors.append(f"claims: cycle detected at {claim_id!r}")
            return
        if claim_id in reachable or claim_id not in claim_by_id:
            return
        visiting.add(claim_id)
        reachable.add(claim_id)
        for child_id in children_by_id.get(claim_id, []):
            visit(child_id)
        visiting.remove(claim_id)

    for root_id in covered_roots:
        visit(root_id)
    for claim_id in sorted(set(claim_by_id) - reachable):
        errors.append(f"claims: claim {claim_id!r} is unreachable from source-block roots")
    if forest.get("status") == "complete" and _as_list(forest.get("warnings")):
        errors.append("status: a complete claim forest must have no warnings")
    return errors


def validate_paths(
    source_path: Path, forest_path: Path, schema_path: Path | None = None
) -> list[str]:
    source = _read_json(source_path, "source map")
    forest = _read_json(forest_path, "claim forest")
    errors = _source_errors(source)
    errors.extend(_schema_errors(forest))
    schema_file = schema_path if schema_path is not None else DEFAULT_SCHEMA
    errors.extend(_jsonschema_errors(forest, schema_file))
    if errors:
        return errors
    if not isinstance(source, Mapping) or not isinstance(forest, Mapping):
        return errors
    errors.extend(_semantic_errors(source, forest, source_path, forest_path))
    return errors


def validate_command(source_path: Path, forest_path: Path, schema_path: Path | None) -> int:
    try:
        errors = validate_paths(source_path, forest_path, schema_path)
    except ForestError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(f"FAIL ({len(errors)} error{'s' if len(errors) != 1 else ''})", file=sys.stderr)
        return 1
    print("PASS: DianaClaimForest v0.1 schema, source binding, coverage, and forest checks passed")
    return 0


def stats(forest_path: Path, source_path: Path | None) -> int:
    forest = _read_json(forest_path, "claim forest")
    if not isinstance(forest, Mapping):
        print("ERROR: claim forest must be a JSON object", file=sys.stderr)
        return 1
    claims = [claim for claim in _as_list(forest.get("claims")) if isinstance(claim, Mapping)]
    source_blocks = [entry for entry in _as_list(forest.get("source_blocks")) if isinstance(entry, Mapping)]
    parents = [claim for claim in claims if isinstance(claim.get("id"), str) and claim["id"].startswith("C")]
    leaves = [claim for claim in claims if isinstance(claim.get("id"), str) and claim["id"].startswith("A")]
    evidenced = {
        locator.get("block_id")
        for claim in claims
        for locator in _as_list(claim.get("evidence"))
        if isinstance(locator, Mapping) and isinstance(locator.get("block_id"), str)
    }
    zero = {
        entry.get("block_id")
        for entry in source_blocks
        if not _as_list(entry.get("root_ids")) and isinstance(entry.get("block_id"), str)
    }
    source_hash = forest.get("source", {}).get("sha256") if isinstance(forest.get("source"), Mapping) else None
    source_match: bool | None = None
    source_summary: dict[str, Any] = {}
    if source_path is not None:
        source = _read_json(source_path, "source map")
        if isinstance(source, Mapping):
            source_hash_actual = _sha256(source_path)
            source_match = source_hash == source_hash_actual
            source_summary = {
                "source_file": str(source_path),
                "source_sha256": source_hash_actual,
                "source_block_count": len(_as_list(source.get("blocks"))),
                "covered_block_count": len(set(evidenced) | zero),
                "missing_block_count": len(set(
                    block.get("id") for block in _as_list(source.get("blocks")) if isinstance(block, Mapping)
                ) - (set(evidenced) | zero)),
                "source_hash_matches_forest": source_match,
            }
    result = {
        "forest_file": str(forest_path),
        "forest_sha256": _sha256(forest_path),
        "source_binding_sha256": source_hash,
        "forest_status": forest.get("status"),
        "claim_count": len(claims),
        "parent_count": len(parents),
        "leaf_count": len(leaves),
        "counts_by_role": _counter_dict(str(claim.get("role")) for claim in claims),
        "counts_by_status": _counter_dict(str(claim.get("status")) for claim in claims),
        "source_block_entry_count": len(source_blocks),
        "evidenced_block_count": len(evidenced),
        "zero_claim_block_count": len(zero),
        "covered_block_count": len(evidenced | zero),
        "warning_count": len(_as_list(forest.get("warnings"))),
    }
    if source_summary:
        result["source"] = source_summary
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Prepare, integrate, validate, and summarize a Diana Stage-02 local claim forest."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    preflight_parser = subparsers.add_parser("preflight", help="check and summarize a Stage-01 source map")
    preflight_parser.add_argument("source", type=Path, help="reviewed paper.source.json")

    prepare_parser = subparsers.add_parser("prepare", help="write a claim-free source ledger")
    prepare_parser.add_argument("source", type=Path, help="reviewed paper.source.json")
    prepare_parser.add_argument("output", type=Path, help="source-ledger JSON output path")

    integrate_parser = subparsers.add_parser("integrate", help="integrate reviewed local-forest fragments")
    integrate_parser.add_argument("source", type=Path, help="reviewed paper.source.json")
    integrate_parser.add_argument("output", type=Path, help="paper.claim-forest.json output path")
    integrate_parser.add_argument("fragments", type=Path, nargs="+", help="one or more fragment JSON paths")

    validate_parser = subparsers.add_parser("validate", help="validate a claim forest against its source map")
    validate_parser.add_argument("source", type=Path, help="reviewed paper.source.json")
    validate_parser.add_argument("forest", type=Path, help="paper.claim-forest.json")
    validate_parser.add_argument("--schema", type=Path, default=None, help=f"optional schema path (default: {DEFAULT_SCHEMA})")

    stats_parser = subparsers.add_parser("stats", help="print claim, role, coverage, and SHA statistics")
    stats_parser.add_argument("forest", type=Path, help="paper.claim-forest.json")
    stats_parser.add_argument("--source", type=Path, default=None, help="optional Stage-01 source map for coverage/hash comparison")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "preflight":
            return preflight(args.source)
        if args.command == "prepare":
            return prepare(args.source, args.output)
        if args.command == "integrate":
            return integrate(args.source, args.output, args.fragments)
        if args.command == "validate":
            return validate_command(args.source, args.forest, args.schema)
        if args.command == "stats":
            return stats(args.forest, args.source)
    except ForestError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
