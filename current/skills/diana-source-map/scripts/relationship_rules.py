"""Bounded, paper-specific matching for figure, table, and supplement links.

Patterns are deliberately the only source of matches.  They are compiled with
``re.IGNORECASE`` for every profile; a profile cannot opt into other flags.
"""

from __future__ import annotations

import re
from typing import Any


FIELDS = ("figure_refs", "table_refs", "supplement_refs")
_PROFILE_KEYS = {"rules", "examples"}
_RULE_KEYS = {"field", "pattern", "targets"}
_EXAMPLE_KEYS = {"text", *FIELDS}
_ID_PATTERNS = {
    "figure_refs": re.compile(r"F\d+"),
    "table_refs": re.compile(r"T\d+"),
    "supplement_refs": re.compile(r"SUP[A-Z]+\d+"),
}


def _fail(message: str) -> None:
    raise ValueError(f"relationship rules: {message}")


def _expect(condition: bool, message: str) -> None:
    if not condition:
        _fail(message)


def _validate_id(field: str, identifier: Any, where: str) -> None:
    pattern = _ID_PATTERNS[field]
    _expect(
        isinstance(identifier, str) and pattern.fullmatch(identifier) is not None,
        f"{where} has invalid {field} ID {identifier!r}; expected {pattern.pattern}",
    )


def _validate_expected_ids(value: Any, field: str, where: str) -> list[str]:
    _expect(isinstance(value, list), f"{where} must be a list")
    result: list[str] = []
    for offset, identifier in enumerate(value):
        _validate_id(field, identifier, f"{where}[{offset}]")
        _expect(identifier not in result, f"{where} contains duplicate ID {identifier!r}")
        result.append(identifier)
    return result


def _validate_targets(value: Any, field: str, rule_index: int) -> dict[str, tuple[str, ...]]:
    where = f"rule {rule_index} targets"
    _expect(isinstance(value, dict) and value, f"{where} must be a non-empty object")
    result: dict[str, tuple[str, ...]] = {}
    source_labels: dict[str, str] = {}
    for raw_label, raw_ids in value.items():
        _expect(isinstance(raw_label, str) and raw_label != "", f"{where} labels must be non-empty strings")
        ids = _validate_expected_ids(raw_ids, field, f"{where}[{raw_label!r}]")
        _expect(ids, f"{where}[{raw_label!r}] must contain at least one ID")
        key = raw_label.casefold()
        if key in result:
            _expect(
                result[key] == tuple(ids),
                f"{where} has conflicting case-folded aliases {source_labels[key]!r} and {raw_label!r}",
            )
            continue
        result[key] = tuple(ids)
        source_labels[key] = raw_label
    return result


def _minimum_width(pattern: str) -> int | None:
    """Return the regex parser's minimum width when available."""

    try:
        # ``re._parser`` is the parser used by the stdlib ``re`` module.  It
        # lets us reject zero-width expressions even when the empty string is
        # not itself a match (for example, a positive look-ahead).
        parsed = re._parser.parse(pattern, re.IGNORECASE)  # type: ignore[attr-defined]
        return parsed.getwidth()[0]
    except (AttributeError, TypeError, ValueError):
        return None


def _compile_rule(raw_rule: Any, index: int) -> dict[str, Any]:
    _expect(isinstance(raw_rule, dict), f"rule {index} must be an object")
    _expect(set(raw_rule) == _RULE_KEYS, f"rule {index} must contain only field, pattern, and targets")
    field = raw_rule["field"]
    _expect(field in FIELDS, f"rule {index} has unsupported field {field!r}")
    pattern = raw_rule["pattern"]
    _expect(isinstance(pattern, str) and pattern != "", f"rule {index} pattern must be a non-empty string")
    try:
        regex = re.compile(pattern, re.IGNORECASE)
    except (re.error, TypeError) as exc:
        _fail(f"rule {index} has invalid regex: {exc}")
    if _minimum_width(pattern) == 0:
        _fail(f"rule {index} regex can match an empty span")
    _expect("label" in regex.groupindex, f"rule {index} regex must define a named 'label' group")
    targets = _validate_targets(raw_rule["targets"], field, index)
    return {"index": index, "field": field, "pattern": pattern, "regex": regex, "targets": targets}


def _validate_example(raw_example: Any, index: int) -> tuple[str, dict[str, list[str]]]:
    _expect(isinstance(raw_example, dict), f"example {index} must be an object")
    _expect(set(raw_example) == _EXAMPLE_KEYS, f"example {index} has an invalid schema")
    text = raw_example["text"]
    _expect(isinstance(text, str), f"example {index} text must be a string")
    expected = {
        field: _validate_expected_ids(raw_example[field], field, f"example {index} {field}")
        for field in FIELDS
    }
    return text, expected


def _strictly_contains(outer: dict[str, Any], inner: dict[str, Any]) -> bool:
    return (
        outer["start"] <= inner["start"]
        and inner["end"] <= outer["end"]
        and (outer["start"] < inner["start"] or inner["end"] < outer["end"])
    )


def _overlap(left: dict[str, Any], right: dict[str, Any]) -> bool:
    return max(left["start"], right["start"]) < min(left["end"], right["end"])


def _describe(candidate: dict[str, Any]) -> str:
    return f"rule {candidate['rule_index']} {candidate['field']} span {candidate['start']}:{candidate['end']}"


def _resolve(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not candidates:
        return []

    # A complete mention owns every strictly nested mention, independent of
    # field.  Remove those inner candidates before checking true conflicts.
    owned = [
        candidate
        for candidate in candidates
        if not any(
            other is not candidate and _strictly_contains(other, candidate)
            for other in candidates
        )
    ]
    ordered = sorted(owned, key=lambda item: (item["start"], item["end"], item["rule_index"]))
    winners: list[dict[str, Any]] = []
    for candidate in ordered:
        duplicate = False
        for previous in winners:
            if candidate["start"] == previous["start"] and candidate["end"] == previous["end"]:
                if (candidate["field"], candidate["ids"]) != (previous["field"], previous["ids"]):
                    _fail(f"equal-span conflict between {_describe(previous)} and {_describe(candidate)}")
                duplicate = True
                break
            if _overlap(previous, candidate):
                _fail(f"partial-overlap conflict between {_describe(previous)} and {_describe(candidate)}")
        if not duplicate:
            winners.append(candidate)
    return winners


def _matched_candidates(text: str, compiled: dict[str, Any]) -> list[dict[str, Any]]:
    _expect(isinstance(text, str), "text must be a string")
    _expect(
        isinstance(compiled, dict) and compiled.get("_relationship_rules_compiled") is True,
        "compiled must be the result of compile_rules(profile)",
    )
    candidates: list[dict[str, Any]] = []
    for rule in compiled["rules"]:
        for match in rule["regex"].finditer(text):
            start, end = match.span()
            if start == end:
                _fail(f"rule {rule['index']} produced an empty match at {start}")
            label = match.group("label")
            if not isinstance(label, str) or label == "":
                _fail(f"rule {rule['index']} produced an empty captured label at {start}")
            key = label.casefold()
            candidates.append(
                {
                    "start": start,
                    "end": end,
                    "field": rule["field"],
                    "ids": rule["targets"].get(key),
                    "label": label,
                    "rule_index": rule["index"],
                }
            )
    winners = _resolve(candidates)
    for candidate in winners:
        if candidate["ids"] is None:
            _fail(f"rule {candidate['rule_index']} has unknown captured label {candidate['label']!r}")
    return winners


def _result(candidates: list[dict[str, Any]]) -> dict[str, list[str]]:
    result = {field: [] for field in FIELDS}
    for candidate in candidates:
        output = result[candidate["field"]]
        for identifier in candidate["ids"]:
            if identifier not in output:
                output.append(identifier)
    return result


def compile_rules(profile: Any) -> dict[str, Any]:
    """Validate a profile, compile its patterns, and validate its examples."""

    _expect(isinstance(profile, dict), "profile must be an object")
    _expect(set(profile) == _PROFILE_KEYS, "profile must contain only rules and examples")
    raw_rules = profile["rules"]
    raw_examples = profile["examples"]
    _expect(isinstance(raw_rules, list), "rules must be a list")
    _expect(isinstance(raw_examples, list), "examples must be a list")

    rules = [_compile_rule(raw_rule, index) for index, raw_rule in enumerate(raw_rules)]
    compiled: dict[str, Any] = {"_relationship_rules_compiled": True, "rules": rules}
    exercised: set[int] = set()
    for example_index, raw_example in enumerate(raw_examples):
        text, expected = _validate_example(raw_example, example_index)
        candidates = _matched_candidates(text, compiled)
        actual = _result(candidates)
        if actual != expected:
            _fail(f"example {example_index} expected {expected!r}, matched {actual!r}")
        exercised.update(candidate["rule_index"] for candidate in candidates)

    missing = [index for index in range(len(rules)) if index not in exercised]
    _expect(not missing, f"rules require an example that exercises each rule; missing {missing}")
    return compiled


def match_relationships(text: str, compiled: dict[str, Any]) -> dict[str, list[str]]:
    """Return source-ordered, unique links for all three relationship fields."""

    return _result(_matched_candidates(text, compiled))

