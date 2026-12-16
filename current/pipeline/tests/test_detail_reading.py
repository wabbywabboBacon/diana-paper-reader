import unittest
from copy import deepcopy
from current.pipeline.tests.test_grammar import prepared
from current.pipeline.reading import compile_stage
from current.pipeline.detail_reading import _inherit_arrangements, inherited_headings
from current.pipeline.reading_polish import units


class AutomaticDetailsTests(unittest.TestCase):
    def setUp(self):
        self.draft, self.inputs = prepared()
        self.frame = self.inputs["semantic"]["blocks"][1]["nodes"][2]
        # The separate calibration statement needs its own selector.
        self.draft["details"] = [self.draft["details"][1]]

    def compile(self):
        return compile_stage(self.draft, self.inputs)

    def test_sparse_transfer_retains_all_exact_references_and_values(self):
        original = deepcopy((self.draft, self.inputs))
        output = self.compile()
        self.assertEqual(output, self.compile())
        self.assertEqual(original, (self.draft, self.inputs))
        first, second = output["paper.reading.json"]["cards"]
        # F1 is a step in a sequence. Its exact position adds information.
        self.assertNotIn("retained_front_refs", first)
        self.assertEqual(second["retained_front_refs"], [["P2", "F3"]])
        self.assertEqual(len(output["reading-evidence.json"]["front_retention"]), 1)
        self.assertEqual(first["details"][0]["arrangement"], "sequence")
        order = first["details"][0]["order"]
        self.assertEqual([next(iter(entry.values())).rsplit(":", 1)[1] for entry in order],
                         self.inputs["semantic"]["blocks"][0]["groups"][0]["children"])
        self.assertEqual(second["front_terms"][0]["ground_ids"], ["G1"])
        self.assertEqual(second["front_terms"][0]["local_refs"][0]["id"], "L1")
        row = second["details"][0]["rows"][0]
        self.assertEqual(row["v2"], self.frame["v2"])
        self.assertEqual(row["reading_groups"][0]["rows"][0]["value"], .42)

    def test_ranked_members_keep_their_position_and_bindings(self):
        group = self.inputs["semantic"]["blocks"][0]["groups"][0]
        for mode in ("sequence", "either", "simultaneous"):
            group["arrangement"] = mode
            card = self.compile()["paper.reading.json"]["cards"][0]
            self.assertNotIn("retained_front_refs", card)
            self.assertEqual(card["details"][0]["arrangement"], mode)
            step = card["details"][0]["children"][0]["rows"][0]
            self.assertEqual(step["terms"], card["front_terms"])
        group["arrangement"] = "independent"
        self.assertEqual(self.compile()["paper.reading.json"]["cards"][0]["retained_front_refs"],
                         [["P1", "F1"]])

    def test_exact_front_does_not_erase_prior_work_or_a_research_gap(self):
        for assertion, purpose in (("prior_evidence", "Earlier work"), ("research_gap", "Research gap"),
                                   ("research_goal", "Research goal")):
            self.frame["assertion"] = assertion
            card = self.compile()["paper.reading.json"]["cards"][1]
            self.assertNotIn("retained_front_refs", card)
            self.assertEqual(card["detail_headings"], {card["details"][0]["id"]: purpose})
            self.assertEqual(card["details"][0]["rows"][0]["terms"], card["front_terms"])

    def test_missing_selector_or_ambiguous_owner_still_needs_author(self):
        del self.draft["details"]
        with self.assertRaisesRegex(ValueError, "F2.*missing bindings"):
            self.compile()
        self.inputs["links"]["nodes"][0]["semantic_refs"].append(["P1", "F2"])
        with self.assertRaisesRegex(ValueError, "F2.*M1.*M2"):
            self.compile()

    def test_revised_condition_never_automatically_covers_detail(self):
        card = self.draft["cards"]["R1"]
        front = self.compile()["paper.reading.json"]["cards"][1]["v2"]
        front["condition"] = "Additional condition"
        card.update(v2=front, v2_basis="New scope for this example.")
        self.draft["details"].append({"semantic_ref": ["P2","F3"], "terms": card["front_terms"]})
        result = self.compile()["paper.reading.json"]["cards"][1]
        self.assertNotIn("retained_front_refs", result)
        self.assertNotIn("detail_headings", result)

    def test_derive_statistics_from_one_scoped_test_only(self):
        packet = self.inputs["semantic"]["blocks"][1]
        packet["nodes"][1]["label"] = "r"
        packet["nodes"].append({"kind": "L", "label": "p", "id": "V2", "value": .06})
        packet["modifiers"].append(dict(packet["modifiers"][0], target="V2"))
        result = self.compile()
        card = result["paper.reading.json"]["cards"][1]
        self.assertEqual(list(card["detail_headings"].values()), ["Statistics"])
        self.assertEqual(result["reading-evidence.json"]["inherited_headings"]["R1"], card["detail_headings"])
        packet["nodes"].append({"kind": "L", "label": "dose", "id": "V3", "value": 4})
        packet["modifiers"].append(dict(packet["modifiers"][0], target="V3"))
        self.assertNotIn("detail_headings", self.compile()["paper.reading.json"]["cards"][1])

    def test_prior_evidence_and_override(self):
        self.frame["assertion"] = "prior_evidence"
        self.draft["cards"]["R1"]["front_terms"] = []
        self.draft["details"].append(prepared()[0]["details"][2])
        result = self.compile()["paper.reading.json"]["cards"][1]
        self.assertNotIn("retained_front_refs", result)
        group = result["details"][0]["id"]
        self.assertEqual(result["detail_headings"], {group: "Earlier work"})
        self.draft["detail_headings"] = {"R1": {group: "Supporting evidence"}}
        result = self.compile()["paper.reading.json"]["cards"][1]
        self.assertEqual(result["detail_headings"][group], "Supporting evidence")

    def test_one_role_per_uniform_group_preserves_explicit_and_mixed_roles(self):
        def child(name):
            return {"id": name, "label": name, "rows": [
                {"id": name+"-row", "expression": name, "semantic_refs": [["P", name]],
                 "assertion": "prior_evidence", "v2": {"type": "finding"}}]}
        a, b = child("a"), child("b")
        group = {"id": "g", "semantic_group": {"id": "G"}, "children": [a, b]}
        data = {"cards": [{"id": "C", "semantic_front": "", "natural": "", "details": [group]}]}
        self.assertEqual(inherited_headings(data, {}, {}), {"C": {"g": "Earlier work"}})
        group["label"] = "Figure 4d"
        self.assertEqual(inherited_headings(data, {}, {}), {"C": {"g": "Earlier work · Figure 4d"}})
        self.assertEqual(inherited_headings(data, {}, {"C": {"a": "Figure key"}}),
                         {"C": {"b": "Earlier work"}})
        b["rows"][0].update(assertion="definition", v2={"type": "definition"})
        self.assertEqual(inherited_headings(data, {}, {}), {"C": {"a": "Earlier work", "b": "Definition"}})


class InheritedOrderTests(unittest.TestCase):
    def project(self, refs, mode="sequence", **fields):
        # Deliberately store children in a different order to the semantic order.
        children = [{"id": k, "rows": [{"id": "row"+k, "v2": {"op": "run"},
                     "semantic_refs": [["P", k]]}]} for k in "bac"]
        source = {"id": "source", "children": children, "arrangement": mode,
                  "order": [{"group": k} for k in "abc"]}
        index = units({"id": "M", "semantic_front": "", "natural": "", "details": [source]})
        group = dict(title="Method", rows=[{"refs": r} for r in refs], **fields)
        _inherit_arrangements({"groups": [group]}, index, "M")
        return group

    def test_follows_exact_source_order_and_keeps_combined_evidence(self):
        first = [["P", "a"], ["other", "c"]]
        last = [["P", "b"], ["P", "c"]]
        group = self.project([last, first])
        self.assertEqual(group["arrangement"], "sequence")
        self.assertEqual([r["refs"] for r in group["rows"]], [first, last])

    def test_distinct_modes_and_conflicts(self):
        rows = [[["P", k]] for k in "ab"]
        for mode, expected in (("either", "either"), ("simultaneous", "both")):
            self.assertEqual(self.project(rows, mode)["arrangement"], expected)
        with self.assertRaisesRegex(ValueError, "conflicts"):
            self.project(rows, arrangement="either")
        for fields in ({"parallel": True}, {"supported": True}):
            self.assertNotIn("arrangement", self.project(rows, **fields))

    def test_no_numbering_for_one_step_split_members_or_unrelated_frames(self):
        a, b, c = (["P", k] for k in "abc")
        for refs in ([[a]], [[a, b]], [[a], [a]], [[a, c], [b]], [[a], [["other","b"]]]):
            self.assertNotIn("arrangement", self.project(refs))
        self.assertNotIn("arrangement", self.project([[a],[b]], "independent"))


class DetailReadingTests(unittest.TestCase):
    def setUp(self):
        self.draft, self.inputs = prepared()
        self.row = {"type": "method", "a": "sample", "op": "measure", "refs": [["P1", "F2"]]}
        self.group = {"title": "How it was measured", "rows": [self.row]}
        self.draft["detail_plans"] = {"M1": {"onFront": [["P1", "F1"]], "groups": [self.group]}}

    def run_stage(self):
        return compile_stage(self.draft, self.inputs)

    def test_optional_projection_preserves_science(self):
        self.draft["detail_headings"] = {"R1": {"detail:R1:P2:F3": "Evidence"}}
        output = self.run_stage()
        self.assertEqual(output, self.run_stage())
        raw = output["paper.reading.json"]
        self.assertEqual(set(output["reading-evidence.json"]["detail_inputs"]), {"M1", "R1"})
        self.assertEqual(raw["cards"][0].pop("detail_plan"), self.draft["detail_plans"]["M1"])
        self.assertEqual(raw["cards"][1].pop("detail_headings"), self.draft["detail_headings"]["R1"])
        inherited = compile_stage(*prepared())["paper.reading.json"]
        self.assertEqual(inherited["cards"][0].pop("detail_headings"), {"detail:M1:P1:B1:F2": "Method"})
        self.assertEqual(raw, inherited)

    def test_unknown_or_incomplete_membership(self):
        self.draft["detail_plans"]["M1"]["groups"] = []
        with self.assertRaisesRegex(ValueError, "incomplete detail coverage"):
            self.run_stage()
        self.draft["detail_plans"]["M1"]["onFront"].append(["P1", "F2"])
        with self.assertRaisesRegex(ValueError, "front retention"):
            self.run_stage()

    def test_scope_and_order_require_a_purpose_and_multiple_steps(self):
        self.group.update(title="Method", scope="At each temperature", arrangement="sequence")
        with self.assertRaisesRegex(ValueError, "arrangement"):
            self.run_stage()
        self.group["rows"].append(dict(self.row, a="second sample"))
        raw = self.run_stage()["paper.reading.json"]
        self.assertEqual(raw["cards"][0]["detail_plan"]["groups"][0], self.group)
        self.group["title"] = ""
        with self.assertRaisesRegex(ValueError, "scope"):
            self.run_stage()

    def test_blank_single_row_label_matches_reader(self):
        self.group["title"] = "   "
        with self.assertRaisesRegex(ValueError, "purpose"):
            self.run_stage()
        self.group["title"] = ""
        self.run_stage()

    def test_no_invented_scientific_link(self):
        self.group["rows"].append(deepcopy(self.row))
        self.group["supported"] = True
        with self.assertRaisesRegex(ValueError, "no recorded support"):
            self.run_stage()

    def test_invalid_word_or_grammar(self):
        self.row["links"] = {"unseen": "G_missing"}
        with self.assertRaisesRegex(ValueError, "Ground"):
            self.run_stage()
        self.row["op"] = "may perhaps measure"
        with self.assertRaisesRegex(ValueError, "operation"):
            self.run_stage()

    def test_distinct_conditions_do_not_share_a_result(self):
        self.row.update(type="finding", op="equals", b="30")
        self.group.update(parallel=True, rows=[self.row,dict(self.row,condition="other study")])
        with self.assertRaisesRegex(ValueError, "parallel observations"):
            self.run_stage()
