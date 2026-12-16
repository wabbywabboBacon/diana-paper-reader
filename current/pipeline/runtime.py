"""Small local run ledger; compilation is separate from scientific acceptance."""
from __future__ import annotations

import importlib
import os
import shutil
import subprocess
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from tempfile import TemporaryDirectory

from .common import VERSION, digest, file_hash, load, records, references, relative_output, write
from . import native, run_scope

STAGES = {
    "01": "diana-source-map", "02": "diana-local-claim-forest-compact",
    "03a-local": "diana-local-meaning", "03a-ground": "diana-paper-ground",
    "03b": "diana-semantic-groups", "04": "diana-paper-links", "05": "diana-reading-transfer",
}
ARTIFACTS = {"source": ("01", "paper.source.json"), "claims": ("02", "paper.claims.json"),
             "local": ("03a-local", "local.meanings.json"), "ground": ("03a-ground", "paper.ground.json"),
             "semantic": ("03b", "paper.semantic.json"), "links": ("04", "paper.links.json"),
             "structure": ("04", "paper.structure.json")}
EXPECTED_INPUTS = {"01": [], "02": ["source"], "03a-local": ["source", "claims"],
                   "03a-ground": ["local"], "03b": ["source", "claims", "local", "ground"],
                   "04": ["source", "claims", "semantic"], "05": list(ARTIFACTS)}
ACCEPTED = {"accepted", "accepted_with_unresolved"}
COMPILERS = {"03b": "semantic", "04": "links", "05": "reading"}


@contextmanager
def _run_lock(root):
    if not (root / "run.json").is_file():
        raise ValueError("run is not initialized")
    with relative_output(root, ".operation-lock").open("a+b") as lock:
        try:
            if os.name == "nt":
                import msvcrt
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("another operation is updating this run") from exc
        yield


def _mutating_run(fn):
    @wraps(fn)
    def call(root, *args, **kwargs):
        root = Path(root).resolve()
        with _run_lock(root):
            return fn(root, *args, **kwargs)
    return call


def accepted_path(root, state, name):
    stage, artifact = ARTIFACTS[name]
    identifier = state["stages"].get(stage, {}).get("accepted")
    if not identifier:
        raise ValueError(f"{name}: stage {stage} has no accepted revision")
    record = revision_record(root, stage, identifier)
    path = Path(root) / record["directory"] / artifact
    if record["status"] not in {"accepted", "accepted_with_unresolved"}:
        raise ValueError(f"{name}: upstream review is incomplete")
    if not path.is_file() or file_hash(path) != record["artifacts"].get(artifact):
        raise ValueError(f"{name}: accepted upstream artifact changed")
    return path


def require_inputs(root, state, stage, paths, skills, claims_candidate=None):
    if claims_candidate and stage != "03a-local":
        raise ValueError("--claims-candidate is only allowed for03a-local")
    statuses = status(root, skills)
    for name in EXPECTED_INPUTS[stage]:
        if name == "claims" and claims_candidate:
            candidate_claims(root, state, stage, paths[name], skills, claims_candidate, statuses)
            continue
        expected = accepted_path(root, state, name)
        parent, _ = ARTIFACTS[name]
        if (name not in paths or file_hash(paths[name]) != file_hash(expected)
                or statuses[parent]["status"] not in {"accepted", "accepted_with_unresolved"}):
            raise ValueError(f"{name}: use the current accepted, unchanged {parent} artifact")


def _check_input_names(stage, paths, *, preparing=False):
    allowed = ["pdf"] if stage == "01" and preparing else EXPECTED_INPUTS[stage]
    if unexpected := paths.keys() - set(allowed):
        raise ValueError(f"stage {stage}: unknown input names {sorted(unexpected)}")


def now():
    return datetime.now(timezone.utc).isoformat()


def init(root):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    if (root / "run.json").exists():
        raise ValueError("run already initialized")
    state = {"format": "diana.pipeline.run", "version": VERSION, "diana_version": 2,
             "created_utc": now(), "stages": {}}
    write(root / "run.json", state)
    return state


def state_at(root):
    state = load(Path(root) / "run.json")
    if state.get("format") != "diana.pipeline.run" or state.get("version") != VERSION:
        raise ValueError("unsupported run manifest")
    return state


def paths_for(root, arguments):
    paths = {}
    for argument in arguments:
        name, sep, path = argument.partition("=")
        if not sep or not name or name in paths:
            raise ValueError("inputs use unique NAME=PATH pairs")
        p = Path(path).resolve()
        if not p.is_file():
            raise ValueError(f"input does not exist: {p}")
        paths[name] = p
    return paths


def input_records(root, paths):
    """Snapshot immutable inputs once, retaining their origin for changed-input detection."""
    result = {}
    for name, path in sorted(paths.items()):
        sha = file_hash(path)
        dest = Path(root) / "inputs" / sha / path.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() and file_hash(dest) != sha:
            raise ValueError(f"immutable input snapshot changed: {dest}")
        if not dest.exists():
            with TemporaryDirectory(dir=dest.parent) as work:
                candidate = Path(work) / "snapshot"
                shutil.copy2(path, candidate)
                if file_hash(candidate) != sha or file_hash(path) != sha:
                    raise ValueError(f"input changed while taking snapshot: {path}")
                candidate.replace(dest)
        if file_hash(dest) != sha or file_hash(path) != sha:
            raise ValueError(f"input changed while taking snapshot: {path}")
        result[name] = {"path": dest.relative_to(root).as_posix(), "sha256": sha,
                        "origin": str(path)}
    return result


def _skill_files(skills, stage):
    directory = Path(skills) / STAGES[stage]
    return {p.relative_to(directory).as_posix(): p for p in directory.rglob("*")
            if p.is_file() and not {"__pycache__", "tests"} & set(p.relative_to(directory).parts)}


def rule_hash(skills, stage):
    paths = {name: file_hash(path) for name, path in _skill_files(skills, stage).items()
             if name.endswith(".md")}
    for name in ("CORE_RULES.md", "SYMBOLS.md", "pipeline/WORKFLOW.md"):
        path = Path(skills).parent / name
        if path.is_file():
            paths[f"shared/{name}"] = file_hash(path)
    if stage in COMPILERS:
        paths["runner/GRAMMAR.md"] = file_hash(Path(__file__).with_name("GRAMMAR.md"))
    return digest(paths)


def tool_hash(skills, stage):
    mod = COMPILERS.get(stage, "native")
    module_names = {"common", "diana", "native", "runtime", "review_scope", "agent_inputs", "run_scope", mod}
    if stage in COMPILERS:
        module_names.add("grammar")
    if stage in {"02", "03a-local"}:
        module_names.add("combined")
    if stage in {"04", "05"}:
        module_names.add("ranking")
    if stage == "05":
        module_names.update({"reading_polish", "reading_equations", "detail_reading"})
    paths = {name: file_hash(path) for name, path in _skill_files(skills, stage).items()
             if not name.endswith(".md") and name != "sealed-release.json"}
    paths.update({f"runner/{name}.py": file_hash(Path(__file__).with_name(name + ".py"))
                  for name in module_names})
    return digest(paths)


@_mutating_run
def prepare(root, stage, paths, skills, claims_candidate=None):
    root = Path(root).resolve()
    state = state_at(root)
    _check_input_names(stage, paths, preparing=True)
    if stage != "01":
        require_inputs(root, state, stage, paths, skills, claims_candidate)
    scope = active_scope(root, state) if stage != "01" else None
    bound = input_records(root, paths)
    revision = digest({"stage": stage, "inputs": bound, "tool": tool_hash(skills, stage),
                       "rules": rule_hash(skills, stage), "scope": scope, "claims_candidate": claims_candidate})[:20]
    dest = root / stage / "work" / revision
    if dest.exists():
        raise ValueError(f"prepared work already exists; resume it: {dest}")
    immutable = {k: root / v["path"] for k, v in bound.items()}
    packets = None
    inputs = {k: load(p) for k, p in immutable.items() if p.suffix.lower() == ".json"}
    if stage in native.SCRIPTS:
        native.prepare(skills, stage, immutable, dest, **({"scope": scope} if scope else {}))
    else:
        dest.mkdir(parents=True)
        inputs = {k: load(p) for k, p in immutable.items()}
        if scope:
            inputs["scope"] = run_scope.context(scope, inputs.get("claims"))
        marker = {"diana_version": 2, "statement_grammar": 2} if state.get("diana_version") == 2 else {}
        if stage == "03b":
            from .semantic import prepare_packets
            packets = prepare_packets(inputs, {k: {"path": v["path"], "sha256": v["sha256"]} for k, v in bound.items()})
            for bid, packet in packets.items():
                write(relative_output(dest / "packets", bid + ".json"), packet)
            write(dest / "decisions.json", {"format": "diana.pipeline.semantic.draft", "version": VERSION,
                                            **marker, **({"verbs": {}} if marker else {}), "blocks": []})
        else:
            # Complete exact inputs remain available; this index avoids repeating their payloads.
            index = {name: [{"id": r["id"], "qualified_id": r["qualified_id"], "path": r["path"]}
                            for r in records(value)] for name, value in inputs.items()}
            write(dest / "index.json", index)
            write(dest / "decisions.json", {"format": f"diana.pipeline.{stage}.draft", "version": VERSION, **marker})
    agent_index = None
    if stage in {'03a-local', '03a-ground', '03b', '04', '05'}:
        from .agent_inputs import write_agent_inputs
        if stage in native.SCRIPTS:
            inputs = {k: load(p) for k, p in immutable.items()}
        write_agent_inputs(stage, inputs, bound, dest, packets=packets)
        agent_index = str(dest / 'agent' / 'index.json')
    if scope:
        write(dest / "run-scope.json", run_scope.context(scope, inputs.get("claims")))
        if "source" in immutable:
            write(dest / "selected-source-view.json", run_scope.selected_view(load(immutable["source"]), scope))
    write(dest / "pipeline-inputs.json", bound)
    state["stages"].setdefault(stage, {})["work"] = dest.relative_to(root).as_posix()
    write(root / "run.json", state)
    return {"work": str(dest), "inputs": bound, "status": "awaiting_authored_decisions",
            **({'agent_index': agent_index} if agent_index else {})}


def _reader_check(skills, script, *args):
    path = Path(skills) / STAGES["05"] / "scripts/reader" / script
    result = subprocess.run(["node", str(path), *(str(item) for item in args)],
                            capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise ValueError(f"{script} failed: " + result.stdout + result.stderr)
    return result.stdout.strip()


def export_html(data, output, skills):
    """Create a standalone copy without changing the run or its evidence."""
    from .reading import render_html
    data, output = Path(data), Path(output)
    if output.suffix.lower() != ".html" or output.exists():
        raise ValueError("standalone output must be a new .html file")
    template = Path(skills) / STAGES["05"] / "assets/reader.html"
    data_hash, template_hash = file_hash(data), file_hash(template)
    _reader_check(skills, "validate-reading.mjs", data)
    html = render_html(load(data), template)
    if file_hash(data) != data_hash or file_hash(template) != template_hash:
        raise ValueError("reading map or shared reader changed during export")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        stream.write(html.encode("utf-8"))
    return {"output": str(output), "sha256": file_hash(output),
            "reading_sha256": data_hash, "reader_sha256": template_hash}


def checked_outputs(root, stage, directory, inputs, paths, skills):
    if stage == "04":
        from .links import validate_graph
        semantic = inputs["semantic"]
        state = state_at(root)
        packet_dir = accepted_path(root, state, "semantic").parent / "packets"
        if not packet_dir.is_dir():
            raise ValueError("accepted Stage03B packet artifacts are missing")
        result = validate_graph(load(directory / "paper.links.json"), semantic, packet_dir, root, skills=skills)
        write(directory / "validation.json", result)
        if result["status"] == "FAIL":
            raise ValueError("Stage04 validation failed: " + "; ".join(result["errors"]))
        return result
    if stage == "03b":
        result = load(directory / "validation.json")
        unresolved = {p["block_id"]: p["unresolved_arrangement_groups"] for p in result["packets"]
                      if p["unresolved_arrangement_groups"]}
        return {"status": "PASS_WITH_UNRESOLVED" if unresolved else "PASS", "unresolved_arrangements": unresolved,
                "scope": "structural only; source, normalized views and rendered combined graph require primary review"}
    if stage == "05":
        reading = directory / "paper.reading.json"
        checked = {
            "status": "PASS",
            "validator_output": _reader_check(skills, "validate-reading.mjs", reading),
            "ranked_output": _reader_check(skills, "audit-ranked.mjs", reading, directory / "ranked-audit"),
            "structure_output": _reader_check(skills, "audit-structure.mjs", reading, directory / "structure-audit.json"),
        }
        from . import grammar
        data = load(reading)
        if grammar.enabled(data):
            checked["v2"] = grammar.validate_map(data, strict=True)
        write(directory / "validation.json", checked)
        return checked
    return {"status": "PASS", "scope": "compiler structural checks; scientific review remains required"}


def _upstream(state, stage, claims_candidate=None):
    parents = {ARTIFACTS[name][0] for name in EXPECTED_INPUTS[stage]}
    return {parent: claims_candidate if parent == "02" and claims_candidate else state["stages"][parent]["accepted"] for parent in sorted(parents)}


def _recipe_path(root, stage, revision):
    return relative_output(root, str(Path(stage) / "recipes" / (revision + ".json")))


def _verify_bound(root, records):
    paths = {}
    for name, item in records.items():
        path = relative_output(root, item["path"])
        origin = Path(item["origin"])
        if (not path.is_file() or not origin.is_file() or
                file_hash(path) != item["sha256"] or file_hash(origin) != item["sha256"]):
            raise ValueError(f"{name}: saved recipe input or origin changed")
        paths[name] = path
    return paths


def _inventory(directory):
    return {p.relative_to(directory).as_posix(): file_hash(p)
            for p in directory.rglob("*") if p.is_file()}


def _archive_attempt(root, stage, directory):
    failed = root / stage / "failed"
    if (directory.resolve() != directory or failed.resolve() != failed or
            not directory.is_relative_to(root / stage / "revisions") or not failed.is_relative_to(root)):
        raise ValueError("failed revision paths must remain inside the run directory")
    failed.mkdir(parents=True, exist_ok=True)
    target = failed / directory.name
    index = 2
    while target.exists() or target.is_symlink():
        target = failed / f"{directory.name}-{index}"
        index += 1
    if target.resolve() != target:
        raise ValueError("failed revision destination resolves outside its intended path")
    directory.rename(target)


def _publish_candidate(root, stage, revision):
    state = state_at(root)
    entry = state["stages"][stage]
    if entry.get("attempt") != revision:
        raise ValueError("active compile attempt changed before publication")
    entry["candidate"] = revision
    entry.pop("attempt")
    write(root / "run.json", state)


def _execute_recipe(root, stage, revision, skills):
    state = state_at(root)
    recipe_file = _recipe_path(root, stage, revision)
    recipe = load(recipe_file)
    if digest(recipe)[:20] != revision or recipe["stage"] != stage:
        raise ValueError("compile recipe changed")
    if (recipe["tool_sha256"] != tool_hash(skills, stage) or
            recipe["rule_sha256"] != rule_hash(skills, stage)):
        raise ValueError("compilation tool or rules changed; compile a new recipe")
    immutable = _verify_bound(root, recipe["inputs"])
    draft = _verify_bound(root, {"authored": recipe["authored"]})["authored"]
    require_inputs(root, state, stage, immutable, skills, recipe.get("claims_candidate"))
    if recipe.get("scope") != active_scope(root, state):
        raise ValueError("run scope changed; compile a new recipe")
    if recipe["upstream"] != _upstream(state, stage, recipe.get("claims_candidate")):
        raise ValueError("accepted upstream revisions changed; compile a new recipe")
    directory = root / stage / "revisions" / revision
    if directory.resolve() != directory:
        raise ValueError("revision directory resolves outside its intended path")
    if (directory / "revision.json").is_file():
        record = revision_record(root, stage, revision)
        if _artifact_errors(directory, record["artifacts"]):
            raise ValueError("saved compiler outputs changed before publication")
        if record.get("recipe_sha256") != file_hash(recipe_file):
            raise ValueError("saved revision is not bound to the saved recipe")
    else:
        if directory.exists():
            _archive_attempt(root, stage, directory)
        directory.mkdir(parents=True)
        record = _compile_recipe(root, stage, directory, recipe, immutable, draft, skills)
    _publish_candidate(root, stage, revision)
    return record


def _compile_recipe(root, stage, directory, recipe, immutable, draft, skills):
    bound = recipe["inputs"]
    metadata = {k: {"path": v["path"], "sha256": v["sha256"]} for k, v in bound.items()}
    saved_draft = directory / "authored.json"
    try:
        shutil.copy2(draft, saved_draft)
        if file_hash(saved_draft) != recipe["authored"]["sha256"]:
            raise ValueError("copied authored decisions differ from the recipe")
        inputs = {k: load(p) for k, p in immutable.items() if p.suffix.lower() == ".json"
                  and k != "preparation_manifest"}
        scope = recipe.get("scope")
        if scope:
            inputs["scope"] = run_scope.context(scope, inputs.get("claims"))
            write(directory / "run-scope.json", inputs["scope"])
            if "source" in inputs:
                write(directory / "selected-source-view.json", run_scope.selected_view(inputs["source"], scope))
        if stage in native.SCRIPTS:
            native.compile_native(skills, stage, immutable, saved_draft, directory,
                                  prepared=immutable.get("preparation_manifest"),
                                  paper_type=recipe["options"]["paper_type"], timestamp=recipe["timestamp"],
                                  **({"scope": scope} if scope else {}))
            if scope and stage == "02":
                inputs["scope"] = run_scope.context(scope, load(directory / "paper.claims.json"))
                write(directory / "run-scope.json", inputs["scope"])
        else:
            mod = importlib.import_module("." + COMPILERS[stage], __package__)
            decisions = load(saved_draft)
            if state_at(root).get("diana_version") == 2 and decisions.get("diana_version") != 2:
                raise ValueError(f"Stage {stage}: new runs require diana_version 2 in decisions.json")
            artifacts = mod.compile_stage(decisions, inputs, metadata,
                                          **({"require_rank_review": True} if stage in {"04", "05"} else {}))
            for name, value in artifacts.items():
                write(relative_output(directory, name), value)
        validation = checked_outputs(root, stage, directory, inputs, immutable, skills)
        revision = directory.name
        record = {"revision": revision, "directory": directory.relative_to(root).as_posix(),
                  "inputs": bound, "authored": {"path": recipe["authored"]["origin"],
                                                "snapshot": recipe["authored"]["path"],
                                                "sha256": recipe["authored"]["sha256"]},
                  "tool_sha256": recipe["tool_sha256"], "rule_sha256": recipe["rule_sha256"],
                  "options": recipe["options"], "upstream": recipe["upstream"],
                  "scope": recipe.get("scope"), "claims_candidate": recipe.get("claims_candidate"),
                  "recipe_sha256": file_hash(_recipe_path(root, stage, revision)),
                  "artifacts": _inventory(directory),
                  "status": "review_required", "validation": validation}
        write(directory / "revision.json", record)
        return record
    except Exception as exc:
        write(directory / "failure.json", {"status": "FAIL", "error": str(exc)})
        raise


@_mutating_run
def compile_run(root, stage, paths, draft_path, skills, prepared=None, paper_type="research", claims_candidate=None):
    root = Path(root).resolve()
    state = state_at(root)
    if stage == "01":
        raise ValueError("Stage01 uses native capture/review/audit/finalize; register its reviewed output")
    if prepared is not None and stage != "02":
        raise ValueError("--prepared is only supported for Stage 02")
    if "preparation_manifest" in paths:
        raise ValueError("preparation manifest uses --prepared")
    _check_input_names(stage, paths)
    paths = {name: Path(path).resolve() for name, path in paths.items()}
    if prepared is not None:
        prepared = Path(prepared).resolve()
        paths["preparation_manifest"] = prepared / "manifest.json" if prepared.is_dir() else prepared
    bound = input_records(root, paths)
    require_inputs(root, state, stage, {name: root / row["path"] for name, row in bound.items()}, skills, claims_candidate)
    recipe = {"stage": stage, "inputs": bound, "options": {"paper_type": paper_type},
              "upstream": _upstream(state, stage, claims_candidate), "timestamp": state["created_utc"],
              "scope": active_scope(root, state), "claims_candidate": claims_candidate,
              "tool_sha256": tool_hash(skills, stage), "rule_sha256": rule_hash(skills, stage),
              "authored": input_records(root, {"authored": Path(draft_path).resolve()})["authored"]}
    revision = digest(recipe)[:20]
    if (root / stage / "revisions" / revision / "revision.json").exists():
        raise ValueError(f"revision already compiled: {revision}")
    previous = state["stages"].get(stage, {}).get("attempt")
    if previous and previous != revision:
        partial = root / stage / "revisions" / previous
        if partial.exists() and not (partial / "revision.json").exists():
            _archive_attempt(root, stage, partial)
    write(_recipe_path(root, stage, revision), recipe)
    state["stages"].setdefault(stage, {})["attempt"] = revision
    write(root / "run.json", state)
    return _execute_recipe(root, stage, revision, skills)


def resume(root, skills, *, stage=None, execute=False):
    root = Path(root).resolve()
    if execute:
        with _run_lock(root):
            state = state_at(root)
            for name in [stage] if stage else STAGES:
                if revision := state["stages"].get(name, {}).get("attempt"):
                    _execute_recipe(root, name, revision, skills)
    return status(root, skills)


@_mutating_run
def register_source(root, source_run, skills):
    """Import only a finalized native source bundle, after its existing acceptance audit."""
    root = Path(root).resolve(); state = state_at(root)
    source_run = Path(source_run).resolve()
    if root.is_relative_to(source_run):
        raise ValueError("source bundle cannot contain the pipeline run")
    files = _inventory(source_run)
    if "paper.source.json" not in files or {"revision.json", "acceptance.json", "failure.json"} & files.keys():
        raise ValueError("expected a finalized native source bundle")
    tool, rules = tool_hash(skills, "01"), rule_hash(skills, "01")
    revision = digest({"stage": "01", "bundle": files, "tool": tool, "rules": rules})[:20]
    directory = root / "01/revisions" / revision
    entry = state["stages"].setdefault("01", {})
    registration_base = {name: entry.get(name) for name in ("candidate", "accepted")}
    if directory.resolve() != directory:
        raise ValueError("source revision directory resolves outside its intended path")
    if directory.exists():
        if (directory / "revision.json").exists():
            record = revision_record(root, "01", revision)
            if (revision in registration_base.values() or
                    record.get("registration_base") != registration_base or record.get("status") != "review_required"):
                raise ValueError(f"source revision already registered: {revision}")
            copied = _inventory(directory)
            copied.pop("revision.json")
            if (record.get("revision") != revision or record.get("directory") != directory.relative_to(root).as_posix()
                    or record.get("source_bundle") != str(source_run) or record.get("artifacts") != files
                    or copied != files or record.get("tool_sha256") != tool or record.get("rule_sha256") != rules
                    or record.get("validation", {}).get("native_audit", {}).get("audit") != "PASS"):
                raise ValueError("saved source revision no longer matches the audited bundle")
            manifest = load(directory / "bundle.json")
            pdf = record["inputs"]["pdf"]
            if (Path(pdf["origin"]) != Path(manifest["input_pdf"]).resolve()
                    or pdf["sha256"] != manifest["input_sha256"]):
                raise ValueError("saved PDF provenance does not match the audited bundle")
            _verify_bound(root, record["inputs"])
            entry["candidate"] = revision
            write(root / "run.json", state)
            return record
        _archive_attempt(root, "01", directory)
    try:
        shutil.copytree(source_run, directory)
        if _inventory(directory) != files or _inventory(source_run) != files:
            raise ValueError("source bundle changed while taking its snapshot")
        manifest = load(directory / "bundle.json")
        bound = input_records(root, {"pdf": Path(manifest["input_pdf"]).resolve()})
        if bound["pdf"]["sha256"] != manifest["input_sha256"]:
            raise ValueError("source PDF differs from the finalized bundle")
        with native.module(skills, "01", "source_review.py") as mod:
            validation = mod.audit(directory, acceptance=True)
        if validation.get("audit") != "PASS":
            raise ValueError("native source acceptance audit did not pass")
        _verify_bound(root, bound)
        if _inventory(directory) != files:
            raise ValueError("source acceptance audit changed the copied bundle")
    except Exception as exc:
        if directory.is_dir():
            write(directory / "failure.json", {"status": "FAIL", "error": str(exc)})
        raise
    record = {"revision": revision, "directory": directory.relative_to(root).as_posix(), "inputs": bound,
              "authored": {"path": str(source_run / "paper.source.json"), "sha256": files["paper.source.json"]},
              "source_bundle": str(source_run), "options": {}, "upstream": {}, "artifacts": files,
              "registration_base": registration_base,
              "tool_sha256": tool, "rule_sha256": rules,
              "status": "review_required", "validation": {"status": "PASS", "native_audit": validation}}
    write(directory / "revision.json", record)
    entry["candidate"] = revision
    write(root / "run.json", state)
    return record


def revision_record(root, stage, identifier):
    return load(Path(root) / stage / "revisions" / identifier / "revision.json")


def _artifact_errors(directory, artifacts):
    errors = []
    for name, sha in artifacts.items():
        path = relative_output(directory, name)
        if not path.is_file() or file_hash(path) != sha:
            errors.append(f"output changed: {name}")
    return errors


def _acceptance_errors(directory, record):
    approval = directory / "acceptance.json"
    errors = _artifact_errors(directory, record.get("acceptance_artifacts", {}))
    if not approval.is_file() or file_hash(approval) != record.get("acceptance_sha256"):
        errors.append("acceptance evidence changed")
    return errors


GROUND_AUDIT = "paper.ground.audit.json"
GROUND_AUDIT_PATHS = {
    "ground_draft_json": "authored.json",
    "output_json": "paper.ground.json",
    "compact_draft_json": "paper.ground.draft.compact.json",
}


def _normalized_ground_audit(directory, artifacts):
    if any(name not in artifacts for name in GROUND_AUDIT_PATHS.values()):
        return None
    directory = directory.resolve()
    audit = load(directory / GROUND_AUDIT)
    for field, name in GROUND_AUDIT_PATHS.items():
        if audit.get(field) != str(directory / name):
            return None
        audit[field] = name
    return digest(audit)


def _review_reusable(root, stage, record, previous):
    """Reuse only full review evidence on equal frozen inputs and compiled bytes."""
    directory = root / previous["directory"]
    input_hashes = lambda revision: {name: row["sha256"] for name, row in revision["inputs"].items()}
    artifacts = lambda revision: {name: sha for name, sha in revision["artifacts"].items() if name != "authored.json"}
    if (previous["status"] not in ACCEPTED or not previous.get("rule_sha256") or
            previous["rule_sha256"] != record["rule_sha256"] or previous.get("options") != record.get("options") or
            previous["authored"]["sha256"] != record["authored"]["sha256"] or
            input_hashes(previous) != input_hashes(record) or
            previous["validation"]["status"] != record["validation"]["status"] or
            _artifact_errors(directory, previous["artifacts"]) or _acceptance_errors(directory, previous)):
        return None
    old_artifacts, new_artifacts = artifacts(previous), artifacts(record)
    normalized = []
    if old_artifacts != new_artifacts:
        if stage != "03a-ground" or GROUND_AUDIT not in old_artifacts or GROUND_AUDIT not in new_artifacts:
            return None
        old_artifacts.pop(GROUND_AUDIT)
        new_artifacts.pop(GROUND_AUDIT)
        if old_artifacts != new_artifacts:
            return None
        old_audit = _normalized_ground_audit(directory, previous["artifacts"])
        new_audit = _normalized_ground_audit(root / record["directory"], record["artifacts"])
        if old_audit is None or old_audit != new_audit:
            return None
        normalized = [f"{GROUND_AUDIT}#{field}" for field in GROUND_AUDIT_PATHS]
    review = load(directory / "acceptance.json")
    return (review, normalized) if review.get("whole_stage_reviewed") is True else None


def status(root, skills):
    root = Path(root).resolve(); state = state_at(root)
    results = {}
    for stage in STAGES:
        entry = state["stages"].get(stage, {})
        if attempt := entry.get("attempt"):
            directory = root / stage / "revisions" / attempt
            failure = directory / "failure.json"
            pending = "failed" if failure.is_file() else "interrupted"
            results[stage] = {"revision": attempt, "status": pending, "needs_rebuild": True,
                              "needs_scientific_review": False,
                              "reasons": [load(failure)["error"]] if failure.is_file() else ["compile recipe awaits publication"]}
            continue
        identifier = entry.get("candidate") or entry.get("accepted")
        if not identifier:
            results[stage] = {"status": "prepared" if entry.get("work") else "not_started"}
            continue
        record = revision_record(root, stage, identifier)
        rebuild, review, reasons = False, False, []
        for name, item in record["inputs"].items():
            for label, path in (("snapshot", root / item["path"]), ("origin", Path(item["origin"]))):
                if not path.is_file() or file_hash(path) != item["sha256"]:
                    rebuild = review = True; reasons.append(f"{name} {label} changed or unavailable")
        draft = Path(record["authored"]["path"])
        if not draft.is_file() or file_hash(draft) != record["authored"]["sha256"]:
            rebuild = review = True; reasons.append("authored decisions changed or unavailable")
        if record["authored"].get("snapshot"):
            saved = relative_output(root, record["authored"]["snapshot"])
            if not saved.is_file() or file_hash(saved) != record["authored"]["sha256"]:
                rebuild = review = True; reasons.append("authored decisions snapshot changed or unavailable")
        if record["tool_sha256"] != tool_hash(skills, stage):
            rebuild = True; reasons.append("compiler or executable tool changed")
        if "rule_sha256" in record and record["rule_sha256"] != rule_hash(skills, stage):
            rebuild = review = True; reasons.append("scientific rule version changed")
        directory = root / record["directory"]
        errors = _artifact_errors(directory, record["artifacts"])
        if record["status"] in ACCEPTED:
            errors.extend(_acceptance_errors(directory, record))
        if record.get("recipe_sha256"):
            recipe = _recipe_path(root, stage, identifier)
            if not recipe.is_file() or file_hash(recipe) != record["recipe_sha256"]:
                errors.append("compile recipe changed")
        if "source_bundle" in record and _inventory(Path(record["source_bundle"])) != record["artifacts"]:
            errors.append("original source bundle changed or unavailable")
        if errors:
            rebuild = review = True; reasons.extend(errors)
        if stage != "01":
            try:
                if record.get("scope") != active_scope(root, state):
                    rebuild = review = True; reasons.append("run scope changed")
            except ValueError as exc:
                rebuild = review = True; reasons.append(str(exc))
        for parent, expected in record["upstream"].items():
            parent_info = results.get(parent, {})
            candidate_ok = (stage == "03a-local" and parent == "02" and record.get("claims_candidate") == expected
                            and state["stages"].get(parent, {}).get("candidate") == expected
                            and not parent_info.get("needs_rebuild", True))
            if not candidate_ok and (state["stages"].get(parent, {}).get("accepted") != expected or parent_info.get("status") not in ACCEPTED):
                rebuild = True
                review = review or parent_info.get("status") != "stale" or parent_info.get("needs_scientific_review")
                reasons.append(f"upstream {parent} changed")
        reusable = entry.get("accepted")
        if (rebuild or not reusable or reusable == identifier or
                _review_reusable(root, stage, record, revision_record(root, stage, reusable)) is None):
            reusable = None
        recorded_status = record["status"]
        if (record.get("pending_acceptance") or (directory / "acceptance.json").is_file()) and entry.get("accepted") != identifier:
            recorded_status = "acceptance_interrupted"
            reasons.append("saved acceptance awaits publication")
        results[stage] = {"revision": identifier, "status": "stale" if rebuild else recorded_status,
                          "needs_rebuild": rebuild,
                          "needs_scientific_review": review or recorded_status == "review_required" and not reusable,
                          "reasons": reasons}
        if reusable:
            results[stage]["reuse_review_from"] = reusable
    return results


def _review_text(value):
    return isinstance(value, str) and bool(value.strip())


def review_plan(root, stage, skills):
    """Calculate carry-forward coverage against the last intact accepted revision."""
    from .review_scope import compare
    root = Path(root).resolve()
    state = state_at(root)
    entry = state['stages'].get(stage, {})
    identifier, base = entry.get('candidate'), entry.get('accepted')
    if not identifier or not base or identifier == base:
        raise ValueError('review-plan needs a new candidate and a previous accepted revision')
    record = revision_record(root, stage, identifier)
    previous = revision_record(root, stage, base)
    reasons = []
    if stage == '01':
        reasons.append('source capture requires full source review')
    if previous['status'] not in ACCEPTED:
        reasons.append('previous revision is not accepted')
    if previous.get('rule_sha256') != record.get('rule_sha256'):
        reasons.append('review rules changed')
    if previous.get('tool_sha256') != record.get('tool_sha256'):
        reasons.append('compiler changed')
    if previous.get('options') != record.get('options'):
        reasons.append('compile options changed')
    for revision in (previous, record):
        reasons.extend(_artifact_errors(root / revision['directory'], revision['artifacts']))
    reasons.extend(_acceptance_errors(root / previous['directory'], previous))
    if status(root, skills)[stage]['needs_rebuild']:
        reasons.append('candidate needs rebuilding')

    def documents(revision):
        output = {}
        for name, row in revision['inputs'].items():
            path = root / row['path']
            if not path.is_file() or file_hash(path) != row['sha256']:
                raise ValueError('review input snapshot changed: ' + name)
            output['input/' + name] = load(path)
        for name in revision['artifacts']:
            if (name in {'local.meanings.json', 'authored.json', 'reading-evidence.json'} or
                    name.startswith('paper.') and name.endswith('.json') and 'audit' not in name):
                output['output/' + name] = load(root / revision['directory'] / name)
        if not any(name.startswith('output/') for name in output):
            raise ValueError('review-plan needs authoritative paper outputs')
        return output

    comparison = compare(documents(previous), documents(record)) if not reasons else {}
    return {'format': 'diana.pipeline.review-plan', 'version': VERSION,
            'revision': identifier, 'base_revision': base,
            'base_acceptance_sha256': previous.get('acceptance_sha256'),
            'rule_sha256': record.get('rule_sha256'), 'tool_sha256': record.get('tool_sha256'),
            'mode': 'full' if reasons else 'scoped', 'reasons': reasons, **comparison}


def _check_review(stage, review, identifier, validation):
    if (review.get("revision") != identifier or review.get("status") not in ACCEPTED
            or not _review_text(review.get("reviewer")) or review.get("source_reviewed") is not True
            or review.get("whole_stage_reviewed") is not True):
        raise ValueError("review requires the exact revision, accepted status, reviewer, source and whole-stage review")
    flags = {"01": ["raw_bundle_reviewed"], "03b": ["normalized_views_reviewed", "combined_graph_reviewed"],
             "04": ["source_first_independent_reviewed"], "05": ["rendered_reviewed"]}
    for field in flags.get(stage, []):
        if review.get(field) is not True:
            raise ValueError(f"stage {stage} review requires {field}")
    if stage == "04":
        independent = review.get("independent_reviewer")
        if not _review_text(independent) or independent.strip().casefold() == review["reviewer"].strip().casefold():
            raise ValueError("stage 04 requires a different source-first independent reviewer")
    if validation not in {"PASS", "PASS_WITH_UNRESOLVED"}:
        raise ValueError("compiler diagnostics remain unresolved; update declarations and rebuild")
    if validation == "PASS_WITH_UNRESOLVED" and review["status"] != "accepted_with_unresolved":
        raise ValueError("record unresolved compiler/source issues in accepted_with_unresolved review")


STRUCTURE_REVIEW = "review-evidence/structure-review.json"
STRUCTURE_AUDIT = "review-evidence/structure-audit.json"


def _review_structure(directory, sidecar, skills):
    if not sidecar:
        raise ValueError("stage 05 review requires --structure-review FILE")
    reading = directory / "paper.reading.json"
    with TemporaryDirectory(dir=directory) as work:
        review_copy = Path(work) / "review.json"
        audit = Path(work) / "audit.json"
        shutil.copy2(sidecar, review_copy)
        _reader_check(skills, "audit-structure.mjs", reading, audit, "--review", review_copy)
        if load(audit).get("status") != "REVIEWED":
            raise ValueError("stage 05 structure audit still requires review")
        output = directory / STRUCTURE_REVIEW
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(review_copy, output)
        shutil.copy2(audit, directory / STRUCTURE_AUDIT)
    return {name: file_hash(directory / name) for name in (STRUCTURE_REVIEW, STRUCTURE_AUDIT)}


def _publish_acceptance(root, stage, identifier):
    state = state_at(root)
    entry = state["stages"][stage]
    if entry.get("candidate") != identifier or entry.get("attempt"):
        raise ValueError("candidate changed before acceptance publication")
    entry["accepted"] = identifier
    write(root / "run.json", state)


def _match_review_request(request_hash, saved_hash, structure_review, evidence):
    if (request_hash != saved_hash or
            (structure_review and evidence.get(STRUCTURE_REVIEW) != file_hash(structure_review))):
        raise ValueError("different acceptance evidence cannot overwrite the saved review")


@_mutating_run
def accept(root, stage, review_path, skills, *, structure_review=None):
    root = Path(root).resolve(); state = state_at(root)
    identifier = state["stages"].get(stage, {}).get("candidate")
    if not identifier:
        raise ValueError("no candidate revision to review")
    record = revision_record(root, stage, identifier)
    if stage != "01":
        require_inputs(root, state, stage, {name: root / row["path"] for name, row in record["inputs"].items()}, skills)
    if status(root, skills)[stage]["needs_rebuild"]:
        raise ValueError("candidate is stale; rebuild before acceptance")
    request_hash = file_hash(review_path)
    review = load(review_path)
    if file_hash(review_path) != request_hash or not isinstance(review, dict):
        raise ValueError("review request changed or is not an object")
    if stage != "05" and structure_review is not None:
        raise ValueError("structure review applies only to Stage 05")
    directory = root / record["directory"]
    approval_path = directory / "acceptance.json"
    if record["status"] in ACCEPTED:
        approval = load(approval_path)
        _match_review_request(request_hash, approval.get("review_request_sha256"),
                              structure_review, record.get("acceptance_artifacts", {}))
        _publish_acceptance(root, stage, identifier)
        return record

    pending = record.get("pending_acceptance")
    if pending:
        evidence = pending["review_artifacts"]
        _match_review_request(request_hash, pending["review_request_sha256"], structure_review, evidence)
        expected_artifacts = {STRUCTURE_REVIEW, STRUCTURE_AUDIT} if stage == "05" else set()
        if set(evidence) != expected_artifacts or _artifact_errors(directory, evidence):
            raise ValueError("saved acceptance artifacts changed")
    elif approval_path.exists():
        raise ValueError("saved approval has no acceptance journal")

    requested_scoped_review = 'scoped_review' in review
    if requested_scoped_review and 'reuse_review_from' in review:
        raise ValueError('choose either whole-revision reuse or scoped review')
    if "reuse_review_from" in review:
        previous_id = state["stages"][stage].get("accepted")
        if (not previous_id or previous_id != review["reuse_review_from"] or
                review.get("revision") != identifier or not _review_text(review.get("reviewer"))):
            raise ValueError("reuse requires the exact current and previous accepted revisions and requester")
        previous = revision_record(root, stage, previous_id)
        reusable = _review_reusable(root, stage, record, previous)
        if reusable is None:
            raise ValueError("review reuse requires intact approval and identical evidence, rules, and compiled outputs")
        accepted, normalized = reusable
        if stage == "05":
            if structure_review is not None:
                raise ValueError("reuse uses the previously reviewed structure sidecar")
            structure_review = root / previous["directory"] / STRUCTURE_REVIEW
            if pending and evidence[STRUCTURE_REVIEW] != file_hash(structure_review):
                raise ValueError("saved structure review differs from the previously accepted sidecar")
        review = {**accepted, "revision": identifier, "reuse_review_from": previous_id,
                  "reused_review_sha256": previous["acceptance_sha256"], "reuse_requested_by": review["reviewer"],
                  "reuse_metadata_only_paths": normalized}
    if requested_scoped_review:
        from .review_scope import validate
        if not isinstance(review['scoped_review'], dict):
            raise ValueError('scoped_review must be an object')
        plan = review_plan(root, stage, skills)
        review = {**review, 'scoped_coverage': validate(plan, review['scoped_review']),
                  'base_acceptance_sha256': plan['base_acceptance_sha256']}
    _check_review(stage, review, identifier, record["validation"]["status"])

    if not pending:
        evidence = _review_structure(directory, structure_review, skills) if stage == "05" else {}
    approval = {**review, "review_request_sha256": request_hash, "review_artifacts": evidence}
    journal = {"review_request_sha256": request_hash, "approval_sha256": digest(approval),
               "review_artifacts": evidence}
    if pending:
        if journal != pending:
            raise ValueError("recovered approval differs from the acceptance journal")
    else:
        record["pending_acceptance"] = journal
        write(directory / "revision.json", record)
    if not approval_path.exists():
        write(approval_path, approval)
    if file_hash(approval_path) != journal["approval_sha256"]:
        raise ValueError("saved approval differs from the acceptance journal")

    record.pop("pending_acceptance")
    record["status"] = approval["status"]
    record["acceptance_artifacts"] = evidence
    record["acceptance_sha256"] = journal["approval_sha256"]
    write(directory / "revision.json", record)
    _publish_acceptance(root, stage, identifier)
    return record


def impact(root, changed_ids, effect="meaning"):
    root = Path(root).resolve(); state = state_at(root)
    affected = {}
    wanted = set(changed_ids)
    for stage, entry in state["stages"].items():
        identifier = entry.get("candidate") or entry.get("accepted")
        if not identifier:
            continue
        record = revision_record(root, stage, identifier)
        hits = []
        for name in record["artifacts"]:
            if not name.endswith(".json"):
                continue
            for item in records(load(root / record["directory"] / name)):
                if wanted & ({item["id"], item["qualified_id"]} | references(item["record"], item["scope"])):
                    hits.append({"artifact": name, "record_id": item["qualified_id"], "path": item["path"]})
        if hits:
            affected[stage] = hits
    return {"effect": effect, "changed_ids": sorted(wanted), "recorded_uses": affected,
            "additional_review": "For meaning/structure changes, inspect relevant whole parts for newly applicable uses absent from this index."
            if effect in {"meaning", "structure"} else "Rebuild and review the changed wording/mechanical projection."}


def candidate_claims(root, state, stage, path, skills, identifier, statuses=None):
    if stage != '03a-local':
        raise ValueError('unaccepted claims are only allowed for combined03A-local authoring')
    if state['stages'].get('02', {}).get('candidate') != identifier:
        raise ValueError('claims candidate changed; bind the current02 revision')
    record = revision_record(root, '02', identifier)
    expected = Path(root) / record['directory'] / 'paper.claims.json'
    info = (statuses or status(root, skills))['02']
    if info.get('needs_rebuild', True) or record['validation']['status'] != 'PASS' or file_hash(path) != file_hash(expected):
        raise ValueError('claims candidate is stale, invalid, or differs from exact02 output')


def active_scope(root, state):
    item = state.get('scope')
    if not item:
        return None
    paths = _verify_bound(root, {'scope': item['declaration'], 'scope_source': item['source']})
    if file_hash(paths["scope_source"]) != file_hash(accepted_path(root, state, "source")):
        raise ValueError("run scope is bound to an older source revision")
    return run_scope.validate(load(paths['scope']), load(paths['scope_source']), file_hash(paths['scope_source']))


@_mutating_run
def set_scope(root, source, declaration, skills):
    state = state_at(root)
    source, declaration = Path(source).resolve(), Path(declaration).resolve()
    expected = accepted_path(root, state, 'source')
    if file_hash(source) != file_hash(expected) or status(root, skills)['01']['status'] not in ACCEPTED:
        raise ValueError('scope requires current accepted complete Stage01 source')
    value = run_scope.validate(load(declaration), load(source), file_hash(source))
    bound = input_records(root, {'source': source, 'declaration': declaration})
    state['scope'] = bound
    write(root / 'run.json', state)
    return run_scope.context(value)
