import copy
import json
import tempfile
import unittest
from pathlib import Path

from current.pipeline.common import digest, encoded
from current.pipeline.links import compile_stage, validate_graph


def fixture():
    source = {"blocks": [{"id": "P1"}, {"id": "P2"}, {"id": "P3"}]}
    claims = {"claims": [
        {"id": "C1", "evidence": [{"block_id": "P1"}, {"block_id": "P3"}]},
        {"id": "C2", "evidence": [{"block_id": "P1"}]},
        {"id": "C3", "evidence": [{"block_id": "P2"}]},
    ]}
    semantic = {"format": "diana.semantic-groups.local-semantic-collection", "blocks": [
        {"block_id": "P1", "claims": [{"id": "C1"}, {"id": "C2"}], "nodes": [
            {"id": "F1", "kind": "F", "claim_ids": ["C1"]},
            {"id": "F2", "kind": "F", "claim_ids": ["C2"]},
        ]},
        {"block_id": "P2", "claims": [{"id": "C3"}],
         "frames": [{"id": "F1", "claim_ids": ["C3"]}]},
    ]}
    draft = {
        "nodes": [
            {"id": "method_group", "label": "Measurements", "part": "methods", "role": "group",
             "children": ["method"], "arrangement": "sequence", "performed": False},
            {"id": "method", "label": "Measure the sample", "part": "methods", "role": "method",
             "performed": True, "semantic_refs": [["P1", "F1"], ["P1", "F2"]]},
            {"id": "finding", "label": "Report the measurement", "part": "results", "role": "finding",
             "performed": False, "semantic_refs": [["P2", "F1"]]},
        ],
        "aliases": [{"from": "retired", "to": "method", "reason": "Same procedure", "claim_ids": ["C2"]}],
        "ownership_changes": [{"action": "merge", "from": "retired", "to": "method",
                               "reason": "The repeated description gives the same procedure."}],
        "links": [
            {"id": "produce", "source": "method", "target": "finding", "kind": "study",
             "direction": "directed", "coverage": "produces", "relation": "reports",
             "basis": "The report gives the measured value from the specified procedure.",
             "source_semantic_refs": [["P1", "F1"]], "target_semantic_refs": [["P2", "F1"]],
             "evidence_semantic_refs": [["P2", "F1"], ["P1", "F1"]]},
        ],
        "review": {"status": "candidate_pending_primary_review", "scope": "Synthetic fixture"},
        "structure": {
            "view_blocks": [
                {"id": "methods", "label": "Measure", "purpose": "Obtain the sample value",
                 "part": "methods", "order": 0, "roots": ["method_group"],
                 "members": ["method_group", "method"]},
                {"id": "results", "label": "Report", "purpose": "Give the resulting value",
                 "part": "results", "order": 1, "roots": ["finding"], "members": ["finding"]},
            ],
            "logical_order": [
                {"source": "method", "target": "finding", "basis": "Obtain the value before reporting it.",
                 "claim_ids": ["C3"], "link_id": "produce"},
            ],
            "order_review": [{"link_id": "produce", "use_for_rank": True}],
        },
    }
    return draft, {"source": source, "claims": claims, "semantic": semantic}


class CompileLinksTests(unittest.TestCase):
    def test_branch_question_requires_real_evidence(self):
        draft, inputs = fixture()
        cue = {"question": "Which measurements vary?", "source_refs": ["P2"]}
        draft["nodes"][-1]["motivation"] = cue
        graph = compile_stage(draft, inputs)["paper.links.json"]
        self.assertEqual(graph["nodes"][-1]["motivation"], cue)
        cue["source_refs"] = ["not-a-source"]
        with self.assertRaisesRegex(ValueError, "passage"):
            compile_stage(draft, inputs)

    def setUp(self):
        self.draft, self.inputs = fixture()

    def compile(self):
        return compile_stage(self.draft, self.inputs)

    def test_exact_scopes_and_evidence_expand_without_mutation(self):
        draft, inputs = copy.deepcopy((self.draft, self.inputs))
        outputs = self.compile()
        graph = outputs["paper.links.json"]
        struct = outputs["paper.structure.json"]
        self.assertEqual(graph["version"], "0.3.0")
        self.assertEqual(graph["roots"], {"background": [], "methods": ["method_group"],
                                         "results": ["finding"], "discussion": []})
        method = graph["nodes"][1]
        self.assertEqual(method["claim_ids"], ["C1", "C2"])
        self.assertEqual(method["source_refs"], ["P1", "P3"])
        link, = graph["links"]
        self.assertEqual(link["claim_ids"], ["C3", "C1"])
        self.assertEqual(link["source_refs"], ["P2", "P1", "P3"])
        self.assertEqual(link["source_semantic_refs"], [["P1", "F1"]])
        self.assertEqual(link["target_semantic_refs"], [["P2", "F1"]])
        self.assertNotIn("evidence_semantic_refs", link)
        self.assertEqual(graph["aliases"], draft["aliases"])
        self.assertEqual(graph["ownership_changes"], draft["ownership_changes"])
        self.assertEqual(graph["review"], draft["review"])
        self.assertEqual(struct["source_graph_sha256"], digest(graph))
        self.assertEqual(struct["navigation"], {"version": "1.0.0"})
        self.assertEqual(struct["view_blocks"][0]["source_refs"], ["P1", "P3"])
        self.assertEqual(struct["logical_order"][0]["source_refs"], ["P2"])
        self.assertEqual(struct["order_review"], draft["structure"]["order_review"])
        self.assertEqual((self.draft, self.inputs), (draft, inputs))
        self.assertEqual(encoded(outputs), encoded(self.compile()))

    def test_existing_validator_runs_with_bound_graph_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            packets = root / "packets"
            packets.mkdir()
            for semantic in self.inputs["semantic"]["blocks"]:
                pid = semantic["block_id"]
                blocks = [pid, "P3"] if pid == "P1" else [pid]
                packet = {"block_id": pid, "blocks": blocks, "claims": semantic["claims"]}
                (packets / f"{pid}.json").write_bytes(encoded(packet))
            source = self.inputs["source"]
            path = root / "source.json"
            path.write_bytes(encoded(source))
            records = {"source": {"path": "source.json", "sha256": digest(source)}}
            graph = compile_stage(self.draft, self.inputs, records)["paper.links.json"]
            report = validate_graph(graph, self.inputs["semantic"], packets, root)
            self.assertEqual(graph["inputs"], records)
            self.assertEqual(report["status"], "PASS", json.dumps(report))
            self.assertEqual(report["performed_method_paths"]["method"]["edge_ids"], ["produce"])
            path.write_text("changed", encoding="utf-8")
            report = validate_graph(graph, self.inputs["semantic"], packets, root)
            self.assertIn("input hash mismatch: source.json", report["errors"])

    def test_rejects_incomplete_or_invalid_scientific_declarations(self):
        cases = [
            (lambda draft: draft["nodes"][0].pop("arrangement"), "explicit arrangement"),
            (lambda draft: draft["nodes"][1]["semantic_refs"].pop(), "claims without a canonical home"),
            (lambda draft: draft["nodes"][0]["children"].append("finding"), "crosses parts"),
            (lambda draft: draft["links"][0].update(source="retired"), "unknown canonical IDs"),
            (lambda draft: draft["links"][0].update(source_semantic_refs=[]), "owned by endpoint"),
            (lambda draft: draft["links"][0].update(source_semantic_refs=[["P2", "F1"]]), "owned by endpoint"),
            (lambda draft: draft["links"][0].update(source_semantic_refs=[["P1", "UNKNOWN"]]),
             "unknown qualified frame"),
            (lambda draft: draft["links"][0].pop("coverage"), "explicit coverage marker"),
            (lambda draft: draft["links"][0].pop("evidence_semantic_refs"), "select claim or frame evidence"),
            (lambda draft: draft["aliases"][0].update(claim_ids=["C3"]), "retain all alias claim evidence"),
        ]
        for edit, error in cases:
            with self.subTest(error=error):
                draft = copy.deepcopy(self.draft)
                edit(draft)
                with self.assertRaisesRegex(ValueError, error):
                    compile_stage(draft, self.inputs)

    def test_unordered_scientific_return_keeps_its_exact_endpoints(self):
        link = self.draft["links"][0]
        self.draft["links"].append({
            **link, "id": "return", "source": "finding", "target": "method", "coverage": None,
            "kind": "reasoning", "relation": "evaluates", "basis": "The report evaluates the procedure.",
            "source_semantic_refs": [["P2", "F1"]], "target_semantic_refs": [["P1", "F1"]],
        })
        result = self.compile()
        self.assertEqual(len(result["paper.links.json"]["links"]), 2)
        self.assertEqual(len(result["paper.structure.json"]["logical_order"]), 1)
        self.draft["structure"]["logical_order"].append({
            "source": "finding", "target": "method", "basis": "Return",
            "source_refs": ["P2"], "link_id": "return",
        })
        with self.assertRaisesRegex(ValueError, "reverses part order"):
            self.compile()

    def test_rejects_order_that_cycles_after_projection_to_blocks(self):
        structure = self.draft["structure"]
        self.draft["nodes"].append({"id": "separate", "label": "Separate method",
                                    "part": "methods", "role": "method", "performed": False})
        structure["view_blocks"].append({
            "id": "separate_block", "label": "Separate", "purpose": "Separate operation",
            "part": "methods", "order": 0, "roots": ["separate"], "members": ["separate"],
        })
        structure["logical_order"].extend([
            {"source": "method_group", "target": "separate", "basis": "First", "source_refs": ["P1"]},
            {"source": "separate", "target": "method", "basis": "Next", "source_refs": ["P1"]},
        ])
        with self.assertRaisesRegex(ValueError, "projected block precedence cycle"):
            self.compile()

    def test_rejects_missing_or_duplicate_block_membership(self):
        members = self.draft["structure"]["view_blocks"][0]["members"]
        members.remove("method")
        with self.assertRaisesRegex(ValueError, "missing block membership"):
            self.compile()
        members.extend(["method", "method"])
        with self.assertRaisesRegex(ValueError, "duplicate IDs"):
            self.compile()


if __name__ == "__main__":
    unittest.main()
