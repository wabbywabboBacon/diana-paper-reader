"""Compile reviewed Stage 05 declarations without changing scientific inputs."""
from __future__ import annotations

import json
import hashlib
import re
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
from urllib.parse import quote

from .reading_polish import apply_coverage, ground_help
from .detail_reading import apply_detail_reading, assertion_purpose, inherited_headings
from .reading_equations import compile_equations
from .ranking import compile_ranking
from . import grammar


PARTS = ("background", "methods", "results", "discussion")
MODIFIERS = {
    "ARGM-TMP": "Timing", "ARGM-LOC": "Location", "ARGM-MNR": "How",
    "ARGM-CAU": "Reason", "ARGM-PRP": "Purpose", "ARGM-EXT": "Value or extent",
    "ARGM-CND": "Conditions",
}
MOUNT = re.compile(
    r'(getElementById\("root"\)\)\.render\(\(0,[\w$]+\.jsx\)\([\w$]+,'
    r'\{children:\(0,[\w$]+\.jsx\)\([\w$]+,)\{\}(\)\}\)\);)'
)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _text(obj, key, where):
    value = obj.get(key)
    _require(isinstance(value, str) and value.strip(), f"{where}: missing {key}")
    return value


def _uid(*parts):
    return ":".join(quote(part, safe="") for part in parts)


def _unique(values):
    return list(dict.fromkeys(values))


def _index(rows, key, where):
    result = {}
    for row in rows:
        identity = _text(row, key, where)
        _require(identity not in result, f"{where}: duplicate {identity}")
        result[identity] = row
    return result


def _ref(value, where):
    _require(
        isinstance(value, (list, tuple)) and len(value) == 2
        and all(isinstance(item, str) and item for item in value),
        f"{where}: expected packet-qualified semantic ID, got {value!r}",
    )
    return tuple(value)


def _members(values, known, where):
    missing = set(values) - set(known)
    _require(not missing, f"{where}: unknown IDs {sorted(missing)}")


def _coverage(actual, expected, where):
    _members(actual, expected, where)
    missing = set(expected) - set(actual)
    _require(not missing, f"{where}: missing IDs {sorted(missing)}")


def _group(identity, label, **fields):
    return {
        "id": identity, "label": label, "arrangement": None, "rows": [],
        "children": [], "shared_settings": [], **fields,
    }


def _serialized(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"


def render_html(reading: dict, template_path: Path) -> str:
    """Preload the existing reader through its App initialPaper argument."""
    html = template_path.read_text(encoding="utf-8")
    payload_id = "diana-preloaded-reading"
    root = '<div id="root"></div>'
    _require(html.count(root) == 1 and payload_id not in html,
             "Reader template is missing its unique unpopulated root")
    _require(len(list(MOUNT.finditer(html))) == 1,
             "Reader template is missing its unique unpopulated App mount")
    payload = _serialized(reading).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    tag = f'<script id="{payload_id}" type="application/json">{payload}</script>'
    props = '{initialPaper:JSON.parse(document.getElementById(' + json.dumps(payload_id) + ').textContent)}'
    html = html.replace(root, tag + root, 1)
    return MOUNT.sub(lambda match: match[1] + props + match[2], html, count=1)


class _Transfer:
    def __init__(self, draft, inputs, input_records, require_rank_review=False):
        self.draft = draft
        self.v2 = grammar.enabled(draft, inputs["semantic"], inputs["links"])
        self.verbs = grammar.validate_verbs(inputs["semantic"].get("verbs", {})) if self.v2 else {}
        self.graph = inputs["links"]
        self.structure = inputs["structure"]
        self.input_records = input_records or {}
        self.require_rank_review = require_rank_review
        self.run_scope = deepcopy(inputs.get("scope"))
        self.sources = _index(inputs["source"]["blocks"], "id", "source blocks")
        self.forest = _index(inputs["claims"]["claims"], "id", "claim forest")
        self.locals = _index(inputs["local"]["entries"], "entry_id", "local entries")
        self.grounds = _index(inputs["ground"]["ground"], "id", "Grounds")
        self.packets = _index(inputs["semantic"]["blocks"], "block_id", "semantic packets")
        self.nodes = _index(self.graph["nodes"], "id", "Stage 04 nodes")
        self.links = _index(self.graph["links"], "id", "Stage 04 links")
        self.blocks = _index(self.structure["view_blocks"], "id", "Stage 04 blocks")
        self.words = draft["cards"]
        self.placements = _index(draft.get("placements", []), "node_id", "detail placements")
        self.local_targets = draft.get("local_targets", {})
        self.atoms, self.frames, self.groups = {}, {}, {}
        self.modifiers = defaultdict(list)
        self.claim_sources = {}
        self.frame_paths = {}
        self.binding_components = []
        self.cross_refs = []
        self.semantic_links = []
        self.operand_edges = defaultdict(list)
        self.operand_placements = defaultdict(list)
        self.active_operand_relations = set()
        self.term_access = {}
        self._index_inputs(inputs["semantic"])
        self.local_connections = list(self._connections())
        for edge in self.local_connections:
            source, target = edge["semantic_refs"]
            if source in self.frames and target in self.frames:
                continue
            # Operand relationships describe exact local objects, not card-to-card
            # scientific inference. Anchor a mixed relation to its explicit frame;
            # otherwise attach it to each actual use of its source operand.
            anchor = source if target not in self.frames else target
            self.operand_edges[anchor].append(edge)

    def _index_inputs(self, semantic):
        link_record = self.input_records.get("links")
        if link_record:
            _require(self.structure.get("source_graph_sha256") == link_record["sha256"],
                     "Stage 04 structure source_graph_sha256 differs from links")
        for name in ("source", "claims", "local", "ground"):
            accepted = self.input_records.get(name)
            prior = semantic.get("inputs", {}).get(name)
            if accepted and prior:
                _require(accepted["sha256"] == prior["sha256"],
                         f"Stage 03B {name} input SHA-256 differs from accepted input")
        self.semantic_claims = {}
        for packet_id, packet in self.packets.items():
            nodes = _index(packet["nodes"], "id", f"{packet_id} semantic nodes")
            groups = _index(packet.get("groups", []), "id", f"{packet_id} semantic groups")
            _require(not set(nodes) & groups.keys(), f"{packet_id}: node and group ID collision")
            for identity, value in nodes.items():
                self.atoms[packet_id, identity] = value
                if value["kind"] == "F":
                    if self.v2:
                        grammar.validate_statement(value.get("v2"), f"{packet_id}:{identity}", self.verbs)
                    self.frames[packet_id, identity] = value
            self.groups.update({(packet_id, identity): value for identity, value in groups.items()})
            for claim in packet["claims"]:
                cid = _text(claim, "id", f"{packet_id} semantic claim")
                _require(cid not in self.semantic_claims, f"{packet_id}: duplicate semantic claim {cid}")
                _require(cid in self.forest, f"{packet_id}: unknown semantic claim {cid}")
                _require(claim["original"] == self.forest[cid]["natural"],
                         f"{packet_id}: original semantic wording differs for {cid}")
                self.semantic_claims[cid] = claim
            for modifier in packet.get("modifiers", []):
                source = modifier["source"]
                target = modifier["target"]
                _members([source, target], nodes, f"{packet_id}: modifier")
                self.modifiers[packet_id, source].append(modifier)
        _coverage(self.semantic_claims, self.forest, "semantic claims")
        for cid, claim in self.forest.items():
            refs = _unique(item["block_id"] for item in claim["evidence"])
            _require(refs, f"Claim {cid}: missing source evidence")
            _members(refs, self.sources, f"Claim {cid} source evidence")
            self.claim_sources[cid] = refs
        self._index_placements()
        self._index_details()

    def _index_placements(self):
        _require(not set(self.words) & self.placements.keys(),
                 f"Nodes authored as both cards and details: {sorted(set(self.words) & self.placements.keys())}")
        _coverage(set(self.words) | self.placements.keys(), self.nodes, "Stage 04 node placement")
        homes = defaultdict(list)
        for block in self.blocks.values():
            _members(block["members"], self.nodes, f"{block['id']} membership")
            _members(block["roots"], block["members"], f"{block['id']} roots")
            for node_id in block["members"]:
                _require(self.nodes[node_id]["part"] == block["part"], f"{block['id']}: wrong part for {node_id}")
                homes[node_id].append(block["id"])
        for node_id in self.nodes:
            _require(len(homes[node_id]) == 1, f"{node_id}: expected one Stage 04 block, got {homes[node_id]}")
        self.node_to_card = {node_id: node_id for node_id in self.words}
        for node_id, placement in self.placements.items():
            card_id = _text(placement, "card_id", node_id)
            _text(placement, "basis", node_id)
            if "expression" in placement:
                _text(placement, "expression", node_id)
            else:
                _require("terms" not in placement, f"{node_id}: placement terms need an explicit expression")
            _require(card_id in self.words and homes[node_id] == homes[card_id],
                     f"{node_id}: detail placement must target a retained card in the same block, got {card_id}")
            self.node_to_card[node_id] = card_id
        _members(self.local_targets, self.locals, "Local reference targets")
        for local_id, target in self.local_targets.items():
            _members([target["card_id"]], self.words, f"{local_id} local reference target")
            if "target_scope" in target:
                _text(target, "target_scope", local_id)

    def _index_details(self):
        self.node_refs = {}
        candidates = defaultdict(list)
        for node_id, node in self.nodes.items():
            _members(node["claim_ids"], self.forest, node_id)
            _members(node["source_refs"], self.sources, node_id)
            refs = [_ref(value, node_id) for value in node["semantic_refs"]]
            _members(refs, self.frames, node_id)
            self.node_refs[node_id] = refs
            for ref in _unique(refs):
                candidates[ref].append(node_id)
        self.detail_specs = {}
        self.frame_owner = {}
        self.explicit_coverage = {item.get("card_id") for item in self.draft.get("display_coverage", [])
                                  if isinstance(item, dict)}
        declarations = self.draft.get("details", [])
        _require(isinstance(declarations, list), "Reading details must be an array")
        for spec in declarations:
            ref = _ref(spec["semantic_ref"], "Reading detail")
            _require(ref not in self.detail_specs, f"{ref}: duplicate detail wording")
            options = candidates[ref]
            owner = spec.get("card_id")
            if owner is None and len(options) == 1:
                owner = options[0]
            _require(owner in options,
                     f"{ref}: specify its exact Stage 04 owner via card_id; candidates {options}")
            if "retained_in" in spec:
                _require(spec["retained_in"] == "front" and owner in self.words,
                         f"{ref}: front retention requires an owning retained card")
                _text(spec, "basis", ref)
            elif not self.v2 or "expression" in spec:
                _text(spec, "expression", ref)
            self.frame_owner[ref] = owner
            self.detail_specs[ref] = spec
        # v2 already has the exact sentence and its operands. Require a human
        # choice only for ambiguous ownership and uncovered term selectors.
        if self.v2:
            for ref in self.frames:
                if ref in self.detail_specs:
                    continue
                options = candidates[ref]
                _require(len(options) == 1,
                         f"{ref}: specify its exact Stage 04 owner via card_id; candidates {options}")
                self.frame_owner[ref] = options[0]
                self.detail_specs[ref] = {"semantic_ref": list(ref)}
        _coverage(self.detail_specs, self.frames, "Reading detail frames")
        # A member of a ranked group carries information through its position,
        # even when its words also appear on the front. Include nested groups.
        self.ranked_members = set()
        pending = [ref for ref, group in self.groups.items()
                   if group.get("arrangement") in ("sequence", "either", "simultaneous", "both")
                   and len(group["children"]) > 1]
        while pending:
            packet, gid = pending.pop()
            for child in self.groups[packet, gid]["children"]:
                member = (packet, child)
                if member in self.ranked_members:
                    continue
                self.ranked_members.add(member)
                if member in self.groups:
                    pending.append(member)

    def _inherit_front(self, cid, face):
        """Suppress only the exact frame used to generate an unchanged v2 front."""
        spec = self.words[cid]
        if "v2" in spec or cid in self.draft.get("detail_plans", {}) or cid in self.explicit_coverage:
            return
        selectors = spec["front_terms"]
        bound = {tuple(ref) for term in selectors for ref in term["semantic_refs"]}
        for ref in face["title_semantic_refs"]:
            detail = self.detail_specs[ref]
            if self.frame_owner[ref] != cid or "retained_in" in detail:
                continue
            # Equal spellings on distinct source nouns are not interchangeable.
            # Preserve any more specific selector or additional local explanation.
            if any(term not in selectors for term in detail.get("terms", [])):
                continue
            args = set(self._argument_bindings([ref]))
            if any(arg not in bound and any(self._identities([arg], ref)) for arg in args):
                continue
            if ref in self.ranked_members or assertion_purpose(self.frames[ref].get("assertion")):
                # Keep the step or attribution in context. Reuse only selectors
                # belonging to this exact frame, never another front row.
                terms = [term for term in selectors
                         if all(tuple(r) in args for r in term["semantic_refs"])]
                self.detail_specs[ref] = {**detail, "terms": terms}
                continue
            self.detail_specs[ref] = {
                **detail, "retained_in": "front",
                "basis": "Exact inherited 03B statement and bindings on this card front.",
            }

    def _argument_bindings(self, frame_refs):
        refs = []
        for packet_id, identity in frame_refs:
            for argument in self.frames[packet_id, identity].get("args", {}).values():
                ref = (packet_id, argument)
                _require(ref in self.atoms, f"{packet_id}:{identity}: unknown argument {argument}")
                if self.atoms[ref]["kind"] in ("N", "L"):
                    refs.append(ref)
        return _unique(refs)

    def _local_ref(self, local_id):
        entry = self.locals[local_id]
        target = self.local_targets.get(local_id, {})
        ref = {"id": local_id, "label": entry["label"], "meaning": entry["meaning"],
               "target": target.get("card_id")}
        if target:
            ref["target_scope"] = target.get("target_scope", "related procedure")
        return ref

    def _identities(self, refs, where):
        grounds = _unique(value for ref in refs for value in self.atoms[ref].get("ground_ids", []))
        locals_ = _unique(value for ref in refs for value in self.atoms[ref].get("local_entry_ids", []))
        _members(grounds, self.grounds, where)
        _members(locals_, self.locals, where)
        return grounds, locals_

    def _terms(self, expression, declarations, allowed, where, *, complete=False, covered=((), ())):
        terms = []
        ground_access, local_access = set(covered[0]), set(covered[1])
        for declaration in declarations:
            if "visibility" in declaration:
                _require(declaration["visibility"] == "internal",
                         f"{where}: term visibility must be internal when supplied")
            internal = declaration.get("visibility") == "internal"
            if internal:
                selector = declaration.get("text", "")
                _require(isinstance(selector, str), f"{where}: internal term text must be a string")
            else:
                selector = _text(declaration, "text", where)
                _require(selector in expression, f"{where}: term {selector!r} absent from {expression!r}")
            refs = [_ref(ref, where) for ref in declaration["semantic_refs"]]
            _members(refs, allowed, f"{where} term {selector!r}")
            ground_ids, local_ids = self._identities(refs, where)
            _require(ground_ids or local_ids, f"{where}: term {selector!r} has no bound identities in {refs}")
            term = {"text": selector, "ground_ids": ground_ids,
                    "local_refs": [self._local_ref(lid) for lid in local_ids], "semantic_refs": refs}
            if internal:
                term["visibility"] = "internal"
            if "local_note" in declaration:
                note = _text(declaration, "local_note", where)
                _require(ground_ids and local_ids,
                         f"{where}: local_note requires both Ground and local identities")
                term["local_note"] = note
            if "binding_role" in declaration:
                _require(declaration["binding_role"] == "components" and selector == expression,
                         f"{where}: component binding must select the exact owning statement")
                term["binding_role"] = "components"
                self.binding_components.append({"where": where, **term})
            terms.append(term)
            ground_access.update(ground_ids)
            local_access.update(local_ids)
        if complete:
            for ref in allowed:
                grounds, locals_ = self._identities([ref], where)
                missing = sorted(set(grounds) - ground_access | (set(locals_) - local_access))
                _require(not missing, f"{where}: missing bindings for {ref}: {missing}")
        return terms

    def _label_row(self, ref, identity, *, prefix=""):
        node = self.atoms[ref]
        label = _text(node, "label", ref)
        expression = prefix + label
        extra = {}
        if node["kind"] == "L":
            value, unit = node.get("value"), node.get("unit")
            extra = {"value": value, "unit": unit}
            if value is not None:
                shown = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True)
                shown = f"{shown} {unit}" if unit else shown
                if not re.search(r"(?<![\w.])" + re.escape(shown) + r"(?![\w.])", expression):
                    expression += f" ({shown})"
        grounds, locals_ = self._identities([ref], ref)
        declaration = [{"text": label, "semantic_refs": [ref]}] if grounds or locals_ else []
        return {"id": identity, "expression": expression, "semantic_refs": [ref],
                "terms": self._terms(expression, declaration, [ref], identity), **extra}

    def _frame_preview(self, ref, origin, relation):
        target = self.node_to_card[self.frame_owner[ref]]
        return {
            "id": _uid("preview", origin, *ref), "label": self.frames[ref]["label"],
            "target": target, "target_scope": "related semantic statement", "semantic_refs": [ref],
            "semantic_connection": {"relation": relation, "target_card": target},
        }

    def _operand_relation_groups(self, ref, path, active=()):
        # A modifier/calculation can return to a relation already being expanded.
        # Keep that edge's row/payload, but never recursively reopen its subtree.
        if ref in self.active_operand_relations:
            return []
        self.active_operand_relations.add(ref)
        try:
            return self._build_operand_relation_groups(ref, path, active)
        finally:
            self.active_operand_relations.remove(ref)

    def _operand_owned_groups(self, ref, path, active=()):
        _require(ref not in active, f"Operand detail cycle: {(*active, ref)}")
        atom = self.atoms[ref]

        def child_group(identity, child_path, ancestors):
            child = (ref[0], identity)
            _require(child not in ancestors, f"Operand detail cycle: {(*ancestors, child)}")
            group = self.groups.get(child)
            display_id = _uid(child_path, identity)
            if group is not None:
                children = [child_group(gid, display_id, (*ancestors, child)) for gid in group["children"]]
                details = [child_group(gid, _uid(display_id, "details"), (*ancestors, child))
                           for gid in group.get("detail_groups", [])]
                ranked = _group(display_id, group["label"], children=children,
                    arrangement=group.get("arrangement"), shared_settings=self._settings(child, display_id),
                    semantic_refs=[child], semantic_group=deepcopy(group))
                return (_group(_uid(display_id, "with-details"), group["label"], children=[ranked, *details])
                        if details else ranked)
            _members([child], self.atoms, f"{ref} operand child")
            row = self._label_row(child, _uid(display_id, "row"))
            row["semantic_payload"] = deepcopy(self.atoms[child])
            if child in self.frames:
                row["terms"].append({"text": row["expression"], "local_refs": [
                    self._frame_preview(child, row["id"], "owns details")
                ]})
            else:
                row["reading_groups"] = (self._operand_owned_groups(child, row["id"], ancestors)
                                         + self._operand_relation_groups(child, row["id"]))
            return _group(display_id, row["expression"], rows=[row], semantic_refs=[child])

        groups = self._modifier_groups(ref, path) + self._calculation_groups(ref, path)
        children = [child_group(gid, _uid(path, "children"), (*active, ref)) for gid in atom.get("children", [])]
        settings = self._settings(ref, path)
        if children or settings:
            groups.append(_group(_uid(path, "components"), atom["label"], children=children,
                                 arrangement=atom.get("arrangement"), shared_settings=settings, semantic_owner=[ref]))
        groups.extend(child_group(gid, _uid(path, "details"), (*active, ref)) for gid in atom.get("detail_groups", []))
        return groups

    def _build_operand_relation_groups(self, ref, path, active=()):
        if ref in active or not self.operand_edges[ref]:
            return []
        grouped = {}
        for edge in self.operand_edges[ref]:
            source, target = edge["semantic_refs"]
            other = target if source == ref else source
            # Preserve direction explicitly, including reverse-anchored mixed links.
            arrow = {"directed": "→" if source == ref else "←",
                     "symmetric": "↔", "undirected": "—"}.get(edge["direction"])
            _require(arrow is not None, f"{edge['id']}: unsupported operand direction {edge['direction']}")
            key = (edge["semantic_relation"], arrow)
            if key not in grouped:
                identity = _uid(path, "operand-relation", *key)
                label = f"{self.atoms[ref]['label']} {arrow} {edge['semantic_relation'].replace('_', ' ')}"
                grouped[key] = _group(identity, label, semantic_owner=[ref])
            group = grouped[key]
            row = self._label_row(other, _uid(group["id"], edge["id"]))
            row.update(semantic_connection=deepcopy(edge), semantic_payload={
                "source": deepcopy(self.atoms[source]), "target": deepcopy(self.atoms[target])})
            if other in self.frames:
                row["terms"].append({"text": row["expression"], "local_refs": [
                    self._frame_preview(other, row["id"], edge["semantic_relation"])
                ]})
            row["reading_groups"] = ([] if other in self.frames or other in self.active_operand_relations
                                     else self._operand_owned_groups(other, row["id"]))
            row["reading_groups"].extend(self._operand_relation_groups(other, row["id"], (*active, ref)))
            group["rows"].append(row)
        return list(grouped.values())

    def _calculation_groups(self, ref, identity, active=()):
        calculation = self.atoms[ref].get("calculation")
        if not isinstance(calculation, dict) or "operand_refs" not in calculation or ref in active:
            return []
        operands = calculation["operand_refs"]
        _require(isinstance(operands, list) and operands, f"{ref}: calculation requires ordered operand_refs")
        group_id = _uid(identity, "calculation")
        rows = []
        # Position is part of the identity: a repeated operand remains repeated.
        for position, target in enumerate(operands, 1):
            target_ref = (ref[0], target)
            _members([target_ref], self.atoms, f"{ref} calculation operand {position}")
            row = self._label_row(target_ref, _uid(group_id, str(position), target), prefix=f"{position}. ")
            row.update(operand_position=position, semantic_payload=deepcopy(self.atoms[target_ref]))
            if target_ref in self.frames:
                row["terms"].append({"text": row["expression"], "local_refs": [
                    self._frame_preview(target_ref, row["id"], "calculation operand")
                ]})
            row["reading_groups"] = (self._calculation_groups(target_ref, row["id"], (*active, ref))
                                     + self._operand_relation_groups(target_ref, row["id"]))
            rows.append(row)
        return [_group(group_id, "Calculation operands", rows=rows,
                       order=[{"row": row["id"]} for row in rows], calculation=deepcopy(calculation),
                       semantic_owner=[ref])]

    def _modifier_groups(self, ref, path, active=()):
        _require(ref not in active, f"Nested semantic modifier cycle: {(*active, ref)}")
        grouped = defaultdict(list)
        for modifier in self.modifiers[ref]:
            role, target = modifier["role"], (ref[0], modifier["target"])
            _require(role in MODIFIERS, f"{ref}: unknown modifier role {role}")
            group_id = _uid(path, role)
            row_id = _uid(group_id, target[1])
            _require(all(row["id"] != row_id for row in grouped[role]),
                     f"{ref}: duplicate modifier {role} for {target}")
            row = self._label_row(target, row_id)
            row["semantic_modifier"] = deepcopy(modifier)
            if target in self.frames:
                row["terms"].append({
                    "text": row["expression"], "local_refs": [self._frame_preview(target, row_id, role)],
                })
            else:
                row["reading_groups"] = (self._modifier_groups(target, row_id, (*active, ref))
                                         + self._calculation_groups(target, row_id)
                                         + self._operand_relation_groups(target, row_id))
            grouped[role].append(row)
        return [_group(_uid(path, role), MODIFIERS[role], rows=rows,
                       arrangement="independent" if len(rows) > 1 else None)
                for role, rows in grouped.items()]

    def _natural(self, spec, node_id, title_refs):
        _require(("natural" in spec) != ("natural_ref" in spec),
                 f"{node_id}: provide exactly one of natural or natural_ref")
        if "natural" in spec:
            return _text(spec, "natural", node_id)
        where = f"{node_id}: natural_ref"
        ref = spec["natural_ref"]
        _require(isinstance(ref, dict) and ref.keys() == {"input", "id"},
                 f"{where}: expected an object with input and id")
        name = _text(ref, "input", where)
        cid = _text(ref, "id", where)
        choices = {"claims": (self.forest, "natural"), "semantic": (self.semantic_claims, "normalized")}
        _require(name in choices, f"{where}: unknown input {name}")
        claims, field = choices[name]
        _require(cid in claims, f"{where} {name}: unknown claim ID {cid}")
        _require(any(cid in self.frames[title_ref]["claim_ids"] for title_ref in title_refs),
                 f"{where} {name}/{cid}: claim is not supported by the title's semantic references")
        return _text(claims[cid], field, f"{where} {name}/{cid}")

    def _face(self, node_id):
        node = self.nodes[node_id]
        spec = self.words[node_id]
        _require("title_semantic_refs" in spec and "front_terms" in spec,
                 f"{node_id}: explicitly declare title_semantic_refs and front_terms")
        refs = [_ref(ref, node_id) for ref in spec["title_semantic_refs"]]
        _members(refs, self.node_refs[node_id], f"{node_id} title")
        _require(refs or not node["claim_ids"], f"{node_id}: title needs exact semantic evidence")
        if self.v2:
            table = grammar.project_front(spec, self.frames, refs, node_id, self.verbs)
            _require(refs or node["role"] == "group", f"{node_id}: only an organizational group may be a heading")
            front = grammar.front_text(table) if refs else _text(spec, "semantic_front", node_id)
        else:
            _require("v2" not in spec, f"{node_id}: a v2 front requires diana_version 2")
            front = _text(spec, "semantic_front", node_id)
        natural = self._natural(spec, node_id, refs)
        return {
            **({"v2": table} if self.v2 else {}),
            "title": _text(spec, "title", node_id) if "title" in spec else natural,
            "semantic_front": front,
            "natural": natural,
            "front_terms": self._terms(front, spec["front_terms"], self._argument_bindings(refs), node_id),
            "title_semantic_refs": refs,
        }

    def _frame_row(self, ref, identity):
        spec = self.detail_specs[ref]
        node_id = self.frame_owner[ref]
        frame = self.frames[ref]
        bindings = self._argument_bindings([ref])
        expression = spec.get("expression")
        covered = ((), ())
        if spec.get("retained_in") == "front":
            covered = self.term_access[node_id]
            expression = expression or "Statement details"
        if self.v2:
            # Validate word links against the actual statement, including its scope.
            statement = frame["v2"]
            expression = grammar.front_text({"type": statement["type"],
                                             "condition": statement.get("condition", ""),
                                             "rows": [statement]}, full=True)
        expression = _text({"expression": expression}, "expression", ref)
        terms = self._terms(expression, spec.get("terms", []), bindings, ref, complete=True, covered=covered)
        arguments = {role: {"semantic_refs": [(ref[0], arg)], "id": arg,
                            "expression": self.atoms[ref[0], arg]["label"], "kind": self.atoms[ref[0], arg]["kind"]}
                     for role, arg in frame.get("args", {}).items()}
        row = {"id": identity, "expression": expression, "terms": terms, "semantic_refs": [ref],
               **({"v2": deepcopy(frame["v2"])} if self.v2 else {}),
               "semantic_expression": {"predicate": frame["predicate"], "args": arguments},
               "semantic_payload": {"frame": deepcopy(frame), "referenced_nodes": [
                   deepcopy(self.atoms[ref[0], argument]) for argument in _unique(frame.get("args", {}).values())
               ]},
               "claim_ids": deepcopy(frame["claim_ids"])}
        for key in ("topology", "assertion", "polarity", "significance"):
            if key in frame:
                row[key] = deepcopy(frame[key])
        significance = frame.get("significance")
        if isinstance(significance, str) and significance and significance not in expression:
            row["qualifier"] = significance
        groups = (self._modifier_groups(ref, identity) + self._calculation_groups(ref, identity)
                  + self._operand_relation_groups(ref, identity))
        for arg in bindings:
            groups.extend(self._operand_relation_groups(arg, _uid(identity, arg[1])))
            nested = (self._modifier_groups(arg, _uid(identity, arg[1]))
                      + self._calculation_groups(arg, _uid(identity, arg[1])))
            if nested:
                groups.append(_group(_uid(identity, "operand", arg[1]), self.atoms[arg]["label"],
                                     rows=[self._label_row(arg, _uid(identity, "operand-row", arg[1]))],
                                     children=nested, semantic_refs=[arg]))
        if groups:
            row["reading_groups"] = groups
        return row

    def _settings(self, ref, identity):
        """Only explicit reviewed shared settings receive inherited-setting treatment."""
        settings = []
        for label, target in self.atoms.get(ref, self.groups.get(ref, {})).get("shared_settings", {}).items():
            target_ref = (ref[0], target)
            _members([target_ref], self.atoms, f"{ref} shared setting {label}")
            row = self._label_row(target_ref, _uid(identity, "setting", label), prefix=f"{label} → ")
            if target_ref in self.frames:
                row["terms"].append({"text": row["expression"], "local_refs": [
                    self._frame_preview(target_ref, row["id"], "shared setting")
                ]})
            row["reading_groups"] = (self._calculation_groups(target_ref, row["id"])
                                     + self._operand_relation_groups(target_ref, row["id"]))
            settings.append(row)
        return settings

    def _node_details(self, node_id):
        result = []
        selected_by_packet = defaultdict(list)
        for ref, owner in self.frame_owner.items():
            if self.node_to_card[owner] == node_id:
                selected_by_packet[ref[0]].append(ref[1])
        for packet_id, selected in selected_by_packet.items():
            packet = self.packets[packet_id]
            visited = set()

            def as_group(child):
                if child and "expression" in child:
                    return _group(_uid(child["id"], "group"), child["expression"], rows=[child],
                                  semantic_refs=child["semantic_refs"])
                return child

            def attachments(atom, ref, display_id, path, active, force):
                children = [as_group(child) for gid in atom.get("children", [])
                            if (child := visit(gid, path, active, force)) is not None]
                result = []
                if children:
                    result.append(_group(_uid(display_id, "children"), "Components",
                                         arrangement=atom.get("arrangement"), children=children,
                                         semantic_owner=[ref]))
                result.extend(as_group(child) for gid in atom.get("detail_groups", [])
                              if (child := visit(gid, path, active, force)) is not None)
                return result

            def visit(identity, path, active=(), include_noun=False):
                ref = (packet_id, identity)
                _require(identity not in active, f"{packet_id}: local group/detail cycle {(*active, identity)}")
                group = self.groups.get(ref)
                atom = self.atoms.get(ref)
                _require(group is not None or atom is not None, f"{ref}: unknown local group child")
                path = (*path, identity)
                display_id = _uid("detail", node_id, packet_id, *path)
                active = (*active, identity)
                if group is not None:
                    rows, children, order = [], [], []
                    relevant = include_noun
                    for child in group["children"]:
                        child_atom = self.atoms.get((packet_id, child), {})
                        noun = child_atom.get("kind") in ("N", "L")
                        component = visit(child, path, active, include_noun or noun)
                        if component is None:
                            continue
                        relevant = relevant or not noun
                        if "expression" in component:
                            rows.append(component)
                            order.append({"row": component["id"]})
                        else:
                            children.append(component)
                            order.append({"group": component["id"]})
                    details = [as_group(child) for gid in group.get("detail_groups", [])
                               if (child := visit(gid, path, active, include_noun)) is not None]
                    if not relevant and not details:
                        return None
                    ranked = _group(display_id, group["label"], arrangement=group.get("arrangement"),
                                  rows=rows, children=children, order=order, shared_settings=self._settings(ref, display_id),
                                  semantic_refs=[ref], semantic_group=deepcopy(group))
                    return (_group(_uid(display_id, "with-details"), group["label"], children=[ranked, *details])
                            if details else ranked)
                if identity in selected:
                    visited.add(identity)
                    row = self._frame_row(ref, _uid(display_id, "statement"))
                    children = attachments(atom, ref, display_id, path, active, True)
                    # Resolve annotations of noun/literal operands as well as the frame.
                    annotated, pending = set(), [ref, *self._argument_bindings([ref])]
                    while pending:
                        parent = pending.pop()
                        if parent in annotated:
                            continue
                        annotated.add(parent)
                        pending.extend((parent[0], modifier["target"]) for modifier in self.modifiers[parent])
                    for arg in sorted(annotated - {ref}):
                        value = self.atoms[arg]
                        if value["kind"] in ("N", "L") and (value.get("children") or value.get("detail_groups") or value.get("shared_settings")):
                            attached = visit(arg[1], (*path, "operand"), active, True)
                            row.setdefault("reading_groups", []).append(as_group(attached))
                    detail = _group(display_id, row["expression"], rows=[row], children=children,
                                    semantic_refs=[ref], shared_settings=self._settings(ref, display_id))
                    self.frame_paths.setdefault(ref, []).append((detail, row))
                    return detail
                if atom["kind"] in ("N", "L") and include_noun:
                    row = self._label_row(ref, display_id)
                    row["reading_groups"] = (self._modifier_groups(ref, display_id)
                                             + self._calculation_groups(ref, display_id)
                                             + self._operand_relation_groups(ref, display_id))
                    children = attachments(atom, ref, display_id, path, active, True)
                    settings = self._settings(ref, display_id)
                    if children or settings:
                        row["reading_groups"].append(_group(_uid(display_id, "components"), atom["label"],
                            children=children, shared_settings=settings))
                    return row
                if atom["kind"] == "F":
                    children = attachments(atom, ref, display_id, path, active, include_noun)
                    if children or include_noun:
                        spec = self.detail_specs[ref]
                        owner = self.frame_owner[ref]
                        label = (grammar.front_text({"type": atom["v2"]["type"],
                                                    "condition": atom["v2"].get("condition", ""),
                                                    "rows": [atom["v2"]]}, full=True) if self.v2
                                 else spec.get("expression") or self.words[owner]["semantic_front"])
                        return _group(display_id, label, rows=[{
                            "id": _uid(display_id, "reference"), "expression": label, "semantic_refs": [ref],
                            "terms": [{"text": label, "local_refs": [self._frame_preview(ref, display_id, "owns details")]}],
                        }], children=children, semantic_refs=[ref], shared_settings=self._settings(ref, display_id))
                return None

            result.extend(detail for root in packet.get("roots", [])
                          if (detail := visit(root, ())) is not None)
            for identity in _unique([*self.node_refs[node_id], *((packet_id, item) for item in selected)]):
                if identity[0] == packet_id and identity[1] in selected and identity[1] not in visited:
                    result.append(visit(identity[1], ()))
        return result

    def _connections(self):
        seen = set()
        for packet_id, packet in self.packets.items():
            raw = []
            for (pid, identity), frame in self.frames.items():
                if pid != packet_id:
                    continue
                raw.extend((identity, target, role, "frame_argument", frame)
                           for role, target in frame.get("args", {}).items()
                           if (pid, target) in self.frames)
                if frame.get("relationship_ref"):
                    raw.append((identity, frame["relationship_ref"], "relationship_ref",
                                "relationship_ref", frame))
            raw.extend((e["source"], e["target"], e["relation"], "logic", e)
                       for e in packet.get("logic", []))
            raw.extend((e["source"], e["target"], e["role"], "frame_modifier", e)
                       for e in packet.get("modifiers", [])
                       if (packet_id, e["source"]) in self.frames and (packet_id, e["target"]) in self.frames)
            for source, target, relation, kind, record in raw:
                pair = [(packet_id, source), (packet_id, target)]
                _members(pair, self.atoms, f"{packet_id} {kind} {relation}")
                base_key = _uid("semantic", packet_id, source, target, kind, relation)
                cids = record.get("claim_ids") or _unique(
                    cid for ref in pair for cid in self.atoms[ref].get("claim_ids", [])
                )
                evidence_hash = hashlib.sha256(_serialized(sorted(cids)).encode("utf-8")).hexdigest()[:16]
                key = base_key + ":evidence:" + evidence_hash
                _require(key not in seen, f"Duplicate semantic connection {key}")
                seen.add(key)
                _members(cids, self.forest, key)
                yield {
                    "id": key, "review_key": base_key, "kind": kind, "semantic_relation": relation,
                    "relation": MODIFIERS.get(relation, "refers to" if kind in
                                               ("frame_argument", "relationship_ref") else relation),
                    "direction": record.get("direction", "directed"),
                    "semantic_refs": pair, "claim_ids": cids, "source_refs": self._source_refs(cids),
                    "original_relation": deepcopy(record),
                }

    def _connect_local_semantics(self, cards):
        def index_operands(group, card_id):
            for row in [*group["rows"], *group["shared_settings"]]:
                if "semantic_connection" in row:
                    edge = row["semantic_connection"]
                    self.operand_placements[edge["id"]].append({"card_id": card_id, "group_id": group["id"],
                        "row_id": row["id"], "anchor_ref": group["semantic_owner"][0]})
                for child in row.get("reading_groups", []):
                    index_operands(child, card_id)
            for child in group["children"]:
                index_operands(child, card_id)

        for card_id, card in cards.items():
            for group in card["details"]:
                index_operands(group, card_id)
        reviews = {}
        used_reviews = set()
        for row in self.draft.get("semantic_connection_reviews", []):
            source = _ref(row["source"], "Semantic connection review source")
            target = _ref(row["target"], "Semantic connection review target")
            _require(source[0] == target[0], f"Nonlocal semantic connection review {source} -> {target}")
            key = _uid("semantic", source[0], source[1], target[1], row["kind"], row["relation"])
            if "claim_ids" in row:
                _members(row["claim_ids"], self.forest, key)
                key += ":evidence:" + hashlib.sha256(_serialized(sorted(row["claim_ids"])).encode("utf-8")).hexdigest()[:16]
            _require(key not in reviews, f"Duplicate semantic connection review {key}")
            _text(row, "basis", key)
            reviews[key] = row
        internal = defaultdict(list)
        for edge in self.local_connections:
            source, target = edge["semantic_refs"]
            if source not in self.frames or target not in self.frames:
                _require(self.operand_placements[edge["id"]],
                         f"Operand connection has no exact reading placement: {source} -> {target}")
                continue
            left, right = (self.node_to_card[self.frame_owner[ref]] for ref in (source, target))
            if left == right and edge["direction"] == "directed" and source != target:
                a, _ = self.frame_paths[source][0]
                b, _ = self.frame_paths[target][0]
                internal[left].append({**edge, "source": a["id"], "target": b["id"]})
                continue
            _require(left != right,
                     f"{edge['id']}: unchanged detail renderer cannot represent this internal {edge['direction']} connection")
            review = reviews.get(edge["id"], reviews.get(edge["review_key"]))
            if review:
                used_reviews.add(edge["id"] if edge["id"] in reviews else edge["review_key"])
            _require(review or edge["kind"] == "frame_modifier",
                     f"{edge['id']}: review exact semantic navigation {source} -> {target} ({left} -> {right})")
            if review and "link_id" in review:
                link_id = review["link_id"]
                _members([link_id], self.links, edge["id"])
                linked = self.links[link_id]
                source_scope, target_scope = [
                    {_ref(ref, link_id) for ref in linked.get(key, [])}
                    for key in ("source_semantic_refs", "target_semantic_refs")
                ]
                link_source, link_target = (self.node_to_card[linked[key]] for key in ("source", "target"))
                aligned = ((left, right) == (link_source, link_target)
                           and source_scope == {source} and target_scope == {target})
                reversed_ = ((left, right) == (link_target, link_source)
                             and target_scope == {source} and source_scope == {target})
                direction = edge["direction"]
                _require(linked["direction"] == direction and (aligned or
                         direction in ("symmetric", "undirected") and reversed_),
                         f"{edge['id']}: Stage 04 link {link_id} does not preserve exact endpoint scope")
            elif left != right:
                # This connection is already a reviewed 03B relationship. Export it visibly,
                # retaining its exact frame scope; do not infer scientific links from proximity.
                self.semantic_links.append({**deepcopy(edge), "source": left, "target": right,
                    "source_semantic_refs": [source], "target_semantic_refs": [target],
                    "basis": review["basis"] if review else "Reviewed frame modifier from Stage 03B.",
                    "origin": "stage03b", "semantic_review": deepcopy(review)})
            complete_edge = {**edge, "source_card": left, "target_card": right, "review": deepcopy(review)}
            self.cross_refs.append(complete_edge)
            if edge["kind"] == "frame_modifier":
                continue
            for near, far, destination in ((source, target, right), (target, source, left)):
                for _, row in self.frame_paths[near]:
                    local = {"id": _uid(edge["id"], near[1]), "label": self.frames[far]["label"],
                             "target": destination, "target_scope": "related semantic statement",
                             "semantic_refs": [far], "semantic_connection": complete_edge}
                    selector = review.get("source_text" if near == source else "target_text") if review else None
                    if selector is None:
                        label = self.frames[far]["label"]
                        selector = label if label in row["expression"] else row["expression"]
                    _require(selector and selector in row["expression"],
                             f"{edge['id']}: missing exact selector {selector!r} for {near}")
                    binding = {"text": selector, "local_refs": [local]}
                    if selector == row["expression"]:
                        binding["binding_role"] = "components"
                        self.binding_components.append({"where": edge["id"], **binding})
                    row["terms"].append(binding)
        _require(set(reviews) == used_reviews, f"Unused semantic connection reviews: {sorted(set(reviews) - used_reviews)}")
        return internal

    def _source_refs(self, claim_ids):
        return _unique(source for cid in claim_ids for source in self.claim_sources[cid])

    def _cards(self):
        cards = {}
        placement_evidence, endpoints = [], {}
        card_issue_ids = defaultdict(list)
        for issue in self.graph.get("issues", []):
            _members(issue["node_ids"], self.nodes, issue["id"])
            for node_id in issue["node_ids"]:
                card_issue_ids[self.node_to_card[node_id]].append(issue["id"])
        for node_id, node in self.nodes.items():
            if node_id not in self.words:
                continue
            face = self._face(node_id)
            if self.v2:
                self._inherit_front(node_id, face)
            self.term_access[node_id] = (
                _unique(gid for term in face["front_terms"] for gid in term["ground_ids"]),
                _unique(lr["id"] for term in face["front_terms"] for lr in term["local_refs"]),
            )
            contributors = [node_id, *(other for other in self.nodes
                                       if other != node_id and self.node_to_card[other] == node_id)]
            families = {other: _unique(self.node_to_card[child] for child in self.nodes[other]["children"]
                                       if self.node_to_card[child] != node_id) for other in contributors}
            children = _unique(child for family in families.values() for child in family)
            arrangements = _unique(self.nodes[other]["arrangement"] for other in contributors if families[other])
            _require(len(arrangements) <= 1,
                     f"{node_id}: projected children combine incompatible arrangements from {contributors}")
            if arrangements and arrangements[0] in ("sequence", "either", "simultaneous"):
                _require(children in families.values() and all(
                    family == [child for child in children if child in family] for family in families.values()
                ), f"{node_id}: projected children would invent a shared arrangement across {contributors}")
            claim_ids = _unique(cid for other in contributors for cid in self.nodes[other]["claim_ids"])
            refs = _unique(ref for other in contributors for ref in self.node_refs[other])
            card = {
                **face, "id": node_id, "part": node["part"], "role": node["role"],
                "children": children, "arrangement": arrangements[0] if arrangements else None,
                "semantic_refs": refs, "claim_ids": claim_ids,
                "detail_semantic_refs": [ref for ref, owner in self.frame_owner.items() if owner in contributors],
                "source_refs": _unique([*(sid for other in contributors for sid in self.nodes[other]["source_refs"]),
                                        *self._source_refs(claim_ids)]),
                "ground_ids": [], "local_refs": [], "issues": _unique(card_issue_ids[node_id]),
                "details": self._node_details(node_id),
            }
            # Carry the reviewed choice to the reader. The frame and its
            # subordinate measurements still belong in the evidence tree.
            retained = [ref for ref in card["detail_semantic_refs"]
                        if self.detail_specs[ref].get("retained_in") == "front"]
            if retained:
                card["retained_front_refs"] = retained
            for other in contributors[1:]:
                placement = self.placements[other]
                original = self.nodes[other]
                ref = _uid("placement", other)
                expression = placement.get("expression")
                if expression is None:
                    exact = self.node_refs[other]
                    _require(len(exact) == 1 and self.frame_owner[exact[0]] == other,
                             f"{other}: detail placement needs expression for its exact Stage 04 scope {exact}")
                    ref = self.frame_paths[exact[0]][0][0]["id"]
                else:
                    terms = self._terms(expression, placement.get("terms", []),
                                        self._argument_bindings(self.node_refs[other]), ref)
                    card["details"].append(_group(ref, expression, rows=[
                        {"id": _uid(ref, "statement"), "expression": expression, "terms": terms,
                         "semantic_refs": self.node_refs[other], "original_card_id": other},
                    ], semantic_refs=self.node_refs[other],
                        source_refs=original["source_refs"], original_card_id=other))
                endpoints[other] = ref
                placement_evidence.append({**deepcopy(placement), "detail_id": ref,
                                           "semantic_refs": self.node_refs[other], "claim_ids": original["claim_ids"],
                                           "source_refs": original["source_refs"]})
            card["projection_members"] = contributors
            cues = [self.nodes[n]["motivation"] for n in contributors if "motivation" in self.nodes[n]]
            if cues:
                _require(all(cue == cues[0] for cue in cues),
                         f"{node_id}: distinct scientific questions need separate branch entrances")
                _members(cues[0]["source_refs"], self.sources, f"{node_id} motivation")
                card["motivation"] = deepcopy(cues[0])
            cards[node_id] = card
        return cards, endpoints, placement_evidence

    def _project_links(self, cards, endpoints, internal):
        projected, evidence = [], []
        scopes = {}
        overrides = self.draft.get("internal_endpoints", {})
        used_overrides = set()
        for link_id, original in self.links.items():
            left, right = original["source"], original["target"]
            source, target = self.node_to_card[left], self.node_to_card[right]
            placement = {}
            _members(original["source_refs"], self.sources, link_id)
            _members(original["claim_ids"], self.forest, link_id)
            for side, node, card in (("source", left, source), ("target", right, target)):
                scoped_refs = [_ref(ref, link_id) for ref in original.get(f"{side}_semantic_refs", [])]
                _members(scoped_refs, self.node_refs[node], f"{link_id} {side} {node}")
                placement[side] = {"old_id": node, "card_id": card,
                                   "kind": "detail" if node in endpoints else "card"}
            edge = {**deepcopy(original), "source": source, "target": target}
            if (left, right) != (source, target):
                edge.update(original_link=deepcopy(original), endpoint_placements=placement)
            if source != target:
                projected.append(edge)
                evidence.append({"link_id": link_id, "disposition": "cross_card", "endpoint_placements": placement})
                continue
            _require(original["direction"] == "directed",
                     f"{link_id}: unchanged detail renderer cannot represent internal {original['direction']} direction")
            if link_id in overrides:
                used_overrides.add(link_id)
                _members(overrides[link_id], ("source", "target"), f"{link_id} internal endpoint keys")
            for side, node in (("source", left), ("target", right)):
                scoped = [_ref(ref, link_id) for ref in original.get(f"{side}_semantic_refs", [])]
                explicit = overrides.get(link_id, {}).get(side)
                if explicit is not None:
                    ref = _ref(explicit, link_id)
                    _require(scoped == [ref], f"{link_id} {side}: a single-frame override cannot replace exact scope {scoped}")
                elif len(scoped) == 1 and self.node_to_card[self.frame_owner[scoped[0]]] == source:
                    ref = scoped[0]
                else:
                    ref = None
                if ref is not None:
                    _require(self.node_to_card[self.frame_owner[ref]] == source,
                             f"{link_id}: {side} frame {ref} is not in card {source}")
                    edge[side] = self.frame_paths[ref][0][0]["id"]
                else:
                    if node in endpoints and set(scoped) == set(self.node_refs[node]):
                        edge[side] = endpoints[node]
                    else:
                        _require(scoped and all(self.node_to_card[self.frame_owner[item]] == source for item in scoped),
                                 f"{link_id}: {side} scope {scoped} is not represented in card {source}")
                        key = (source, tuple(sorted(scoped)))
                        if key not in scopes:
                            token = hashlib.sha256(_serialized(key).encode("utf-8")).hexdigest()[:16]
                            identity = _uid("scope", source, token)
                            rows = []
                            for exact in scoped:
                                original_row = self.frame_paths[exact][0][1]
                                label, terms = original_row["expression"], original_row["terms"]
                                if self.detail_specs[exact].get("retained_in") == "front":
                                    owner = self.frame_owner[exact]
                                    label, terms = cards[owner]["semantic_front"], cards[owner]["front_terms"]
                                rows.append({"id": _uid(identity, *exact), "expression": label,
                                             **({"v2": deepcopy(original_row["v2"])} if self.v2 else {}),
                                             "semantic_refs": [exact], "terms": deepcopy(terms),
                                             "detail_reference": self.frame_paths[exact][0][0]["id"]})
                            cards[source]["details"].append(_group(identity, "Linked statements", rows=rows,
                                semantic_refs=scoped, exact_endpoint_scope=True))
                            scopes[key] = identity
                        edge[side] = scopes[key]
            _require(edge["source"] != edge["target"], f"{link_id}: exact internal endpoints collapse to one detail")
            edge.update(original_link=deepcopy(original), endpoint_placements=placement)
            internal[source].append(edge)
            evidence.append({"link_id": link_id, "disposition": "internal_detail", "card_id": source,
                             "source_detail_id": edge["source"], "target_detail_id": edge["target"],
                             "endpoint_placements": placement})
        _coverage(used_overrides, overrides, "Internal endpoint overrides used")
        return projected, evidence

    def _attach_connections(self, cards, internal):
        for card_id, edges in internal.items():
            groups = cards[card_id]["details"]
            paths = {}

            def index(group, path):
                path = [*path, group]
                paths[group["id"]] = path
                for child in group["children"]:
                    index(child, path)
                for row in group["rows"]:
                    for child in row.get("reading_groups", []):
                        index(child, path)

            for group in groups:
                index(group, [])
            remaining = []
            for edge in edges:
                a, b = paths[edge["source"]], paths[edge["target"]]
                common = [left for left, right in zip(a[:-1], b[:-1]) if left is right]
                if common:
                    common[-1].setdefault("connections", []).append(edge)
                else:
                    remaining.append(edge)
            if remaining:
                cards[card_id]["details"] = [_group(_uid("linked-details", card_id), "Linked details",
                                                     children=groups, connections=remaining)]

    def _navigation(self, cards):
        parents = defaultdict(list)
        for card_id, card in cards.items():
            for child in card["children"]:
                _require(cards[child]["part"] == card["part"], f"{card_id}: cross-part child {child}")
                parents[child].append(card_id)
        for child, owners in parents.items():
            _require(len(owners) == 1, f"{child}: projected containment has multiple parents {owners}")
        for card_id in cards:
            seen = set()
            parent = card_id
            while parent in parents:
                _require(parent not in seen, f"{card_id}: projected containment cycle {sorted(seen)}")
                seen.add(parent)
                parent = parents[parent][0]
        roots = {part: _unique(self.node_to_card[node] for node in self.graph["roots"][part]) for part in PARTS}
        for part, ids in roots.items():
            _coverage(ids, [cid for cid, c in cards.items() if c["part"] == part and cid not in parents],
                      f"{part} projected roots")
        introductions = self.draft["block_introductions"]
        _coverage(introductions, self.blocks, "Block introductions")
        blocks = []
        for bid, block in self.blocks.items():
            spec = introductions[bid]
            supporting = spec["card_ids"]
            _require(supporting, f"{bid}: introduction needs supporting card_ids")
            _members(supporting, cards, f"{bid} introduction support")
            refs = _unique(ref for cid in supporting for ref in cards[cid]["source_refs"])
            _require(refs, f"{bid}: introduction needs unchanged source evidence")
            for cid in _unique(self.node_to_card[node] for node in block["members"]):
                cue = cards[cid].get("motivation")
                if cue and cue["question"].strip().casefold() in spec["text"].casefold():
                    cards[cid].pop("motivation")
                    refs = _unique([*refs, *cue["source_refs"]])
            blocks.append({
                **deepcopy(block), "roots": _unique(self.node_to_card[node] for node in block["roots"]),
                "members": _unique(self.node_to_card[node] for node in block["members"]),
                "introduction": {"text": _text(spec, "text", bid), "card_ids": _unique(supporting), "source_refs": refs},
            })
        order, internal = [], []
        for entry in self.structure["logical_order"]:
            source, target = (self.node_to_card[entry[key]] for key in ("source", "target"))
            _members(entry.get("source_refs", []), self.sources, f"Logical order {entry['source']} -> {entry['target']}")
            if source == target:
                internal.append(deepcopy(entry))
            elif (source, target) != (entry["source"], entry["target"]):
                order.append({**deepcopy(entry), "source": source, "target": target, "original_order": deepcopy(entry)})
            else:
                order.append(deepcopy(entry))
        _require(self.structure["navigation"]["version"] == "1.0.0", "Ranked navigation version 1.0.0 is required")
        return roots, blocks, order, internal, parents

    def _ranking(self, cards, links, blocks, order):
        base = self.structure.get("rank_review")
        extra = self.draft.get("rank_review")
        if not (self.require_rank_review or base is not None or extra is not None):
            return order, {}
        visible = {edge["id"] for edge in links if edge.get("kind") != "containment"}
        rows = {}
        for review in (base, extra):
            if review is None:
                continue
            _require(isinstance(review, dict) and review.get("version") == "1.0.0",
                     "rank_review requires version 1.0.0")
            seen = set()
            for row in review.get("links", []):
                _require(isinstance(row, dict), "rank review links must be records")
                _require(not ("link_id" in row and "link_ids" in row), "rank review: use link_id or link_ids")
                ids = row.get("link_ids", [row.get("link_id")])
                _require(isinstance(ids, list) and ids and all(isinstance(lid, str) and lid for lid in ids),
                         "rank review: nonempty link IDs required")
                for lid in ids:
                    _require(lid not in seen, f"rank review: duplicate link decision {lid}")
                    seen.add(lid)
                    if review is extra:
                        _require(lid in visible, f"rank review: unknown visible link {lid}")
                    if lid in visible:
                        _members(row.get("source_refs", []), self.sources, f"rank link {lid}")
                        rows[lid] = {**deepcopy(row), "link_id": lid}
                        rows[lid].pop("link_ids", None)
        # Existing reviewed nodes survive deterministic placement/projection.
        base_cards = (base or {}).get("cards", [])
        reviewed = {self.node_to_card.get(row if isinstance(row, str) else row.get("card_id"))
                    for row in base_cards}
        if extra and "cards" in extra:
            extra_cards = extra["cards"]
            _require(isinstance(extra_cards, list), "rank review cards must be an array")
            reviewed.update(row if isinstance(row, str) else row.get("card_id") for row in extra_cards)
        reviewed.discard(None)
        review = {"version": "1.0.0", "cards": sorted(reviewed), "links": list(rows.values())}
        if extra and "scope_notes" in extra:
            review["scope_notes"] = deepcopy(extra["scope_notes"])
        ranked = compile_ranking(list(cards.values()), links, blocks, order, review)
        return ranked["logical_order"], {"rank_review": review, "rank_accounting": ranked["rank_accounting"]}

    def run(self):
        cards, endpoints, placements = self._cards()
        internal = self._connect_local_semantics(cards)
        links, edge_evidence = self._project_links(cards, endpoints, internal)
        _require(not set(self.links) & {edge["id"] for edge in self.semantic_links}, "Semantic and Stage 04 link ID collision")
        links.extend(self.semantic_links)
        if self.v2:
            for edge in self.semantic_links:
                review = edge.get("semantic_review") or {}
                decision = review.get("v2")
                if decision is None and edge["kind"] == "frame_modifier":
                    decision = {"type": "Reference", "role": "modifier"}
                edge["v2"] = grammar.link_record(decision, edge["basis"], edge["id"])
        edge_evidence.extend({"link_id": edge["id"], "disposition": "cross_card_semantic",
                              "source_semantic_refs": edge["source_semantic_refs"],
                              "target_semantic_refs": edge["target_semantic_refs"]} for edge in self.semantic_links)
        self._attach_connections(cards, internal)
        display_inventory = apply_coverage(cards, self.draft.get("display_coverage", []))
        equation_stories, equation_placements = [], []
        if "equation_stories" in self.draft:
            cards, equation_stories, equation_placements = compile_equations(
                self.draft["equation_stories"], cards, self.sources,
                set(self.atoms) | set(self.groups), self.grounds)
        help_by_ground = ground_help(self.grounds, self.draft.get("ground_reading", {}))
        roots, blocks, order, internal_order, parents = self._navigation(cards)
        order, rank_fields = self._ranking(cards, links, blocks, order)
        paper = {key: _text(self.draft["paper"], key, "Paper") for key in ("id", "title", "subtitle")}
        overview = self.draft["overview"]
        _require(overview and overview == _unique(overview), "Overview needs distinct retained card IDs")
        _members(overview, cards, "Overview")
        claim_placements, claims = [], []
        for cid, claim in self.forest.items():
            card_ids = [card_id for card_id, card in cards.items() if cid in card["claim_ids"]]
            _require(card_ids, f"{cid}: no reviewed reading placement")
            refs = self.claim_sources[cid]
            claims.append({"id": cid, "original": claim["natural"], "block_id": refs[0],
                           "section": self.sources[refs[0]]["section_id"], "source_refs": refs, "card_ids": card_ids})
            for card_id in card_ids:
                title = cards[card_id]["title_semantic_refs"]
                main = any(cid in self.frames[ref]["claim_ids"] for ref in title)
                placement = {"claim_id": cid, "card_id": card_id}
                if main:
                    claim_placements.append({**placement, "kind": "child_card" if parents[card_id] else "main_card"})
                    continue
                detail_ids = _unique(self.frame_paths[ref][0][0]["id"] for ref, node_id in self.frame_owner.items()
                                     if self.node_to_card[node_id] == card_id and cid in self.frames[ref]["claim_ids"])
                if not detail_ids:
                    detail_ids = [endpoint for node, endpoint in endpoints.items()
                                  if self.node_to_card[node] == card_id and cid in self.nodes[node]["claim_ids"]]
                _require(detail_ids, f"{cid}: {card_id} needs an explicit title or exact detail placement")
                claim_placements.extend({**placement, "kind": "detail", "detail_id": identity} for identity in detail_ids)
        evidence = {
            "display_inventory": display_inventory,
            "display_coverage": deepcopy(self.draft.get("display_coverage", [])),
            "ground_reading": deepcopy(self.draft.get("ground_reading", {})),
            "format": "diana.reading-evidence", "version": "0.1.0", "inputs": deepcopy(self.input_records),
            "placements": claim_placements, "detail_placements": placements,
            "working_titles": [{"card_id": cid, **{key: card[key] for key in
                                 ("title", "semantic_front", "natural", "title_semantic_refs", "source_refs")},
                                **({"natural_ref": deepcopy(self.words[cid]["natural_ref"])}
                                   if "natural_ref" in self.words[cid] else {})}
                               for cid, card in cards.items()],
            "scientific_link_ledger": edge_evidence, "cross_card_semantic_connections": self.cross_refs,
            "internal_logical_order": internal_order,
            "front_retention": [{"semantic_ref": ref, "card_id": self.frame_owner[ref], "basis": spec["basis"]}
                                for ref, spec in self.detail_specs.items() if spec.get("retained_in") == "front"],
            "component_bindings": self.binding_components,
            "operand_semantic_connections": [{**deepcopy(edge), "placements": self.operand_placements[edge["id"]]}
                                             for edge in self.local_connections
                                             if any(ref not in self.frames for ref in edge["semantic_refs"])],
        }
        reading = {
            "format": "diana.reading-map", "version": "0.1.0", "paper": paper, "cards": list(cards.values()),
            "links": links, "roots": roots, "overview": overview, "view_blocks": blocks, "logical_order": order,
            "navigation": deepcopy(self.structure["navigation"]), "claims": claims,
            "sources": [{"block_id": sid, "text": source["text"], "pages": source["pages"]}
                        for sid, source in self.sources.items()],
            "grounds": [{"ground_id": gid, "name": ground["name"], "definition": ground["definition"],
                         "definition_refs": ground.get("definition_refs", []),
                         **({"reading_help": help_by_ground[gid]} if gid in help_by_ground else {})}
                        for gid, ground in self.grounds.items()],
            "issues": deepcopy(self.graph.get("issues", [])),
            "provenance": {"inputs": deepcopy(self.input_records), "input_sha256": {
                name: record["sha256"] for name, record in self.input_records.items()
            }, "hierarchy_projection": {"placements": placements, "scientific_link_ledger": edge_evidence,
                                        "original_links": deepcopy(self.graph["links"]),
                                        "internal_logical_order": internal_order},
                "shared_scopes": deepcopy(self.graph.get("shared_scopes", [])),
                "detail_binding_audit": {"component_fallbacks": self.binding_components}},
        }
        reading.update(rank_fields)
        if "ground_aliases" in self.draft:
            aliases = self.draft["ground_aliases"]
            _require(isinstance(aliases, dict), "ground_aliases must map Ground IDs to lists of names")
            _members(aliases, self.grounds, "ground_aliases")
            for gid, names in aliases.items():
                _require(isinstance(names, list) and names and
                         all(isinstance(name, str) and name.strip() for name in names),
                         f"{gid}: supply reviewed Ground aliases")
            reading["ground_aliases"] = deepcopy(aliases)
        if self.run_scope:
            _require(set(self.run_scope.get("selected_claim_ids", [])) == set(self.forest),
                     "Run scope differs from the exact selected claim inventory")
            graph_scope = self.graph.get("run_scope")
            _require(graph_scope and graph_scope.get("scope_sha256") == self.run_scope.get("scope_sha256"),
                     "Stage 04 run scope differs from reading scope")
            reading["run_scope"] = deepcopy(self.run_scope)
            evidence["run_scope"] = deepcopy(self.run_scope)
        if "equation_stories" in self.draft:
            reading["equation_stories"] = equation_stories
            evidence["equation_stories"] = deepcopy(self.draft["equation_stories"])
            evidence["equation_placements"] = equation_placements
        if self.v2:
            reading.update(diana_version=2, statement_grammar=2, verbs=deepcopy(self.verbs))
            evidence["v2"] = {
                "counts": grammar.validate_map(reading, strict=True),
                "revisions": {cid: word["v2_basis"] for cid, word in self.words.items() if "v2_basis" in word},
            }
        if self.v2 or "detail_plans" in self.draft or "detail_headings" in self.draft:
            plans = self.draft.get("detail_plans", {})
            headings = self.draft.get("detail_headings", {})
            defaults = inherited_headings(reading, plans, headings)
            if defaults:
                evidence["inherited_headings"] = defaults
                headings = {**headings, **{cid: {**titles, **headings.get(cid, {})}
                                           for cid, titles in defaults.items()}}
            evidence["detail_inputs"] = apply_detail_reading(
                reading, plans, headings)
        return json.loads(_serialized({"paper.reading.json": reading, "reading-evidence.json": evidence}))


def compile_stage(draft: dict, inputs: dict, input_records: dict | None = None, *, require_rank_review=False) -> dict:
    """Return the portable reader input and source-linked review evidence."""
    return _Transfer(draft, inputs, input_records, require_rank_review).run()
