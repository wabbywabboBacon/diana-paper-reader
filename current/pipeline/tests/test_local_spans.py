"""Reviewed operand positions must never weaken ordinary mention matching."""
from pathlib import Path
import unittest

from current.pipeline import native


SKILLS = Path(__file__).resolve().parents[2] / "skills"
FORMULA = "C = maxp(X)I(X; Y) (10)"


class ReviewedSpanTest(unittest.TestCase):
    def setUp(self):
        manager = native.module(SKILLS, "03a-local")
        self.local = manager.__enter__()
        self.addCleanup(manager.__exit__, None, None, None)

    def resolve(self, selector, target=FORMULA):
        _, text, occurrence, span = self.local.mention_parts(selector, "test.mention")
        return self.local.expand(text, target, occurrence, span, "test.mention")

    def selector(self, **overrides):
        return ["source", "p(X)", 1, {"start": 7, "end": 11, "reason": "Reviewed operand", **overrides}]

    def test_exact_operand_requires_explicit_reviewed_positions(self):
        with self.assertRaisesRegex(ValueError, "exact text is not anchored"):
            self.resolve(["source", "p(X)", 1])
        self.assertEqual(self.resolve(self.selector()), [
            {"text": "p(X)", "occurrence": 1, "start": 7, "end": 11}])

    def test_ordinary_substrings_stay_rejected_and_repeat_expansion_stays_exact(self):
        with self.assertRaisesRegex(ValueError, "exact text is not anchored"):
            self.resolve(["source", "cat"], "concatenate")
        self.assertEqual(self.resolve(["source", "cat"], "cat concatenate cat"), [
            {"text": "cat", "occurrence": 1, "start": 0, "end": 3},
            {"text": "cat", "occurrence": 2, "start": 16, "end": 19}])

    def test_explicit_number_counts_literal_matches_and_preserves_unicode_positions(self):
        target = "😀maxp(X)I + p(X)"
        last = target.rindex("p(X)")
        selector = ["source", "p(X)", 2, {"start": last, "end": last + 4, "reason": "Second operand"}]
        self.assertEqual(self.resolve(selector, target)[0]["start"], last)
        self.assertEqual(self.resolve(["source", "p(X)", 1], target)[0]["start"], last)
        selector[2] = 1
        with self.assertRaisesRegex(ValueError, "disagrees with literal occurrence"):
            self.resolve(selector, target)
        selector[2] = 3
        with self.assertRaisesRegex(ValueError, "occurrence 3 exceeds 2"):
            self.resolve(selector, target)

    def test_invalid_spans_fail_with_actionable_errors(self):
        cases = [
            ({"start": True}, "integer positions"),
            ({"start": -1}, "integer positions"),
            ({"start": 7.0}, "integer positions"),
            ({"end": 7}, "integer positions"),
            ({"end": 100}, "does not match exact text"),
            ({"start": 6, "end": 10}, "does not match exact text"),
            ({"reason": " "}, "review reason"),
            ({"reason": False}, "review reason"),
            ({"extra": 1}, "exactly start, end and reason"),
        ]
        for overrides, error in cases:
            with self.subTest(overrides=overrides), self.assertRaisesRegex(ValueError, error):
                self.resolve(self.selector(**overrides))
        for occurrence in (None, True, 0, -1, "1"):
            selector = self.selector()
            selector[2] = occurrence
            with self.subTest(occurrence=occurrence), self.assertRaisesRegex(ValueError, "positive integer"):
                self.resolve(selector)
        for value in (None, [], {"start": 7, "end": 11}):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "exactly start, end and reason"):
                self.resolve(["source", "p(X)", 1, value])


if __name__ == "__main__":
    unittest.main()
