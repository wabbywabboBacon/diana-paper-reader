#!/usr/bin/env python3
"""Regression tests for bounded paper relationship matching."""

from __future__ import annotations

import unittest

from relationship_rules import compile_rules, match_relationships


def example(text: str, *, figures=None, tables=None, supplements=None):
    return {
        "text": text,
        "figure_refs": [] if figures is None else figures,
        "table_refs": [] if tables is None else tables,
        "supplement_refs": [] if supplements is None else supplements,
    }


class RelationshipRulesTests(unittest.TestCase):
    def test_supplementary_mention_owns_inner_ordinary_table(self):
        profile = {
            "rules": [
                {
                    "field": "supplement_refs",
                    "pattern": r"\bSupplementary\s+Table\s+(?P<label>\d+)\b",
                    "targets": {"1": ["SUPTAB01"]},
                },
                {
                    "field": "table_refs",
                    "pattern": r"\bTable\s+(?P<label>\d+)\b",
                    "targets": {"1": ["T01"]},
                },
            ],
            "examples": [
                example("Supplementary Table 1", supplements=["SUPTAB01"]),
                example("Table 1", tables=["T01"]),
            ],
        }
        compiled = compile_rules(profile)
        self.assertEqual(
            match_relationships("Supplementary Table 1, Table 1", compiled),
            {"figure_refs": [], "table_refs": ["T01"], "supplement_refs": ["SUPTAB01"]},
        )

    def test_figure_range_uses_explicit_target_mapping(self):
        profile = {
            "rules": [
                {
                    "field": "figure_refs",
                    "pattern": r"\bFigs?\.?\s+(?P<label>2[-–]4)\b",
                    "targets": {"2-4": ["F02", "F03", "F04"], "2–4": ["F02", "F03", "F04"]},
                },
            ],
            "examples": [example("Figs. 2–4", figures=["F02", "F03", "F04"])],
        }
        compiled = compile_rules(profile)
        self.assertEqual(
            match_relationships("Figs. 2-4", compiled)["figure_refs"],
            ["F02", "F03", "F04"],
        )

    def test_arbitrary_casefolded_label_is_supported(self):
        profile = {
            "rules": [
                {
                    "field": "figure_refs",
                    "pattern": r"\bPanel\s+(?P<label>[IVX]+)\b",
                    "targets": {"iv": ["F04"]},
                },
            ],
            "examples": [example("Panel IV", figures=["F04"])],
        }
        self.assertEqual(
            match_relationships("panel IV", compile_rules(profile))["figure_refs"],
            ["F04"],
        )

    def test_unknown_label_fails_clearly(self):
        profile = {
            "rules": [
                {
                    "field": "table_refs",
                    "pattern": r"\bTable\s+(?P<label>\d+)\b",
                    "targets": {"1": ["T01"]},
                },
            ],
            "examples": [example("Table 1", tables=["T01"])],
        }
        with self.assertRaisesRegex(ValueError, "unknown captured label '2'"):
            match_relationships("Table 2", compile_rules(profile))

    def test_empty_profile_is_valid_and_has_no_heuristic_fallback(self):
        compiled = compile_rules({"rules": [], "examples": []})
        self.assertEqual(
            match_relationships("Fig. 1, Table 1, Supplementary Table 1", compiled),
            {"figure_refs": [], "table_refs": [], "supplement_refs": []},
        )

    def test_malformed_profiles_are_rejected(self):
        base = {
            "rules": [
                {
                    "field": "figure_refs",
                    "pattern": r"Fig\.\s+(?P<label>\d+)",
                    "targets": {"1": ["F01"]},
                }
            ],
            "examples": [example("Fig. 1", figures=["F01"])],
        }
        with self.assertRaises(ValueError):
            compile_rules({"rules": base["rules"]})
        with self.assertRaises(ValueError):
            compile_rules({"rules": [{**base["rules"][0], "pattern": "("}], "examples": []})
        with self.assertRaises(ValueError):
            compile_rules({"rules": [{**base["rules"][0], "pattern": r"Fig\.\s+\d+"}], "examples": []})
        with self.assertRaises(ValueError):
            compile_rules({"rules": [{**base["rules"][0], "targets": {"1": ["T01"]}}], "examples": base["examples"]})
        with self.assertRaises(ValueError):
            compile_rules({"rules": [{**base["rules"][0], "pattern": r"(?P<label>.*)"}], "examples": []})

    def test_rules_must_be_exercised_by_examples(self):
        profile = {
            "rules": [
                {
                    "field": "table_refs",
                    "pattern": r"\bTable\s+(?P<label>\d+)\b",
                    "targets": {"1": ["T01"]},
                }
            ],
            "examples": [],
        }
        with self.assertRaisesRegex(ValueError, "exercises each rule"):
            compile_rules(profile)

    def test_equal_and_partial_conflicts_are_rejected(self):
        equal = {
            "rules": [
                {
                    "field": "figure_refs",
                    "pattern": r"\bFig\.\s+(?P<label>1)\b",
                    "targets": {"1": ["F01"]},
                },
                {
                    "field": "table_refs",
                    "pattern": r"\bFig\.\s+(?P<label>1)\b",
                    "targets": {"1": ["T01"]},
                },
            ],
            "examples": [example("Fig. 1", figures=["F01"])],
        }
        with self.assertRaisesRegex(ValueError, "equal-span conflict"):
            compile_rules(equal)

        partial = {
            "rules": [
                {"field": "figure_refs", "pattern": r"(?P<label>ab)", "targets": {"ab": ["F01"]}},
                {"field": "figure_refs", "pattern": r"(?P<label>bc)", "targets": {"bc": ["F02"]}},
            ],
            "examples": [example("ab", figures=["F01"]), example("bc", figures=["F02"])],
        }
        with self.assertRaisesRegex(ValueError, "partial-overlap conflict"):
            match_relationships("abc", compile_rules(partial))

    def test_equal_same_result_is_deduplicated(self):
        profile = {
            "rules": [
                {
                    "field": "table_refs",
                    "pattern": r"\bTable\s+(?P<label>1)\b",
                    "targets": {"1": ["T01"]},
                },
                {
                    "field": "table_refs",
                    "pattern": r"\b(?:Table|Tbl)\s+(?P<label>1)\b",
                    "targets": {"1": ["T01"]},
                },
            ],
            "examples": [example("Table 1", tables=["T01"]), example("Tbl 1", tables=["T01"])],
        }
        self.assertEqual(
            match_relationships("Table 1", compile_rules(profile))["table_refs"],
            ["T01"],
        )

    def test_conflicting_casefolded_aliases_are_rejected(self):
        profile = {
            "rules": [
                {
                    "field": "figure_refs",
                    "pattern": r"\bPanel\s+(?P<label>[IVX]+)\b",
                    "targets": {"iv": ["F01"], "IV": ["F02"]},
                }
            ],
            "examples": [],
        }
        with self.assertRaisesRegex(ValueError, "conflicting case-folded aliases"):
            compile_rules(profile)


if __name__ == "__main__":
    unittest.main()

