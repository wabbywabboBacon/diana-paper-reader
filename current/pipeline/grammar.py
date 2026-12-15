"""Diana v2 statement projection and offline reading-map contract checks."""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import re


TYPES = ("question", "hypothesis", "prediction", "method", "finding",
         "interpretation", "definition", "assumption")
LINK_TYPES = ("Process", "Supports", "Challenges", "Explains", "Motivates", "Reference")
SYMBOLS = {"gt": ">", "lt": "<", "equals": "=", "neq": "≠", "approx": "≈", "up": "↑", "down": "↓",
           "pos": "↔", "neg": "↔", "corr": "↔", "association": "↔",
           "affects": "—affects→", "predicts": "—predicts→", "define": ":=",
           "add": "+", "subtract": "−", "multiply": "×", "divide": "÷",
           "slope_pos": "↗", "slope_neg": "↘", "lte": "≤", "gte": "≥"}
BINARY = set(SYMBOLS) - {"up", "down"}
ROW_FIELDS = ("a", "op", "b", "qual", "aspect")
VERBS = {
    "reflect", "explain", "depend on", "require", "increase", "decrease", "compare",
    "measure", "calibrate", "select", "record", "swap", "remove", "estimate from",
    "average across", "compare across", "check", "report", "retain", "mix", "prepare",
    "randomize", "score on", "apply to", "bake", "test", "display", "match",
    "regress on", "partition into", "average within", "reassign via", "decide from",
    "rank correlation",
}
PREPOSITIONS = set("with via by in across for as on into over near from at of within to after "
                   "under between through against before around along toward towards about out".split())
FORBIDDEN = set("may might could should can cannot must would will shall not never no does do did "
                "is are was were am be being been has had ought perhaps possibly probably potentially "
                "seems likely apparently also still both jointly more less and or the a an".split())
ALIASES = set(SYMBOLS.values()) | {
    "higher than", "greater than", "lower than", "less than", "more than", "exceed", "exceeds",
    "exceeded", "is greater than", "is less than", "equal", "equal to", "approximate", "predict",
    "affect", "correlate", "correlate with", "associate with", "rise", "fall",
    "compare with", "match to", "mix for", "measure in", "average over",
}
VERB_PATTERN = r"^[a-z]+(?:-[a-z]+)*$"
METHOD_LABELS = {
    "partition into": ("Divide", "into"), "decide from": ("Decide whether to accept", "using"),
    "compare": ("Compare", "with"), "reassign via": ("Reassign", "by"),
    "match": ("Match", "to"), "rank correlation": ("Calculate rank correlations of", "with"),
    "measure": ("Measure", "in"), "mix": ("Mix", "for"),
}
# Block ordinary inflections of known roots without guessing that all words
# ending in s are inflected. Scientific verbs such as "assess" must still work.
for _root in {v.split()[0] for v in VERBS}:
    FORBIDDEN.update({_root + "s", _root + "es", _root.removesuffix("e") + "ed",
                      _root.removesuffix("e") + "ing"})
FORBIDDEN.update({"applies", "applied", "swapped", "swapping", "associated", "correlated"})


def vocabulary():
    """Machine-readable contract shared with the offline reader's validator."""
    return {"symbols": dict(SYMBOLS), "verbs": sorted(VERBS), "prepositions": sorted(PREPOSITIONS),
            "forbidden": sorted(FORBIDDEN), "aliases": sorted(ALIASES), "pattern": VERB_PATTERN}


def validate_verbs(verbs):
    """Return the accepted additional operations for a paper."""
    _require(isinstance(verbs, dict), "verbs must map a custom operation to a short example")
    for op, example in verbs.items():
        _require(_text(op) and _text(example), f"verbs: {op!r} requires a short example")
        _require(op not in ALIASES and op not in SYMBOLS and op not in VERBS,
                 f"verbs: {op!r} must use its canonical operation code")
        words = op.split(" ")
        _require((len(words) == 1 or len(words) == 2 and words[1] in PREPOSITIONS)
                 and re.fullmatch(VERB_PATTERN, words[0])
                 and words[0] not in FORBIDDEN | PREPOSITIONS,
                 f"verbs: {op!r} needs a base verb and at most one preposition")
    return verbs


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _text(s):
    return isinstance(s, str) and bool(s.strip())


def enabled(draft, *upstream):
    """Legacy collections remain consumable. Version transitions require review."""
    values = [x.get("diana_version", 1) for x in (draft, *upstream)]
    _require(all(type(v) is int and v in (1, 2) for v in values), "Unsupported diana_version")
    _require(len(set(values)) == 1, "diana_version differs between decisions and upstream records")
    for doc in (draft, *upstream):
        if "statement_grammar" in doc:
            _require(values[0] == 2 and type(doc["statement_grammar"]) is int and doc["statement_grammar"] == 2,
                     "Unsupported statement_grammar")
    return values[0] == 2


def _refs(value, where):
    _require(isinstance(value, list), f"{where}: expected an array of [block, frame] pairs")
    refs = []
    for pair in value:
        _require(isinstance(pair, (list, tuple)) and len(pair) == 2 and all(map(_text, pair)),
                 f"{where}: invalid [block, frame] pair")
        refs.append(tuple(pair))
    _require(len(refs) == len(set(refs)), f"{where}: repeated statement reference")
    return refs


def _operand(value, kind, where, verbs, references, depth, front):
    if isinstance(value, str):
        _require(_text(value), f"{where}: empty operand")
        return
    _require(isinstance(value, dict), f"{where}: expected text, grouped items or a grouped expression")
    if "items" in value:
        items = value["items"]
        _require(set(value) <= {"items", "qual"} and isinstance(items, list) and len(items) >= 2
                 and all(_text(s) and s.strip() != "?" for s in items)
                 and isinstance(value.get("qual", ""), str), f"{where}: invalid grouped items")
        return
    _require("expr" in value and set(value) <= {"expr", "refs", "label"},
             f"{where}: expected a grouped expression")
    if "label" in value or (front and depth == 2):
        _require(_text(value.get("label")), f"{where}: grouped expression needs a short label")
    refs = _refs(value.get("refs", []), where)
    if references is not None:
        references.update(refs)
    child = value["expr"]
    _require(isinstance(child, dict) and set(child) <= STATEMENT_FIELDS, f"{where}: invalid nested statement")
    child_kind = child.get("type", "finding")
    _require(child_kind in TYPES, f"{where}: invalid nested type")
    _row(child, child_kind, where, verbs, references, depth + 1, front)


STATEMENT_FIELDS = set(ROW_FIELDS) | {"type", "condition", "negated", "strength"}


def _row(row, kind, where, verbs, references=None, depth=0, front=False):
    _require(isinstance(row, dict), f"{where}: expected a row")
    for key in ("op", "qual", "aspect", "condition", "strength"):
        _require(isinstance(row.get(key, ""), str), f"{where}: {key} must be text")
    a, op, b = row.get("a"), row.get("op"), row.get("b", "")
    _require(_text(op), f"{where}: op required")
    _require(row.get("type", kind) == kind, f"{where}: mixed statement types on one front")
    _require(type(row.get("negated", False)) is bool, f"{where}: negated must be boolean")
    _require(op not in BINARY or b != "", f"{where}: {op} requires b")
    if verbs is None:  # Compatibility only for previously exported RC1 maps.
        _require(_text(a) and isinstance(b, str) and (op not in BINARY or _text(b)), f"{where}: invalid RC1 operands")
    else:
        _require(op in SYMBOLS or op in VERBS or op in verbs, f"{where}: undeclared operation {op!r}")
        _operand(a, kind, f"{where}.a", verbs, references, depth, front)
        if b != "":
            _operand(b, kind, f"{where}.b", verbs, references, depth, front)
    unknown = sum(isinstance(v, str) and v.strip() == "?" for v in (a, b))
    _require(kind == "question" or not unknown, f"{where}: unknown operand outside question")
    _require(unknown != 2, f"{where}: both operands cannot be unknown")


def validate_statement(value, where, verbs=None, references=None):
    """A local 03B frame is already an addressable row. Its identity stays local."""
    _require(isinstance(value, dict) and value.get("type") in TYPES, f"{where}: v2 statement type required")
    _require(set(value) <= STATEMENT_FIELDS, f"{where}: unknown v2 statement field")
    _row(value, value["type"], where, validate_verbs(verbs) if verbs is not None else {}, references)


def validate_link(v, where):
    _require(isinstance(v, dict) and v.get("type") in LINK_TYPES, f"{where}: invalid v2 link type")
    _require(_text(v.get("reason")), f"{where}: short v2 reason required")
    role = v.get("role")
    _require(_text(role), f"{where}: v2 role required")
    process = role in ("input", "output", "next")
    _require(process == (v["type"] == "Process"), f"{where}: input/output/next only for Process")
    _require(role != "answer" or v["type"] == "Reference", f"{where}: answer must be a Reference")


def link_record(declaration, basis, where):
    _require(isinstance(declaration, dict), f"{where}: missing v2 connection")
    v = {"role": "other", "reason": basis, **declaration}
    validate_link(v, where)
    return v


def _check_front(front, owned, where, verbs, references=None):
    _require(isinstance(front, dict), f"{where}: missing v2 front")
    kind = front.get("type")
    _require(kind in (*TYPES, "heading"), f"{where}: invalid v2 statement type")
    _require(isinstance(front.get("condition"), str), f"{where}: condition text required")
    rows = front.get("rows")
    _require(isinstance(rows, list) and (not rows) == (kind == "heading"),
             f"{where}: substantive fronts need rows, headings have none")
    selected = set()
    for i, row in enumerate(rows):
        label = f"{where} row {i+1}"
        _row(row, kind, label, verbs, references, front=True)
        if verbs is not None:
            _require(set(row) <= STATEMENT_FIELDS | {"refs", "terms"}, f"{label}: unknown v2 row field")
        refs = _refs(row.get("refs"), label)
        _require(refs and set(refs) <= owned, f"{label}: missing or unowned statement references {set(refs)-owned}")
        selected.update(refs)
    return selected


def project_front(spec, frames, refs, where, verbs=None):
    """Select reviewed rows by address. Never derive an operator from title prose."""
    _require(len(refs) == len(set(refs)), f"{where}: repeated title statement")
    verbs = validate_verbs({} if verbs is None else verbs)
    statements = {}
    for ref in refs:
        st = frames[ref].get("v2")
        validate_statement(st, ref, verbs)
        statements[ref] = st
    kinds = {st["type"] for st in statements.values()}
    _require(len(kinds) <= 1, f"{where}: mixed statement types on one front")
    kind = next(iter(kinds), "heading")
    conditions = {st.get("condition", "") for st in statements.values()}
    common = next(iter(conditions)) if len(conditions) == 1 else ""
    front = {"type": kind, "condition": common, "rows": []}
    for ref, st in statements.items():
        row = {k: deepcopy(st.get(k, "")) for k in ROW_FIELDS}
        row.update({k: st[k] for k in ("negated", "strength") if k in st})
        if not common and st.get("condition"):
            row["qual"] = " · ".join(filter(None, (st["condition"], row["qual"])))
        front["rows"].append({**row, "refs": [list(ref)]})
    if "v2" in spec:
        proposed = deepcopy(spec["v2"])
        covered = _check_front(proposed, set(refs), where, verbs)
        _require(covered == set(refs) and proposed["type"] == kind, f"{where}: front type/reference coverage mismatch")
        if proposed != front:
            _require(_text(spec.get("v2_basis")), f"{where}: reviewed v2_basis required for revised front")
            for row in proposed["rows"]:
                _require(all(statements[tuple(ref)]["op"] == row["op"] for ref in row["refs"]),
                         f"{where}: front operation differs from 03B")
                for ref in row["refs"]:
                    st = statements[tuple(ref)]
                    _require(_signature(st) == _signature(row), f"{where}: front changes polarity, strength or grouping")
            front = proposed
    else:
        _check_front(front, set(refs), where, verbs)
    return front


def _signature(row):
    """A reviewed wording change cannot silently remove or reverse a nested assertion."""
    def operand(obj):
        if isinstance(obj, str):
            return "unknown" if obj.strip() == "?" else "text"
        if "items" in obj:
            return ("items", obj["items"], obj.get("qual", ""))
        return ("expr", obj["expr"], _refs(obj.get("refs", []), "grouped statement"))
    return (row.get("negated", False), row.get("strength", ""), operand(row["a"]), operand(row.get("b", "")))


def _operand_text(value, depth, front):
    if isinstance(value, str):
        return value
    if "items" in value:
        return " ".join(filter(None, ("[" + " & ".join(value["items"]) + "]", value.get("qual"))))
    if front and depth == 2:
        return "[" + value["label"] + "]"
    child = value["expr"]
    text = _expression_text(child, child.get("type", "finding"), depth + 1, front)
    return "[" + " · ".join(filter(None, (child.get("condition"), child.get("aspect"), text, child.get("qual")))) + "]"


def _expression_text(row, kind, depth, front):
    a = _operand_text(row["a"], depth, front)
    b = _operand_text(row.get("b", ""), depth, front)
    op = row["op"]
    negative = "✕ " if row.get("negated") else ""
    question = "?" if kind == "question" and "?" not in (a.strip(), b.strip()) else ""
    join = lambda *parts: " ".join(filter(None, parts))
    if op in SYMBOLS and op not in ("predicts", "affects"):
        prefix = "Test association ·" if kind == "method" and op == "association" else ""
        return join(prefix, a, negative + SYMBOLS[op] + question, b, {"pos": "[+]", "neg": "[−]"}.get(op))
    if kind == "method" and op not in SYMBOLS:
        verb, _, prep = op.partition(" ")
        verb, prep = METHOD_LABELS.get(op, (verb.capitalize(), prep))
        return join(negative + verb, a, prep if b else "", b)
    relation = negative + {"predicts": "predict", "affects": "affect"}.get(op, op) + question
    return join(a, "—" + relation + "→" if b else relation, b)


def front_text(front, *, full=False):
    """Compatibility text for the old reader, search and inline term checks."""
    lines = [front["condition"]]
    for row in front["rows"]:
        expression = _expression_text(row, front["type"], 0, not full)
        lines.extend((row.get("aspect"), expression, row.get("qual")))
    return "\n".join(filter(None, lines))


def _detail_rows(groups):
    for group in groups:
        for row in group.get("rows", []) + group.get("shared_settings", []):
            yield row
            yield from _detail_rows(row.get("reading_groups", []))
        yield from _detail_rows(group.get("children", []))


def validate_map(reading, *, strict=False):
    """Check the v2 layer, in addition to the normal map and rank validators."""
    _require(isinstance(reading, dict) and reading.get("format") == "diana.reading-map"
             and enabled(reading), "Expected diana.reading-map with diana_version 2")
    cards, links = reading.get("cards"), reading.get("links")
    _require(isinstance(cards, list) and cards and isinstance(links, list), "Expected cards and links arrays")
    rc2 = reading.get("statement_grammar") == 2
    _require(rc2 or (not strict and "verbs" not in reading), "Expected statement_grammar 2")
    verbs = validate_verbs(reading.get("verbs", {})) if rc2 else None
    references, targets = set(), set()
    owners, seen, counts = {}, set(), Counter()
    for card in cards:
        _require(isinstance(card, dict) and _text(card.get("id")), "Card requires an id")
        cid = card["id"]
        _require(cid not in owners, f"Duplicate card {cid}")
        owned = set(_refs(card.get("semantic_refs", []), cid))
        extra = set(_refs(card.get("front_semantic_refs", []), cid))
        _require(not extra or card.get("source_refs"), f"{cid}: additional front references require source evidence")
        targets.update(_check_front(card.get("v2"), owned | extra, cid, verbs, references))
        counts["rows"] += len(card["v2"]["rows"])
        owners[cid] = owned | extra | set(_refs(card.get("detail_semantic_refs", []), cid))
        if rc2:
            for row in _detail_rows(card.get("details", [])):
                label = f"{cid} detail {row.get('id')}"
                frame = row.get("semantic_payload", {}).get("frame", {})
                if "v2" in row or "semantic_expression" in row or "v2" in frame:
                    validate_statement(row.get("v2"), label, verbs, references)
                    refs = set(_refs(row.get("semantic_refs", []), label))
                    _require(refs and refs <= owners[cid], f"{label}: missing or unowned statement references")
                    targets.update(refs)
                    if "v2" in frame:
                        _require(frame["v2"] == row["v2"], f"{label}: detail statement differs from 03B")
    _require(references <= targets, f"Unknown grouped statement references {sorted(references - targets)}")
    for link in links:
        _require(isinstance(link, dict) and _text(link.get("id")), "Link requires an id")
        lid = link["id"]
        _require(lid not in seen, f"Duplicate link {lid}")
        seen.add(lid)
        for side in ("source", "target"):
            cid = link.get(side)
            _require(_text(cid) and cid in owners, f"{lid}: unknown {side} card")
            refs = _refs(link.get(side + "_semantic_refs", []), f"{lid} {side}")
            _require(set(refs) <= owners[cid], f"{lid}: {side} refs outside {cid}")
        if link.get("kind") == "containment":
            continue
        validate_link(link.get("v2"), lid)
        counts[link["v2"]["type"]] += 1
    return {"cards": len(cards), "links": len(links), **counts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Validate Diana v2 reading statements and connections")
    parser.add_argument("map", type=Path)
    parser.add_argument("--strict", action="store_true", help="Require the new statement grammar, rejecting RC1 maps")
    args = parser.parse_args()
    try:
        print(json.dumps(validate_map(json.loads(args.map.read_bytes()), strict=args.strict), sort_keys=True))
    except (OSError, ValueError, RecursionError) as error:
        parser.error(str(error))
