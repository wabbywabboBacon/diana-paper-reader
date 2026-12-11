from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from current.pipeline import native
from current.pipeline.common import file_hash, load, write


SKILLS = Path(__file__).resolve().parents[2] / "skills"
SOURCE_FIXTURE = SKILLS / "diana-source-map" / "references" / "minimal-clean.source.json"
PARAGRAPH = "S01.P001"
CAPTION = "F01.CAP"
PARAGRAPH_TEXT = "Marker β was visible and β was measured [1] (Fig. 1a)."
CAPTION_TEXT = "Fig. 1 | Reference marker is visible."
ROOT_CLAIM = "Marker β was visible and β was measured."
LEAF_CLAIM = "Marker β was measured."
CAPTION_CLAIM = "The reference marker is visible."
TIMESTAMP = "2026-01-01T00:00:00Z"


class NativeAdapterTest(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory(prefix="diana-native-test-")
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        source = load(SOURCE_FIXTURE)
        source["blocks"][0]["text"] = PARAGRAPH_TEXT
        source["blocks"][1]["text"] = CAPTION_TEXT
        self.source_path = self.root / "source.json"
        write(self.source_path, source)
        self.source_hash = file_hash(self.source_path)
        self.claim_draft = {
            "source_sha256": self.source_hash,
            "blocks": [
                {"block_id": PARAGRAPH, "roots": [
                    {"natural": ROOT_CLAIM, "role": "result", "evidence": [
                        {"block_id": PARAGRAPH, "figures": ["F01"], "cite": ["REF001"]}
                    ], "children": [
                        {"natural": LEAF_CLAIM, "role": "method", "evidence": [{"block_id": PARAGRAPH}]}
                    ]}
                ]},
                {"block_id": CAPTION, "roots": [
                    {"natural": CAPTION_CLAIM, "role": "result", "evidence": [{"block_id": CAPTION}]}
                ]},
            ],
        }
        self.claim_work = self.root / "claims-work"
        self.claim_output = self.root / "claims-revision"
        self.claim_draft_path = self.root / "claim-draft.json"

    def compile_claims(self, draft=None):
        write(self.claim_draft_path, self.claim_draft if draft is None else draft)
        native.prepare(SKILLS, "02", {"source": self.source_path}, self.claim_work)
        native.compile_native(SKILLS, "02", {"source": self.source_path}, self.claim_draft_path,
                              self.claim_output, prepared=self.claim_work, paper_type="research")
        return self.claim_output / "paper.claims.json"

    def prepare_local(self):
        claims_path = self.compile_claims()
        paths = {"source": self.source_path, "claims": claims_path}
        work = self.root / "local-work"
        native.prepare(SKILLS, "03a-local", paths, work)
        combined = work / "decisions.json"
        drafts = load(combined)
        claim_ids = {claim["natural"]: claim["id"] for claim in load(claims_path)["claims"]}
        entries = {
            PARAGRAPH: {"id": "R1", "label": "marker β", "kind": "object",
                        "meaning": "The marked object in the measurement.",
                        "mentions": [["source", "β"], [claim_ids[ROOT_CLAIM], "β", 2]],
                        "context": {"sample": "measurement"}, "guessed": False},
            CAPTION: {"id": "R1", "label": "reference marker", "kind": "object",
                      "meaning": "The illustrated reference marker.",
                      "mentions": [["source", "Reference marker"], [claim_ids[CAPTION_CLAIM], "reference marker"]],
                      "context": {"sample": "reference"}, "guessed": False},
        }
        for draft in drafts:
            draft["entries"] = [entries[draft["block_id"]]]
        return paths, work, combined, drafts, claim_ids

    def test_claim_native_compilation_keeps_explicit_hierarchy_and_provenance(self):
        path = self.compile_claims()
        manifest = load(self.claim_work / "manifest.json")
        self.assertEqual(manifest["source_sha256"], self.source_hash)
        packets = [row for name in manifest["batches"] for row in load(self.claim_work / name)["blocks"]]
        self.assertEqual([row["block_id"] for row in packets], [PARAGRAPH, CAPTION])
        self.assertEqual(packets[0]["text"], PARAGRAPH_TEXT)
        result = load(path)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["source"]["sha256"], self.source_hash)
        by_text = {claim["natural"]: claim for claim in result["claims"]}
        self.assertEqual(by_text[ROOT_CLAIM]["children"], [by_text[LEAF_CLAIM]["id"]])
        self.assertEqual(by_text[ROOT_CLAIM]["evidence"][0]["cite"], ["REF001"])
        self.assertEqual(by_text[ROOT_CLAIM]["evidence"][0]["figures"], ["F01"])
        self.assertEqual(by_text[CAPTION_CLAIM]["evidence"][0]["block_id"], CAPTION)
        self.assertEqual(file_hash(self.source_path), self.source_hash)

    def test_claim_native_fails_with_draft_diagnostic_and_preserves_input(self):
        draft = deepcopy(self.claim_draft)
        draft["source_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "claim-draft.json.*source_sha256 mismatch"):
            self.compile_claims(draft)
        self.assertFalse((self.claim_output / "paper.claims.json").exists())
        self.assertEqual(load(self.claim_draft_path), draft)
        self.assertEqual(file_hash(self.source_path), self.source_hash)

    def test_combined_local_draft_is_authoritative_and_spans_are_exact(self):
        paths, work, combined, drafts, claim_ids = self.prepare_local()
        write(combined, list(reversed(drafts)))
        # Prepared per-block files are informational copies. A stale edit there
        # must not change the authored decisions or the compiled local artifact.
        stale_path = work / "local" / (PARAGRAPH + ".json")
        stale = deepcopy(drafts[0])
        stale["entries"][0]["meaning"] = "Stale draft text"
        write(stale_path, stale)
        output = self.root / "local-revision"
        native.compile_native(SKILLS, "03a-local", paths, combined, output, prepared=work, timestamp=TIMESTAMP)
        full = load(output / "local.meanings.json")
        self.assertEqual(full["created_utc"], TIMESTAMP)
        self.assertEqual(full["source_sha256"], self.source_hash)
        self.assertEqual(full["forest_sha256"], file_hash(paths["claims"]))
        indexed = {row["entry_id"]: row for row in full["entries"]}
        marker = indexed[PARAGRAPH + ".R1"]
        self.assertEqual(marker["meaning"], drafts[0]["entries"][0]["meaning"])
        root_id = claim_ids[ROOT_CLAIM]
        self.assertCountEqual(marker["mentions"], [
            {"from": "source", "block_id": PARAGRAPH, "text": "β", "start": PARAGRAPH_TEXT.index("β"),
             "end": PARAGRAPH_TEXT.index("β") + 1, "occurrence": 1},
            {"from": "source", "block_id": PARAGRAPH, "text": "β", "start": PARAGRAPH_TEXT.rindex("β"),
             "end": PARAGRAPH_TEXT.rindex("β") + 1, "occurrence": 2},
            {"from": root_id, "text": "β", "start": ROOT_CLAIM.rindex("β"),
             "end": ROOT_CLAIM.rindex("β") + 1, "occurrence": 2},
        ])
        self.assertEqual(load(output / "local.meanings.compact.json"), sorted(drafts, key=lambda row: row["block_id"]))
        self.assertEqual(load(stale_path), stale)
        self.assertTrue((output / "local.meanings.compact.audit.json").exists())

    def test_reviewed_formula_span_survives_validation_compilation_and_compact_replay(self):
        formula = "C = maxp(X)I(X; Y) (10)"
        source = load(self.source_path)
        source["blocks"][0]["text"] = PARAGRAPH_TEXT + " " + formula + "; p(X)"
        write(self.source_path, source)
        self.source_hash = file_hash(self.source_path)
        self.claim_draft["source_sha256"] = self.source_hash
        paths, work, combined, drafts, _ = self.prepare_local()
        start = source["blocks"][0]["text"].index("p(X)")
        selector = ["source", "p(X)", 1, {"start": start, "end": start + 4, "reason": "Reviewed formula operand"}]
        drafts[0]["entries"].append({"id": "R2", "label": "input distribution", "kind": "quantity",
                                      "meaning": "Probability distribution over inputs.", "mentions": [selector]})
        write(combined, drafts)
        output = self.root / "formula-revision"
        native.compile_native(SKILLS, "03a-local", paths, combined, output, prepared=work, timestamp=TIMESTAMP)
        full = load(output / "local.meanings.json")
        entry = next(e for e in full["entries"] if e["entry_id"] == PARAGRAPH + ".R2")
        self.assertEqual(entry["mentions"], [{"from": "source", "block_id": PARAGRAPH, "text": "p(X)",
                                             "occurrence": 1, "start": start, "end": start + 4}])
        self.assertEqual(full["review"]["mention_counts"]["reviewed_spans"], 1)
        self.assertEqual(load(output / "local.meanings.compact.json"), sorted(drafts, key=lambda row: row["block_id"]))
        rebuilt = self.root / "formula-rebuild"
        native.compile_native(SKILLS, "03a-local", paths, output / "local.meanings.compact.json", rebuilt,
                              timestamp=TIMESTAMP)
        for name in ("local.meanings.json", "local.meanings.compact.json"):
            self.assertEqual(file_hash(output / name), file_hash(rebuilt / name))
        mixed = deepcopy(drafts)
        mixed[0]["entries"][-1]["mentions"].append(["source", "p(X)", 1])
        mixed_path = self.root / "mixed-ordinal.json"
        write(mixed_path, mixed)
        with self.assertRaisesRegex(ValueError, "conflicting occurrence number"):
            native.compile_native(SKILLS, "03a-local", paths, mixed_path, self.root / "mixed-output", timestamp=TIMESTAMP)
        ground_draft = self.root / "formula-ground-draft.json"
        write(ground_draft, {"ground": [], "local_only": {
            e["entry_id"]: {"category": "reference"} for e in full["entries"]}})
        ground_output = self.root / "formula-ground"
        native.compile_native(SKILLS, "03a-ground", {"local": output / "local.meanings.json"},
                              ground_draft, ground_output, timestamp=TIMESTAMP)
        ground = load(ground_output / "paper.ground.json")
        self.assertEqual(next(m for m in ground["mentions"] if m["entry_id"] == PARAGRAPH + ".R2")["start"], start)
        with native.module(SKILLS, "03a-ground") as mod:
            for field, value in (("entry_id", "wrong"), ("from", "wrong"), ("text", "wrong"),
                                 ("start", start - 1), ("end", start + 5), ("occurrence", 2),
                                 ("reason", " ")):
                altered = deepcopy(full)
                block = next(b for b in altered["review"]["block_counts"] if b["block_id"] == PARAGRAPH)
                block["reviewed_spans"][0][field] = value
                with self.subTest(field=field), self.assertRaisesRegex(ValueError, "violates alphanumeric boundary"):
                    mod.check_bound_spans(altered)
            altered = deepcopy(full)
            altered["review"] = {}
            with self.assertRaisesRegex(ValueError, "violates alphanumeric boundary"):
                mod.check_bound_spans(altered)
        with native.module(SKILLS, "03a-local") as mod:
            frozen_source = output / "local-run" / "source.json"
            altered = load(frozen_source)
            altered["blocks"][0]["text"] += " changed"
            write(frozen_source, altered)
            _, checked = mod.validate_run(output / "local-run", write_report=False)
            self.assertIn("source copy hash changed", checked["report"]["errors"])

    def test_local_adapter_requires_all_block_and_reviewed_atom_ids(self):
        paths, work, combined, drafts, _ = self.prepare_local()
        for name, invalid in (
            ("missing-block", drafts[1:]),
            ("duplicate-block", [drafts[0], drafts[0]]),
            ("unknown-block", [drafts[0], {**drafts[1], "block_id": "S99.P999"}]),
        ):
            with self.subTest(name=name):
                write(combined, invalid)
                with self.assertRaisesRegex(ValueError, "block IDs must exactly match the prepared source scope"):
                    native.compile_native(SKILLS, "03a-local", paths, combined, self.root / name, prepared=work)
        drafts[0]["reviewed_atom_ids"].pop()
        write(combined, drafts)
        with self.assertRaisesRegex(ValueError, f"{PARAGRAPH}.*reviewed_atom_ids must cover"):
            native.compile_native(SKILLS, "03a-local", paths, combined, self.root / "missing-reviewed-atom", prepared=work)
        report = load(self.root / "missing-reviewed-atom" / "local-run" / "validation.json")
        self.assertIn(f"{PARAGRAPH}: reviewed_atom_ids must cover exactly every packet claim", report["errors"])

    def test_ground_bridge_preserves_local_occurrences_and_emits_valid_numeric_indexes(self):
        paths, work, combined, drafts, claim_ids = self.prepare_local()
        write(combined, drafts)
        local_output = self.root / "local-revision"
        native.compile_native(SKILLS, "03a-local", paths, combined, local_output, prepared=work, timestamp=TIMESTAMP)
        local_path = local_output / "local.meanings.json"
        local_hash = file_hash(local_path)
        ground_paths = {"local": local_path}
        ground_work = self.root / "ground-work"
        native.prepare(SKILLS, "03a-ground", ground_paths, ground_work)
        ground_draft_path = ground_work / "decisions.json"
        ground_draft = load(ground_draft_path)
        self.assertIsInstance(ground_draft["local_only"], dict)
        ground_draft["ground"] = [{"id": "G_marker", "name": "Marker", "definition": "An identified measurement object.",
                                   "definition_basis": "synthetic paragraph", "local_ids": [PARAGRAPH + ".R1"]}]
        ground_draft["local_only"][CAPTION + ".R1"] = {"category": "reference"}
        write(ground_draft_path, ground_draft)
        output = self.root / "ground-revision"
        native.compile_native(SKILLS, "03a-ground", ground_paths, ground_draft_path, output,
                              prepared=ground_work, timestamp=TIMESTAMP)
        ground_path = output / "paper.ground.json"
        full = load(ground_path)
        mentions = full["mentions"]
        local_rows = load(local_path)["entries"]

        def signature(row):
            return (row["from"], row.get("block_id"), row["text"], row["start"], row["end"], row["occurrence"])

        for entry in local_rows:
            matched = [row for row in mentions if row["entry_id"] == entry["entry_id"]]
            self.assertCountEqual([signature(row) for row in matched], [signature(row) for row in entry["mentions"]])
            if entry["block_id"] == CAPTION:
                self.assertTrue(all(row["binding"] == "local_only" and row["ground_ids"] == [] for row in matched))
            else:
                self.assertTrue(all(row["ground_ids"] == ["G_marker"] for row in matched))
        self.assertEqual(file_hash(local_path), local_hash)
        self.assertTrue((output / "paper.ground.bindings.numeric.json").is_file())
        self.assertTrue((output / "paper.ground.spans.numeric.json").is_file())
        audit = load(output / "paper.ground.compact.audit.json")
        self.assertEqual(audit["source_sha256"], file_hash(ground_path))
        with native.module(SKILLS, "03a-ground", "compact.py") as compact:
            bindings, spans = compact.validate_directory(ground_path, output)
        self.assertEqual(bindings[claim_ids[ROOT_CLAIM]], ["G_marker"])
        self.assertTrue(spans[claim_ids[CAPTION_CLAIM]]["local"])


if __name__ == "__main__":
    unittest.main()
