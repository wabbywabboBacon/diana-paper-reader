"""Exercise real focused compilation, acceptance and portable 03A packaging in a temp run."""
import unittest
from pathlib import Path

from current.pipeline import native, runtime, ground_tree
from current.pipeline.common import digest, file_hash, load, write
from current.pipeline.ground_binding import SKILLS, load_inventory
from current.pipeline.tests import test_run_scope


class InventoryTests(unittest.TestCase):
    def setUp(self):
        # Reuse the two-block focused source fixture, including native Stage 02 acceptance.
        fixture = test_run_scope.ScopeTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.root = fixture.run
        claims, path = fixture.claims()
        fixture.accept("02", claims["revision"])
        inputs = {"source": fixture.source, "claims": path}
        work = runtime.prepare(self.root, "03a-local", inputs, SKILLS)
        draft = Path(work["work"]) / "decisions.json"
        rows = load(draft)
        rows[0]["entries"] = [{"id": "R1", "label": "marker", "kind": "object",
                              "meaning": "The marker measured in this claim.",
                              "mentions": [["source", "example"], ["A001", "marker"]]}]
        write(draft, rows)
        local = runtime.compile_run(self.root, "03a-local", inputs, draft, SKILLS)
        fixture.accept("03a-local", local["revision"])
        self.local = self.root / local["directory"]
        draft = fixture.base / "ground.json"
        write(draft, {"ground": [{"id": "Gmarker", "name": "Marker", "definition": "A measured attribute.",
                                  "definition_basis": "paper", "local_ids": ["S01.P001.R1"],
                                  "evidence_blocks": ["S01.P001"], "evidence_local_ids": ["S01.P001.R1"]}]})
        ground = runtime.compile_run(self.root, "03a-ground", {"local": self.local / "local.meanings.json"},
                                     draft, SKILLS)
        fixture.accept("03a-ground", ground["revision"])
        self.ground = self.root / ground["directory"]
        self.delivery = fixture.base / "portable"

    def export(self):
        with native.module(SKILLS, "03a-ground", "delivery.py") as delivery:
            delivery.export(self.local / "local-run", self.ground / "paper.ground.json",
                            self.ground, self.delivery)

    def test_focused_companion_with_excluded_evidence_retains_selection(self):
        from types import SimpleNamespace
        from current.pipeline.tests.test_ground_tree import entry
        before = runtime._inventory(self.root)
        args = SimpleNamespace(action="prepare", run=self.root, delivery=None, lexical=True,
                               work=self.root.parent / "tree-work", out=self.root.parent / "tree")
        ground_tree.execute(args)
        decisions = args.work / "decisions.json"
        draft = load(decisions)
        rows = draft["entries"]
        marker = rows["Gmarker"]
        marker.update(tag="Quantity", topic="Measurement",
                      external={"F01.CAP": "The figure is outside the selected Methods."},
                      reading={"explanation": "A property being tracked.", "example": "Height.",
                               "why": "Follow changes in a measurement."})
        for tag, name in zip(ground_tree.TAGS, ("Property", "Reference value", "Measurement")):
            rows[tag] = entry(tag, name, [])
            marker["links"].append([tag, "related", "general", "background", name])
        write(decisions, draft)
        for args.action in ("compile", "validate"):
            self.assertEqual(ground_tree.execute(args)["scope"], "methods")
        scope = load(args.out / "manifest.json")["binding"]["scope"]
        self.assertEqual(scope["selected_claim_ids"], ["A001"])
        self.assertEqual(scope["excluded_block_ids"], ["F01.CAP"])
        self.assertEqual(runtime._inventory(self.root), before)

    def test_focused_run_and_portable_inventory_share_exact_records_without_writes(self):
        self.export()
        before = runtime._inventory(self.root.parent)
        binding, originals = load_inventory(self.root, run=True)
        legacy, portable = load_inventory(self.delivery)
        self.assertEqual(runtime._inventory(self.root.parent), before)
        self.assertEqual(portable, originals)
        self.assertEqual(binding["revision"], legacy["reported_revision"])
        self.assertEqual(binding["scope"]["mode"], "methods")
        self.assertEqual(binding["scope"]["selected_block_ids"], ["S01.P001"])
        self.assertEqual(binding["scope"]["excluded_block_ids"], ["F01.CAP"])
        self.assertEqual(binding["scope"]["selected_claim_ids"], ["A001"])
        self.assertEqual(legacy["scope"]["mode"], "legacy")
        self.assertIsNone(legacy["scope"]["scope_sha256"])
        for key in ("paper_id", "source_sha256", "forest_sha256", "local_sha256", "ground_sha256", "audit_sha256"):
            self.assertEqual(binding[key], legacy[key])
        row = originals["Gmarker"]
        self.assertEqual(row["record_sha256"], digest(load(self.ground / "paper.ground.json")["ground"][0]))
        self.assertEqual(row["provenance"]["evidence_local_ids"], ["S01.P001.R1"])
        self.assertNotIn("tag", row)

    def test_accepted_chain_rejects_stale_upstream_scope_approval_or_snapshot(self):
        path = self.ground / "revision.json"
        record = load(path)
        for change, error in (({"upstream": {"03a-local": "wrong"}}, "stale upstream"),
                              ({"scope": None}, "run scope changed"),
                              ({"status": "review_required"}, "review is incomplete")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, error):
                write(path, {**record, **change})
                load_inventory(self.root, run=True)
        write(path, record)
        approval = self.local / "acceptance.json"
        saved = approval.read_bytes()
        write(approval, {})
        with self.assertRaisesRegex(ValueError, "acceptance evidence changed"):
            load_inventory(self.root, run=True)
        approval.write_bytes(saved)
        write(self.root / record["inputs"]["local"]["path"], {})
        with self.assertRaisesRegex(ValueError, "stale local snapshot"):
            load_inventory(self.root, run=True)

    def test_delivery_checks_manifest_and_bound_provenance(self):
        self.export()
        manifest = self.delivery / "delivery.json"
        original = load(manifest)
        write(manifest, {**original, "version": "future"})
        with self.assertRaisesRegex(ValueError, "unsupported delivery version"):
            load_inventory(self.delivery)
        write(manifest, original)
        audit = self.delivery / "paper.ground.audit.json"
        data = load(audit)
        data["ground_provenance"]["Gmarker"]["evidence_local_ids"] = ["S01.P001.R2"]
        write(audit, data)
        with self.assertRaisesRegex(ValueError, "delivery hash"):
            load_inventory(self.delivery)
        original["files"][audit.name] = {"bytes": audit.stat().st_size, "sha256": file_hash(audit)}
        write(manifest, original)
        with self.assertRaisesRegex(ValueError, "audit provenance mismatch"):
            load_inventory(self.delivery)
