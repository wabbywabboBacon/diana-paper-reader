import copy
import importlib.util
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from current.pipeline import links, reading, run_scope
from current.pipeline.common import write, file_hash
from current.pipeline.tests.test_links import fixture as links_fixture
from current.pipeline.tests.test_reading import fixture as reading_fixture


def review(nodes, edges):
    return {"version": "1.0.0", "cards": [n["id"] for n in nodes], "links": [
        {"link_id": e["id"], "disposition": "order", "basis": "Source-supported prerequisite.",
         "source_refs": e.get("source_refs", ["P1"])} for e in edges]}


class IntegrationTests(unittest.TestCase):
    def test_fresh_links_require_complete_rank_review(self):
        draft, inputs = links_fixture()
        with self.assertRaisesRegex(ValueError, "rank_review"):
            links.compile_stage(draft, inputs, require_rank_review=True)
        draft["structure"]["rank_review"] = review(draft["nodes"], draft["links"])
        draft["structure"]["logical_order"] = []
        result = links.compile_stage(draft, inputs, require_rank_review=True)
        structure = result["paper.structure.json"]
        self.assertEqual(len(structure["rank_accounting"]["cards"]), 3)
        self.assertEqual(structure["logical_order"][0]["link_id"], "produce")
        draft["structure"]["rank_review"]["cards"].pop()
        with self.assertRaisesRegex(ValueError, "missing"):
            links.compile_stage(draft, inputs, require_rank_review=True)

    def test_method_output_boundary_is_exact_and_scope_specific(self):
        draft, inputs = links_fixture()
        draft["nodes"] = draft["nodes"][:2]
        draft["links"] = []
        draft["structure"]["view_blocks"] = draft["structure"]["view_blocks"][:1]
        draft["structure"]["logical_order"] = []
        inputs["claims"]["claims"] = inputs["claims"]["claims"][:2]
        inputs["semantic"]["blocks"] = inputs["semantic"]["blocks"][:1]
        inputs["scope"] = {"mode": "methods", "selected_claim_ids": ["C1", "C2"],
                           "blocks": {"P1": 1, "P2": 0, "P3": 1}, "scope_sha256": "fixture"}
        draft["scope_boundaries"] = [{"node_id": "method", "kind": "method_output",
                                      "output": "Measured sample value", "basis": "The requested workflow ends here.",
                                      "claim_ids": ["C1"]}]
        graph = links.compile_stage(draft, inputs)["paper.links.json"]
        self.assertEqual(graph["scope_boundaries"][0]["source_refs"], ["P1", "P3"])
        inputs["scope"]["mode"] = "full"
        with self.assertRaisesRegex(ValueError, "Only a methods"):
            links.compile_stage(draft, inputs)

    def test_boundary_paths_do_not_invent_findings_or_hide_missing_work(self):
        p = Path(__file__).parents[2] / "skills/diana-paper-links/scripts/validate_links.py"
        spec = importlib.util.spec_from_file_location("polish_link_validator", p)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        nodes = {x: {"role": "method", "performed": True, "claim_ids": ["C1"]} for x in ("M1", "M2", "M3")}
        graph = {"scope_boundaries": [{"node_id": "M2", "kind": "method_output", "output": "Clean signal",
                                       "basis": "Workflow ends at its output", "claim_ids": ["C1"], "source_refs": ["P1"]}]}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "source.json", {"blocks": [{"id": "P1"}]})
            sha = file_hash(root / "source.json")
            graph["inputs"] = {"source": {"path": "source.json", "sha256": sha}}
            declaration = {"format": run_scope.FORMAT, "mode": "methods", "goal": "Obtain clean signal",
                           "blocks": {"P1": 1}, "source_sha256": sha}
            graph["run_scope"] = {**run_scope.context(declaration), "selected_claim_ids": ["C1"]}
            errors = []
            paths = module._scoped_method_paths(graph, nodes, {"C1"}, {"P1"}, {"M1": [("M2", "E1")]}, errors.append, root)
            self.assertEqual(errors, [])
            self.assertEqual(paths["M1"]["node_ids"], ["M1", "M2"])
            self.assertNotIn("M3", paths)
            self.assertEqual(paths["M2"]["edge_ids"], [])
            declaration["mode"] = "results"
            graph["run_scope"] = {**run_scope.context(declaration), "selected_claim_ids": ["C1"]}
            self.assertFalse(module._scoped_method_paths(graph, nodes, {"C1"}, {"P1"}, {}, errors.append, root))
            self.assertTrue(errors)

    def test_reading_inherits_rank_review_without_reauthoring_all_links(self):
        draft, inputs, _ = reading_fixture()
        with self.assertRaisesRegex(ValueError, "missing"):
            reading.compile_stage(draft, inputs, require_rank_review=True)
        inputs["structure"]["rank_review"] = review(inputs["links"]["nodes"], inputs["links"]["links"])
        result = reading.compile_stage(draft, inputs, require_rank_review=True)["paper.reading.json"]
        self.assertEqual(len(result["rank_accounting"]["cards"]), len(result["cards"]))
        self.assertEqual({r["link_id"] for r in result["rank_review"]["links"]}, {e["id"] for e in result["links"]})


if __name__ == "__main__":
    unittest.main()
