"""Reviewed display coverage and Ground reading help; never infer equivalence."""
from copy import deepcopy

from .common import digest


def require(condition, message):
    if not condition:
        raise ValueError(message)


def units(card):
    """Index only rendered units, not IDs inside frozen semantic payloads."""
    front = {"expression": card["semantic_front"], "natural": card["natural"],
             "terms": card.get("front_terms", []), "badge": card.get("badge")}
    if "v2" in card:
        # The compact text alone does not bind the rendered row terms or scope.
        front["v2"] = card["v2"]
    result = {"front": (front, None, "front")}

    def add(item, parent, kind):
        identity = item.get("id")
        require(isinstance(identity, str) and identity not in result,
                f"{card['id']}: missing or duplicate display ID {identity}")
        result[identity] = (item, parent, kind)
        if kind == "group":
            for row in item.get("rows", []) + item.get("shared_settings", []):
                add(row, identity, "row")
            for group in item.get("children", []):
                add(group, identity, "group")
        else:
            for group in item.get("reading_groups", []):
                add(group, identity, "group")

    for group in card.get("details", []):
        add(group, "front", "group")
    return result


def apply_coverage(cards, declarations):
    require(isinstance(declarations, list), "display_coverage must be an array")
    indexes = {cid: units(card) for cid, card in cards.items()}
    inventory = [{"card_id": cid, "id": identity, "parent": parent, "kind": kind,
                  "sha256": digest(item), "label": item.get("expression", item.get("label", ""))}
                 for cid, index in indexes.items() for identity, (item, parent, kind) in index.items()]
    reviewed = {cid: [] for cid in cards}

    def targets(record):
        # Only the primary target inherits links. The others contribute facts.
        return [record["target_id"], *(part["id"] for part in record.get("covered_by", []))]

    def identities(item, excluded=()):
        if item.get("id") in excluded:
            return set()
        result = set()
        statement = item.get("v2") or {}
        terms = statement.get("terms", item.get("terms", []))
        for term in terms:
            for gid in term.get("ground_ids", []) + ([term["ground_id"]] if term.get("ground_id") else []):
                result.add(("ground", gid))
            for ref in term.get("local_refs", []) + ([term["local_ref"]] if term.get("local_ref") else []):
                result.add(("local", ref["id"]))
        for key in ("rows", "children", "shared_settings", "reading_groups"):
            for child in item.get(key, []):
                result.update(identities(child, excluded))
        for row in statement.get("rows", []):
            result.update(identities(row))
        return result
    for record in declarations:
        require(isinstance(record, dict), "display_coverage record must be an object")
        required = {"card_id", "hidden_id", "target_id", "kind", "basis", "hidden_sha256", "target_sha256"}
        require(set(record) - {"covered_by"} == required,
                "display_coverage requires exact IDs, kind, basis and both hashes")
        cid, hidden, target = (record[key] for key in ("card_id", "hidden_id", "target_id"))
        require(all(isinstance(value, str) for value in (cid, hidden, target)), "display_coverage IDs must be strings")
        require(cid in indexes, f"display_coverage: unknown card {cid}")
        index = indexes[cid]
        require(hidden in index and target in index, f"{cid}: unknown display coverage endpoint")
        require(hidden != "front" and hidden != target, f"{cid}: cannot hide front or cover a unit with itself")
        require(record["kind"] in ("same_fact", "parent_statement"), f"{cid}: invalid coverage kind")
        require(isinstance(record["basis"], str) and record["basis"].strip(), f"{cid}: coverage needs reviewed basis")
        checks = [(hidden, record["hidden_sha256"]), (target, record["target_sha256"])]
        if "covered_by" in record:
            parts = record["covered_by"]
            require(record["kind"] == "same_fact" and isinstance(parts, list) and parts,
                    f"{cid}: covered_by requires same_fact and a nonempty list")
            for part in parts:
                require(isinstance(part, dict) and set(part) == {"id", "sha256"}
                        and isinstance(part["id"], str) and part["id"] in index,
                        f"{cid}: covered_by requires an existing same-card ID and hash")
                checks.append((part["id"], part["sha256"]))
            require(len({identity for identity, _ in checks}) == len(checks),
                    f"{cid}: covered_by must name distinct surviving targets")
        for identity, expected in checks:
            item = index[identity][0]
            valid = expected == digest(item)
            if not valid and identity == "front" and "v2" in item and "covered_by" not in record:
                # Single-target declarations made before v2 tables entered the inventory.
                valid = expected == digest({k: v for k, v in item.items() if k != "v2"})
            require(valid, f"{cid}: stale coverage hash for {identity}")
        if record["kind"] == "parent_statement":
            parent = index[hidden][1]
            while parent is not None and parent != target:
                parent = index[parent][1]
            require(parent == target, f"{cid}: parent_statement must target a visible ancestor")
        reviewed[cid].append(deepcopy(record))
    for cid, records in reviewed.items():
        hidden_ids = [record["hidden_id"] for record in records]
        require(len(set(hidden_ids)) == len(hidden_ids), f"{cid}: repeated hidden coverage ID")
        index = indexes[cid]
        for record in records:
            # Every contributor must survive, including its path to the card.
            for identity in [*targets(record), index[record["hidden_id"]][1]]:
                while identity is not None:
                    require(identity not in hidden_ids, f"{cid}: coverage overlaps or targets hidden content")
                    identity = index[identity][1]
        if records:
            for record in records:
                hidden = identities(index[record["hidden_id"]][0])
                visible = set()
                for identity in targets(record):
                    visible.update(identities(index[identity][0], set(hidden_ids)))
                require(hidden <= visible,
                        f"{cid}: retained statement loses definition/local access {sorted(hidden - visible)}")
            cards[cid]["display_coverage"] = records
    return inventory


def ground_help(grounds, declarations):
    require(isinstance(declarations, dict), "ground_reading must be an object keyed by Ground ID")
    result = {}
    for gid, record in declarations.items():
        require(gid in grounds, f"ground_reading: unknown Ground {gid}")
        require(isinstance(record, dict) and set(record) <= {"ground_sha256", "explanation", "example"},
                f"{gid}: reading help accepts only Ground hash, explanation and example")
        require(record.get("ground_sha256") == digest(grounds[gid]), f"{gid}: stale Ground reading hash")
        help_ = {key: value for key, value in record.items() if key != "ground_sha256"}
        require(help_ and all(isinstance(value, str) and value.strip() for value in help_.values()),
                f"{gid}: reading help needs nonempty explanation or illustrative example")
        result[gid] = deepcopy(help_)
    return result
