from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from current.pipeline.common import digest, encoded
from current.pipeline.reading import compile_stage
from current.pipeline.reading_polish import apply_coverage, units
from current.pipeline.runtime import rule_hash
from current.pipeline.tests.test_reading import fixture


def declaration(card, hidden, target, kind="same_fact"):
    index = units(card)
    return {"card_id": card["id"], "hidden_id": hidden, "target_id": target,
            "kind": kind, "basis": "Reviewed same complete fact in this owning context.",
            "hidden_sha256": digest(index[hidden][0]), "target_sha256": digest(index[target][0])}


class ReadingPolishTest(unittest.TestCase):
    def test_title_fallback_preserves_explicit_override_and_input(self):
        draft, inputs, _ = fixture()
        del draft["cards"]["M1"]["title"]
        before = deepcopy((draft, inputs))
        output = compile_stage(draft, inputs)["paper.reading.json"]
        cards = {card["id"]: card for card in output["cards"]}
        self.assertEqual(cards["M1"]["title"], draft["cards"]["M1"]["natural"])
        self.assertEqual(cards["R1"]["title"], draft["cards"]["R1"]["title"])
        self.assertEqual((draft, inputs), before)
        draft["cards"]["M1"]["title"] = ""
        with self.assertRaisesRegex(ValueError, "missing title"):
            compile_stage(draft, inputs)

    def card(self):
        def row(identity):
            return {"id": identity, "expression": "width: 4 mm", "semantic_refs": [["P", identity]],
                    "qualifier": "Gaussian", "value": 4, "unit": "mm"}
        return {"id": "C", "semantic_front": "Smooth with a 4 mm Gaussian kernel",
                "natural": "Use a 4 mm Gaussian smoothing kernel.", "details": [
                    {"id": "G", "label": "Smoothing", "rows": [row("R1"), row("R2")], "children": []}]}

    def test_coverage_retains_every_raw_record_and_hashes(self):
        card = self.card()
        raw = deepcopy(card)
        coverage = declaration(card, "R2", "R1")
        inventory = apply_coverage({"C": card}, [coverage])
        self.assertEqual(card["details"], raw["details"])
        self.assertEqual(card["display_coverage"], [coverage])
        self.assertEqual({row["id"] for row in inventory}, {"front", "G", "R1", "R2"})

    def test_parent_front_and_group_coverage(self):
        for hidden, target in (("R1", "G"), ("G", "front")):
            card = self.card()
            apply_coverage({"C": card}, [declaration(card, hidden, target, "parent_statement")])

    def split(self, card):
        record = declaration(card, "R1", "R2")
        record["covered_by"] = [{"id": "front", "sha256": digest(units(card)["front"][0])}]
        return record

    def test_split_coverage_requires_union_of_preserved_identities_and_hashes(self):
        card = self.card()
        left, right = card["details"][0]["rows"]
        left["terms"] = [{"text": "Gaussian", "ground_id": "G1"},
                         {"text": "4 mm", "local_ref": {"id": "width"}}]
        right["terms"] = [deepcopy(left["terms"][1])]
        card["v2"] = {"rows": [{"terms": [deepcopy(left["terms"][0])], "qual": "rest"}]}
        with self.assertRaisesRegex(ValueError, "loses definition/local access"):
            apply_coverage({"C": card}, [declaration(card, "R1", "R2")])
        record = self.split(card)
        out = deepcopy(card)
        apply_coverage({"C": out}, [record])
        self.assertEqual(out.pop("display_coverage"), [record])
        self.assertEqual(out, card)
        card["v2"]["rows"][0]["qual"] = "exercise"
        with self.assertRaisesRegex(ValueError, "stale coverage hash for front"):
            apply_coverage({"C": card}, [record])
        card["v2"]["rows"][0]["terms"] = []
        with self.assertRaisesRegex(ValueError, "loses definition/local access"):
            apply_coverage({"C": card}, [self.split(card)])

    def test_legacy_front_digest_only_accepted_for_single_target(self):
        card = self.card()
        old = declaration(card, "R1", "front")
        card["v2"] = {"rows": [{"a": "width", "op": "equals", "b": "4 mm"}]}
        apply_coverage({"C": deepcopy(card)}, [old])
        split = self.split(card)
        split["covered_by"][0]["sha256"] = old["target_sha256"]
        with self.assertRaisesRegex(ValueError, "stale coverage hash"):
            apply_coverage({"C": card}, [split])

    def test_split_coverage_rejects_invalid_overlapping_and_disappearing_parts(self):
        card = self.card()
        front = self.split(card)["covered_by"][0]
        for parts in (None, [], {}, [front, front], [{"id": "R2", "sha256": "duplicate"}],
                      [{"id": "R1", "sha256": "hidden"}], [{"id": "front"}],
                      [{"id": "other", "sha256": "unknown"}], [dict(front, extra=1)]):
            with self.subTest(parts=parts), self.assertRaises(ValueError):
                apply_coverage({"C": card}, [dict(self.split(card), covered_by=parts)])
        with self.assertRaisesRegex(ValueError, "requires same_fact"):
            apply_coverage({"C": card}, [dict(self.split(card), kind="parent_statement")])
        card["details"].append({"id": "extra", "rows": [{"id": "partial", "expression": "4 mm"}]})
        record = self.split(card)
        record["covered_by"].append({"id": "partial", "sha256": digest(units(card)["partial"][0])})
        for hidden in ("extra", "partial"):
            with self.assertRaisesRegex(ValueError, "overlaps or targets hidden"):
                apply_coverage({"C": card}, [record, declaration(card, hidden, "front")])

    def test_surviving_statement_keeps_definition_access(self):
        card = self.card()
        card["details"][0]["rows"][0]["terms"] = [{"text": "Gaussian", "ground_id": "G1"}]
        with self.assertRaisesRegex(ValueError, "loses definition/local access"):
            apply_coverage({"C": card}, [declaration(card, "R1", "front", "parent_statement")])
        card["front_terms"] = [{"text": "Gaussian", "ground_id": "G1"}]
        apply_coverage({"C": card}, [declaration(card, "R1", "front", "parent_statement")])

    def test_full_compiler_coverage_keeps_original_detail_payload(self):
        draft, inputs, _ = fixture()
        draft["cards"]["R1"]["semantic_front"] += "; r = 0.42"
        baseline = compile_stage(draft, inputs)
        card = next(c for c in baseline["paper.reading.json"]["cards"] if c["id"] == "R1")
        row = next(r for r in baseline["reading-evidence.json"]["display_inventory"]
                   if r["card_id"] == "R1" and r["kind"] == "row" and "0.42" in r["label"])
        draft["display_coverage"] = [declaration(card, row["id"], "front", "parent_statement")]
        result = compile_stage(draft, inputs)
        projected = next(c for c in result["paper.reading.json"]["cards"] if c["id"] == "R1")
        self.assertEqual(projected["details"], card["details"])
        self.assertEqual(result["paper.reading.json"]["links"], baseline["paper.reading.json"]["links"])
        self.assertEqual(result["reading-evidence.json"]["display_coverage"], draft["display_coverage"])
        self.assertEqual(encoded(result), encoded(compile_stage(draft, inputs)))

    def test_stale_changed_qualifier_or_parent_wording_rejected(self):
        for changed in ("hidden", "target"):
            card = self.card()
            coverage = declaration(card, "R1", "front", "parent_statement")
            if changed == "hidden":
                card["details"][0]["rows"][0]["qualifier"] = "different condition"
            else:
                card["semantic_front"] = "An unrelated statement"
            with self.assertRaisesRegex(ValueError, "stale coverage hash"):
                apply_coverage({"C": card}, [coverage])

    def test_bad_coverage_endpoints_and_chains_rejected(self):
        for hidden, target, kind in (("front", "R1", "same_fact"), ("R1", "R1", "same_fact"),
                                     ("G", "R1", "same_fact"), ("R1", "R2", "parent_statement")):
            card = self.card()
            with self.subTest(hidden=hidden, target=target, kind=kind), self.assertRaises(ValueError):
                apply_coverage({"C": card}, [declaration(card, hidden, target, kind)])
        card = self.card()
        for records in ([declaration(card, "R1", "R2"), declaration(card, "R2", "R1")],
                        [declaration(card, "G", "front"), declaration(card, "R1", "front")]):
            with self.assertRaisesRegex(ValueError, "overlaps or targets hidden"):
                apply_coverage({"C": deepcopy(card)}, records)
        record = declaration(card, "R1", "front")
        record["target_id"] = "other-card-row"
        with self.assertRaisesRegex(ValueError, "unknown display coverage endpoint"):
            apply_coverage({"C": card}, [record])

    def test_ground_supplement_isolated_and_deterministic(self):
        draft, inputs, _ = fixture()
        ground = inputs["ground"]["ground"][0]
        draft["ground_reading"] = {"G1": {"ground_sha256": digest(ground),
            "explanation": "The observations selected for this measurement.",
            "example": "For example, the readings from ten measured objects."}}
        before = deepcopy(inputs)
        out = compile_stage(draft, inputs)
        self.assertEqual(out["paper.reading.json"]["grounds"][0]["definition"], ground["definition"])
        self.assertEqual(out["paper.reading.json"]["grounds"][0]["reading_help"]["example"],
                         draft["ground_reading"]["G1"]["example"])
        self.assertEqual(inputs, before)
        self.assertEqual(encoded(out), encoded(compile_stage(draft, inputs)))
        inputs["ground"]["ground"][0]["definition"] = "Changed meaning"
        with self.assertRaisesRegex(ValueError, "stale Ground reading hash"):
            compile_stage(draft, inputs)

    def test_ground_help_rejects_unknown_and_override_fields(self):
        draft, inputs, _ = fixture()
        for spec in ({"unknown": {}}, {"G1": {"ground_sha256": digest(inputs["ground"]["ground"][0]),
                                              "definition": "Override meaning"}}):
            draft["ground_reading"] = spec
            with self.assertRaises(ValueError):
                compile_stage(draft, inputs)

    def test_shared_rules_participate_in_acceptance_hash(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            skills = root / "skills"
            skills.mkdir()
            first = rule_hash(skills, "05")
            (root / "CORE_RULES.md").write_text("Rule A", encoding="utf-8")
            second = rule_hash(skills, "05")
            self.assertNotEqual(first, second)
            (root / "CORE_RULES.md").write_text("Rule B", encoding="utf-8")
            self.assertNotEqual(second, rule_hash(skills, "05"))


if __name__ == "__main__":
    unittest.main()
