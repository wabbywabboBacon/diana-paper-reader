"""Attach validated, revision-bound single-paper Ground artifacts to a reading copy."""
from __future__ import annotations

import argparse
from pathlib import Path
from .common import digest, encoded, load
from .ground_tree import TREE, READING, VERSION


def attach(paper, directory):
    directory = Path(directory)
    manifest = load(directory / "manifest.json")
    binding = manifest["binding"]
    hashes = paper["provenance"]["input_sha256"]
    for name in ("ground", "source"):
        if not hashes.get(name) or hashes[name] != binding[name + "_sha256"]:
            raise ValueError(f"{name} revision differs from the reading map")
    artifacts = {}
    for name in (TREE, READING, "validation.json"):
        blob = load(directory / name)
        if digest(blob) != manifest["files"][name]:
            raise ValueError(f"modified Ground artifact {name}")
        artifacts[name] = blob
    tree, reading = artifacts[TREE], artifacts[READING]
    if (artifacts["validation.json"].get("status") != "PASS"
            or tree["format"] != VERSION or reading["format"] != VERSION
            or tree["binding_sha256"] != digest(binding)
            or reading["tree_sha256"] != digest(tree)):
        raise ValueError("Ground validation or version binding mismatch")
    nodes, entries = tree["nodes"], reading["entries"]
    originals = {g["ground_id"]: g for g in paper["grounds"]}
    if originals.keys() != {k for k, n in nodes.items() if n["original"]} or entries.keys() != nodes.keys():
        raise ValueError("Ground inventory mismatch")
    for key, node in nodes.items():
        if node["id"] != key or entries[key]["identity_sha256"] != digest(node):
            raise ValueError(f"wrong Ground identity for {key}")
        if node["original"]:
            record = originals[key]
            # 05 projects id as ground_id and keeps calculations outside this row.
            # Older sidecars predate the definition-only digest.
            if "definition_sha256" in node:
                bound = node["definition_sha256"] == digest(record["definition"])
            else:
                legacy = {"id": key, "name": record["name"], "definition": record["definition"],
                          "definition_refs": record.get("definition_refs", []), "calculation": None}
                bound = digest(legacy) == node["record_sha256"]
            if node["name"] != record["name"] or not bound:
                raise ValueError(f"changed definition or name for {key}")
    return {**paper, "ground_tree": {"tree": tree, "reading": reading}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paper", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = attach(load(args.paper), args.directory)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as stream:
        stream.write(encoded(data))


if __name__ == "__main__":
    main()
