import copy
import unittest

from current.pipeline.ranking import compile_ranking, validate_ranking


def fixture():
    nodes = [{"id": cid, "part": "methods", "children": []} for cid in ("a", "b", "c")]
    links = [{"id": "ab", "source": "a", "target": "b", "direction": "directed", "kind": "study"},
             {"id": "ba", "source": "b", "target": "a", "direction": "directed", "kind": "study"},
             {"id": "bc", "source": "b", "target": "c", "direction": "directed", "kind": "study"}]
    blocks = [{"id": "methods", "members": ["a", "b", "c"]}]
    review = {"version": "1.0.0", "cards": ["a", "b", "c"], "links": [
        {"link_id": "ab", "disposition": "order", "basis": "A is needed for B.", "source_refs": ["P1"]},
        {"link_id": "ba", "disposition": "return", "basis": "B refers back to A.", "source_refs": ["P1"]},
        {"link_id": "bc", "disposition": "reference", "basis": "Related context, no prerequisite.", "source_refs": ["P1"]},
    ]}
    return nodes, links, blocks, [], review


class RankingTests(unittest.TestCase):
    def test_missing_order_is_derived_and_return_reference_stay_out(self):
        args = fixture()
        before = copy.deepcopy(args)
        result = compile_ranking(*args)
        self.assertEqual([(e["source"], e["target"]) for e in result["logical_order"]], [("a", "b")])
        cards = {row["card_id"]: row for row in result["rank_accounting"]["cards"]}
        self.assertEqual([cards[x]["sibling_rank"] for x in "abc"], [1, 2, 1])
        self.assertEqual(cards["a"]["peer_ids"], ["c"])
        self.assertEqual(cards["c"]["role"], "peer")
        self.assertEqual(before, args)
        validate_ranking(*args[:3], result["logical_order"], args[4], result["rank_accounting"])
        with self.assertRaisesRegex(ValueError, "missing reviewed prerequisites"):
            validate_ranking(*args, result["rank_accounting"])

    def test_missing_card_or_link_decision_is_not_a_peer(self):
        args = fixture()
        args[4]["cards"].remove("c")
        with self.assertRaisesRegex(ValueError, "rank card review: missing.*c"):
            compile_ranking(*args)
        args = fixture()
        args[4]["links"].pop()
        with self.assertRaisesRegex(ValueError, "rank link review: missing.*bc"):
            compile_ranking(*args)

    def test_duplicates_unknown_and_version_rejected(self):
        for key, value, message in [("cards", ["a", "a", "b", "c"], "duplicate a"),
                                    ("cards", ["a", "b", "c", "d"], "unknown.*d"),
                                    ("version", "2", "version 1.0.0")]:
            args = fixture()
            args[4][key] = value
            with self.assertRaisesRegex(ValueError, message):
                compile_ranking(*args)

    def test_peer_and_ordered_are_local_to_owning_family(self):
        args = fixture()
        args[0].append({"id": "parent", "part": "methods", "children": ["a", "b"], "arrangement": "sequence"})
        args[2][0]["members"].append("parent")
        args[4]["cards"].append("parent")
        result = compile_ranking(*args)
        accounts = {row["card_id"]: row for row in result["rank_accounting"]["cards"]}
        self.assertEqual(accounts["a"]["owner"], "family:parent")
        self.assertEqual(accounts["parent"]["role"], "container")
        self.assertEqual(accounts["parent"]["sibling_rank"], 1)
        self.assertEqual(accounts["c"]["peer_ids"], ["parent"])
        args[0][-1]["arrangement"] = "independent"
        with self.assertRaisesRegex(ValueError, "independent metadata conflicts.*a.*b"):
            compile_ranking(*args)

    def test_parent_is_a_container_even_when_child_is_exact_prerequisite(self):
        args = fixture()
        args[0][1]["children"] = ["a"]
        result = compile_ranking(*args)
        accounts = {row["card_id"]: row for row in result["rank_accounting"]["cards"]}
        self.assertEqual(result["logical_order"][0]["target"], "b")
        self.assertEqual(accounts["b"]["role"], "container")
        self.assertEqual(accounts["a"]["owner"], "family:b")

    def test_true_cycle_vs_collapsed_family_conflict(self):
        args = fixture()
        args[4]["links"][1]["disposition"] = "order"
        with self.assertRaisesRegex(ValueError, "Logical precedence cycle"):
            compile_ranking(*args)
        args = fixture()
        args[0].extend({"id": cid, "part": "methods", "children": children}
                       for cid, children in [("d", []), ("left", ["a", "c"]), ("right", ["b", "d"])])
        args[2][0]["members"].extend(["d", "left", "right"])
        args[4]["cards"].extend(["d", "left", "right"])
        args[3].append({"source": "d", "target": "c", "basis": "An independently reviewed explanatory prerequisite."})
        with self.assertRaisesRegex(ValueError, "collapsed projection conflict.*exact scientific graph is acyclic"):
            compile_ranking(*args)

    def test_block_projection_conflict_distinct_from_scientific_cycle(self):
        args = fixture()
        args[4]["links"][2]["disposition"] = "order"
        args[2][:] = [{"id": "left", "members": ["a", "c"]}, {"id": "right", "members": ["b"]}]
        with self.assertRaisesRegex(ValueError, "Collapsed block projection conflict"):
            compile_ranking(*args)

    def test_explicit_order_cannot_reverse_endpoints_or_use_return(self):
        args = fixture()
        args[3].append({"source": "b", "target": "a", "link_id": "ab", "basis": "Bad reversal"})
        with self.assertRaisesRegex(ValueError, "exact directed endpoints"):
            compile_ranking(*args)
        args[3][0]["link_id"] = "ba"
        with self.assertRaisesRegex(ValueError, "non-order link used"):
            compile_ranking(*args)

    def test_deterministic_grouped_review_and_card_inventory(self):
        args = fixture()
        args[4]["links"][1]["disposition"] = "reference"
        args[4]["links"][1]["basis"] = "Reading references."
        args[4]["links"][2]["basis"] = "Reading references."
        expected = compile_ranking(*args)
        args[4]["links"][1:] = [{"link_ids": ["bc", "ba"], "disposition": "reference",
                                 "basis": "Reading references.", "source_refs": ["P1"]}]
        args[0].reverse()
        args[1].reverse()
        args[4]["cards"].reverse()
        args[2][0]["members"].reverse()
        self.assertEqual(expected, compile_ranking(*args))

    def test_stale_accounting_rejected(self):
        args = fixture()
        result = compile_ranking(*args)
        result["rank_accounting"]["cards"][0]["sibling_rank"] = 5
        with self.assertRaisesRegex(ValueError, "missing or stale derived ranks"):
            validate_ranking(*args[:3], result["logical_order"], args[4], result["rank_accounting"])

    def test_projected_card_endpoints_keep_original_node_identity(self):
        args = fixture()
        args[1][0].update(original_link={"id": "ab", "source": "node_a", "target": "node_b"},
                          endpoint_placements={"source": {"old_id": "node_a", "card_id": "a"},
                                               "target": {"old_id": "node_b", "card_id": "b"}})
        original_order = {"source": "node_a", "target": "node_b", "link_id": "ab", "basis": "Reviewed node prerequisite."}
        args[3].append({**original_order, "source": "a", "target": "b", "original_order": original_order})
        before = copy.deepcopy(args)
        result = compile_ranking(*args)
        self.assertEqual(result["logical_order"][0]["original_order"], original_order)
        self.assertEqual(args, before)

    def test_unlabelled_family_retains_partial_order_and_unrelated_sibling(self):
        args = fixture()
        args[0].append({"id": "parent", "part": "methods", "children": ["a", "b", "c"], "arrangement": None})
        args[2][0]["members"].append("parent")
        args[4]["cards"].append("parent")
        args[4]["scope_notes"] = {"family:parent": "A precedes B; C remains independent context."}
        result = compile_ranking(*args)
        scope = next(row for row in result["rank_accounting"]["scopes"] if row["id"] == "family:parent")
        self.assertEqual(scope["rows"], [["a", "c"], ["b"]])
        self.assertEqual(scope["review_note"], args[4]["scope_notes"]["family:parent"])


if __name__ == "__main__":
    unittest.main()
