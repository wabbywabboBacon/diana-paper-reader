"""Assemble authored Stage 03B semantics against frozen Stage 01/02/03A inputs."""

from collections import defaultdict
from copy import deepcopy
import re
from . import grammar


VERSION = "0.1.0"
DRAFT_FORMAT = "diana.pipeline.semantic.draft"
BLOCK_FORMAT = "diana.semantic-groups.draft"
COLLECTION_FORMAT = "diana.semantic-groups.local-semantic-collection"
INPUT_NAMES = ("source", "claims", "local", "ground")
ARGUMENTS = {f"ARG{i}" for i in range(7)}
MODIFIER_ROLES = {f"ARGM-{role}" for role in ("TMP", "LOC", "MNR", "CAU", "PRP", "EXT", "CND")}
ARRANGEMENTS = (None, "sequence", "simultaneous", "either", "independent")
REVIEW_FIELDS = ("limitations", "flags", "unresolved", "issues", "pending_links")
BINDING_FIELDS = ("from", "entry_id", "block_id", "start", "end")
NUMBERS = re.compile(r"(?:(?<![A-Za-z0-9])[-+])?(?:[0-9]+(?:\.[0-9]+)?|(?<![0-9])\.[0-9]+)(?:[eE][-+]?[0-9]+)?")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty_text(value):
    return isinstance(value, str) and bool(value.strip())


def index_rows(rows, label, key="id"):
    require(isinstance(rows, list), f"{label}: expected an array")
    result = {}
    for row in rows:
        require(isinstance(row, dict) and nonempty_text(row.get(key)), f"{label}: missing {key}")
        identifier = row[key]
        require(identifier not in result, f"{label}: duplicate ID {identifier}")
        result[identifier] = row
    return result


def refs(values, allowed, label, *, required=False):
    require(isinstance(values, list) and all(nonempty_text(ref) for ref in values),
            f"{label}: expected an array of IDs")
    require(not required or values, f"{label}: requires an ID")
    require(len(set(values)) == len(values), f"{label}: duplicate IDs in {values!r}")
    unknown = {ref for ref in values if ref not in allowed}
    require(not unknown, f"{label}: unknown IDs {sorted(unknown)}")
    return values


def check_cycles(adjacency, label):
    active, visited = set(), set()

    def visit(identifier):
        require(identifier not in active, f"{label}: cycle at {identifier}")
        if identifier in visited:
            return
        active.add(identifier)
        for target in adjacency.get(identifier, ()):
            visit(target)
        active.remove(identifier)
        visited.add(identifier)

    for identifier in adjacency:
        visit(identifier)


def check_assertion(record, field, expected, label):
    if field in record:
        require(record[field] == expected, f"{label}: supplied {field} differs from frozen selection")


def binding_key(mention, label):
    require(isinstance(mention, dict) and all(nonempty_text(mention.get(key)) for key in BINDING_FIELDS[:2])
            and all(type(mention.get(key)) is int for key in BINDING_FIELDS[3:]),
            f"{label}: exact binding requires from, entry_id, start and end")
    source_id = mention.get("block_id")
    if mention["from"] == "source" or "block_id" in mention:
        require(nonempty_text(source_id), f"{label}: source binding requires block_id")
    return tuple(mention.get(key) for key in BINDING_FIELDS)


def evidence_components(claims, blocks):
    """Locate shared evidence packets without deriving any semantic edges."""
    order = {identifier: position for position, identifier in enumerate(blocks)}
    parents, evidence = {}, {}

    def root(identifier):
        while parents[identifier] != identifier:
            parents[identifier] = parents[parents[identifier]]
            identifier = parents[identifier]
        return identifier

    for identifier, claim in claims.items():
        rows = claim.get("evidence")
        require(isinstance(rows, list) and rows and all(isinstance(row, dict) for row in rows),
                f"{identifier}: missing source evidence")
        require(all(nonempty_text(row.get("block_id")) for row in rows), f"{identifier}: evidence block ID required")
        source_ids = list(dict.fromkeys(row["block_id"] for row in rows))
        refs(source_ids, blocks, f"{identifier} evidence", required=True)
        evidence[identifier] = source_ids
        for source_id in source_ids:
            parents.setdefault(source_id, source_id)
        for source_id in source_ids[1:]:
            first, second = sorted((root(source_ids[0]), root(source_id)), key=order.__getitem__)
            parents[second] = first

    components, assignment = defaultdict(list), defaultdict(list)
    for source_id in blocks:
        if source_id in parents:
            components[root(source_id)].append(source_id)
    for claim_id, source_ids in evidence.items():
        assignment[root(source_ids[0])].append(claim_id)
    return components, assignment, evidence


def scoped_ground(mentions, ground):
    ground_ids = {key for mention in mentions for key in mention["ground_ids"]}
    for mention in mentions:
        for field in ("local_meaning_refs", "surface_refs"):
            ground_ids.update(ref["ground_id"] for ref in mention.get(field, []))
    used = set()
    while ground_ids:
        identifier = ground_ids.pop()
        require(identifier in ground, f"frozen Ground reference {identifier} is unknown")
        used.add(identifier)
        ground_ids.update(ref["ground_id"] for ref in ground[identifier].get("definition_refs", [])
                          if ref["ground_id"] not in used)
    return [ground[identifier] for identifier in sorted(used)]


def prepare_packets(inputs, input_records=None):
    """Return canonical Stage 03B evidence packets keyed by the first source block."""
    require(isinstance(inputs, dict), "Stage 03B inputs must be an object")
    for name in INPUT_NAMES:
        require(isinstance(inputs.get(name), dict), f"Stage 03B requires {name} input")
    source, forest, local_doc, ground_doc = (inputs[name] for name in INPUT_NAMES)
    if input_records is not None:
        require(isinstance(input_records, dict), "Stage 03B input records must be an object")
        for name in INPUT_NAMES:
            row = input_records.get(name)
            require(isinstance(row, dict) and nonempty_text(row.get("path"))
                    and isinstance(row.get("sha256"), str)
                    and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]),
                    f"Stage 03B input record {name}: path and SHA-256 required")
        for name, field in (("source", "source_sha256"), ("claims", "forest_sha256")):
            require(local_doc.get(field) == input_records[name]["sha256"],
                    f"03A local {field} differs from frozen {name} SHA-256")
    records = {name: input_records[name] for name in INPUT_NAMES} if input_records is not None else {}
    blocks = index_rows(source.get("blocks"), "source blocks")
    sections = index_rows(source.get("sections", []), "source sections")
    forest_blocks = index_rows(forest.get("source_blocks", []), "forest source blocks", "block_id")
    claims = index_rows(forest.get("claims"), "Stage 02 claims")
    local = index_rows(local_doc.get("entries"), "frozen local entries", "entry_id")
    ground = index_rows(ground_doc.get("ground"), "frozen Ground records")
    components, assignment, evidence = evidence_components(claims, blocks)
    block_homes = {source_id: packet_id for packet_id, members in components.items() for source_id in members}
    claim_homes = {claim_id: packet_id for packet_id, members in assignment.items() for claim_id in members}
    packet_mentions, occurrences, local_occurrences = defaultdict(list), set(), {}
    for identifier, entry in local.items():
        if "mentions" in entry:
            rows = entry["mentions"]
            require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows),
                    f"{identifier}: expected frozen local mention records")
            local_occurrences[identifier] = {binding_key({**row, "entry_id": identifier}, identifier): row for row in rows}
    atom_flags = ground_doc.get("atom_flags", {})
    require(isinstance(atom_flags, dict), "frozen Ground atom_flags: expected an object")
    refs(list(atom_flags), claims, "frozen Ground atom_flags")
    mentions = ground_doc.get("mentions")
    require(isinstance(mentions, list), "frozen Ground mentions: expected an array")
    for mention in mentions:
        mention_key = binding_key(mention, "frozen Ground mention")
        origin, entry_id, source_id, start, end = mention_key
        label = f"frozen mention {entry_id} {source_id or origin}[{start}:{end}]"
        require(mention_key not in occurrences, f"{label}: duplicate occurrence identity")
        occurrences.add(mention_key)
        require(entry_id in local and (source_id is None or source_id in blocks),
                f"{label}: unknown local entry or source block")
        if entry_id in local_occurrences:
            local_mention = local_occurrences[entry_id].get(mention_key)
            require(local_mention is not None, f"{label}: occurrence absent from frozen local entry")
            require(all(local_mention.get(field) == mention.get(field) for field in ("text", "occurrence")),
                    f"{label}: occurrence text or index disagrees with frozen local entry")
        ground_ids = refs(mention.get("ground_ids"), ground, f"{label} Ground IDs")
        if "binding" in mention:
            cardinality = {"local_only": len(ground_ids) == 0, "single": len(ground_ids) == 1,
                           "collection": bool(ground_ids)}
            require(isinstance(mention["binding"], str) and cardinality.get(mention["binding"], False),
                    f"{label}: binding mode {mention['binding']!r} disagrees with Ground IDs")
        for field in ("atom_ids", "context_atom_ids"):
            refs(mention.get(field, []), claims, f"{label} {field}")
        if origin == "source":
            text, owner = blocks[source_id].get("text"), block_homes.get(source_id)
        else:
            require(origin in claims and (source_id is None or source_id in evidence[origin]),
                    f"{label}: unknown claim or source evidence")
            text, owner = claims[origin].get("natural"), claim_homes[origin]
        require(isinstance(text, str) and 0 <= start < end <= len(text) and text[start:end] == mention.get("text"),
                f"{label}: frozen mention span differs from original")
        if owner is not None:
            packet_mentions[owner].append(mention)

    packets = {}
    block_order = list(blocks)
    positions = {identifier: position for position, identifier in enumerate(block_order)}
    for block_id, source_ids in components.items():
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", block_id) and not block_id.endswith("."),
                f"{block_id}: invalid packet filename ID")
        block = blocks[block_id]
        packet_claims = [claims[claim_id] for claim_id in assignment[block_id]]
        used_mentions = packet_mentions[block_id]
        local_ids = sorted({mention["entry_id"] for mention in used_mentions})
        context_ids = set()
        for source_id in source_ids:
            position = positions[source_id]
            section_id = blocks[source_id].get("section_id")
            context_ids.update(neighbor for neighbor in block_order[max(0, position - 1):position + 2]
                               if neighbor not in source_ids and blocks[neighbor].get("section_id") == section_id)
        packets[block_id] = {
            "block_id": block_id, "block": block, "blocks": [blocks[key] for key in source_ids],
            "section": sections.get(block.get("section_id")),
            "block_contexts": {key: forest_blocks.get(key, {}).get("context", {}) for key in source_ids},
            "context_blocks": [blocks[key] for key in sorted(context_ids, key=positions.__getitem__)],
            "claims": packet_claims, "mentions": used_mentions,
            "atom_flags": {claim["id"]: atom_flags[claim["id"]] for claim in packet_claims if claim["id"] in atom_flags},
            "local": [local[key] for key in local_ids], "ground": scoped_ground(used_mentions, ground),
            "inputs": records,
        }
    return deepcopy(packets)


def compile_claims(authored, packet):
    claims = index_rows(authored, f"{packet['block_id']} authored claims")
    originals = {claim["id"]: claim for claim in packet["claims"]}
    require(claims.keys() == originals.keys(),
            f"{packet['block_id']}: missing claims {sorted(originals.keys() - claims.keys())}, "
            f"unknown claims {sorted(claims.keys() - originals.keys())}")
    bindings = defaultdict(list)
    for mention in packet["mentions"]:
        bindings[mention["from"]].append(mention)
    result = []
    for identifier, original in originals.items():
        row = claims[identifier]
        text = original.get("natural")
        unchanged = "normalized_unchanged" in row
        require(("normalized" in row) != unchanged,
                f"{identifier}: provide exactly one of normalized or normalized_unchanged=true")
        if unchanged:
            require(row["normalized_unchanged"] is True,
                    f"{identifier}: normalized_unchanged must be true")
        normalized = text if unchanged else row["normalized"]
        require(nonempty_text(text) and nonempty_text(normalized), f"{identifier}: original and normalized text required")
        require(NUMBERS.findall(text.replace("−", "-")) == NUMBERS.findall(normalized.replace("−", "-")),
                f"{identifier}: normalized text changes ordered numeric tokens")
        check_assertion(row, "original", text, identifier)
        check_assertion(row, "bindings", bindings[identifier], identifier)
        expanded = {key: value for key, value in row.items() if key != "normalized_unchanged"}
        result.append({**expanded, "normalized": normalized, "original": text, "bindings": bindings[identifier]})
    return result


def bind_node(node, label, mentions, ground, local, *, portable):
    if portable and "binding_refs" not in node:
        refs(node.get("ground_ids"), ground, f"{label} Ground IDs")
        refs(node.get("local_entry_ids"), local, f"{label} local entry IDs")
        check_assertion(node, "meaning_bindings", [], label)
        return
    selectors = node.get("binding_refs", [])
    require(isinstance(selectors, list), f"{label}: binding_refs must be an array")
    selected = {}
    for selector in selectors:
        key = binding_key(selector, label)
        require(key in mentions and key not in selected, f"{label}: unknown or duplicate frozen binding {key!r}")
        mention = mentions[key]
        require(mention["from"] == "source" or mention["from"] in node["claim_ids"],
                f"{label}: binding claim {mention['from']} is outside node evidence")
        for field, value in selector.items():
            require(field in mention and value == mention[field], f"{label}: binding {key!r} alters {field}")
        selected[key] = mention
    exact = list(selected.values())
    fields = {
        "ground_ids": list(dict.fromkeys(identifier for row in exact for identifier in row["ground_ids"])),
        "local_entry_ids": list(dict.fromkeys(row["entry_id"] for row in exact)),
    }
    if selectors or "meaning_bindings" in node:
        fields["meaning_bindings"] = exact
    for field, value in fields.items():
        check_assertion(node, field, value, label)
    node.update(fields)


def validate_frame(node, label, argument_ids, frame_ids):
    require(nonempty_text(node.get("predicate")), f"{label}: predicate required")
    args = node.get("args")
    require(isinstance(args, dict) and args and args.keys() <= ARGUMENTS, f"{label}: invalid ARG0–ARG6 mapping")
    for slot, target in args.items():
        require(isinstance(target, str) and target in argument_ids, f"{label}: invalid {slot} target {target!r}")
    topology = node.get("topology")
    width = 1 if len(args) == 1 else 2
    require(isinstance(topology, list) and topology and all(
        isinstance(pair, list) and len(pair) == width and all(isinstance(slot, str) and slot in args for slot in pair)
        for pair in topology
    ), f"{label}: invalid frame topology {topology!r}")
    require({slot for pair in topology for slot in pair} == args.keys()
            and len({tuple(pair) for pair in topology}) == len(topology)
            and all(len(set(pair)) == width for pair in topology),
            f"{label}: topology must cover each argument without duplicate pairs or self-links")
    targets = [ref for ref in args.values() if ref in frame_ids]
    if "relationship_ref" in node:
        refs([node["relationship_ref"]], frame_ids, f"{label} shared relationship", required=True)
        targets.append(node["relationship_ref"])
    return targets


def validate_edges(block, field, relation_field, known, sources, claim_ids, roles=None):
    rows = block.get(field, [])
    require(isinstance(rows, list), f"{block['block_id']} {field}: expected an array")
    seen = set()
    for row in rows:
        require(isinstance(row, dict), f"{block['block_id']} {field}: expected an edge record")
        source, relation, target = (row.get(key) for key in ("source", relation_field, "target"))
        label = f"{block['block_id']} {field} {source} {relation} {target}"
        refs([source], sources, f"{label} source")
        refs([target], known, f"{label} target")
        require(nonempty_text(relation) and (roles is None or relation in roles), f"{label}: invalid {relation_field}")
        evidence = []
        if field == "logic" or "claim_ids" in row:
            evidence = refs(row.get("claim_ids"), claim_ids, f"{label} evidence", required=True)
        signature = (source, relation, target, tuple(sorted(evidence)) if field == "logic" else ())
        require(signature not in seen, f"{label}: duplicate edge")
        seen.add(signature)
    return rows


def validate_groups(block, nodes, groups, claim_ids, review):
    block_id = block["block_id"]
    known = nodes | groups
    unresolved = []
    for identifier, group in groups.items():
        label = f"{block_id}:{identifier}"
        require(nonempty_text(group.get("label")) and nonempty_text(group.get("rank_basis")),
                f"{label}: group label and rank_basis required")
        require("arrangement" in group and group["arrangement"] in ARRANGEMENTS,
                f"{label}: invalid or missing arrangement {group.get('arrangement')!r}")
        children = refs(group.get("children"), known, f"{label} children", required=True)
        if group["arrangement"] is None and len(children) > 1:
            unresolved.append(identifier)
        owner = group.get("owner")
        if owner is not None:
            refs([owner], known.keys() - {identifier}, f"{label} owner")
        refs(group.get("claim_ids", []), claim_ids, f"{label} evidence")
    require(not unresolved or any(review.get(field) for field in REVIEW_FIELDS),
            f"{block_id}: unresolved arrangements require a review note for {unresolved}")

    hierarchy = {}
    for identifier, item in known.items():
        label = f"{block_id}:{identifier}"
        children = refs(item.get("children", []), known, f"{label} children")
        details = refs(item.get("detail_groups", []), groups, f"{label} detail groups")
        require(not (set(children) & set(details)), f"{label}: group appears both as child and detail")
        require(all(groups[ref].get("owner") == identifier for ref in details),
                f"{label}: mismatched detail ownership in {details}")
        settings = item.get("shared_settings", {})
        require(isinstance(settings, dict) and all(nonempty_text(key) for key in settings),
                f"{label}: shared_settings must map names to node IDs")
        for key, target in settings.items():
            refs([target], nodes, f"{label} shared setting {key}")
        hierarchy[identifier] = children + details
    roots = refs(block.get("roots"), groups, f"{block_id} roots", required=True)
    check_cycles(hierarchy, f"{block_id} group traversal")
    check_cycles({key: [row["owner"]] if row.get("owner") in groups else [] for key, row in groups.items()},
                 f"{block_id} group ownership")
    reached, pending = set(), list(roots) + list(nodes)
    while pending:
        identifier = pending.pop()
        if identifier not in reached:
            reached.add(identifier)
            pending.extend(hierarchy[identifier])
    require(groups.keys() <= reached, f"{block_id}: unreachable groups {sorted(groups.keys() - reached)}")
    return unresolved


def compile_block(block, packet):
    block_id = packet["block_id"]
    portable = block.get("format") == BLOCK_FORMAT
    if "format" in block or "version" in block:
        require(portable and block.get("version") == VERSION, f"{block_id}: unsupported portable block format/version")
    check_assertion(block, "inputs", packet["inputs"], block_id)
    source_ids = [source["id"] for source in packet["blocks"]]
    check_assertion(block, "source_block_ids", source_ids, f"{block_id} source blocks {source_ids}")
    claims = compile_claims(block.get("claims"), packet)
    claim_ids = {claim["id"] for claim in claims}
    labels = {entry["id"]: entry.get("name") for entry in packet["ground"]}
    require(all(nonempty_text(label) for label in labels.values()), f"{block_id}: frozen Ground label missing")
    if "labels" in block:
        authored_labels = block["labels"]
        require(isinstance(authored_labels, dict) and authored_labels.keys() <= labels.keys(),
                f"{block_id}: labels reference unknown Ground IDs")
        require(all(nonempty_text(label) for label in authored_labels.values()), f"{block_id}: empty display label")
        labels.update(authored_labels)

    nodes = index_rows(block.get("nodes"), f"{block_id} nodes")
    groups = index_rows(block.get("groups"), f"{block_id} groups")
    require(not (nodes.keys() & groups.keys()), f"{block_id}: colliding node/group IDs {sorted(nodes.keys() & groups.keys())}")
    frames = {key for key, node in nodes.items() if node.get("kind") == "F"}
    argument_ids = {key for key, node in nodes.items() if node.get("kind") in ("N", "F")}
    local = {entry["entry_id"] for entry in packet["local"]}
    mentions = {binding_key(mention, block_id): mention for mention in packet["mentions"]}
    dependencies = {}
    for identifier, node in nodes.items():
        label = f"{block_id}:{identifier}"
        require(node.get("kind") in ("N", "F", "L") and nonempty_text(node.get("label")),
                f"{label}: N/F/L kind and label required")
        refs(node.get("claim_ids"), claim_ids, f"{label} evidence", required=True)
        bind_node(node, label, mentions, labels, local, portable=portable)
        if "source_quote" in node:
            quote = node["source_quote"]
            require(nonempty_text(quote) and any(quote in source.get("text", "") for source in packet["blocks"]),
                    f"{label}: quotation absent from source blocks {source_ids}")
        if identifier in frames:
            dependencies[identifier] = validate_frame(node, label, argument_ids, frames)
        else:
            require(not ({"args", "topology", "relationship_ref"} & node.keys()), f"{label}: frame fields require F kind")
        if isinstance(node.get("calculation"), dict) and "operand_refs" in node["calculation"]:
            operands = node["calculation"]["operand_refs"]
            require(isinstance(operands, list) and operands, f"{label}: calculation requires operand_refs")
            for operand in operands:
                refs([operand], nodes, f"{label} calculation operand")
    check_cycles(dependencies, f"{block_id} frame argument/relationship")

    claim_frames = block.get("claim_frames")
    require(isinstance(claim_frames, dict), f"{block_id}: claim_frames must be an object")
    require(claim_frames.keys() == claim_ids,
            f"{block_id} claim_frames: missing {sorted(claim_ids - claim_frames.keys())}, "
            f"unknown {sorted(claim_frames.keys() - claim_ids)}")
    for identifier, mapped in claim_frames.items():
        refs(mapped, frames, f"{block_id}:{identifier} frames", required=True)
        for frame in mapped:
            require(identifier in nodes[frame]["claim_ids"], f"{block_id}:{frame} lacks claim provenance for {identifier}")
    modifiers = validate_edges(block, "modifiers", "role", nodes, argument_ids, claim_ids, MODIFIER_ROLES)
    logic = validate_edges(block, "logic", "relation", nodes, nodes, claim_ids)
    authored_review = block.get("review", {})
    require(isinstance(authored_review, dict), f"{block_id}: review must be an object")
    review = {"status": "awaiting-review", "coverage": "", "limitations": [], **authored_review}
    require(nonempty_text(review["status"]) and isinstance(review["limitations"], list), f"{block_id}: invalid review record")
    unresolved = validate_groups(block, nodes, groups, claim_ids, review)
    for group in groups.values():
        group.setdefault("owner", None)
    document = {
        **block, "format": BLOCK_FORMAT, "version": VERSION, "inputs": packet["inputs"],
        "labels": labels, "claims": claims, "modifiers": modifiers, "logic": logic, "review": review,
    }
    return document, unresolved


def reading_tree(document, *, full):
    objects = {row["id"]: row for row in document["nodes"] + document["groups"]}
    relationships = defaultdict(list)
    for field, key in (("modifiers", "role"), ("logic", "relation")):
        for row in document[field]:
            relationships[row["source"]].append((row[key], row["target"], field))
    lines, seen = [], set()

    def emit(identifier, depth, inherited, category=""):
        row = objects[identifier]
        prefix = "  " * depth
        title = row["label"]
        if row.get("arrangement"):
            title += f" [{row['arrangement']}]"
        elif len(row.get("children", [])) > 1 and "arrangement" in row:
            title += " [arrangement pending review]"
        if row.get("kind") == "F":
            participants = ", ".join(f"{slot} {objects[target]['label']}" for slot, target in sorted(row["args"].items()))
            title += f" ({participants})"
            for key in ("assertion", "significance", "polarity"):
                if key in row:
                    title += f" [{key} {row[key]}]"
        repeated = identifier in seen
        lines.append(f"{prefix}- {category}{title} ({identifier})" + (" [reference]" if repeated else ""))
        if repeated:
            return
        seen.add(identifier)
        own = row.get("shared_settings", {})
        for key, target in sorted(own.items()):
            if full or inherited.get(key) != target:
                lines.append(f"{prefix}  - Shared {key}: {objects[target]['label']} ({target})")
        applied = inherited | own
        visible = set(applied.values()) | set(row.get("args", {}).values())
        for label, target, field in relationships[identifier]:
            if full or field != "modifiers" or target not in visible:
                lines.append(f"{prefix}  - {label}: {objects[target]['label']} ({target})")
        if "relationship_ref" in row:
            target = row["relationship_ref"]
            lines.append(f"{prefix}  - Shared relationship: {objects[target]['label']} ({target})")
        calculation = row.get("calculation")
        if row.get("kind") in ("N", "F", "L") and isinstance(calculation, dict):
            for position, target in enumerate(calculation.get("operand_refs", []), 1):
                lines.append(f"{prefix}  - Operand {position}: {objects[target]['label']} ({target})")
        for child in row.get("children", []):
            emit(child, depth + 1, applied)
        for detail in row.get("detail_groups", []):
            emit(detail, depth + 1, {}, "Details · ")

    for root in document["roots"]:
        emit(root, 0, {})
    for row in document["nodes"]:
        if row["id"] not in seen and (full or row.get("detail_groups")):
            emit(row["id"], 0, {}, "Referenced in graph · ")
    return "\n".join(lines)


def diagram(document):
    nodes, groups = document["nodes"], document["groups"]
    objects = nodes + groups
    group_ids = {group["id"] for group in groups}
    aliases = {row["id"]: f"v{index}" for index, row in enumerate(objects, 1)}
    lines = ["flowchart TD"]
    escapes = {ord(char): f"#{ord(char)};" for char in '"#&<>|`'}

    def escaped(value):
        return " ".join(value.translate(escapes).split())

    def link(source, target, arrow, label):
        lines.append(f"    {aliases[source]} {arrow}|{escaped(label)}| {aliases[target]}")

    for row in objects:
        identifier = row["id"]
        kind = "B" if identifier in group_ids else row["kind"]
        title = f"{kind} / {row['label']} ({identifier})"
        if kind == "F":
            topology = ", ".join("–".join(pair) for pair in row["topology"])
            title += f" / {row['predicate']} / {topology}"
        if kind == "B":
            arrangement = row["arrangement"] or ("pending review" if len(row["children"]) > 1 else "single member")
            title += f" / {arrangement}"
        lines.append(f'    {aliases[identifier]}["{escaped(title)}"]')
    for row in objects:
        identifier = row["id"]
        if identifier not in group_ids:
            for slot, target in sorted(row.get("args", {}).items()):
                link(identifier, target, "-->", slot)
            if "relationship_ref" in row:
                link(identifier, row["relationship_ref"], "-.->", "relationship reference")
            calculation = row.get("calculation")
            if isinstance(calculation, dict):
                for position, target in enumerate(calculation.get("operand_refs", []), 1):
                    link(identifier, target, "-.->", f"operand {position}")
        elif row.get("owner") is not None:
            link(identifier, row["owner"], "-.->", "owner")
        for index, target in enumerate(row.get("children", []), 1):
            link(identifier, target, "==>", f"step {index}" if row.get("arrangement") == "sequence" else "contains")
        for target in row.get("detail_groups", []):
            link(identifier, target, "==>", "details")
        for key, target in sorted(row.get("shared_settings", {}).items()):
            link(identifier, target, "-.->", f"shared {key}")
    for field, key in (("modifiers", "role"), ("logic", "relation")):
        for row in document[field]:
            link(row["source"], row["target"], "-.->", row[key])
    return "\n".join(lines) + "\n"


def compile_stage(draft: dict, inputs: dict, input_records: dict | None = None) -> dict:
    """Build the portable collection and exact per-block review artifacts without I/O."""
    require(isinstance(draft, dict) and draft.get("version") == VERSION,
            "Stage 03B requires a version 0.1.0 draft object")
    draft = deepcopy(draft)
    v2 = grammar.enabled(draft)
    verbs = grammar.validate_verbs(draft.get("verbs", {})) if v2 else {}
    references, frame_ids = set(), set()
    draft_format = draft.get("format")
    if draft_format == BLOCK_FORMAT:
        rows, envelope = [draft], {}
    else:
        require(draft_format in (DRAFT_FORMAT, COLLECTION_FORMAT), f"Stage 03B unsupported draft format {draft_format!r}")
        rows = draft.get("blocks")
        envelope = {key: value for key, value in draft.items() if key not in {"format", "version", "blocks"}}
    authored = index_rows(rows, "Stage 03B draft blocks", "block_id")
    packets = prepare_packets(inputs, input_records)
    require(authored.keys() == packets.keys(),
            f"Stage 03B block coverage: missing {sorted(packets.keys() - authored.keys())}, "
            f"unknown {sorted(authored.keys() - packets.keys())}")
    records = {key: deepcopy(input_records[key]) for key in INPUT_NAMES} if input_records is not None else {}
    check_assertion(envelope, "inputs", records, "Stage 03B collection")

    outputs, documents, coverage = {}, [], []
    for block_id, packet in packets.items():
        block = authored[block_id]
        if draft_format == COLLECTION_FORMAT:
            require(block.get("format") == BLOCK_FORMAT, f"{block_id}: collection requires portable blocks")
        document, unresolved = compile_block(block, packet)
        for node in document["nodes"]:
            label = f"{block_id}:{node['id']}"
            if v2 and node["kind"] == "F":
                grammar.validate_statement(node.get("v2"), label, verbs, references)
                frame_ids.add((block_id, node["id"]))
            else:
                require("v2" not in node, f"{label}: v2 statements require diana_version 2 and an F frame")
        documents.append(document)
        outputs[f"packets/{block_id}.json"] = packet
        outputs[f"outputs/{block_id}.json"] = document
        source_ids = [row["id"] for row in packet["blocks"]]
        claim_ids = [claim["id"] for claim in document["claims"]]
        outputs[f"review/{block_id}.json"] = {
            "block_id": block_id, "source_blocks": packet["blocks"], "claims": document["claims"],
            "tree": reading_tree(document, full=False), "full_tree": reading_tree(document, full=True),
            "mermaid": diagram(document), "review": document["review"], "inputs": records,
        }
        coverage.append({"block_id": block_id, "source_block_ids": source_ids, "claim_ids": claim_ids,
                         "unresolved_arrangement_groups": unresolved, "authored_review_status": document["review"]["status"]})
    require(references <= frame_ids, f"Unknown grouped statement references {sorted(references - frame_ids)}")
    pending_links = {doc["block_id"]: doc["review"]["pending_links"] for doc in documents
                     if doc["review"].get("pending_links")}
    check_assertion(envelope, "pending_links", pending_links, "Stage 03B collection")
    outputs["paper.semantic.json"] = {
        **({"diana_version": 2, "statement_grammar": 2, "verbs": verbs} if v2 else {}),
        "id_scope": "Nodes and groups are local to each block_id. Cross-packet attachments remain pending.",
        **envelope, "format": COLLECTION_FORMAT, "version": VERSION, "inputs": records,
        "blocks": documents, "pending_links": pending_links,
    }
    homes = {source_id: row["block_id"] for row in coverage for source_id in row["source_block_ids"]}
    forest_blocks = {row["block_id"]: row for row in inputs["claims"].get("source_blocks", [])}
    unassigned = defaultdict(list)
    for mention in inputs["ground"]["mentions"]:
        if mention["from"] == "source" and mention["block_id"] not in homes:
            unassigned[mention["block_id"]].append(deepcopy(mention))
    outputs["validation.json"] = {
        "format": "diana.pipeline.semantic.validation", "version": VERSION,
        "structural_status": "PASS", "scientific_review": "required", "inputs": records, "packets": coverage,
        "source_block_inventory": [
            {"block_id": row["id"], "packet_id": homes.get(row["id"]),
             "zero_claim_reason": forest_blocks.get(row["id"], {}).get("zero_claim_reason"),
             "unassigned_source_only_mentions": unassigned[row["id"]]}
            for row in inputs["source"]["blocks"]
        ],
    }
    return outputs
