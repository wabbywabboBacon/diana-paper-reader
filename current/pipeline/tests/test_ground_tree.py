"""Single-paper coverage, dependency direction and companion replay."""
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory

from current.pipeline import common, ground_axes, ground_tree as gt


def entry(tag, name, links):
    return dict(tag=tag, topic="Motion", links=links, name=name,
                definition="Definition of " + name, basis="Background",
                reading=dict(explanation="Meaning of " + name, example="Imagine motion.", why="To study motion."))


class TreeTests(TestCase):
    def setUp(self):
        self.binding = {"revision": "one", "scope": {"mode": "methods", "excluded_block_ids": ["B2"]}}
        self.originals = {"V": dict(name="Speed", definition="Distance per unit time.",
                                    record_sha256="f" * 64, provenance={"evidence_blocks": ["B1"]})}
        self.draft = gt.starter(self.binding, self.originals)
        self.rows = self.draft["entries"]
        speed = self.rows["V"]
        speed.update(tag="Quantity", topic="Motion", links=[
            ["A", "related", "general", "background", "Motion is being described."],
            ["B", "prerequisite", "local", "paper", "Divide the distance by elapsed time.", "Uniform motion"]],
            operation=dict(inputs=["B"], action="Divide by duration", output="Speed"),
            reading=dict(explanation="How fast you move.", example="A metre each second.", why="Compare speeds."),
            external={"B2": "Timing protocol outside this selection."})
        self.rows.update(A=entry("Concept", "Motion", []), B=entry("Quantity", "Distance", []),
                         M=entry("Method", "Speed comparison", [
                             ["V", "prerequisite", "general", "background", "Compare two speeds."]]))
        speed["reuse"] = {"M": "The method uses speed directly."}

    def resolve(self):
        return gt.resolve(self.binding, self.originals, self.draft)

    def build(self):
        nodes, edges, errors, gaps = self.resolve()
        self.assertEqual((errors, gaps), ([], []))
        return gt.artifacts(self.binding, self.draft, nodes, edges)

    def test_portable_attachment_checks_revision_and_explanation_identity(self):
        from current.pipeline.reading_ground import attach
        self.binding.update(ground_sha256="ground-v1", source_sha256="source-v1")
        self.draft["binding_sha256"] = common.digest(self.binding)
        document = {"grounds": [{"ground_id": "V", "name": "Speed",
                                "definition": self.originals["V"]["definition"]}],
                    "provenance": {"input_sha256": {"ground": "ground-v1", "source": "source-v1"}}}
        with TemporaryDirectory() as folder:
            out = Path(folder) / "tree"
            gt.publish(out, self.build())
            copy = attach(document, out)
            self.assertNotIn("ground_tree", document)
            self.assertEqual(len(copy["ground_tree"]["tree"]["nodes"]), 4)
            document["provenance"]["input_sha256"]["ground"] = "different"
            with self.assertRaisesRegex(ValueError, "revision"):
                attach(document, out)
            document["provenance"]["input_sha256"]["ground"] = "ground-v1"
            document["grounds"][0]["definition"] = "Different meaning"
            with self.assertRaisesRegex(ValueError, "definition"):
                attach(document, out)
            common.write(out / gt.READING, {})
            with self.assertRaisesRegex(ValueError, "modified Ground artifact"):
                attach(document, out)

    def test_incoming_needs_confirmation_even_with_an_external_pointer(self):
        del self.rows["V"]["reuse"]
        del self.rows["M"]["reading"]
        _, _, errors, gaps = self.resolve()
        self.assertIn("M.reading", errors[0])
        self.assertEqual(gaps, [{"id": "V", "column": "Method", "incoming": ["M"]}])
        self.rows["V"]["reuse"] = {"B": "Already available."}
        self.assertIn("incoming link", str(self.resolve()[2]))

    def test_incoming_enables_browsing_without_reversing_prerequisite(self):
        files = self.build()
        tree, report = files[gt.TREE], files["validation.json"]
        self.assertEqual(report["external"], 1)
        self.assertEqual(report["reused"], 1)
        self.assertNotIn("definition", tree["nodes"]["V"])
        self.assertEqual(tree["axes"]["required"], ["B", "V"])
        self.assertEqual(tree["axes"]["related_only"], ["A", "M"])
        self.assertEqual(tree["axes"]["prerequisites"]["M"], ["V"])
        self.assertEqual(tree["axes"]["reverse"]["V"]["prerequisite"], ["M"])
        self.assertEqual(len(tree["edges"]), 3)

    def test_reading_rewrite_changes_only_reading_and_manifest(self):
        before = self.build()
        self.rows["V"]["reading"]["example"] = "A car crosses a bridge."
        after = self.build()
        self.assertEqual(before[gt.TREE], after[gt.TREE])
        self.assertNotEqual(before[gt.READING], after[gt.READING])
        self.assertNotEqual(before["manifest.json"], after["manifest.json"])

    def test_operation_inputs_do_not_add_prerequisites_or_fill_columns(self):
        speed = self.rows["V"]
        speed["definition_roles"] = {"B": "feature"}
        # A has a related link. M has only a reverse link, so treating its
        # presence in the calculation as a direct edge would invent a cycle.
        speed["operation"]["inputs"] = ["B", "A", "M"]
        tree = self.build()[gt.TREE]
        self.assertEqual(tree["nodes"]["V"]["operation"], speed["operation"])
        self.assertEqual(tree["nodes"]["V"]["definition_roles"], {"B": "feature"})
        self.assertEqual(tree["axes"]["prerequisites"]["V"], ["B"])
        self.assertEqual(tree["axes"]["related_only"], ["A", "M"])
        self.assertEqual(len(tree["edges"]), 3)
        self.assertEqual(next(edge["condition"] for edge in tree["edges"] if edge["target"] == "B"),
                         "Uniform motion")
        del speed["reuse"]
        self.assertEqual(self.resolve()[3], [{"id": "V", "column": "Method", "incoming": ["M"]}])

    def test_operation_inputs_require_resolved_nonself_ids(self):
        for inputs in (["gone"], ["V"], [None], "B"):
            with self.subTest(inputs=inputs):
                self.rows["V"]["operation"]["inputs"] = inputs
                self.assertIn("operation input", str(self.resolve()[2]))

    def test_definition_roles_match_only_confirmed_direct_links_without_a_limit(self):
        speed = self.rows["V"]
        for roles in ([], {"B": "topic"}, {}, {"B": "class", "A": "feature"}, {"gone": "class"}):
            with self.subTest(roles=roles):
                speed["definition_roles"] = roles
                self.assertIn("definition_roles", str(self.resolve()[2]))
        self.rows["C"] = entry("Quantity", "Elapsed time", [])
        speed["links"][0][1] = "prerequisite"
        speed["links"].append(["C", "prerequisite", "general", "background", "Duration of motion."])
        speed["definition_roles"] = {"A": "class", "B": "feature", "C": "feature"}
        tree = self.build()[gt.TREE]
        self.assertEqual(tree["axes"]["prerequisites"]["V"], ["A", "B", "C"])

    def test_invalid_sources_inputs_duplicates_and_stale_targets(self):
        self.rows["V"]["external"] = {"B1": "In scope."}
        self.assertIn("not outside", str(self.resolve()[2]))
        self.rows["V"].pop("external")
        self.rows["V"]["operation"]["inputs"] = ["gone"]
        self.rows["V"]["links"].extend([self.rows["V"]["links"][0],
                                        ["gone", "related", "local", "paper", "Missing"]])
        self.rows["M"]["links"][0][3] = "paper"
        self.rows["clone"] = dict(self.rows["B"])
        errors = str(self.resolve()[2])
        for issue in ("operation input gone", "duplicate target", "missing target",
                      "invalid basis", "duplicate Ground"):
            self.assertIn(issue, errors)
        self.binding["revision"] = "two"
        with self.assertRaisesRegex(ValueError, "stale tree draft"):
            self.resolve()

    def test_graph_failure_before_encoding_and_output_modification_detection(self):
        with TemporaryDirectory() as temp, patch.object(
                gt.ground_binding, "load_inventory", return_value=(self.binding, self.originals)):
            base = Path(temp)
            args = SimpleNamespace(action="prepare", run=base, delivery=None, work=base / "work",
                                   out=base / "tree", lexical=False, model_setup=None)
            gt.execute(args)
            self.rows["B"]["links"].append(["V", "prerequisite", "general", "background", "Cycle"])
            common.write(args.work / "decisions.json", self.draft)
            args.action = "compile"
            with self.assertRaisesRegex(ValueError, "cycle"):
                gt.execute(args)
            self.assertFalse(args.out.exists())
            self.rows["B"]["links"].clear()
            common.write(args.work / "decisions.json", self.draft)
            args.lexical = True
            gt.execute(args)
            args.action = "validate"
            self.assertEqual(gt.execute(args)["status"], "PASS")
            common.write(args.out / gt.READING, {})
            with self.assertRaisesRegex(ValueError, "modified tree output"):
                gt.execute(args)
            common.write(args.work / "inventory.json", {})
            with self.assertRaisesRegex(ValueError, "modified inventory"):
                gt.execute(args)

    def test_empty_selection_has_no_invented_roots(self):
        self.assertEqual(ground_axes.build_axes({}, [])["required"], [])

    def test_cache_rejects_edits_and_stale_scientific_text(self):
        nodes, *_ = self.resolve()
        with TemporaryDirectory() as temp:
            work = Path(temp)
            setup = work / "setup.json"
            common.write(setup, {"model": "fixture", "revision": "one"})
            with patch.object(gt, "_model_vectors", return_value={k: [1, 0] for k in nodes}):
                before = gt.vectors_for(nodes, work, setup)
            self.assertEqual(before, gt.vectors_for(nodes, work, None, verify=True))
            cache = common.load(work / "vectors.json")
            cache["vectors"]["V"] = [0, 1]
            common.write(work / "vectors.json", cache)
            with self.assertRaisesRegex(ValueError, "corrupt"):
                gt.vectors_for(nodes, work, None, verify=True)
            nodes["V"]["definition"] += " Revised."
            with self.assertRaisesRegex(ValueError, "stale"):
                gt.vectors_for(nodes, work, None, verify=True)
