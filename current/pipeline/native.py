"""Adapters for existing Stage01–03A tools, preserving their scientific behavior."""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

from .common import load, write, relative_output

SCRIPTS = {
    "01": ("diana-source-map", "diana_source_map.py"),
    "02": ("diana-local-claim-forest-compact", "diana_compact.py"),
    "03a-local": ("diana-local-meaning", "local.py"),
    "03a-ground": ("diana-paper-ground", "ground.py"),
}


@contextlib.contextmanager
def module(skills, stage, filename=None):
    skill, name = SCRIPTS[stage]
    path = Path(skills) / skill / "scripts" / (filename or name)
    spec = importlib.util.spec_from_file_location("diana_native_" + stage.replace("-", "_"), path)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(mod)
        yield mod
    finally:
        sys.path.pop(0)


def invoke(skills, stage, arguments):
    skill, script = SCRIPTS[stage]
    return subprocess.call([sys.executable, "-B", str(Path(skills) / skill / "scripts" / script), *arguments])


def prepare(skills, stage, paths, destination, scope=None):
    destination = Path(destination)
    with contextlib.redirect_stdout(io.StringIO()) as log:
        if stage == "01":
            code = invoke(skills, stage, ["capture", str(paths["pdf"]), "--output-dir", str(destination)])
            if code:
                raise ValueError(f"source capture failed with exit {code}; inspect its diagnostics")
        elif stage == "02":
            with module(skills, stage) as mod:
                mod.prepare(paths["source"], destination, 12000)
                if scope:
                    for batch in load(destination / "manifest.json")["batches"]:
                        data = load(destination / batch)
                        data["blocks"] = [b for b in data["blocks"] if scope["blocks"][b["block_id"]]]
                        write(destination / batch, data)
        elif stage == "03a-local":
            with module(skills, stage) as mod:
                _scope_local(mod, scope)
                mod.prepare(argparse.Namespace(source_json=paths["source"], forest_json=paths["claims"], run_dir=destination))
            manifest = load(destination / "manifest.json")
            drafts = [load(destination / "local" / (bid + ".json")) for bid in manifest["scope"]["included_block_ids"]]
            write(destination / "decisions.json", drafts)
        elif stage == "03a-ground":
            destination.mkdir(parents=True, exist_ok=False)
            write(destination / "decisions.json", {"ground": [], "local_only": {}, "review": {}})
            write(destination / "inputs.json", {name: str(path) for name, path in paths.items()})
        else:
            raise ValueError(f"no native preparation adapter for {stage}")
    return log.getvalue()


def compile_native(skills, stage, paths, draft_path, destination, *, prepared=None, paper_type="research", timestamp=None, scope=None):
    """Write into a NEW unpublished revision; failed candidates never replace acceptance."""
    destination = Path(destination)
    with contextlib.redirect_stdout(io.StringIO()) as log:
        if stage == "02":
            with module(skills, stage) as mod:
                if scope:
                    draft = load(draft_path)
                    expected = {k for k,v in scope["blocks"].items() if v}
                    supplied = [b["block_id"] for b in draft["blocks"]]
                    automatic = set()
                    if prepared:
                        manifest_path = Path(prepared) / "manifest.json" if Path(prepared).is_dir() else Path(prepared)
                        automatic = {b["block_id"] for b in load(manifest_path).get("auto_zero", [])}
                    if (set(supplied) - expected or expected - set(supplied) - automatic
                            or len(supplied) != len(set(supplied))):
                        raise ValueError("scoped02 draft must cover exactly every selected whole block")
                    draft["blocks"].extend({"block_id": k, "zero": "Intentionally excluded by declared run scope; not a scientific zero-claim judgment."} for k,v in scope["blocks"].items() if not v)
                    draft_path = destination / "scope-expanded-draft.json"
                    write(draft_path, draft)
                mod.integrate(paths["source"], destination / "paper.claims.json", [draft_path], paper_type,
                              (Path(prepared) / "manifest.json" if Path(prepared).is_dir() else Path(prepared))
                              if prepared else None)
        elif stage == "03a-local":
            with module(skills, stage) as mod:
                if timestamp:
                    mod.utc = lambda: timestamp
                _scope_local(mod, scope)
                work = destination / "local-run"
                for block in mod.source_blocks(load(paths["source"])):
                    relative_output(work / "packets", mod.block_id(block) + ".json")
                mod.prepare(argparse.Namespace(source_json=paths["source"], forest_json=paths["claims"], run_dir=work))
                drafts = load(draft_path)
                if not isinstance(drafts, list):
                    raise ValueError("local authoring input must be a combined array of block drafts")
                by_id = {d.get("block_id"): d for d in drafts if isinstance(d, dict)}
                expected = load(work / "manifest.json")["scope"]["included_block_ids"]
                if len(by_id) != len(drafts) or set(by_id) != set(expected):
                    raise ValueError("local draft block IDs must exactly match the prepared source scope")
                for bid in expected:
                    write(relative_output(work / "local", bid + ".json"), by_id[bid])
                mod.integrate(argparse.Namespace(run_dir=work))
                for name in ("local.meanings.json", "local.meanings.compact.json", "local.meanings.compact.audit.json"):
                    shutil.copy2(work / name, destination / name)
        elif stage == "03a-ground":
            with module(skills, stage) as mod:
                if timestamp:
                    mod.utc = lambda: timestamp
                mod.integrate(argparse.Namespace(local_json=paths["local"], draft_json=draft_path,
                                                 out_json=destination / "paper.ground.json"))
            with module(skills, stage, "compact.py") as mod:
                # Use the existing exporter and round-trip validator, not a new encoding.
                index_dir = destination / "compact"
                mod.export(destination / "paper.ground.json", index_dir)
                for name in (mod.BINDINGS, mod.SPANS, mod.AUDIT):
                    if (destination / name).exists():
                        raise ValueError(f"numeric export destination already exists: {name}")
                    (index_dir / name).rename(destination / name)
                index_dir.rmdir()
        elif stage == "01":
            # A reviewed source map is authored from immutable evidence, never inferred here.
            raise ValueError("Stage01 uses native capture/review/audit/finalize; register its reviewed output")
        else:
            raise ValueError(f"unknown native compilation stage {stage}")
    return log.getvalue()


def _scope_local(mod, scope):
    if not scope:
        return
    original = mod.scope_blocks
    def selected(blocks):
        included, excluded = original(blocks)
        kept = []
        for block in included:
            if scope['blocks'][mod.block_id(block)]:
                kept.append(block)
            else:
                excluded.append({'block_id': mod.block_id(block), 'reason': 'declared_run_scope', 'kind': mod.kind(block)})
        return kept, excluded
    mod.scope_blocks = selected
    original_context = mod.context_for
    def context_with_full_neighbors(index, blocks, included_ids):
        eligible, _ = original(blocks)
        return original_context(index, blocks, {mod.block_id(b) for b in eligible})
    mod.context_for = context_with_full_neighbors
