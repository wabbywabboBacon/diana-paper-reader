"""Diana v2 contracts with the same synthetic inputs as the legacy compiler tests."""
import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from current.pipeline import grammar, links, reading, semantic, runtime
from current.pipeline.tests.test_links import fixture as graph_fixture
from current.pipeline.tests.test_reading import fixture as reading_fixture
from current.pipeline.tests.test_semantic import fixture as statement_fixture


def prepared():
    draft, inputs, _ = reading_fixture()
    for doc in (draft, inputs["semantic"], inputs["links"]):
        doc["diana_version"] = 2
    types = {
        "F1": {"type": "method", "a": "sample", "op": "measure"},
        "F2": {"type": "method", "a": "sample", "op": "calibrate"},
        "F3": {"type": "finding", "a": "sample", "op": "pos", "b": "signal", "qual": "ns"},
    }
    for p in inputs["semantic"]["blocks"]:
        for n in p["nodes"]:
            if n["kind"] == "F":
                n["v2"] = types[n["id"]]
    for edge, role in zip(inputs["links"]["links"], ("output", "next")):
        edge["v2"] = {"type": "Process", "role": role, "reason": edge["basis"]}
    for face in draft["cards"].values():
        del face["semantic_front"]
    return draft, inputs


class GrammarTests(unittest.TestCase):
    def test_custom_verbs_have_one_declared_base_form(self):
        for verb in ("may reflect", "perhaps", "can", "could perhaps be interpreted as reflecting",
                     "depend on", "depends on", "predict", "greater than", "equals", "measured",
                     "correlate with", "reflects", "selects", "Inspect", "rewire  with", "rewire the"):
            with self.subTest(verb=verb), self.assertRaisesRegex(ValueError, "verbs"):
                grammar.validate_verbs({verb: "A test example."})
        for record in (None, [], {"assess": ""}, {"assess": 1}):
            with self.subTest(record=record), self.assertRaises(ValueError):
                grammar.validate_verbs(record)
        for op in ("assess", "cross", "express", "scale with", "encode", "synchronize with"):
            grammar.validate_statement({"type": "method", "a": "sample", "op": op},
                                       "custom", {op: "A short example."})
        self.assertEqual(json.loads(json.dumps(grammar.vocabulary()))["symbols"], grammar.SYMBOLS)

    def test_grouped_semantic_refs_must_name_frames(self):
        draft, inputs, records = statement_fixture()
        draft["diana_version"] = 2
        frames = [n for n in draft["blocks"][0]["nodes"] if n["kind"] == "F"]
        key = draft["blocks"][0]["block_id"]
        frames[0]["v2"] = {"type": "finding", "a": "Signal", "op": "up"}
        group = {"expr": {"a": "Signal", "op": "up"}, "refs": [[key, frames[0]["id"]]]}
        frames[1]["v2"] = {"type": "interpretation", "a": "Stimulus", "op": "explain", "b": group}
        semantic.compile_stage(draft, inputs, records)
        group["refs"] = [[key, "unknown"]]
        with self.assertRaisesRegex(ValueError, "Unknown grouped"):
            semantic.compile_stage(draft, inputs, records)

    def test_yes_no_and_open_questions_and_operator_scope(self):
        q = {"type": "question", "condition": "", "rows": [{"a": "Anatomy", "op": "predicts", "b": "activity"}]}
        self.assertEqual(grammar.front_text(q), "Anatomy —predict?→ activity")
        q["rows"][0]["b"] = "?"
        self.assertEqual(grammar.front_text(q), "Anatomy —predict→ ?")
        row = {"type": "interpretation", "a": {"items": ["Density", "variance"], "qual": "alone"},
               "op": "explain", "negated": True, "strength": "cannot",
               "b": {"expr": {"a": "Volume", "op": "association", "b": "trait", "qual": "ns"}}}
        grammar.validate_statement(row, "paired")
        front = {"type": row["type"], "condition": "", "rows": [row]}
        self.assertEqual(grammar.front_text(front), "[Density & variance] alone —✕ explain→ [Volume ↔ trait · ns]")
        for bad in ({"negated": "yes"}, {"strength": True}, {"a": {"items": ["X"]}},
                    {"a": {"items": ["x", ""]}}, {"b": {"expr": {"a": "A", "op": "may reflect"}}},
                    {"b": {"expr": {"a": "A", "op": "gt"}}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                grammar.validate_statement({**row, **bad}, "bad")

    def test_two_visible_levels_and_full_detail(self):
        deep = {"expr": {"a": "C", "op": "corr", "b": "D"}}
        middle = {"expr": {"a": "B", "op": "affects", "b": deep}}
        st = {"a": "A", "op": "explain", "b": middle, "type": "finding"}
        frames = {("B", "F"): {"v2": st}}
        def project():
            return grammar.project_front({}, frames, list(frames), "nested")
        self.assertEqual(grammar.front_text(project()), "A —explain→ [B —affect→ [C ↔ D]]")
        st["b"] = {"expr": {"a": "group", "op": "require", "b": middle}}
        with self.assertRaisesRegex(ValueError, "short label"):
            project()
        deep["label"] = "association"
        self.assertIn("[association]", grammar.front_text(project()))
        self.assertIn("[C ↔ D]", grammar.front_text(project(), full=True))

    def test_custom_clause_detail_scope_and_new_map_gate(self):
        draft, inputs = prepared()
        draft["details"][1].pop("expression")
        inputs["semantic"]["verbs"] = {"encode": "The signal encodes size."}
        statement = inputs["semantic"]["blocks"][1]["nodes"][2]["v2"]
        statement.update(op="encode", negated=True, strength="did not",
                         b={"expr": {"a": "size", "op": "up"}, "refs": [["P1", "F2"]]})
        data = reading.compile_stage(draft, inputs)["paper.reading.json"]
        self.assertEqual(data["verbs"], inputs["semantic"]["verbs"])
        self.assertEqual(data["statement_grammar"], 2)
        grammar.validate_map(data, strict=True)
        row = data["cards"][1]["v2"]["rows"][0]
        self.assertTrue(row["negated"])
        self.assertEqual(row["strength"], "did not")
        row["b"]["refs"][0][1] = "missing"
        with self.assertRaisesRegex(ValueError, "Unknown grouped"):
            grammar.validate_map(data)
        row["b"]["refs"][0][1] = "F2"
        detail = next(r for r in grammar._detail_rows(data["cards"][1]["details"]) if "v2" in r)
        self.assertEqual(detail["v2"], statement)
        detail["v2"]["op"] = "may encode"
        with self.assertRaisesRegex(ValueError, "undeclared"):
            grammar.validate_map(data)
        detail["v2"] = statement
        del data["verbs"]
        with self.assertRaisesRegex(ValueError, "undeclared"):
            grammar.validate_map(data)

    def test_revised_front_preserves_polarity_and_rejects_prose(self):
        draft, inputs = prepared()
        target = draft["cards"]["R1"]
        target["v2_basis"] = "Reviewed phrasing."
        row = {"a": "sample", "op": "pos", "b": "signal", "refs": [["P2", "F3"]], "negated": True}
        target["v2"] = {"type": "finding", "condition": "", "rows": [row]}
        with self.assertRaisesRegex(ValueError, "polarity"):
            reading.compile_stage(draft, inputs)
        row["op"] = "may reflect"
        with self.assertRaisesRegex(ValueError, "undeclared"):
            reading.compile_stage(draft, inputs)

    def test_rc1_export_is_readable_but_cannot_pass_strict_audit(self):
        data = reading.compile_stage(*prepared())["paper.reading.json"]
        data["cards"][0]["v2"]["rows"][0]["op"] = "might reflect"
        with self.assertRaisesRegex(ValueError, "undeclared"):
            grammar.validate_map(data)
        del data["statement_grammar"]
        with self.assertRaisesRegex(ValueError, "statement_grammar"):
            grammar.validate_map(data)
        del data["verbs"]
        grammar.validate_map(data)
        with self.assertRaisesRegex(ValueError, "statement_grammar"):
            grammar.validate_map(data, strict=True)

    def test_new_runs_and_legacy_maps(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(runtime.init(tmp)["diana_version"], 2)
        old = reading.compile_stage(*reading_fixture())["paper.reading.json"]
        self.assertNotIn("diana_version", old)
        with self.assertRaisesRegex(ValueError, "diana_version"):
            grammar.validate_map(old)

    def test_full_local_coverage(self):
        draft, inputs, records = statement_fixture()
        draft["diana_version"] = 2
        frames = [n for n in draft["blocks"][0]["nodes"] if n["kind"] == "F"]
        frames[0]["v2"] = {"type": "finding", "a": "Signal A", "op": "subtract", "b": "Signal B"}
        with self.assertRaisesRegex(ValueError, "F_replication"):
            semantic.compile_stage(draft, inputs, records)
        frames[1]["v2"] = {"type": "finding", "a": "Follow-up", "op": "replicate", "b": "difference"}
        with self.assertRaisesRegex(ValueError, "undeclared"):
            semantic.compile_stage(draft, inputs, records)
        draft["verbs"] = {"replicate": "Follow-up replicates the difference."}
        result = semantic.compile_stage(draft, inputs, records)["paper.semantic.json"]
        self.assertEqual(result["diana_version"], 2)
        self.assertEqual(result["statement_grammar"], 2)
        self.assertEqual(result["verbs"], draft["verbs"])
        self.assertEqual(semantic.compile_stage(result, inputs, records)["paper.semantic.json"], result)

    def test_questions_and_types(self):
        for data in [
            {"type": "finding", "a": "Temperature", "op": "equals", "b": "?"},
            {"type": "finding", "a": "Temperature", "op": "gt"},
            {"type": "finding", "a": "Temperature", "op": "higher than", "b": "baseline"},
            {"type": "unknown", "a": "Temperature", "op": "up"},
        ]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                grammar.validate_statement(data, "F1")
        grammar.validate_statement({"type": "question", "a": "Temperature", "op": "approx", "b": "?"}, "F1")
        grammar.validate_statement({"type": "method", "a": "Edges", "op": "rewire"}, "F2",
                                   {"rewire": "Rewire the network edges."})

    def test_04_scope_and_roles(self):
        draft, inputs = graph_fixture()
        draft["diana_version"] = 2
        with self.assertRaisesRegex(ValueError, "differs"):
            links.compile_stage(draft, inputs)
        inputs["semantic"]["diana_version"] = 2
        for block in inputs["semantic"]["blocks"]:
            for frame in block.get("nodes", block.get("frames", [])):
                frame["v2"] = {"type": "method", "a": "sample", "op": "calibrate"}
        edge = draft["links"][0]
        edge["v2"] = {"type": "Process"}
        with self.assertRaisesRegex(ValueError, "input/output/next"):
            links.compile_stage(draft, inputs)
        edge["v2"]["role"] = "output"
        result = links.compile_stage(draft, inputs)["paper.links.json"]
        self.assertEqual(result["links"][0]["v2"]["reason"], edge["basis"])
        self.assertNotIn("reason", edge["v2"])
        edge["v2"] = {"type": "Reference", "role": "answer"}
        with self.assertRaisesRegex(ValueError, "cannot set rank"):
            links.compile_stage(draft, inputs)

    def test_projection_evidence_and_cli(self):
        draft, inputs = prepared()
        original = copy.deepcopy((draft, inputs))
        result = reading.compile_stage(draft, inputs)
        self.assertEqual((draft, inputs), original)
        self.assertEqual(result, reading.compile_stage(draft, inputs))
        data = result["paper.reading.json"]
        counts = grammar.validate_map(data)
        self.assertEqual(counts, {"cards": 2, "rows": 2, "links": 1, "Process": 1})
        self.assertEqual(data["cards"][1]["v2"]["rows"][0]["refs"], [["P2", "F3"]])
        self.assertEqual(data["cards"][1]["semantic_front"], "sample ↔ signal [+]\nns")
        with tempfile.TemporaryDirectory() as tmp:
            import sys
            path = Path(tmp) / "map.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            command = [sys.executable, grammar.__file__, str(path)]
            self.assertEqual(json.loads(subprocess.check_output(command)), counts)
            data["cards"][1]["v2"]["rows"][0]["refs"] = [["P1", "F2"]]
            path.write_text(json.dumps(data), encoding="utf-8")
            bad = subprocess.run(command, capture_output=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn(b"unowned", bad.stderr)

    def test_05_cannot_lose_science(self):
        draft, inputs = prepared()
        target = draft["cards"]["R1"]
        target["v2"] = {"type": "interpretation", "condition": "", "rows": [
            {"a": "sample", "op": "pos", "b": "signal", "refs": [["P2", "F3"]]}]}
        with self.assertRaisesRegex(ValueError, "coverage mismatch"):
            reading.compile_stage(draft, inputs)
        target["v2"]["type"] = "finding"
        target["v2"]["rows"][0]["op"] = "neg"
        target["v2_basis"] = "Reviewed"
        with self.assertRaisesRegex(ValueError, "operation differs"):
            reading.compile_stage(draft, inputs)
        del target["v2"]
        del inputs["links"]["links"][0]["v2"]
        with self.assertRaisesRegex(ValueError, "invalid v2 link"):
            reading.compile_stage(draft, inputs)

    def test_multirow_scoping_and_type_split(self):
        a = {"type": "finding", "a": "responsiveness", "op": "down", "qual": "sig:***", "condition": "after treatment"}
        b = {"type": "finding", "a": "change", "op": "neg", "b": "volume"}
        frames = {("P", "F1"): {"v2": a}, ("P", "F2"): {"v2": b}}
        front = grammar.project_front({}, frames, list(frames), "result")
        self.assertEqual(front["condition"], "")
        self.assertEqual([r["qual"] for r in front["rows"]], ["after treatment · sig:***", ""])
        b["condition"] = a["condition"]
        self.assertEqual(grammar.project_front({}, frames, list(frames), "result")["condition"], a["condition"])
        b["type"] = "interpretation"
        with self.assertRaisesRegex(ValueError, "mixed statement types"):
            grammar.project_front({}, frames, list(frames), "result")
