import copy
import unittest

from current.pipeline.common import corrected, digest, lookup


class CorrectionsTest(unittest.TestCase):
    def setUp(self):
        self.value = {
            "cards": {"M1": {"title": "Before", "semantic_front": "A → B"}},
            "details": [{"semantic_ref": ["P1", "F1"], "expression": "Before"}],
            "placements": [{"node_id": "M2", "card_id": "M1", "expression": "Before"}],
            "blocks": [{"block_id": "P1", "nodes": [{"id": "F1", "label": "A", "args": {"ARG0": "N1"}}]}],
            "links": [{"id": "E1", "source": "M1", "target": "M2"}],
        }

    def apply(self, *edits):
        sha = digest(self.value)
        return corrected(self.value, {"base_sha256": sha, "effect": "structure", "edits": list(edits)}, sha)

    def test_keyed_cards_details_and_placements_are_exactly_editable(self):
        before = copy.deepcopy(self.value)
        result, _ = self.apply(
            {"record_id": "M1", "record_path": ["cards", "M1"], "set": {"title": "After"}},
            {"record_id": "P1:F1", "record_path": ["details", 0], "set": {"expression": "After"}},
            {"record_id": "M2", "record_path": ["placements", 0], "set": {"expression": "After"}},
        )
        self.assertEqual(result["cards"]["M1"]["title"], "After")
        self.assertEqual(result["details"][0]["expression"], "After")
        self.assertEqual(result["placements"][0]["expression"], "After")
        self.assertEqual(result["blocks"], before["blocks"])
        self.assertEqual(self.value, before)

    def test_ancestor_and_child_overwrites_conflict_in_either_order(self):
        edits = [{"record_id": "P1:F1", "record_path": ["blocks", 0, "nodes", 0], "set": {"label": "B"}},
                 {"record_id": "P1", "set": {"nodes": []}}]
        for order in (edits, list(reversed(edits))):
            with self.assertRaisesRegex(ValueError, "conflicting edits"):
                self.apply(*order)

    def test_add_delete_preserve_unrelated_records_and_qualify_new_id(self):
        result, info = self.apply(
            {"op": "add", "collection": ["blocks", 0, "nodes"], "value": {"id": "F2", "label": "new"}},
            {"op": "add", "collection": ["links"], "value": {"id": "E2", "source": "M2", "target": "M1"}},
            {"op": "delete", "record_id": "E1", "reason": "incorrect direction"},
        )
        self.assertEqual([x["id"] for x in result["links"]], ["E2"])
        self.assertEqual(result["blocks"][0]["nodes"][0], self.value["blocks"][0]["nodes"][0])
        self.assertIn("P1:F2", info["changed_ids"])
        with self.assertRaisesRegex(ValueError, "duplicate added identity"):
            self.apply({"op": "add", "collection": ["links"], "value": {"id": "E1"}})

    def test_dictionary_add_and_two_deletions_keep_exact_base_paths(self):
        self.value["links"].extend([{"id": "E2"}, {"id": "E3"}])
        result, _ = self.apply(
            {"op": "add", "collection": ["cards"], "key": "M3", "value": {"title": "New card"}},
            {"op": "delete", "record_id": "E1", "reason": "merged"},
            {"op": "delete", "record_id": "E2", "reason": "merged"},
        )
        self.assertEqual(result["links"], [{"id": "E3"}])
        self.assertEqual(result["cards"]["M3"]["title"], "New card")

    def test_qualified_argument_lookup_uses_exact_identity(self):
        hits = lookup(self.value, "P1:N1")
        self.assertIn("P1:F1", [x["qualified_id"] for x in hits])
        self.assertFalse(lookup(self.value, "P2:N1"))

    def test_negative_index_cannot_hide_a_conflicting_collection_edit(self):
        with self.assertRaisesRegex(ValueError, "paths must be arrays"):
            self.apply(
                {"record_id": "P1", "set": {"nodes": []}},
                {"op": "add", "collection": ["blocks", -1, "nodes"], "value": {"id": "F2"}},
            )

    def test_native_anonymous_claim_is_editable_inside_its_bound_block(self):
        self.value = {"blocks": [{"block_id": "P1", "roots": [
            {"natural": "Before", "children": [{"natural": "Untouched"}]},
            {"natural": "Other claim"},
        ]}]}
        result, info = self.apply({"record_id": "P1", "within_record": ["roots", 0],
                                  "set": {"natural": "After"}})
        self.assertEqual(result["blocks"][0]["roots"][0]["natural"], "After")
        self.assertEqual(result["blocks"][0]["roots"][0]["children"], [{"natural": "Untouched"}])
        self.assertEqual(result["blocks"][0]["roots"][1], {"natural": "Other claim"})
        self.assertEqual(info["changed_ids"], ["P1"])


if __name__ == "__main__":
    unittest.main()
