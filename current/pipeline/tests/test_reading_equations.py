import unittest
from hashlib import sha256
from copy import deepcopy

from current.pipeline.common import digest
from current.pipeline.reading_equations import compile_equations
from current.pipeline.reading import compile_stage
from current.pipeline.tests.test_reading import fixture


def equation_fixture():
    source = {"id": "P", "kind": "paragraph", "text": "😀 Here: x = α + β. End."}
    step = {"id": "sum", "semantic_refs": [["P", "F"]], "source_ref": "P",
            "source_sha256": digest(source), "span": [8, 17], "inputs": "Two regional activities.",
            "operation": "Add the activities.", "output_meaning": "The group's activity.",
            "symbols": [{"symbol": "x", "meaning": "Group activity", "ground_id": "G"}]}
    story = {"id": "pairing", "title": "Combine regions", "purpose": "Compare larger groups.", "steps": [step]}
    row = {"id": "r", "semantic_refs": [["P", "F"]], "expression": "Add."}
    cards = {"c": {"id": "c", "title_semantic_refs": [["P", "F"]],
                   "details": [{"id": "g", "semantic_owner": [["P", "F"]], "rows": [row], "children": []}]}}
    return [story], cards, {"P": source}, {("P", "F"), ("P", "F2")}, {"G": {}}


class EquationStoriesTest(unittest.TestCase):
    def test_reviewed_display_math_preserves_source_and_rejects_stale_binding(self):
        args = equation_fixture()
        step = args[0][0]["steps"][0]
        expression = "x = α + β"
        step["display_math"] = {"latex": r"x = \alpha + \beta", "placement": "inline", "review": {
            "status": "accepted", "source_sha256": step["source_sha256"],
            "expression_sha256": sha256(expression.encode("utf-8")).hexdigest(),
            "note": "Checked the sum and both source variables."}}
        _, stories, _ = compile_equations(*args)
        self.assertEqual(stories[0]["steps"][0]["expression"], expression)
        self.assertEqual(stories[0]["steps"][0]["display_math"], step["display_math"])
        for field, value in (("status", "draft"), ("source_sha256", "0" * 64),
                             ("expression_sha256", "0" * 64), ("note", "")):
            broken = deepcopy(args)
            broken[0][0]["steps"][0]["display_math"]["review"][field] = value
            with self.assertRaises(ValueError):
                compile_equations(*broken)
        step["display_math"]["placement"] = "automatic"
        with self.assertRaises(ValueError):
            compile_equations(*args)

    def test_empty_stories_and_nonobject_entries(self):
        args = equation_fixture()
        args[0].clear()
        cards, stories, placements = compile_equations(*args)
        self.assertEqual(cards, args[1])
        self.assertEqual((stories, placements), ([], []))
        for declaration in (None, {}, [None], ["story"]):
            args = list(equation_fixture())
            args[0] = declaration
            with self.assertRaises(ValueError):
                compile_equations(*args)
        for value in (None, "step", 123):
            args = equation_fixture()
            args[0][0]["steps"] = [value]
            with self.assertRaises(ValueError):
                compile_equations(*args)

    def test_nested_settings_placements(self):
        args = equation_fixture()
        card = args[1]["c"]
        card["title_semantic_refs"] = []
        group = card["details"][0]
        row = group["rows"].pop()
        group["semantic_owner"] = []
        group["shared_settings"] = [dict(row, id="setting", reading_groups=[
            {"id": "nested", "rows": [dict(row, id="inner")]}])]
        _, _, placements = compile_equations(*args)
        self.assertEqual([p["detail_id"] for p in placements], ["setting", "inner"])

    def test_exact_unicode_shared_order_and_immutability(self):
        args = equation_fixture()
        second = deepcopy(args[0][0]["steps"][0])
        second["id"] = "again"
        args[0][0]["steps"].append(second)
        before = deepcopy(args)
        cards, stories, placements = compile_equations(*args)
        self.assertEqual(args, before)
        self.assertEqual((cards, stories, placements), compile_equations(*args))
        self.assertEqual(stories[0]["steps"][0]["expression"], "x = α + β")
        self.assertEqual([s["id"] for s in stories[0]["steps"]], ["sum", "again"])
        self.assertEqual(len(placements), 4)
        self.assertNotIn("equation_refs", cards["c"]["details"][0])
        self.assertEqual(len(cards["c"]["details"][0]["rows"][0]["equation_refs"]), 2)

    def test_full_equation_source_and_group_fallback(self):
        args = equation_fixture()
        step = args[0][0]["steps"][0]
        args[2]["P"]["kind"] = "equation"
        step["source_sha256"] = digest(args[2]["P"])
        del step["span"]
        args[1]["c"]["details"][0]["rows"] = []
        cards, stories, _ = compile_equations(*args)
        self.assertEqual(stories[0]["steps"][0]["expression"], args[2]["P"]["text"])
        self.assertIn("equation_refs", cards["c"]["details"][0])

    def test_invalid_declarations_rejected(self):
        cases = [
            ("source_sha256", "0" * 64), ("source_ref", "missing"),
            ("span", [-1, 4]), ("span", [1, 999]), ("span", [True, 3]),
            ("span", [3, 3]), ("span", [1.5, 2]), ("span", None),
            ("semantic_refs", [["P", "unknown"]]), ("semantic_refs", []),
            ("semantic_refs", [["P", "F2"]]), ("operation", " "),
            ("symbols", [{"symbol": "x", "meaning": "Activity", "ground_id": "missing"}]),
            ("symbols", []), ("expression", "invented"), ("example", ""),
        ]
        for field, value in cases:
            with self.subTest(field=field, value=value):
                args = equation_fixture()
                args[0][0]["steps"][0][field] = value
                with self.assertRaises(ValueError):
                    compile_equations(*args)
        for change in (lambda stories: stories.append(deepcopy(stories[0])),
                       lambda stories: stories[0]["steps"].append(deepcopy(stories[0]["steps"][0])),
                       lambda stories: stories[0]["steps"][0].pop("span")):
            args = equation_fixture()
            change(args[0])
            with self.assertRaises(ValueError):
                compile_equations(*args)

    def test_compiler_integration_keeps_display_hashes_and_evidence(self):
        draft, inputs, records = fixture()
        baseline = compile_stage(draft, inputs, records)
        source = inputs["source"]["blocks"][0]
        story = equation_fixture()[0][0]
        step = story["steps"][0]
        step.update(source_ref=source["id"], source_sha256=digest(source), span=[0, 1],
                    semantic_refs=[["P1", "F1"]])
        step["symbols"][0]["ground_id"] = "G1"
        draft["equation_stories"] = [story]
        original = deepcopy((draft, inputs, records))
        compiled = compile_stage(draft, inputs, records)
        self.assertEqual((draft, inputs, records), original)
        self.assertEqual(compiled["reading-evidence.json"]["display_inventory"], baseline["reading-evidence.json"]["display_inventory"])
        self.assertEqual(compiled["reading-evidence.json"]["equation_stories"], [story])
        self.assertNotIn("equation_stories", baseline["paper.reading.json"])
        self.assertTrue(compiled["reading-evidence.json"]["equation_placements"])


if __name__ == "__main__":
    unittest.main()
