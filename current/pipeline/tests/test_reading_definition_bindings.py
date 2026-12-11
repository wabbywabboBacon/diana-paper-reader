"""Definition display policy must not weaken scientific identity preservation."""
import unittest
from copy import deepcopy

from current.pipeline.reading import _Transfer, compile_stage
from current.pipeline.tests.test_reading import fixture


class DefinitionBindingTest(unittest.TestCase):
    def setUp(self):
        self.draft, self.inputs, self.records = fixture()
        self.transfer = _Transfer(self.draft, self.inputs, self.records)
        self.ref = ("P1", "N1")

    def terms(self, declaration, *, allowed=None, complete=True):
        return self.transfer._terms("sample measurement", [declaration],
                                    [self.ref] if allowed is None else allowed,
                                    "test", complete=complete)

    def test_internal_preserves_identities_without_visible_words(self):
        for extra, expected_text in (({}, ""), ({"text": "Investigators"}, "Investigators")):
            with self.subTest(extra=extra):
                term = self.terms({"visibility": "internal", "semantic_refs": [self.ref], **extra})[0]
                self.assertEqual(term, {"visibility": "internal", "text": expected_text,
                    "ground_ids": ["G1"], "local_refs": [self.transfer._local_ref("L1")],
                    "semantic_refs": [self.ref]})

    def test_internal_coverage_survives_full_compilation(self):
        self.draft["cards"]["M1"]["front_terms"] = [
            {"visibility": "internal", "semantic_refs": [self.ref]}]
        before = deepcopy((self.draft, self.inputs, self.records))
        result = compile_stage(self.draft, self.inputs, self.records)
        term = result["paper.reading.json"]["cards"][0]["front_terms"][0]
        self.assertEqual(term["visibility"], "internal")
        self.assertEqual(term["text"], "")
        self.assertEqual(term["ground_ids"], ["G1"])
        self.assertEqual(term["local_refs"][0]["id"], "L1")
        self.assertEqual(before, (self.draft, self.inputs, self.records))

    def test_internal_still_requires_allowed_complete_identities(self):
        with self.assertRaisesRegex(ValueError, "unknown IDs"):
            self.terms({"visibility": "internal", "semantic_refs": [self.ref]}, allowed=[])
        with self.assertRaisesRegex(ValueError, "missing bindings"):
            self.transfer._terms("sample", [], [self.ref], "test", complete=True)

    def test_visibility_and_internal_text_validation(self):
        for visibility in ("visible", "hidden", "", None, False, []):
            with self.subTest(visibility=visibility), self.assertRaisesRegex(ValueError, "visibility"):
                self.terms({"text": "sample", "visibility": visibility, "semantic_refs": [self.ref]})
        with self.assertRaisesRegex(ValueError, "text must be a string"):
            self.terms({"visibility": "internal", "text": None, "semantic_refs": [self.ref]})

    def test_local_note_preserved_verbatim_and_checked(self):
        declaration = {"text": "sample", "semantic_refs": [self.ref],
                       "local_note": "  This sample was measured in the calibration task.  "}
        self.assertEqual(self.terms(declaration)[0]["local_note"], declaration["local_note"])
        for note in ("", "  ", None, False, [], 1):
            with self.subTest(note=note), self.assertRaisesRegex(ValueError, "local_note"):
                self.terms({**declaration, "local_note": note})
        for key in ("ground_ids", "local_entry_ids"):
            with self.subTest(missing=key):
                atom = self.transfer.atoms[self.ref]
                saved = atom.pop(key)
                try:
                    with self.assertRaisesRegex(ValueError, "requires both Ground and local"):
                        self.terms(declaration)
                finally:
                    atom[key] = saved

    def test_normal_and_legacy_bindings_still_validate(self):
        term = self.terms({"text": "sample", "semantic_refs": [self.ref]})[0]
        self.assertNotIn("visibility", term)
        self.assertNotIn("local_note", term)
        for text in ("absent", ""):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.terms({"text": text, "semantic_refs": [self.ref]})
        legacy = self.terms({"text": "sample measurement", "semantic_refs": [self.ref],
                             "binding_role": "components"})[0]
        self.assertEqual(legacy["binding_role"], "components")


if __name__ == "__main__":
    unittest.main()
