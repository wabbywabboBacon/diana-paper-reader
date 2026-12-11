"""Readable agent inputs derived from frozen scientific artifacts."""
import json
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

from .common import digest, load, relative_output


PACKET_FORMAT = "diana.agent.semantic-packet.v1"
MEANING_FIELDS = (("local", "meaning", "meaning_ref"),
                  ("mentions", "local_meaning", "local_meaning_ref"))
PACKET_GUIDE = {
    "meanings": "Zero-based exact wording dictionary. Indices identify text only.",
    "meaning_ref": "Read meanings[index] for this local entry's definition.",
    "local_meaning_ref": "Read meanings[index] for this occurrence's own wording. An absent reference supplies no wording.",
    "block_ref": "The primary source block is the row with this id in blocks.",
    "source": "blocks contain source evidence. context_blocks are neighbours. block_contexts and section give source context.",
    "claims": "Stage 02 statements with original IDs and evidence. atom_flags are frozen Ground annotations.",
    "mentions": "from, block_id and start/end locate an occurrence (end exclusive). entry_id and ground_ids bind its scientific identities.",
    "identities": "local gives local labels and definitions. ground gives paper-wide names, definitions and references.",
    "inputs": "Frozen artifact paths relative to the run root and their SHA-256 hashes.",
}
SECTION_GUIDE = {
    "scope": "Packets belong to their first source block's section. related_claims lists statements with evidence here from packets owned elsewhere. Find related_packets in index.json packet_files.",
    "claims": "Stage 02 statements include children and exact evidence. A semantic claim of the same ID supplies normalized wording when different from natural.",
    "identities": "Scope node, frame and group IDs by block_id. labels maps paper Ground IDs to names. Use entry_id in local, or id in ground, for the full definition.",
    "structure": "roots and children link the flat group/node records. args, topology, modifiers, logic and claim_frames retain exact endpoints and claim IDs.",
    "conditions": "Node properties, modifier targets and group settings carry scientific conditions. binding_contexts gives nonempty occurrence contexts by span on claims and nodes.",
    "lookup": "Full occurrence bindings are on the same claim or node in the semantic artifact. Source text is in source.blocks by id. Frozen paths in index.json are run-root relative.",
}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _records(value, name):
    _require(isinstance(value, list) and all(isinstance(row, dict) for row in value),
             f"{name}: expected a list of records")
    return value


def _write_agent_view(path, value):
    """Write valid UTF-8 JSON with a line per record or definition in each collection."""
    def inline(item):
        return json.dumps(item, ensure_ascii=False, sort_keys=True, allow_nan=False)

    def render(item, depth, field=None):
        indent = "  " * depth
        child = indent + "  "
        if isinstance(item, dict) and item:
            rows = [child + inline(k) + ": " + render(item[k], depth + 1, k) for k in sorted(item)]
            return "{\n" + ",\n".join(rows) + "\n" + indent + "}"
        if isinstance(item, list) and item:
            # A section packet or Ground index block itself contains collections.
            rows = []
            for row in item:
                nested = isinstance(row, dict) and (field == "packets" or
                                                     field == "blocks" and "entries" in row)
                rows.append(child + (render(row, depth + 1) if nested else inline(row)))
            return "[\n" + ",\n".join(rows) + "\n" + indent + "]"
        return inline(item)

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".writing")
    temporary.write_bytes((render(value, 0) + "\n").encode("utf-8"))
    temporary.replace(path)


def encode_packet(original):
    """Replace only identical definition strings and the exact primary block copy."""
    packet = deepcopy(original)
    meanings, indices = [], {}
    for collection, field, ref in MEANING_FIELDS:
        for row in _records(packet.get(collection, []), collection):
            _require(ref not in row, f"{collection}: reserved field {ref}")
            value = row.get(field)
            if isinstance(value, str):
                if value not in indices:
                    indices[value] = len(meanings)
                    meanings.append(value)
                row.pop(field)
                row[ref] = indices[value]
    _require("block_ref" not in packet, "reserved field block_ref")
    block = packet.get("block")
    if isinstance(block, dict) and isinstance(block.get("id"), str):
        matches = [b for b in packet.get("blocks", []) if b.get("id") == block["id"]]
        if len(matches) == 1 and digest(matches[0]) == digest(block):
            packet["block_ref"] = packet.pop("block")["id"]
    result = {"format": PACKET_FORMAT, "guide": PACKET_GUIDE.copy(), "meanings": meanings,
              "packet": packet, "original_sha256": digest(original)}
    _require(decode_packet(result) == original, "compact packet failed exact round-trip")
    return result


def decode_packet(encoded):
    _require(isinstance(encoded, dict) and encoded.get("format") == PACKET_FORMAT,
             "expected a Diana compact semantic packet")
    meanings = encoded.get("meanings")
    _require(isinstance(meanings, list) and all(isinstance(value, str) for value in meanings),
             "missing or invalid meanings dictionary")
    _require(isinstance(encoded.get("packet"), dict), "missing packet object")
    packet = deepcopy(encoded["packet"])
    for collection, field, ref in MEANING_FIELDS:
        for row in _records(packet.get(collection, []), collection):
            if ref in row:
                index = row.pop(ref)
                _require(field not in row and type(index) is int and 0 <= index < len(meanings),
                         f"{collection}: invalid {ref} {index!r}")
                row[field] = meanings[index]
    if "block_ref" in packet:
        identifier = packet.pop("block_ref")
        matches = [b for b in _records(packet.get("blocks"), "blocks") if b.get("id") == identifier]
        _require(isinstance(identifier, str) and len(matches) == 1 and "block" not in packet,
                 f"invalid or ambiguous block_ref {identifier!r}")
        packet["block"] = deepcopy(matches[0])
    _require(digest(packet) == encoded.get("original_sha256"),
             "compact packet integrity mismatch: a binding, reference or original field changed")
    return packet


def _without(record, *fields):
    return {k: v for k, v in record.items() if k not in fields}


def _with_contexts(result, row, field):
    contexts = [{k: m[k] for k in ("from", "block_id", "entry_id", "start", "end", "context") if k in m}
                for m in row.get(field, []) if m.get("context")]
    if contexts:
        _require("binding_contexts" not in row, "semantic record already has binding_contexts")
        result["binding_contexts"] = contexts
    return result


def _node(row):
    return _with_contexts(_without(row, "meaning_bindings", "binding_refs"), row, "meaning_bindings")


def _semantic_claim(row, forest):
    result = _with_contexts(_without(row, "bindings"), row, "bindings")
    for field in ("original", "normalized"):
        if field in result and result[field] == forest.get("natural"):
            del result[field]
    return result


def _by_id(rows, key, name):
    result = {}
    for row in _records(rows, name):
        identifier = row.get(key)
        _require(isinstance(identifier, str) and identifier and identifier not in result,
                 f"{name}: missing or duplicate {key} {identifier!r}")
        result[identifier] = row
    return result


def _inventory(inputs):
    source = inputs["source"]
    blocks = _by_id(source["blocks"], "id", "source blocks")
    claims = _by_id(inputs["claims"]["claims"], "id", "claims")
    sections = {row["id"]: row for row in source.get("sections", [])}
    for row in blocks.values():
        sections.setdefault(row.get("section_id"), {"id": row.get("section_id")})
    pages = {sid: {"guide": SECTION_GUIDE, "section": s, "source_block_ids": [],
                   "claims": [], "packets": [], "related_packets": [], "related_claims": []}
             for sid, s in sections.items()}
    for block in blocks.values():
        pages[block.get("section_id")]["source_block_ids"].append(block["id"])
    packet_homes = {}
    for packet in inputs["semantic"]["blocks"]:
        bid = packet["block_id"]
        _require(bid in blocks and bid not in packet_homes, f"unknown or duplicate semantic packet {bid}")
        home = blocks[bid].get("section_id")
        packet_homes[bid] = home
        detail = _without(packet, "inputs", "version", "format", "claims", "nodes", "frames")
        detail["claims"] = []
        evidence = set(packet.get("source_block_ids", [bid]))
        for claim in packet["claims"]:
            cid = claim["id"]
            _require(cid in claims, f"{bid}: unknown Stage 02 claim {cid}")
            forest = claims[cid]
            pages[home]["claims"].append(forest)
            detail["claims"].append(_semantic_claim(claim, forest))
            claim_sources = [ref["block_id"] for ref in forest["evidence"]]
            _require(all(source_id in blocks for source_id in claim_sources),
                     f"{cid}: evidence refers to an unknown source block")
            evidence.update(claim_sources)
            for sid in {blocks[source_id].get("section_id") for source_id in claim_sources} - {home}:
                pages[sid]["related_claims"].append({"block_id": bid, "claim_id": cid,
                                                     "natural": forest.get("natural"), "source_refs": claim_sources})
        for field in ("nodes", "frames"):
            if field in packet:
                detail[field] = [_node(row) for row in packet[field]]
        pages[home]["packets"].append(detail)
        unknown = evidence - blocks.keys()
        _require(not unknown, f"{bid}: unknown source blocks {sorted(unknown)}")
        touched = {blocks[identifier].get("section_id") for identifier in evidence}
        for sid in touched - {home}:
            pages[sid]["related_packets"].append(bid)
    return list(pages.values()), packet_homes


def verify_inventory(inputs, sections):
    """Check complete canonical coverage, including local IDs and anonymous ordered edges."""
    def identities(packets):
        result = Counter()
        for packet in packets:
            bid = packet["block_id"]
            result[("packet", bid)] += 1
            for field in ("claims", "nodes", "frames", "groups"):
                for row in packet.get(field, []):
                    result[(field, bid, row["id"])] += 1
            for field in ("logic", "modifiers"):
                for i, row in enumerate(packet.get(field, [])):
                    result[(field, bid, i, digest(row))] += 1
        return result

    canonical = identities(inputs["semantic"]["blocks"])
    observed = identities(p for section in sections for p in section["packets"])
    _require(canonical == observed,
             f"semantic inventory coverage mismatch: missing {list((canonical-observed).keys())[:5]}, "
             f"extra {list((observed-canonical).keys())[:5]}")
    for name, expected, actual in (
        ("claim", [row["id"] for row in inputs["claims"]["claims"]],
         [r["id"] for s in sections for r in s["claims"]]),
        ("source", [row["id"] for row in inputs["source"]["blocks"]],
         [bid for s in sections for bid in s["source_block_ids"]]),
    ):
        _require(Counter(expected) == Counter(actual), f"{name} inventory coverage mismatch")
    # A packet spanning two sections must still be discoverable from the second.
    source_sections = {row["id"]: row.get("section_id") for row in inputs["source"]["blocks"]}
    claims = {row["id"]: row for row in inputs["claims"]["claims"]}
    packets = {row["block_id"]: row for row in inputs["semantic"]["blocks"]}
    for section in sections:
        sid = section["section"]["id"]
        _require(all(source_sections[bid] == sid for bid in section["source_block_ids"]),
                 "source inventory section mismatch")
        for claim in section["claims"]:
            _require(claim == claims[claim["id"]], f"{claim['id']}: inventory claim differs from Stage 02")
        for shown in section["packets"]:
            bid = shown["block_id"]
            _require(source_sections[bid] == sid, f"{bid}: inventory packet section mismatch")
            frozen = packets[bid]
            for field in ("roots", "groups", "claim_frames", "labels"):
                _require(shown.get(field) == frozen.get(field), f"{bid}: inventory {field} differs from Stage 03B")
            for field in ("nodes", "frames"):
                _require(shown.get(field, []) == [_node(row) for row in frozen.get(field, [])],
                         f"{bid}: inventory {field} properties or endpoints differ from Stage 03B")
            _require(shown["claims"] == [_semantic_claim(row, claims[row["id"]]) for row in frozen["claims"]],
                     f"{bid}: inventory statement wording or conditions differ from Stage 03B")
    packet_visits, claim_visits = Counter(), Counter()
    for packet in inputs["semantic"]["blocks"]:
        bid = packet["block_id"]
        home = source_sections[bid]
        visited = {source_sections[source_id] for source_id in packet.get("source_block_ids", [bid])}
        for row in packet["claims"]:
            locations = {source_sections[ref["block_id"]] for ref in claims[row["id"]]["evidence"]}
            claim_visits.update((sid, bid, row["id"]) for sid in locations - {home})
            visited.update(locations)
        packet_visits.update((sid, bid) for sid in visited - {home})
    _require(packet_visits == Counter((s["section"]["id"], bid) for s in sections for bid in s["related_packets"]),
             "cross-section packet coverage mismatch")
    _require(claim_visits == Counter((s["section"]["id"], row["block_id"], row["claim_id"])
                                     for s in sections for row in s["related_claims"]),
             "cross-section claim coverage mismatch")
    return dict(Counter(key[0] for key in canonical))


def _sections(stage, inputs, directory, index):
    pages, homes = _inventory(inputs)
    index["coverage"] = verify_inventory(inputs, pages)
    paths = {p["section"]["id"]: f"sections/{i:03}.json" for i, p in enumerate(pages, 1)}
    index["sections"] = [{"section": p["section"], "file": paths[p["section"]["id"]]} for p in pages]
    index["packet_files"] = {bid: paths[sid] for bid, sid in homes.items()}
    semantic = inputs["semantic"]
    index["semantic_collection"] = _without(semantic, "blocks", "inputs")
    index["definition_inputs"] = {k: v for k, v in semantic.get("inputs", {}).items() if k in ("ground", "local")}
    for page in pages:
        _write_agent_view(directory / paths[page["section"]["id"]], page)
    if stage == "05":
        index["paper_graph"] = "paper-graph.json"
        graph = inputs["links"]
        _write_agent_view(directory / index["paper_graph"], {
            "guide": "nodes contains every canonical card candidate, including children. links retain exact endpoints and scope. structure gives accepted view blocks and reading order.",
            "graph": _without(graph, "inputs", "format", "version"), "structure": inputs["structure"]})


def write_agent_inputs(stage, inputs, input_records, outputdir, packets=None):
    """Write derived views under a prepare work directory. Snapshot paths are run-relative."""
    work = Path(outputdir)
    directory = work / "agent"
    index = {"format": "diana.agent.index.v1", "stage": stage, "inputs": input_records}
    if stage == "03b":
        _require(isinstance(packets, dict), "03b requires canonical evidence packets")
        index["packets"] = {}
        for bid, packet in packets.items():
            _require(bid == packet["block_id"], f"{bid}: packet identity mismatch")
            path = relative_output(directory / "packets", bid + ".json")
            _write_agent_view(path, encode_packet(packet))
            index["packets"][bid] = path.relative_to(directory.resolve()).as_posix()
    elif stage in ("04", "05"):
        _sections(stage, inputs, directory, index)
    elif stage == "03a-local":
        ids = load(work / "manifest.json")["scope"]["included_block_ids"]
        index["guide"] = "Each packet contains the exact source block, its Stage 02 claims, and neighbouring source context. Open its matching native local draft."
        index["packets"] = {bid: f"../packets/{bid}.json" for bid in ids}
    elif stage == "03a-ground":
        index["guide"] = "Compare local entries across blocks by label and definition. Open the matching block file for exact occurrences, qualifiers and exclusions."
        groups = defaultdict(lambda: {"entries": [], "exclusions": []})
        for field in ("entries", "exclusions"):
            for row in inputs["local"].get(field, []):
                groups[row.get("block_id")][field].append(row)
        index["blocks"] = []
        for i, (bid, group) in enumerate(groups.items(), 1):
            path = f"blocks/{i:03}.json"
            _write_agent_view(directory / path, {"block_id": bid, **group})
            index["blocks"].append({"block_id": bid, "file": path,
                                    "entries": [{k: row[k] for k in ("entry_id", "label", "meaning") if k in row}
                                                for row in group["entries"]]})
    else:
        return None
    _write_agent_view(directory / "index.json", index)
    return index
