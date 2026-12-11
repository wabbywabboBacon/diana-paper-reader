import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from current.pipeline import runtime
from current.pipeline.common import corrected, digest, file_hash, load, lookup, span, write


class ExactEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.draft = {"blocks": [
            {"block_id": "P1", "nodes": [{"id": "F1", "label": "original", "basis": "A"}]},
            {"block_id": "P2", "nodes": [{"id": "F1", "label": "F99", "basis": "B"}]},
        ], "links": [{"id": "L1", "source_semantic_refs": [["P2", "F1"]], "basis": "F99"}]}
        self.base = digest(self.draft)

    def correction(self, *edits, base=None):
        return {"base_sha256": self.base if base is None else base,
                "effect": "meaning", "edits": list(edits)}

    def test_lookup_matches_ids_and_qualified_refs_independently_of_text(self):
        self.assertEqual(lookup(self.draft, "F99"), [])
        results = lookup(self.draft, "P2:F1")
        self.assertIn("P2:F1", [item["qualified_id"] for item in results])
        self.assertIn("L1", [item["qualified_id"] for item in results])
        self.assertNotIn("P1:F1", [item["qualified_id"] for item in results])

    def test_lookup_does_not_fabricate_qualification_for_two_claim_ids(self):
        self.draft["links"][0]["claim_ids"] = ["C1", "C2"]
        self.assertEqual([item["qualified_id"] for item in lookup(self.draft, "C1")], ["L1"])
        self.assertEqual(lookup(self.draft, "C1:C2"), [])

    def test_repeated_exact_text_requires_an_occurrence(self):
        source = "β was measured. Then β was measured again."
        selection = "β was measured"
        with self.assertRaisesRegex(ValueError, "ambiguous selection: 2 matches"):
            span(source, selection)
        start = source.rindex(selection)
        expected = {"start": start, "end": start + len(selection), "text": selection, "occurrence": 2}
        self.assertEqual(span(source, selection, 2), expected)
        with self.assertRaisesRegex(ValueError, "outside the exact match"):
            span(source, selection, 3)
        with self.assertRaisesRegex(ValueError, "does not occur"):
            span(source, "β Was measured")

    def test_correction_needs_a_fresh_base_and_an_exact_record_identity(self):
        edit = {"record_id": "F1", "set": {"label": "corrected"}}
        with self.assertRaisesRegex(ValueError, "stale correction"):
            corrected(self.draft, self.correction(edit, base="0" * 64), self.base)
        with self.assertRaisesRegex(ValueError, "found 2"):
            corrected(self.draft, self.correction(edit), self.base)
        before = copy.deepcopy(self.draft)
        edit["record_id"] = "P2:F1"
        output, summary = corrected(self.draft, self.correction(edit), self.base)
        self.assertEqual(output["blocks"][0], before["blocks"][0])
        self.assertEqual(output["blocks"][1]["nodes"][0]["label"], "corrected")
        self.assertEqual(summary, {"effect": "meaning", "changed_ids": ["P2:F1"]})
        self.assertEqual(self.draft, before)

    def test_conflicting_edits_cannot_rewrite_a_field_twice(self):
        first = {"record_id": "P2:F1", "set": {"label": "corrected"}}
        same_target = ["blocks", 1, "nodes", 0]
        second = {"record_id": "F1", "record_path": same_target, "remove": ["label"]}
        with self.assertRaisesRegex(ValueError, "conflicting edits"):
            corrected(self.draft, self.correction(first, second), self.base)
        with self.assertRaisesRegex(ValueError, "identity changes"):
            corrected(self.draft, self.correction({"record_id": "P2:F1", "set": {"id": "F2"}}), self.base)


class RunLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "run"
        self.skills = self.base / "skills"
        skill = self.skills / runtime.STAGES["02"]
        self.rules = skill / "SKILL.md"
        scripts = skill / "scripts"
        scripts.mkdir(parents=True)
        self.rules.write_text("synthetic required procedure", encoding="utf-8")
        self.compiler = scripts / "diana_compact.py"
        self.compiler.write_text(
            "import json\n"
            "from pathlib import Path\n"
            "def prepare(source_path, destination, limit):\n"
            "    Path(destination).mkdir(parents=True)\n"
            "    (destination / 'manifest.json').write_text(json.dumps({'limit': limit}), encoding='utf-8')\n"
            "def integrate(source_path, output, drafts, paper_type, manifest):\n"
            "    read = lambda path: json.loads(Path(path).read_text(encoding='utf-8'))\n"
            "    payload = {'source': read(source_path), 'draft': read(drafts[0]), 'paper_type': paper_type,\n"
            "               'manifest': read(manifest) if manifest else None}\n"
            "    Path(output).write_text(json.dumps(payload), encoding='utf-8')\n",
            encoding="utf-8",
        )
        runtime.init(self.root)
        self.draft = self.base / "draft.json"
        write(self.draft, {"claims": [{"id": "C1", "label": "synthetic decision"}]})
        self.source_directory = self.root / "01" / "revisions" / "reviewable-source"
        self.source = self.source_directory / "paper.source.json"
        self.review = self.base / "review.json"

    def source_candidate(self, *, accept=False):
        write(self.source, {"blocks": [{"id": "P1", "text": "synthetic evidence"}]})
        source_draft = self.base / "source-draft.json"
        write(source_draft, {"review": "synthetic"})
        record = {
            "revision": self.source_directory.name,
            "directory": self.source_directory.relative_to(self.root).as_posix(),
            "inputs": {}, "authored": {"path": str(source_draft), "sha256": file_hash(source_draft)},
            "tool_sha256": runtime.tool_hash(self.skills, "01"), "rule_sha256": runtime.rule_hash(self.skills, "01"),
            "options": {}, "upstream": {},
            "artifacts": {self.source.name: file_hash(self.source)},
            "status": "review_required", "validation": {"status": "PASS"},
        }
        write(self.source_directory / "revision.json", record)
        state = runtime.state_at(self.root)
        state["stages"]["01"] = {"candidate": record["revision"]}
        write(self.root / "run.json", state)
        if accept:
            self.review_revision("01", record["revision"], raw_bundle_reviewed=True)

    def review_revision(self, stage, identifier, **extras):
        review = {"revision": identifier, "status": "accepted", "reviewer": "Synthetic reviewer",
                  "source_reviewed": True, "whole_stage_reviewed": True, **extras}
        write(self.review, review)
        return runtime.accept(self.root, stage, self.review, self.skills)

    def compile_claims(self, source=None, *, prepared=None, paper_type="research"):
        return runtime.compile_run(
            self.root, "02", {"source": self.source if source is None else source},
            self.draft, self.skills, prepared=prepared, paper_type=paper_type,
        )

    def test_snapshot_binds_original_bytes_and_detects_changed_snapshot(self):
        self.source_candidate()
        paths = {"source": self.source}
        first = runtime.input_records(self.root, paths)["source"]
        snapshot = self.root / first["path"]
        before = snapshot.read_bytes()
        write(self.source, {"blocks": [{"id": "P1", "text": "changed evidence"}]})
        second = runtime.input_records(self.root, paths)["source"]
        self.assertNotEqual(first["sha256"], second["sha256"])
        self.assertEqual(first["origin"], str(self.source))
        self.assertEqual(snapshot.read_bytes(), before)
        (self.root / second["path"]).write_text("tampered", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "immutable input snapshot changed"):
            runtime.input_records(self.root, paths)

    def test_prepared_adapter_and_accepted_candidate_keep_revision_hashes(self):
        self.source_candidate(accept=True)
        before = runtime.status(self.root, self.skills)
        self.assertEqual(before["02"]["status"], "not_started")
        prep = runtime.prepare(self.root, "02", {"source": self.source}, self.skills)
        self.assertEqual(runtime.status(self.root, self.skills)["02"]["status"], "prepared")
        candidate = self.compile_claims(prepared=Path(prep["work"]))
        self.assertEqual(candidate["status"], "review_required")
        path = self.root / candidate["directory"] / "paper.claims.json"
        self.assertEqual(load(path)["manifest"], {"limit": 12000})
        self.assertEqual(candidate["artifacts"]["paper.claims.json"], file_hash(path))
        self.assertEqual(load(path)["source"], load(self.source))
        with self.assertRaises(ValueError):
            self.review_revision("02", "unrelated-revision")
        result = self.review_revision("02", candidate["revision"])
        state = runtime.state_at(self.root)
        self.assertEqual(state["stages"]["02"]["accepted"], candidate["revision"])
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(runtime.status(self.root, self.skills)["02"]["status"], "accepted")

    def test_changed_rule_marks_previously_accepted_revision_stale(self):
        self.source_candidate(accept=True)
        candidate = self.compile_claims()
        self.review_revision("02", candidate["revision"])
        self.rules.write_text("changed rule", encoding="utf-8")
        info = runtime.status(self.root, self.skills)["02"]
        self.assertEqual(info["status"], "stale")
        self.assertTrue(info["needs_rebuild"])
        self.assertTrue(any("rule" in reason for reason in info["reasons"]))

    def test_changed_upstream_artifact_invalidates_downstream(self):
        self.source_candidate(accept=True)
        candidate = self.compile_claims()
        self.review_revision("02", candidate["revision"])
        write(self.source, {"blocks": [{"id": "P1", "text": "changed source"}]})
        report = runtime.status(self.root, self.skills)
        self.assertTrue(report["01"]["needs_rebuild"])
        self.assertTrue(report["02"]["needs_scientific_review"])
        self.assertEqual(report["02"]["status"], "stale")

    def test_pending_source_revision_prevents_stale_reuse(self):
        self.source_candidate(accept=True)
        candidate = self.compile_claims()
        self.review_revision("02", candidate["revision"])
        revised_directory = self.source_directory.parent / "new-source"
        revised_source = revised_directory / self.source.name
        write(revised_source, {"blocks": [{"id": "P1", "text": "revised synthetic evidence"}]})
        previous = load(self.source_directory / "revision.json")
        revised = {
            **previous, "revision": revised_directory.name, "status": "review_required",
            "directory": revised_directory.relative_to(self.root).as_posix(),
            "artifacts": {revised_source.name: file_hash(revised_source)},
        }
        revised.pop("acceptance_sha256", None)
        write(revised_directory / "revision.json", revised)
        state = runtime.state_at(self.root)
        state["stages"]["01"]["candidate"] = revised["revision"]
        write(self.root / "run.json", state)
        self.assertEqual(runtime.status(self.root, self.skills)["02"]["status"], "stale")
        write(self.draft, {"claims": [{"id": "C2", "label": "new synthetic decision"}]})
        with self.assertRaises(ValueError):
            self.compile_claims()

    def test_unreviewed_or_unbound_source_cannot_be_accepted_downstream(self):
        self.source_candidate()
        with self.assertRaises(ValueError):
            claim = self.compile_claims()
            self.review_revision("02", claim["revision"])
        state = runtime.state_at(self.root)
        self.assertFalse(state["stages"].get("02", {}).get("accepted"))
        self.review_revision("01", self.source_directory.name, raw_bundle_reviewed=True)
        other = self.base / "unbound-source.json"
        write(other, {"blocks": [{"id": "P1", "text": "unreviewed substitute"}]})
        with self.assertRaises(ValueError):
            claim = self.compile_claims(other)
            self.review_revision("02", claim["revision"])
        state = runtime.state_at(self.root)
        self.assertFalse(state["stages"].get("02", {}).get("accepted"))

    def test_accepted_review_record_is_bound_to_its_saved_hash(self):
        self.source_candidate(accept=True)
        candidate = self.compile_claims()
        self.review_revision("02", candidate["revision"])
        acceptance = self.root / candidate["directory"] / "acceptance.json"
        write(acceptance, {"revision": candidate["revision"], "status": "accepted", "reviewer": "Changed"})
        report = runtime.status(self.root, self.skills)["02"]
        self.assertNotEqual(report["status"], "accepted")
        self.assertTrue(report["needs_scientific_review"])

    def test_acceptance_cannot_be_rewritten_on_the_same_revision(self):
        self.source_candidate(accept=True)
        candidate = self.compile_claims()
        self.review_revision("02", candidate["revision"])
        acceptance = self.root / candidate["directory"] / "acceptance.json"
        first_hash = file_hash(acceptance)
        with self.assertRaises(ValueError):
            self.review_revision("02", candidate["revision"], reviewer="Different reviewer")
        self.assertEqual(file_hash(acceptance), first_hash)

    def test_options_and_prepared_manifest_are_bound_to_compiled_recipe(self):
        self.source_candidate(accept=True)
        prep = self.base / "prepared"
        manifest = prep / "manifest.json"
        write(manifest, {"limit": 11})
        with patch.object(runtime.native, "compile_native", wraps=runtime.native.compile_native) as run:
            first = self.compile_claims(prepared=prep)
        frozen = self.root / first["inputs"]["preparation_manifest"]["path"]
        self.assertEqual(run.call_args.kwargs["prepared"], frozen)
        self.assertEqual(file_hash(frozen), first["inputs"]["preparation_manifest"]["sha256"])
        second = self.compile_claims(prepared=prep, paper_type="review")
        self.assertNotEqual(first["revision"], second["revision"])
        write(manifest, {"limit": 22})
        third = self.compile_claims(prepared=prep, paper_type="review")
        self.assertNotEqual(second["revision"], third["revision"])
        recipe = load(self.root / "02" / "recipes" / (third["revision"] + ".json"))
        self.assertEqual(recipe["options"], {"paper_type": "review"})
        self.assertEqual(recipe["upstream"], {"01": self.source_directory.name})
        self.assertEqual(load(self.root / third["directory"] / "paper.claims.json")["manifest"], {"limit": 22})

    def test_failed_compile_retains_recipe_and_retries_without_overwriting_attempt(self):
        self.source_candidate(accept=True)
        with patch.object(runtime.native, "compile_native", side_effect=ValueError("synthetic failure")):
            with self.assertRaisesRegex(ValueError, "synthetic failure"):
                self.compile_claims()
        failure = runtime.resume(self.root, self.skills)["02"]
        self.assertEqual(failure["status"], "failed")
        self.assertIn("synthetic failure", failure["reasons"])
        resumed = runtime.resume(self.root, self.skills, execute=True, stage="02")["02"]
        self.assertEqual(resumed["status"], "review_required")
        self.assertEqual(resumed["revision"], failure["revision"])
        archive = self.root / "02" / "failed" / failure["revision"] / "failure.json"
        self.assertEqual(load(archive)["error"], "synthetic failure")

    def test_resume_publishes_completed_unpublished_build(self):
        self.source_candidate(accept=True)
        with patch.object(runtime, "_publish_candidate", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.compile_claims()
        self.assertEqual(runtime.resume(self.root, self.skills)["02"]["status"], "interrupted")
        with patch.object(runtime.native, "compile_native") as run:
            resumed = runtime.resume(self.root, self.skills, execute=True, stage="02")
        run.assert_not_called()
        self.assertEqual(resumed["02"]["status"], "review_required")

    def test_fresh_acceptance_requires_whole_stage_review(self):
        self.source_candidate(accept=True)
        revision = self.compile_claims()["revision"]
        with self.assertRaisesRegex(ValueError, "whole-stage review"):
            self.review_revision("02", revision, whole_stage_reviewed=False, reviewed_ids=["C1"])
        with self.assertRaisesRegex(ValueError, "reviewer"):
            self.review_revision("02", revision, reviewer=" ")
        self.assertIsNone(runtime.state_at(self.root)["stages"]["02"].get("accepted"))

    def test_exact_acceptance_can_repair_an_interrupted_pointer(self):
        self.source_candidate(accept=True)
        candidate = self.compile_claims()
        revision = candidate["revision"]
        with patch.object(runtime, "_publish_acceptance", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.review_revision("02", revision)
        self.assertEqual(runtime.status(self.root, self.skills)["02"]["status"], "acceptance_interrupted")
        with self.assertRaisesRegex(ValueError, "different acceptance evidence"):
            self.review_revision("02", revision, reviewer="Other reviewer")
        original = self.root / candidate["directory"] / "acceptance.json"
        initial_hash = file_hash(original)
        self.review_revision("02", revision)
        self.assertEqual(runtime.state_at(self.root)["stages"]["02"]["accepted"], revision)
        self.assertEqual(file_hash(original), initial_hash)

    def test_interrupted_approval_body_cannot_be_changed_before_commit(self):
        self.source_candidate(accept=True)
        candidate = self.compile_claims()
        revision = candidate["revision"]
        directory = self.root / candidate["directory"]
        original_write = runtime.write

        def stop_before_commit(path, value):
            if path == directory / "revision.json" and value.get("status") == "accepted":
                raise KeyboardInterrupt
            original_write(path, value)

        with patch.object(runtime, "write", side_effect=stop_before_commit):
            with self.assertRaises(KeyboardInterrupt):
                self.review_revision("02", revision)
        approval = directory / "acceptance.json"
        saved = load(approval)
        journal = load(directory / "revision.json")["pending_acceptance"]
        self.assertEqual(journal["approval_sha256"], file_hash(approval))
        write(approval, {**saved, "reviewer": "Edited reviewer"})
        with self.assertRaisesRegex(ValueError, "saved approval differs from the acceptance journal"):
            runtime.accept(self.root, "02", self.review, self.skills)
        self.assertIsNone(runtime.state_at(self.root)["stages"]["02"].get("accepted"))
        write(approval, saved)
        result = runtime.accept(self.root, "02", self.review, self.skills)
        self.assertEqual(result["acceptance_sha256"], journal["approval_sha256"])
        self.assertNotIn("pending_acceptance", result)

    def test_mechanical_rebuild_requires_explicit_identical_review_reuse(self):
        self.source_candidate(accept=True)
        previous = self.compile_claims()
        approved = self.review_revision("02", previous["revision"])
        with self.compiler.open("a", encoding="utf-8") as script:
            script.write("\n# mechanical change, same outputs\n")
        stale = runtime.status(self.root, self.skills)["02"]
        self.assertTrue(stale["needs_rebuild"])
        self.assertFalse(stale["needs_scientific_review"])
        candidate = self.compile_claims()
        stage = runtime.state_at(self.root)["stages"]["02"]
        self.assertEqual(stage["accepted"], previous["revision"])
        self.assertEqual(stage["candidate"], candidate["revision"])
        self.assertEqual(runtime.status(self.root, self.skills)["02"]["reuse_review_from"], previous["revision"])
        write(self.review, {"revision": candidate["revision"], "reviewer": "Reuse requester",
                            "reuse_review_from": previous["revision"]})
        original_write = runtime.write

        def stop_after_journal(path, value):
            if path.name == "acceptance.json":
                raise KeyboardInterrupt
            original_write(path, value)

        with patch.object(runtime, "write", side_effect=stop_after_journal):
            with self.assertRaises(KeyboardInterrupt):
                runtime.accept(self.root, "02", self.review, self.skills)
        self.assertEqual(runtime.status(self.root, self.skills)["02"]["status"], "acceptance_interrupted")
        result = runtime.accept(self.root, "02", self.review, self.skills)
        evidence = load(self.root / result["directory"] / "acceptance.json")
        self.assertEqual(evidence["reused_review_sha256"], approved["acceptance_sha256"])
        self.assertEqual(evidence["reviewer"], "Synthetic reviewer")
        self.assertEqual(evidence["reuse_requested_by"], "Reuse requester")

    def test_reuse_rejects_scientific_rule_change_even_with_identical_outputs(self):
        self.source_candidate(accept=True)
        previous = self.compile_claims()
        self.review_revision("02", previous["revision"])
        self.rules.write_text("new scientific rule", encoding="utf-8")
        candidate = self.compile_claims()
        self.assertEqual(candidate["artifacts"], previous["artifacts"])
        write(self.review, {"revision": candidate["revision"], "reviewer": "Reuse requester",
                            "reuse_review_from": previous["revision"]})
        with self.assertRaisesRegex(ValueError, "identical evidence, rules, and compiled outputs"):
            runtime.accept(self.root, "02", self.review, self.skills)

    def test_scoped_review_acceptance_binds_exact_plan_and_coverage(self):
        self.source_candidate(accept=True)
        write(self.draft, {'claims': [{'id': 'C1', 'label': 'first'}, {'id': 'C2', 'label': 'second'}]})
        previous = self.compile_claims()
        self.review_revision('02', previous['revision'])
        revised = self.base / 'revised.json'
        write(revised, {'claims': [{'id': 'C1', 'label': 'corrected'}, {'id': 'C2', 'label': 'second'}]})
        self.draft = revised
        current = self.compile_claims()
        plan = runtime.review_plan(self.root, '02', self.skills)
        self.assertEqual(plan['mode'], 'scoped')
        self.assertTrue(any(plan['units'][key]['id'] == 'C2' for key in plan['reusable']))
        scoped = {'base_revision': previous['revision'], 'plan_sha256': digest(plan),
                  'reviewed': [], 'source_scope_reviewed': True, 'missing_uses_reviewed': True}
        with self.assertRaisesRegex(ValueError, 'cover'):
            self.review_revision('02', current['revision'], scoped_review=scoped)
        scoped['reviewed'] = plan['review_required']
        accepted = self.review_revision('02', current['revision'], scoped_review=scoped)
        evidence = load(self.root / accepted['directory'] / 'acceptance.json')
        self.assertEqual(evidence['scoped_coverage']['plan_sha256'], digest(plan))
        self.assertEqual(evidence['base_acceptance_sha256'], plan['base_acceptance_sha256'])
        with self.compiler.open('a', encoding='utf-8') as script:
            script.write('\n# mechanical rebuild after scoped acceptance\n')
        rebuilt = self.compile_claims()
        write(self.review, {'revision': rebuilt['revision'], 'reviewer': 'Reuse reviewer',
                            'reuse_review_from': accepted['revision']})
        reused = runtime.accept(self.root, '02', self.review, self.skills)
        self.assertEqual(reused['status'], 'accepted')

    def test_scoped_review_rule_change_requires_full_review(self):
        self.source_candidate(accept=True)
        previous = self.compile_claims()
        self.review_revision('02', previous['revision'])
        self.rules.write_text('different review requirements', encoding='utf-8')
        self.compile_claims()
        plan = runtime.review_plan(self.root, '02', self.skills)
        self.assertEqual(plan['mode'], 'full')
        self.assertIn('review rules changed', plan['reasons'])

    def make_source_bundle(self):
        bundle = self.base / "final-source"
        source = bundle / "paper.source.json"
        write(source, {"blocks": [{"id": "P1"}]})
        pdf = self.base / "synthetic.pdf"
        pdf.write_bytes(b"synthetic raw input")
        manifest = {"input_pdf": str(pdf), "input_sha256": file_hash(pdf)}
        write(bundle / "bundle.json", manifest)
        audit_script = self.skills / runtime.STAGES["01"] / "scripts" / "source_review.py"
        audit_script.parent.mkdir(parents=True)
        audit_script.write_text(
            "def audit(directory, acceptance=False):\n"
            "    assert acceptance and (directory / 'paper.source.json').is_file()\n"
            "    return {'audit': 'PASS', 'audited': str(directory)}\n", encoding="utf-8",
        )
        return bundle, source, pdf, manifest

    def test_source_registration_audits_copied_bundle_before_publishing(self):
        bundle, source, pdf, manifest = self.make_source_bundle()
        record = runtime.register_source(self.root, bundle, self.skills)
        copied = self.root / record["directory"]
        self.assertEqual(Path(record["validation"]["native_audit"]["audited"]), copied)
        self.assertEqual(record["artifacts"]["paper.source.json"], file_hash(source))
        self.assertEqual(file_hash(self.root / record["inputs"]["pdf"]["path"]), manifest["input_sha256"])
        other = self.base / "changed-source"
        write(other / "paper.source.json", {"blocks": [{"id": "P2"}]})
        original_copy = runtime.shutil.copytree

        def change_copy(origin, destination, *args, **kwargs):
            original_copy(origin, destination, *args, **kwargs)
            if Path(origin) == other:
                write(Path(destination) / "paper.source.json", {"blocks": [{"id": "P3"}]})

        with patch.object(runtime.shutil, "copytree", side_effect=change_copy):
            with self.assertRaisesRegex(ValueError, "changed while taking its snapshot"):
                runtime.register_source(self.root, other, self.skills)
        self.assertEqual(runtime.state_at(self.root)["stages"]["01"]["candidate"], record["revision"])
        pdf.write_bytes(b"changed synthetic raw input")
        self.assertEqual(runtime.status(self.root, self.skills)["01"]["status"], "stale")

    def test_source_registration_recovers_audited_but_unpublished_candidate(self):
        bundle, source, _, _ = self.make_source_bundle()
        original_write = runtime.write

        def stop_before_publish(path, value):
            if path == self.root / "run.json":
                raise KeyboardInterrupt
            original_write(path, value)

        with patch.object(runtime, "write", side_effect=stop_before_publish):
            with self.assertRaises(KeyboardInterrupt):
                runtime.register_source(self.root, bundle, self.skills)
        self.assertEqual(runtime.status(self.root, self.skills)["01"]["status"], "not_started")
        revision, = (self.root / "01" / "revisions").iterdir()
        copied_source = revision / source.name
        saved_bytes = copied_source.read_bytes()
        write(copied_source, {"blocks": [{"id": "EDITED"}]})
        with self.assertRaisesRegex(ValueError, "no longer matches the audited bundle"):
            runtime.register_source(self.root, bundle, self.skills)
        copied_source.write_bytes(saved_bytes)
        with patch.object(runtime.native, "module", side_effect=AssertionError("audit should not repeat")):
            record = runtime.register_source(self.root, bundle, self.skills)
        self.assertEqual(record["revision"], revision.name)
        self.assertEqual(runtime.status(self.root, self.skills)["01"]["status"], "review_required")

    def test_ground_reuse_normalizes_only_verified_revision_relative_audit_paths(self):
        def fixture(revision):
            directory = self.root.resolve() / "03a-ground" / "revisions" / revision
            for name in runtime.GROUND_AUDIT_PATHS.values():
                write(directory / name, {"same": name})
            audit = {field: str(directory / name) for field, name in runtime.GROUND_AUDIT_PATHS.items()}
            audit.update(ground_count=1, output_sha256=file_hash(directory / "paper.ground.json"),
                         ground_provenance={"G1": {"subsumes": ["L1"]}})
            write(directory / runtime.GROUND_AUDIT, audit)
            record = {"directory": directory.relative_to(self.root).as_posix(), "rule_sha256": "same-rules",
                      "validation": {"status": "PASS"}, "inputs": {}, "options": {}, "status": "review_required",
                      "authored": {"sha256": file_hash(directory / "authored.json")},
                      "artifacts": {path.name: file_hash(path) for path in directory.iterdir()}}
            return directory, audit, record

        old, _, previous = fixture("old")
        new, audit, current = fixture("new")
        write(old / "acceptance.json", {"whole_stage_reviewed": True, "reviewer": "Prior"})
        previous.update(status="accepted", acceptance_sha256=file_hash(old / "acceptance.json"))
        accepted, normalized = runtime._review_reusable(self.root, "03a-ground", current, previous)
        self.assertEqual(accepted["reviewer"], "Prior")
        self.assertEqual(normalized, [f"{runtime.GROUND_AUDIT}#{field}" for field in runtime.GROUND_AUDIT_PATHS])
        self.assertIsNone(runtime._review_reusable(self.root, "02", current, previous))
        for change in ({"ground_provenance": {"G1": {"subsumes": ["L2"]}}},
                       {"ground_draft_json": audit["compact_draft_json"]},
                       {"output_sha256": "another-output-hash"}):
            with self.subTest(change=change):
                path = new / runtime.GROUND_AUDIT
                write(path, {**audit, **change})
                current["artifacts"][runtime.GROUND_AUDIT] = file_hash(path)
                self.assertIsNone(runtime._review_reusable(self.root, "03a-ground", current, previous))

    def test_stage04_requires_independent_source_first_review(self):
        review = {"revision": "synthetic", "status": "accepted", "reviewer": "Primary",
                  "source_reviewed": True, "whole_stage_reviewed": True}
        with self.assertRaisesRegex(ValueError, "source_first_independent_reviewed"):
            runtime._check_review("04", review, "synthetic", "PASS")
        review.update(source_first_independent_reviewed=True, independent_reviewer=" primary ")
        with self.assertRaisesRegex(ValueError, "different source-first independent reviewer"):
            runtime._check_review("04", review, "synthetic", "PASS")
        review["independent_reviewer"] = "Independent"
        runtime._check_review("04", review, "synthetic", "PASS")

    def test_stage05_runs_all_audits_and_hashes_final_sidecar(self):
        destination = self.base / "reading"
        reading = destination / "paper.reading.json"
        write(reading, {"format": "synthetic"})
        sidecar = self.base / "review-sidecar.json"
        write(sidecar, {"input_sha256": file_hash(reading)})
        calls = []

        def run_check(skills, script, *args):
            calls.append(script)
            if script == "audit-structure.mjs":
                status = "REVIEW_REQUIRED"
                if len(args) > 2:
                    self.assertEqual(args[2], "--review")
                    self.assertEqual(load(args[3])["input_sha256"], file_hash(args[0]))
                    status = "REVIEWED"
                write(args[1], {"status": status})
                return status
            return "PASS"

        with patch.object(runtime, "_reader_check", side_effect=run_check):
            checks = runtime.checked_outputs(self.root, "05", destination, {}, {}, self.skills)
            self.assertEqual(checks["structure_output"], "REVIEW_REQUIRED")
            with self.assertRaisesRegex(ValueError, "requires --structure-review"):
                runtime._review_structure(destination, None, self.skills)
            artifacts = runtime._review_structure(destination, sidecar, self.skills)
        self.assertEqual(calls, ["validate-reading.mjs", "audit-ranked.mjs",
                                 "audit-structure.mjs", "audit-structure.mjs"])
        self.assertEqual(artifacts[runtime.STRUCTURE_REVIEW], file_hash(sidecar))
        self.assertEqual(artifacts[runtime.STRUCTURE_AUDIT], file_hash(destination / runtime.STRUCTURE_AUDIT))


if __name__ == "__main__":
    unittest.main()
