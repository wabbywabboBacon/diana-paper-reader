"""Read a frozen 03A inventory without mutating or re-accepting its paper run."""
from __future__ import annotations

import re
from pathlib import Path

from . import native, run_scope, runtime
from .common import digest, file_hash, load, relative_output


SKILLS = Path(__file__).resolve().parents[1] / "skills"
GROUND_FIELDS = {"id", "name", "definition", "calculation", "definition_refs"}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _accepted(root):
    # Verify archived evidence, not status() against today's tools, rules or downstream stages.
    state = runtime.state_at(root)
    paths, revisions, approvals = {}, {}, {}
    scope = runtime.active_scope(root, state)
    for name in ("source", "claims", "local", "ground"):
        stage, _ = runtime.ARTIFACTS[name]
        identifier = state["stages"].get(stage, {}).get("accepted")
        _require(identifier and Path(identifier).name == identifier and identifier not in {".", ".."},
                 f"{stage}: expected an accepted revision")
        directory = relative_output(root, f"{stage}/revisions/{identifier}")
        record = runtime.revision_record(root, stage, identifier)
        _require(record["revision"] == identifier and root / record["directory"] == directory,
                 f"{stage}: accepted revision path mismatch")
        paths[name] = runtime.accepted_path(root, state, name)
        errors = runtime._artifact_errors(directory, record["artifacts"])
        errors.extend(runtime._acceptance_errors(directory, record))
        _require(not errors, f"{stage}: {', '.join(errors)}")
        approval = load(directory / "acceptance.json")
        _require(approval["revision"] == identifier and approval["status"] == record["status"],
                 f"{stage}: mismatched acceptance evidence")
        runtime._check_review(stage, approval, identifier, record["validation"]["status"])
        _require(record["upstream"] == runtime._upstream(state, stage),
                 f"{stage}: stale upstream revisions")
        if stage != "01":
            _require(record.get("scope") == scope, f"{stage}: run scope changed")
            if record.get("recipe_sha256"):
                recipe_path = runtime._recipe_path(root, stage, identifier)
                recipe = load(recipe_path)
                _require(file_hash(recipe_path) == record["recipe_sha256"]
                         and digest(recipe)[:20] == identifier and recipe["stage"] == stage
                         and all(recipe.get(k) == record.get(k) for k in ("inputs", "upstream", "scope")),
                         f"{stage}: accepted recipe mismatch")
            for parent in runtime.EXPECTED_INPUTS[stage]:
                snapshot = record["inputs"][parent]
                _require(snapshot["sha256"] == file_hash(paths[parent])
                         == file_hash(relative_output(root, snapshot["path"])),
                         f"{stage}: stale {parent} snapshot")
        revisions[stage], approvals[stage] = identifier, record["acceptance_sha256"]

    _require({runtime.GROUND_AUDIT, "paper.ground.draft.compact.json"} <= record["artifacts"].keys(),
             "03a-ground: missing accepted audit or draft")
    _require(load(paths["ground"].with_name(runtime.GROUND_AUDIT))["ground_draft_sha256"]
             == record["artifacts"]["authored.json"], "03a-ground: accepted draft hash mismatch")
    source_sha = file_hash(paths["source"])
    claims = load(paths["claims"])
    _require(claims["source"]["sha256"] == source_sha, "claims source hash mismatch")
    # The saved recipe sorts object keys. Preserve the compiler's selection order even
    # when the submitted scope declaration listed its block keys in source order.
    scope = record.get("scope")
    context = run_scope.context(scope, claims) if scope else None
    if scope:
        for name in ("claims", "local", "ground"):
            expected = run_scope.context(scope) if name == "ground" else context
            _require(load(paths[name].with_name("run-scope.json")) == expected,
                     f"{name}: scope selection mismatch")
    _require(state == runtime.state_at(root), "run changed during Ground inventory check")
    return paths, {"kind": "run", "revision": revisions["03a-ground"], "revisions": revisions,
                   "acceptance_sha256": approvals, "scope": context, "source_sha256": source_sha,
                   "forest_sha256": file_hash(paths["claims"])}


def _delivery(root):
    # The standalone export has no acceptance journal and may have moved since creation.
    # Validate the packaged files (including numeric decoding), never follow audit paths.
    with native.module(SKILLS, "03a-ground", "delivery.py") as delivery:
        manifest = delivery.validate(root)
    _require(load(root / "delivery.json") == manifest, "delivery changed during validation")
    sha = file_hash(root / "delivery.json")
    binding = {"kind": "delivery", "revision": f"delivery:{sha}", "delivery_sha256": sha,
               "delivery_version": manifest["version"], "scope": None, **manifest["identity"]}
    return {name: root / runtime.ARTIFACTS[name][1] for name in ("local", "ground")}, binding


def _legacy_scope(local):
    # A list of reviewed local packets does not establish an exhaustive source partition.
    blocks = local["review"]["block_counts"]
    return {"mode": "legacy", "scope_sha256": None, "whole_selected_paragraphs": False,
            "selected_block_ids": [row["block_id"] for row in blocks], "excluded_block_ids": [],
            "selected_claim_ids": sorted({cid for row in blocks for cid in row["claim_ids"]})}


def _originals(ground, local, audit, draft, scope):
    rows = ground["ground"]
    provenance = audit["ground_provenance"]
    authored = {row["id"]: row for row in draft["ground"]}
    local_ids = {row["entry_id"] for row in local["entries"]}
    blocks = set(scope["selected_block_ids"])
    _require(len(local_ids) == len(local["entries"]) == audit["local_entry_count"]
             and len(ground["mentions"]) == audit["mention_count"], "03A audit count mismatch")
    _require(all(row["block_id"] in blocks for row in local["entries"]), "local entry outside scope")
    _require(len(rows) == audit["ground_count"] == len(authored) == len(draft["ground"])
             and {row["id"] for row in rows} == authored.keys() == provenance.keys(),
             "duplicate or mismatched Ground inventory, draft or provenance IDs")
    originals, ground_ids = {}, set(authored)
    with native.module(SKILLS, "03a-ground") as compiler:
        for row in rows:
            gid = row["id"]
            evidence, decision = provenance[gid], authored[gid]
            _require(evidence == {k: v for k, v in decision.items() if k not in GROUND_FIELDS}
                     and evidence.get("definition_basis"), f"{gid}: Ground audit provenance mismatch")
            for field, allowed in (("local_ids", local_ids), ("evidence_local_ids", local_ids),
                                   ("evidence_blocks", blocks)):
                ids = evidence.get(field, [])
                _require(isinstance(ids, list) and set(ids) <= allowed, f"{gid}: stale {field}")
            expected = {k: v for k, v in decision.items() if k in GROUND_FIELDS}
            expected["definition_refs"] = compiler.compile_text_refs(
                decision.get("definition_refs", []), decision["definition"], ground_ids, gid)
            _require(row == expected, f"{gid}: Ground differs from its bound draft")
            _require(set(compiler.calculation_refs(row.get("calculation"))) <= authored.keys(),
                     f"{gid}: stale calculation reference")
            originals[gid] = {**row, "record_sha256": digest(row), "provenance": evidence}
    return originals


def load_inventory(directory: Path, *, run=False):
    """Return (binding, originals by paper Ground ID) from a run root or 03A delivery."""
    root = Path(directory).resolve()
    try:
        paths, binding = _accepted(root) if run else _delivery(root)
        audit_path = paths["ground"].with_name(runtime.GROUND_AUDIT)
        draft_path = paths["ground"].with_name("paper.ground.draft.compact.json")
        local, ground, audit, draft = map(load, (paths["local"], paths["ground"], audit_path, draft_path))
        _require(local["format"] == "diana-local-meanings/v1" and ground["format"] == "diana-paper-ground/v2"
                 and audit["format"] == "diana-paper-ground-audit/v2", "unsupported 03A input version")
        for key in ("source_sha256", "forest_sha256"):
            _require(re.fullmatch("[0-9a-f]{64}", binding[key]) and binding[key] == local[key] == audit[key],
                     f"03A {key} mismatch")
        for key, path in (("local_json_sha256", paths["local"]), ("output_sha256", paths["ground"]),
                          ("compact_draft_sha256", draft_path)):
            _require(audit[key] == file_hash(path), f"Ground audit {key} mismatch")
        if not run:
            match = re.search(r"(?:^|/)03a-ground/revisions/([0-9a-f]{20})/paper\.ground\.json$",
                              audit.get("output_json", "").replace("\\", "/"))
            if match:
                binding["reported_revision"] = match[1]
        binding.update(paper_id="sha256:" + binding["source_sha256"], local_sha256=audit["local_json_sha256"],
                       ground_sha256=audit["output_sha256"], audit_sha256=file_hash(audit_path),
                       scope=binding["scope"] or _legacy_scope(local))
        return binding, _originals(ground, local, audit, draft, binding["scope"])
    except (KeyError, TypeError, AttributeError, OSError) as exc:
        raise ValueError(f"invalid or incomplete 03A inventory at {root}: {exc}") from exc
