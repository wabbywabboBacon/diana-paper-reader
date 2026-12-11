"""Deterministic storage, exact lookup and revision-bound corrections."""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path

VERSION = "0.1.0"
ID_KEYS = ("id", "entry_id", "ground_id", "block_id")
KEYED_RECORDS = {"cards", "block_introductions", "local_targets", "local_only"}
REF_KEYS = {"claim_ids", "source_refs", "semantic_refs", "source_semantic_refs",
            "target_semantic_refs", "ground_ids", "local_entry_ids", "local_ids",
            "children", "roots", "members", "source", "target", "parent",
            "relationship_ref", "method_id", "finding_ids", "frame_ids", "node_id", "card_id"}
LOCAL_REF_KEYS = {"args", "topology", "children", "roots", "source", "target", "shared_settings"}


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode("utf-8")


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    def pairs(items):
        value = {}
        for key, item in items:
            if key in value:
                raise ValueError(f"duplicate JSON key: {key}")
            value[key] = item
        return value

    def constant(value):
        raise ValueError(f"non-finite JSON value: {value}")

    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=pairs, parse_constant=constant)


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".writing")
    temporary.write_bytes(encoded(value))
    os.replace(temporary, path)


def relative_output(directory, name):
    root = Path(directory).resolve()
    result = (root / name).resolve()
    if result == root or not result.is_relative_to(root):
        raise ValueError(f"output must remain inside its revision: {name}")
    return result


def records(value, path=(), scope=None):
    """Yield identified objects without guessing identities from labels."""
    if isinstance(value, dict):
        scope = value.get("block_id", scope)
        key = next((k for k in ID_KEYS if isinstance(value.get(k), str)), None)
        identifier = value[key] if key else None
        if identifier is None and isinstance(value.get("node_id"), str):
            identifier = value["node_id"]
        semantic_ref = value.get("semantic_ref")
        if identifier is None and (isinstance(semantic_ref, list) and len(semantic_ref) == 2
                                   and all(isinstance(s, str) and s for s in semantic_ref)):
            identifier = ":".join(semantic_ref)
        if identifier is None and len(path) >= 2 and path[-2] in KEYED_RECORDS:
            identifier = path[-1]
        if identifier is not None:
            qualified = f"{scope}:{identifier}" if scope and identifier != scope else identifier
            yield {"id": identifier, "qualified_id": qualified, "path": list(path), "record": value, "scope": scope}
        for key, child in value.items():
            if isinstance(child, (dict, list)):
                yield from records(child, path + (key,), scope)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from records(child, path + (index,), scope)


def references(value, scope=None):
    found = set()
    def values(obj, local=False):
        if isinstance(obj, str):
            found.add(obj)
            if local and scope and ":" not in obj:
                found.add(f"{scope}:{obj}")
        elif isinstance(obj, list):
            for item in obj:
                values(item, local)
        elif isinstance(obj, dict):
            for item in obj.values():
                values(item, local)
    def walk(obj):
        if isinstance(obj, dict):
            for key, item in obj.items():
                if key in {"semantic_ref", "relationship_ref"} and isinstance(item, list) and len(item) == 2:
                    if all(isinstance(x, str) for x in item):
                        found.add(":".join(item))
                elif key in {"semantic_refs", "source_semantic_refs", "target_semantic_refs"}:
                    for pair in item if isinstance(item, list) else []:
                        if isinstance(pair, list) and len(pair) == 2 and all(isinstance(x, str) for x in pair):
                            found.add(":".join(pair))
                elif key in REF_KEYS or key in LOCAL_REF_KEYS:
                    values(item, key in LOCAL_REF_KEYS)
                if isinstance(item, (dict, list)):
                    walk(item)
        elif isinstance(obj, list):
            for item in obj:
                walk(item)
    walk(value)
    return found


def lookup(value, identifier):
    return [item for item in records(value)
            if identifier in (item["id"], item["qualified_id"]) or identifier in references(item["record"], item["scope"])]


def span(text, selected, occurrence=None):
    if not isinstance(text, str) or not isinstance(selected, str) or not selected:
        raise ValueError("span selection requires nonempty exact text")
    starts, start = [], 0
    while True:
        start = text.find(selected, start)
        if start < 0:
            break
        starts.append(start)
        start += 1
    if not starts:
        raise ValueError("selected text does not occur in this source")
    if occurrence is None:
        if len(starts) != 1:
            raise ValueError(f"ambiguous selection: {len(starts)} matches; supply a 1-based occurrence")
        occurrence = 1
    if type(occurrence) is not int or not 1 <= occurrence <= len(starts):
        raise ValueError("occurrence is outside the exact match range")
    start = starts[occurrence - 1]
    return {"start": start, "end": start + len(selected), "text": selected, "occurrence": occurrence}


def corrected(value, correction, expected_hash):
    """Resolve all edits against one base, reject overlap, then edit a deep copy."""
    if correction.get("base_sha256") != expected_hash:
        raise ValueError("stale correction: base_sha256 does not match the authored file")
    if correction.get("effect") not in {"meaning", "structure", "wording", "mechanical"}:
        raise ValueError("correction effect must be meaning, structure, wording or mechanical")
    edits = correction.get("edits")
    if not isinstance(edits, list) or not edits:
        raise ValueError("correction requires nonempty edits")
    output = copy.deepcopy(value)
    touched, changed_ids, actions = [], set(), []
    inventory = list(records(output))

    def at(path):
        obj = output
        if not isinstance(path, list) or any(type(p) not in (str, int) or type(p) is int and p < 0 for p in path):
            raise ValueError("record/collection paths must be arrays of keys and indexes")
        try:
            for part in path:
                obj = obj[part]
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError(f"missing exact path: {path}") from exc
        return obj

    def reserve(address):
        for previous in touched:
            n = min(len(previous), len(address))
            if previous[:n] == address[:n]:
                raise ValueError(f"conflicting edits at {list(address)}")
        touched.append(address)

    for edit in edits:
        if not isinstance(edit, dict):
            raise ValueError("every edit must be an object")
        operation = edit.get("op", "update")
        if operation == "add":
            path = edit.get("collection")
            container = at(path)
            added = copy.deepcopy(edit.get("value"))
            if not isinstance(container, (dict, list)) or not isinstance(added, dict):
                raise ValueError("add requires an object value and array/object collection")
            if isinstance(container, dict):
                key = edit.get("key")
                if not isinstance(key, str) or not key or key in container:
                    raise ValueError("add requires an unused exact dictionary key")
                address = tuple(path) + (key,)
            else:
                key = None
                address = tuple(path) + (len(container) + sum(a[0] == "add" and a[1] is container for a in actions),)
            scope = None
            for length in range(len(path) + 1):
                owner = at(path[:length])
                if isinstance(owner, dict):
                    scope = owner.get("block_id", scope)
            candidates = list(records(added, address, scope))
            if not candidates or candidates[0]["path"] != list(address):
                raise ValueError("added record needs a stable identity")
            identifier = candidates[0]["qualified_id"]
            for existing in inventory:
                if existing["path"][:-1] == path and existing["id"] == candidates[0]["id"]:
                    raise ValueError(f"duplicate added identity: {identifier}")
            reserve(address)
            inventory.extend(candidates)
            changed_ids.add(identifier)
            actions.append(("add", container, key, added))
            continue
        if operation not in {"update", "delete"}:
            raise ValueError(f"unsupported correction operation: {operation}")
        identifier = edit.get("record_id")
        matches = [r for r in inventory if identifier in (r["id"], r["qualified_id"])]
        if "record_path" in edit:
            matches = [r for r in matches if r["path"] == edit["record_path"]]
        if len(matches) != 1:
            raise ValueError(f"{identifier}: expected one record; found {len(matches)} (qualify ID or record_path)")
        record = matches[0]["record"]
        path = matches[0]["path"]
        if "within_record" in edit:
            # Native compact Stage02 claims have no persistent authored ID.
            # Address one exact descendant of its stable block in this bound base.
            suffix = edit["within_record"]
            if not isinstance(suffix, list) or not suffix:
                raise ValueError("within_record requires a nonempty relative path")
            path = path + suffix
            record = at(path)
            if not isinstance(record, dict):
                raise ValueError("within_record must select an exact object")
        if operation == "delete":
            if not path or not isinstance(edit.get("reason"), str) or not edit["reason"].strip():
                raise ValueError("delete requires a non-root record and a reason")
            reserve(tuple(path))
            actions.append(("delete", at(path[:-1]), path[-1], record))
            changed_ids.add(matches[0]["qualified_id"])
            continue
        set_fields, remove_fields = edit.get("set", {}), edit.get("remove", [])
        if not isinstance(set_fields, dict) or not isinstance(remove_fields, list):
            raise ValueError(f"{identifier}: set must be an object and remove an array")
        fields = list(set_fields) + remove_fields
        if not fields or any(not isinstance(f, str) or f in (*ID_KEYS, "node_id", "semantic_ref") for f in fields):
            raise ValueError("edits need fields; identity changes require an explicit revised declaration/mapping")
        for field in fields:
            reserve(tuple(path) + (field,))
        for field in remove_fields:
            if field not in record:
                raise ValueError(f"{identifier}: cannot remove missing field {field}")
        actions.append(("update", record, remove_fields, set_fields))
        changed_ids.add(matches[0]["qualified_id"])
    for operation, obj, keys, data in actions:
        if operation == "update":
            for key in keys:
                del obj[key]
            obj.update(copy.deepcopy(data))
        elif operation == "delete":
            if isinstance(obj, list):
                obj.pop(next(i for i, item in enumerate(obj) if item is data))
            else:
                del obj[keys]
        elif isinstance(obj, list):
            obj.append(data)
        else:
            obj[keys] = data
    return output, {"effect": correction["effect"], "changed_ids": sorted(changed_ids)}
