import copy
import json
import math
import unittest

from current.pipeline.ground_axes import build_axes


def node(name, topic="Dynamics", *, original=True, tag="Concept"):
    return {"name": name, "definition": f"Definition of {name}", "tag": tag,
            "topic": topic, "original": original}


def edge(a, b, kind="prerequisite", scope="general"):
    return {"source": a, "target": b, "type": kind, "scope": scope, "condition": ""}


def leaves(tree):
    if isinstance(tree, str):
        return [tree]
    return [k for branch in tree["children"] for k in leaves(branch)]


class GroundDependencyTests(unittest.TestCase):
    def test_all_inputs_and_optional_branch(self):
        nodes = {k: node(k, original=k in ("goal", "other"))
                 for k in ("goal", "other", "a", "b", "base", "tool", "optional-base")}
        edges = [edge("goal", "a"), edge("goal", "b", scope="local"), edge("a", "base"),
                 edge("goal", "base"), edge("other", "base"), edge("goal", "tool", "related"),
                 edge("tool", "goal", "related"), edge("tool", "optional-base")]
        result = build_axes(nodes, edges)
        self.assertEqual(result["prerequisites"]["goal"], ["a", "b", "base"])
        self.assertEqual(result["reverse"]["base"]["prerequisite"], ["a", "goal", "other"])
        self.assertEqual(result["reverse"]["goal"], {"prerequisite": [], "related": ["tool"]})
        self.assertEqual(set(result["reverse"]), set(nodes))
        self.assertEqual(result["ranks"], {"a": 2, "b": 1, "base": 1, "goal": 3, "other": 2,
                                           "optional-base": 1, "tool": 2})
        self.assertEqual(result["required"], ["b", "base", "a", "other", "goal"])
        self.assertEqual(result["learning_roots"], ["b", "base"])
        self.assertEqual(result["related_only"], ["optional-base", "tool"])
        self.assertCountEqual(leaves(result["topics"]["Dynamics"]), nodes.keys())

    def test_optional_becomes_required_when_a_second_original_needs_it(self):
        nodes = {"x": node("x"), "y": node("y"), "z": node("z", original=False)}
        result = build_axes(nodes, [edge("x", "z", "related"), edge("y", "z")])
        self.assertEqual(result["learning_roots"], ["x", "z"])
        self.assertEqual(result["related_only"], [])
        self.assertEqual(result["reverse"]["z"], {"related": ["x"], "prerequisite": ["y"]})

    def test_unreachable_or_only_points_back_to_original(self):
        nodes = {"x": node("x"), "y": node("y", original=False)}
        for edges in ([], [edge("y", "x", "related")]):
            with self.assertRaisesRegex(ValueError, "unreachable.*y"):
                build_axes(nodes, edges)

    def test_prerequisite_cycles_even_in_optional_subgraph(self):
        nodes = {k: node(k, original=k == "x") for k in "xyz"}
        for edges in ([edge("x", "x"), edge("x", "y"), edge("y", "z")],
                      [edge("x", "y", "related"), edge("y", "z"), edge("z", "y")],
                      [edge("x", "y"), edge("y", "z", scope="local"), edge("z", "x")]):
            with self.assertRaisesRegex(ValueError, "prerequisite cycle: .* -> "):
                build_axes(nodes, edges)

    def test_invalid_graph_data(self):
        for edges in ([edge("x", "missing")], [edge("x", "y", "unknown")],
                      [edge("x", "y", scope="other")]):
            with self.assertRaises(ValueError):
                build_axes({"x": node("x"), "y": node("y")}, edges)
        for field, value in (("topic", " "), ("original", 1), ("tag", "Other")):
            with self.assertRaisesRegex(ValueError, "x: invalid"):
                build_axes({"x": {**node("x"), field: value}}, [])


class GroundTopicTests(unittest.TestCase):
    def test_reviewed_topics_mixed_tags_and_leaf_weighted_average_link(self):
        nodes = {"a": node("a"), "b": node("b", tag="Method"), "c": node("c", tag="Quantity"),
                 "d": node("d"), "e": node("e", "Other")}
        vectors = {"a": [1, 0], "b": [2, 0], "c": [3, 4], "d": [-1, 0], "e": [1, 0]}
        result = build_axes(nodes, [], vectors)
        self.assertEqual(result["similarity"]["vector_source"], "provided")
        self.assertEqual(result["topics"]["Other"], "e")
        ab = {"children": ["a", "b"], "distance": 0.25}
        abc = {"children": ["c", ab], "distance": 0.55}
        # Mean of d-to-a, d-to-b and d-to-c. The two-leaf subtree counts twice.
        self.assertEqual(result["topics"]["Dynamics"], {"children": ["d", abc], "distance": 1.65})

    def test_direction_weight_and_inverse_frequency(self):
        nodes = {k: node(k, "Pair" if k in "ab" else "Inputs") for k in "abuv"}
        vectors = {k: [1] for k in nodes}

        def distance(edges):
            return build_axes(nodes, edges, vectors)["topics"]["Pair"]["distance"]

        shared = [edge("a", "u"), edge("b", "u")]
        self.assertEqual(distance(shared), 0.0)
        self.assertEqual(distance([edge("a", "u"), edge("u", "b")]), 0.25)
        extra = edge("v", "a", "related")
        up, assoc = 1 + math.log(5 / 3), 0.5 * (1 + math.log(5 / 2))
        expected = round(0.25 * (1 - up / (up + assoc)), 5)
        self.assertEqual(distance(shared + [extra]), expected)
        self.assertEqual(distance(shared + [edge("a", "v", "related")]), expected)
        self.assertEqual(distance(shared + [extra, edge("a", "v", "related")]), expected)

    def test_stable_fallback_and_reading_isolation(self):
        nodes = {k: node("临界温度" if k in "ab" else "neural activity") for k in "abcd"}
        edges = [edge("a", "b", "related"), edge("c", "d", "related")]
        before = copy.deepcopy((nodes, edges))
        result = build_axes(nodes, edges)
        self.assertEqual(before, (nodes, edges))
        self.assertEqual(result["similarity"]["vector_source"], "lexical_tf_idf")
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        nodes["a"].update(explanation="unrelated", example="b", why="c")
        reversed_nodes = dict(reversed(list(nodes.items())))
        self.assertEqual(json.dumps(result), json.dumps(build_axes(reversed_nodes, edges[::-1])))
        self.assertEqual([leaves(x) for x in result["topics"]["Dynamics"]["children"]],
                         [["a", "b"], ["c", "d"]])

    def test_malformed_vectors_never_silently_fall_back(self):
        nodes = {"a": node("a"), "b": node("b")}
        for vectors in ({}, {"a": [1]}, {"a": [1], "b": [1, 2]}, {"a": [1], "b": [0]},
                        {"a": [float("inf")], "b": [1]}, {"a": [float("nan")], "b": [1]},
                        {"a": [True], "b": [1]}, {"a": [1], "b": [1], "other": [1]}):
            with self.assertRaisesRegex(ValueError, "vector"):
                build_axes(nodes, [], vectors)
