import json
import re
import unittest
import subprocess
import tempfile
from copy import deepcopy
from pathlib import Path

from current.pipeline.common import digest, encoded
from current.pipeline.reading import compile_stage, render_html


def fixture():
    packets = [{"id": "P1", "section_id": "S1", "text": "A measured sample.", "pages": [1]},
               {"id": "P2", "section_id": "S2", "text": "A positive result. </script>", "pages": [2]}]
    claims = [{"id": f"C{i}", "natural": text, "evidence": [{"block_id": pid}]}
              for i, (text, pid) in enumerate([
                  ("The sample is measured.", "P1"), ("The sample measurement is calibrated.", "P1"),
                  ("The measurement gives a positive result.", "P2"),
              ], 1)]
    frames = [
        {"id": f"F{i}", "kind": "F", "label": claim["natural"], "predicate": predicate,
         "args": args, "topology": [[*args]], "claim_ids": [claim["id"]]}
        for i, (claim, predicate, args) in enumerate(zip(claims, ["MEASURE", "CALIBRATE", "CORRELATION"], [
            {"ARG0": "N1"}, {"ARG0": "F1", "ARG1": "N1"}, {"ARG0": "N1"},
        ]), 1)
    ]
    frames[2]["significance"] = "nonsignificant"
    noun = {"id": "N1", "kind": "N", "label": "sample", "ground_ids": ["G1"], "local_entry_ids": ["L1"]}
    statistic = {"id": "V1", "kind": "L", "label": "correlation coefficient", "value": .42, "unit": None}
    p1 = {"block_id": "P1", "claims": [{"id": c["id"], "original": c["natural"]} for c in claims[:2]],
          "nodes": [noun, *frames[:2]], "roots": ["B1"], "groups": [
              {"id": "B1", "label": "Measurement sequence", "arrangement": "sequence",
               "children": ["F1", "F2", "N1"], "shared_settings": {}},
          ]}
    p2 = {"block_id": "P2", "claims": [{"id": "C3", "original": claims[2]["natural"]}],
          "nodes": [deepcopy(noun), statistic, frames[2]], "roots": ["F3"], "modifiers": [
              {"source": "F3", "target": "V1", "role": "ARGM-EXT", "claim_ids": ["C3"]},
          ]}
    nodes = [
        {"id": node_id, "label": frame["label"], "claim_ids": [claim["id"]],
         "source_refs": [claim["evidence"][0]["block_id"]], "semantic_refs": [[claim["evidence"][0]["block_id"], frame["id"]]],
         "children": ["M2"] if node_id == "M1" else [], "arrangement": "sequence" if node_id == "M1" else None,
         "part": "results" if node_id == "R1" else "methods", "role": "finding" if node_id == "R1" else "method",
         "performed": node_id != "R1"}
        for node_id, frame, claim in zip(["M1", "M2", "R1"], frames, claims)
    ]
    links = {
        "nodes": nodes, "roots": {"background": [], "methods": ["M1"], "results": ["R1"], "discussion": []},
        "links": [
            {"id": "E1", "source": "M2", "target": "R1", "direction": "directed", "relation": "yields",
             "kind": "study", "basis": "The result uses the calibrated measurement.", "coverage": "produces",
             "claim_ids": ["C2", "C3"], "source_refs": ["P1", "P2"],
             "source_semantic_refs": [["P1", "F2"]], "target_semantic_refs": [["P2", "F3"]]},
            {"id": "E2", "source": "M1", "target": "M2", "direction": "directed", "relation": "precedes calibration",
             "kind": "procedure", "basis": "Calibration follows measurement.", "coverage": "procedure",
             "claim_ids": ["C1", "C2"], "source_refs": ["P1"],
             "source_semantic_refs": [["P1", "F1"]], "target_semantic_refs": [["P1", "F2"]]},
        ],
    }
    structure = {
        "source_graph_sha256": digest(links), "navigation": {"version": "1.0.0"}, "logical_order": [
            {"source": "M1", "target": "M2", "basis": "Calibrate after measuring.", "source_refs": ["P1"]},
            {"source": "M2", "target": "R1", "basis": "Report the result.", "source_refs": ["P2"]},
        ], "view_blocks": [
            {"id": "BM", "part": "methods", "label": "Calibration", "order": 1, "members": ["M1", "M2"], "roots": ["M1"]},
            {"id": "BR", "part": "results", "label": "Results", "order": 1, "members": ["R1"], "roots": ["R1"]},
        ],
    }
    inputs = {
        "source": {"blocks": packets}, "claims": {"claims": claims},
        "local": {"entries": [{"entry_id": "L1", "label": "Study sample", "meaning": "The measured study sample."}]},
        "ground": {"ground": [{"id": "G1", "name": "Sample", "definition": "Set of observations.", "definition_refs": ["P1"]}]},
        "semantic": {"blocks": [p1, p2]}, "links": links, "structure": structure,
    }
    terms = {pid: [{"text": "sample", "semantic_refs": [[pid, "N1"]]}] for pid in ["P1", "P2"]}
    declaration = {
        "paper": {"id": "P", "title": "A measurement", "subtitle": "A synthetic example"},
        "cards": {
            "M1": {"title": "Measure the sample", "semantic_front": "sample → measurement",
                   "natural": "The researchers measured the sample.",
                   "title_semantic_refs": [["P1", "F1"]], "front_terms": terms["P1"]},
            "R1": {"title": "Positive correlation", "semantic_front": "sample ↔ positive correlation (nonsignificant)",
                   "natural": "The sample correlation was positive and nonsignificant.",
                   "title_semantic_refs": [["P2", "F3"]], "front_terms": terms["P2"]},
        },
        "details": [
            {"semantic_ref": ["P1", "F1"], "retained_in": "front", "basis": "The front states this same measurement."},
            {"semantic_ref": ["P1", "F2"], "expression": "Calibration of sample measurement", "terms": terms["P1"]},
            {"semantic_ref": ["P2", "F3"], "expression": "Correlation in the sample", "terms": terms["P2"]},
        ],
        "placements": [{"node_id": "M2", "card_id": "M1", "expression": "Calibrated sample measurement",
                        "terms": terms["P1"], "basis": "This is the calibration of that measurement."}],
        "block_introductions": {
            "BM": {"text": "The researchers measured and calibrated the sample.", "card_ids": ["M1"]},
            "BR": {"text": "The researchers reported the correlation.", "card_ids": ["R1", "M1"]},
        },
        "overview": ["M1", "R1"], "local_targets": {"L1": {"card_id": "M1"}},
    }
    records = {name: {"path": f"{name}.json", "sha256": digest(obj)} for name, obj in inputs.items()}
    return declaration, inputs, records


def detail_groups(groups):
    for group in groups:
        yield group
        yield from detail_groups(group["children"])
        for row in group["rows"]:
            yield from detail_groups(row.get("reading_groups", []))


class ReadingExportTest(unittest.TestCase):
    def test_branch_question_is_projected_once(self):
        draft, inputs, records = fixture()
        cue = {"question": "What does the measurement predict?", "source_refs": ["P2"]}
        next(n for n in inputs["links"]["nodes"] if n["id"] == "R1")["motivation"] = cue
        draft["ground_aliases"] = {inputs["ground"]["ground"][0]["id"]: ["examined measure"]}
        def project():
            doc = compile_stage(draft, inputs, records)["paper.reading.json"]
            self.assertEqual(doc["ground_aliases"], draft["ground_aliases"])
            return next(c for c in doc["cards"] if c["id"] == "R1")
        self.assertEqual(project()["motivation"], cue)
        draft["block_introductions"]["BR"]["text"] = cue["question"]
        self.assertNotIn("motivation", project())

    def test_explicit_front_retention_reaches_reader_without_losing_raw_frame(self):
        draft, inputs, records = fixture()
        reading = compile_stage(draft, inputs, records)["paper.reading.json"]
        first, second = reading["cards"]
        self.assertEqual([list(pair) for pair in first["retained_front_refs"]], [["P1", "F1"]])
        self.assertNotIn("retained_front_refs", second)
        self.assertTrue(any(row.get("semantic_payload", {}).get("frame", {}).get("id") == "F1"
                            for group in detail_groups(first["details"]) for row in group["rows"]))

    def test_rank_overlay_rejects_duplicate_and_ambiguous_link_decisions(self):
        draft, inputs, records = fixture()
        base = {"version": "1.0.0", "cards": ["M1", "M2", "R1"], "links": [
            {"link_ids": ["E1", "E2"], "disposition": "order", "basis": "Reviewed prerequisites.", "source_refs": ["P1", "P2"]}]}
        inputs["structure"]["rank_review"] = base
        row = {"link_id": "E1", "disposition": "order", "basis": "Projection reviewed.", "source_refs": ["P2"]}
        for rows, error in [([{**row, "disposition": "return"}, row], "duplicate link decision E1"),
                            ([{**row, "link_ids": ["E1"]}], "use link_id or link_ids"),
                            ([{"link_ids": ["E1", "E1"], **{k: v for k, v in row.items() if k != "link_id"}}], "duplicate link decision E1")]:
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, error):
                draft["rank_review"] = {"version": "1.0.0", "links": rows}
                compile_stage(draft, inputs, records, require_rank_review=True)
        draft["rank_review"] = {"version": "1.0.0", "links": [row]}
        reading = compile_stage(draft, inputs, records, require_rank_review=True)["paper.reading.json"]
        self.assertEqual(reading["rank_review"]["cards"], ["M1", "R1"])
        self.assertEqual(next(r for r in reading["rank_review"]["links"] if r["link_id"] == "E1")["basis"], row["basis"])

    def test_natural_ref_reuses_the_selected_sentence_verbatim(self):
        draft, inputs, records = fixture()
        normalized = "  The positive sample correlation was nonsignificant.\n"
        inputs["semantic"]["blocks"][1]["claims"][0]["normalized"] = normalized
        records["semantic"]["sha256"] = digest(inputs["semantic"])
        draft["cards"]["M1"].pop("title")
        draft["cards"]["M1"]["natural"] = inputs["claims"]["claims"][0]["natural"]
        draft["cards"]["R1"]["natural"] = normalized
        authored = compile_stage(draft, inputs, records)
        refs = {"M1": {"input": "claims", "id": "C1"}, "R1": {"input": "semantic", "id": "C3"}}
        for card_id, ref in refs.items():
            draft["cards"][card_id].pop("natural")
            draft["cards"][card_id]["natural_ref"] = ref

        before = deepcopy((draft, inputs, records))
        reused = compile_stage(draft, inputs, records)
        self.assertEqual(before, (draft, inputs, records))
        self.assertEqual(reused["paper.reading.json"], authored["paper.reading.json"])
        measure, result = reused["paper.reading.json"]["cards"]
        self.assertEqual(measure["title"], inputs["claims"]["claims"][0]["natural"])
        self.assertEqual(result["title"], "Positive correlation")
        self.assertEqual(result["natural"], normalized)
        evidence = reused["reading-evidence.json"]
        for row in evidence["working_titles"]:
            self.assertEqual(row.pop("natural_ref"), refs[row["card_id"]])
        self.assertEqual(evidence, authored["reading-evidence.json"])

    def test_natural_ref_rejects_invalid_or_unrelated_references(self):
        for ref, diagnostic in (
            (None, "expected an object with input and id"),
            ({"input": "semantic"}, "expected an object with input and id"),
            ({"input": "stage-02", "id": "C1"}, "unknown input stage-02"),
            ({"input": "claims", "id": "C99"}, "unknown claim ID C99"),
            ({"input": "semantic", "id": "C99"}, "unknown claim ID C99"),
            ({"input": "claims", "id": "C2"}, "C2.*not supported by the title's semantic references"),
            ({"input": "claims", "id": "C3"}, "C3.*not supported by the title's semantic references"),
            ({"input": "semantic", "id": "C1"}, "C1.*missing normalized"),
        ):
            with self.subTest(ref=ref):
                draft, inputs, _ = fixture()
                card = draft["cards"]["M1"]
                card.pop("natural")
                card["natural_ref"] = ref
                with self.assertRaisesRegex(ValueError, "M1: natural_ref.*" + diagnostic):
                    compile_stage(draft, inputs)

    def test_natural_ref_rejects_conflicting_or_ambiguous_wording(self):
        draft, inputs, _ = fixture()
        card = draft["cards"]["M1"]
        card["natural_ref"] = {"input": "semantic", "id": "C1"}
        with self.assertRaisesRegex(ValueError, "M1: provide exactly one of natural or natural_ref"):
            compile_stage(draft, inputs)
        card.pop("natural")
        c1 = inputs["semantic"]["blocks"][0]["claims"][0]
        c1["normalized"] = " \t"
        with self.assertRaisesRegex(ValueError, "M1: natural_ref.*C1.*missing normalized"):
            compile_stage(draft, inputs)
        inputs["semantic"]["blocks"][1]["claims"].append(deepcopy(c1))
        with self.assertRaisesRegex(ValueError, "duplicate semantic claim C1"):
            compile_stage(draft, inputs)

    def test_noun_logic_preserves_collection_occurrences_and_member_identities(self):
        draft, inputs, records = fixture()
        packet = inputs["semantic"]["blocks"][0]
        packet["nodes"][0]["members"] = ["N2", "N3"]
        packet["nodes"].extend([
            {"id": identity, "kind": "N", "label": label, "ground_ids": [ground],
             "local_entry_ids": [], "claim_ids": ["C1"]}
            for identity, label, ground in [("N2", "first member", "G2"), ("N3", "second member", "G3")]
        ])
        inputs["ground"]["ground"].extend([
            {"id": identity, "name": identity, "definition": identity, "definition_refs": []}
            for identity in ("G2", "G3")
        ])
        packet["logic"] = [
            {"source": "N1", "target": target, "relation": "has_member", "claim_ids": ["C1"]}
            for target in ("N2", "N3")
        ]
        before = deepcopy((draft, inputs))
        output = compile_stage(draft, inputs)
        self.assertEqual(before, (draft, inputs))
        self.assertEqual(encoded(output), encoded(compile_stage(draft, inputs)))
        edges = output["reading-evidence.json"]["operand_semantic_connections"]
        self.assertEqual([edge["original_relation"] for edge in edges], packet["logic"])
        self.assertEqual([edge["semantic_refs"] for edge in edges],
                         [[["P1", "N1"], ["P1", target]] for target in ("N2", "N3")])
        # Two frame arguments and an explicit ranked noun occurrence remain inspectable.
        self.assertEqual(len(output["paper.reading.json"]["links"]), 1)
        self.assertTrue(all(len(edge["placements"]) == 3 for edge in edges))
        groups = list(detail_groups(output["paper.reading.json"]["cards"][0]["details"]))
        rows = [row for group in groups for row in group["rows"] if "semantic_connection" in row]
        self.assertEqual(len(rows), 6)
        for row in rows:
            target = row["semantic_connection"]["semantic_refs"][1][1]
            self.assertEqual(row["terms"][0]["ground_ids"], ["G2" if target == "N2" else "G3"])
            self.assertEqual(row["semantic_payload"]["target"]["id"], target)
            self.assertEqual(row["semantic_payload"]["source"]["members"], ["N2", "N3"])

    def test_noun_logic_rejects_missing_and_unplaced_endpoints(self):
        draft, inputs, _ = fixture()
        packet = inputs["semantic"]["blocks"][0]
        packet["logic"] = [{"source": "N1", "target": "missing", "relation": "has_member", "claim_ids": ["C1"]}]
        with self.assertRaisesRegex(ValueError, "unknown IDs.*missing"):
            compile_stage(draft, inputs)
        packet["nodes"].extend([
            {"id": identity, "kind": "N", "label": identity, "ground_ids": [], "local_entry_ids": []}
            for identity in ("N2", "N3")
        ])
        packet["logic"] = [{"source": "N2", "target": "N3", "relation": "has_member", "claim_ids": ["C1"]}]
        with self.assertRaisesRegex(ValueError, "no exact reading placement.*N2.*N3"):
            compile_stage(draft, inputs)

    def test_operand_cycles_and_mixed_directions_retain_exact_relations(self):
        draft, inputs, _ = fixture()
        packet = inputs["semantic"]["blocks"][0]
        packet["nodes"].append({"id": "N2", "kind": "N", "label": "member", "ground_ids": [], "local_entry_ids": []})
        packet["logic"] = [
            {"source": "N1", "target": "N2", "relation": "has_member", "claim_ids": ["C1"]},
            {"source": "N2", "target": "N1", "relation": "belongs_to", "claim_ids": ["C1"]},
            {"source": "F1", "target": "N2", "relation": "uses", "claim_ids": ["C1"]},
            {"source": "N2", "target": "F2", "relation": "explains", "claim_ids": ["C2"]},
            {"source": "N1", "target": "N2", "relation": "associated", "direction": "symmetric", "claim_ids": ["C1"]},
        ]
        output = compile_stage(draft, inputs)
        edges = output["reading-evidence.json"]["operand_semantic_connections"]
        self.assertEqual([e["original_relation"] for e in edges], packet["logic"])
        self.assertTrue(all(e["placements"] for e in edges))
        self.assertEqual(encoded(output), encoded(compile_stage(draft, inputs)))
        groups = list(detail_groups(output["paper.reading.json"]["cards"][0]["details"]))
        self.assertTrue(any("← explains" in group["label"] for group in groups))
        self.assertTrue(any("↔ associated" in group["label"] for group in groups))

    def test_operand_evidence_variants_are_not_merged(self):
        draft, inputs, _ = fixture()
        packet = inputs["semantic"]["blocks"][0]
        packet["nodes"].append({"id": "N2", "kind": "N", "label": "member", "ground_ids": [], "local_entry_ids": []})
        packet["logic"] = [
            {"source": "N1", "target": "N2", "relation": "has_member", "claim_ids": [claim]}
            for claim in ("C1", "C2")
        ]
        edges = compile_stage(draft, inputs)["reading-evidence.json"]["operand_semantic_connections"]
        self.assertEqual([edge["claim_ids"] for edge in edges], [["C1"], ["C2"]])
        self.assertNotEqual(edges[0]["id"], edges[1]["id"])

    def test_relation_only_member_retains_owned_values_and_children(self):
        draft, inputs, _ = fixture()
        packet = inputs["semantic"]["blocks"][0]
        packet["nodes"].extend([
            {"id": "N2", "kind": "N", "label": "member", "ground_ids": [], "local_entry_ids": [],
             "children": ["B2"], "shared_settings": {"Threshold": "V2"},
             "calculation": {"operand_refs": ["V2", "V2"]}},
            {"id": "V2", "kind": "L", "label": "member duration", "value": 17, "unit": "ms"},
        ])
        packet["groups"].append({"id": "B2", "label": "Member parameters", "children": ["V2"], "arrangement": None})
        packet["logic"] = [{"source": "N1", "target": "N2", "relation": "has_member", "claim_ids": ["C1"]}]
        packet["modifiers"] = [{"source": "N2", "target": "V2", "role": "ARGM-EXT", "claim_ids": ["C1"]}]
        output = compile_stage(draft, inputs)
        groups = list(detail_groups(output["paper.reading.json"]["cards"][0]["details"]))
        self.assertTrue(any(g.get("semantic_group", {}).get("id") == "B2" for g in groups))
        self.assertTrue(any(row.get("value") == 17 and row.get("unit") == "ms"
                            for group in groups for row in group["rows"]))
        self.assertTrue(any(row.get("value") == 17 for group in groups for row in group["shared_settings"]))
        calculations = [g for g in groups if g.get("calculation")]
        self.assertTrue(calculations)
        self.assertEqual([r["semantic_refs"] for r in calculations[0]["rows"]], [[['P1', 'V2']], [['P1', 'V2']]])

    def test_deterministic_exact_projection(self):
        draft, inputs, records = fixture()
        before = deepcopy((draft, inputs, records))
        output = compile_stage(draft, inputs, records)
        self.assertEqual(encoded(output), encoded(compile_stage(draft, inputs, records)))
        self.assertEqual(before, (draft, inputs, records))
        reading = output["paper.reading.json"]
        self.assertEqual(["M1", "R1"], [card["id"] for card in reading["cards"]])
        self.assertEqual(reading["sources"][1]["text"], inputs["source"]["blocks"][1]["text"])
        self.assertEqual(reading["links"][0]["source"], "M1")
        self.assertEqual(reading["links"][0]["original_link"], inputs["links"]["links"][0])
        self.assertEqual(reading["view_blocks"][0]["members"], ["M1"])
        self.assertEqual(reading["logical_order"][0]["original_order"], inputs["structure"]["logical_order"][1])
        groups = list(detail_groups(reading["cards"][0]["details"]))
        sequence = next(group for group in groups if group["label"] == "Measurement sequence")
        self.assertEqual(sequence["arrangement"], "sequence")
        self.assertEqual([g["semantic_refs"][0][1] for g in sequence["children"]], ["F1", "F2"])
        self.assertEqual(sequence["shared_settings"], [])
        self.assertEqual(sequence["rows"][0]["semantic_refs"], [["P1", "N1"]])
        self.assertEqual(sequence["order"][-1], {"row": sequence["rows"][0]["id"]})
        internal = next(edge for edge in sequence["connections"] if edge["id"] == "E2")
        self.assertEqual(internal["original_link"], inputs["links"]["links"][1])
        self.assertNotEqual(internal["source"], internal["target"])
        self.assertIn("ARG0", [edge.get("semantic_relation") for edge in sequence["connections"]])
        finding = list(detail_groups(reading["cards"][1]["details"]))
        self.assertEqual(finding[0]["rows"][0]["qualifier"], "nonsignificant")
        self.assertEqual(finding[1]["rows"][0]["value"], .42)
        self.assertIn("correlation coefficient", finding[1]["rows"][0]["expression"])
        self.assertEqual(reading["cards"][0]["front_terms"][0]["local_refs"][0]["target"], "M1")
        evidence = output["reading-evidence.json"]
        self.assertEqual([placement["kind"] for placement in evidence["placements"]],
                         ["main_card", "detail", "main_card"])
        self.assertEqual(evidence["internal_logical_order"], [inputs["structure"]["logical_order"][0]])

    def test_diagnostic_identifies_ambiguous_frame(self):
        draft, inputs, _ = fixture()
        inputs["links"]["nodes"][0]["semantic_refs"].append(["P1", "F2"])
        with self.assertRaisesRegex(ValueError, r"F2.*M1.*M2"):
            compile_stage(draft, inputs)
        draft["details"][1]["card_id"] = "M2"
        compile_stage(draft, inputs)

    def test_diagnostic_identifies_missing_binding(self):
        draft, inputs, _ = fixture()
        draft["details"][2]["terms"] = []
        with self.assertRaisesRegex(ValueError, r"F3.*N1.*G1.*L1"):
            compile_stage(draft, inputs)

    def test_single_exact_detail_can_supply_the_placement_wording(self):
        draft, inputs, _ = fixture()
        draft["placements"][0].pop("expression")
        draft["placements"][0].pop("terms")
        output = compile_stage(draft, inputs)
        detail_id = output["reading-evidence.json"]["detail_placements"][0]["detail_id"]
        groups = detail_groups(output["paper.reading.json"]["cards"][0]["details"])
        exact = next(group for group in groups if group["id"] == detail_id)
        self.assertEqual(exact["semantic_refs"], [["P1", "F2"]])

    def test_cross_card_semantic_reference_requires_exact_review(self):
        draft, inputs, _ = fixture()
        draft["placements"] = []
        draft["cards"]["M2"] = {
            "title": "Calibrate the measurement", "semantic_front": "sample measurement → calibration",
            "natural": "The researchers calibrated the sample measurement.",
            "title_semantic_refs": [["P1", "F2"]], "front_terms": draft["cards"]["M1"]["front_terms"],
        }
        with self.assertRaisesRegex(ValueError, r"F2.*F1.*review exact semantic navigation"):
            compile_stage(draft, inputs)
        draft["semantic_connection_reviews"] = [{
            "source": ["P1", "F2"], "target": ["P1", "F1"], "kind": "frame_argument", "relation": "ARG0",
            "basis": "The calibrated measurement refers to the original measurement.", "link_id": "E2",
            "source_text": "sample measurement",
        }]
        with self.assertRaisesRegex(ValueError, "does not preserve exact endpoint scope"):
            compile_stage(draft, inputs)
        draft["semantic_connection_reviews"][0].pop("link_id")
        output = compile_stage(draft, inputs)
        edge = output["reading-evidence.json"]["cross_card_semantic_connections"][0]
        self.assertEqual(edge["semantic_refs"], [["P1", "F2"], ["P1", "F1"]])
        self.assertEqual((edge["source_card"], edge["target_card"]), ("M2", "M1"))
        self.assertEqual(output["paper.reading.json"]["links"][:2], inputs["links"]["links"])
        visible = output["paper.reading.json"]["links"][2]
        self.assertEqual((visible["source"], visible["target"]), ("M2", "M1"))
        self.assertEqual(visible["source_semantic_refs"], [["P1", "F2"]])
        self.assertEqual(visible["target_semantic_refs"], [["P1", "F1"]])
        self.assertEqual(visible["origin"], "stage03b")
        matched = {**deepcopy(inputs["links"]["links"][1]), "id": "E3", "source": "M2", "target": "M1",
                   "source_semantic_refs": [["P1", "F2"]], "target_semantic_refs": [["P1", "F1"]],
                   "relation": "refers to"}
        inputs["links"]["links"].append(matched)
        draft["semantic_connection_reviews"][0]["link_id"] = "E3"
        output = compile_stage(draft, inputs)
        self.assertEqual(output["paper.reading.json"]["links"], inputs["links"]["links"])

    def test_ranked_nouns_and_literals_keep_their_explicit_order(self):
        for arrangement in ("sequence", "simultaneous", "either"):
            with self.subTest(arrangement=arrangement):
                draft, inputs, _ = fixture()
                packet = inputs["semantic"]["blocks"][0]
                packet["nodes"].append({"id": "V1", "kind": "L", "label": "threshold", "value": 8, "unit": "Hz"})
                packet["groups"][0].update(arrangement=arrangement, children=["N1", "F1", "V1", "F2"])
                output = compile_stage(draft, inputs)
                group = next(g for g in detail_groups(output["paper.reading.json"]["cards"][0]["details"])
                             if g.get("semantic_group"))
                by_id = {item["id"]: item["semantic_refs"][0][1] for item in group["rows"] + group["children"]}
                self.assertEqual([by_id[next(iter(item.values()))] for item in group["order"]], ["N1", "F1", "V1", "F2"])
                self.assertEqual(group["shared_settings"], [])
                self.assertEqual(group["rows"][1]["value"], 8)

    def test_frame_and_operand_settings_and_direct_children_resolve_values(self):
        draft, inputs, _ = fixture()
        packet = inputs["semantic"]["blocks"][0]
        packet["nodes"].extend([
            {"id": "V1", "kind": "L", "label": "detector cutoff", "value": 8, "unit": "Hz"},
            {"id": "V2", "kind": "L", "label": "exposure", "value": 2, "unit": "s"},
            {"id": "V3", "kind": "L", "label": "temperature", "value": 20, "unit": "C"},
        ])
        packet["nodes"][1].update(shared_settings={"Detector threshold": "V1"}, children=["V2"])
        packet["nodes"][0].update(shared_settings={"Temperature": "V3"})
        output = compile_stage(draft, inputs)
        groups = list(detail_groups(output["paper.reading.json"]["cards"][0]["details"]))
        frame = next(g for g in groups if g.get("semantic_refs") == [["P1", "F1"]])
        self.assertEqual(frame["shared_settings"][0]["value"], 8)
        self.assertIn("detector cutoff (8 Hz)", frame["shared_settings"][0]["expression"])
        self.assertTrue(any(row.get("value") == 2 for g in groups for row in g["rows"]))
        self.assertTrue(any(row.get("value") == 20 for g in groups for row in g["shared_settings"]))
        self.assertEqual(packet["nodes"][1]["children"], ["V2"])

    def test_parallel_logic_evidence_is_preserved(self):
        draft, inputs, _ = fixture()
        inputs["semantic"]["blocks"][0]["logic"] = [
            {"source": "F2", "target": "F1", "relation": "supports", "claim_ids": [cid]}
            for cid in ("C1", "C2")
        ]
        output = compile_stage(draft, inputs)
        edges = [edge for g in detail_groups(output["paper.reading.json"]["cards"][0]["details"])
                 for edge in g.get("connections", []) if edge.get("semantic_relation") == "supports"]
        self.assertEqual(len(edges), 2)
        self.assertNotEqual(edges[0]["id"], edges[1]["id"])
        self.assertEqual([edge["claim_ids"] for edge in edges], [["C1"], ["C2"]])

    def test_calculation_only_operands_preserve_resolved_values_order_and_repetition(self):
        draft, inputs, _ = fixture()
        packet = inputs["semantic"]["blocks"][0]
        packet["nodes"].extend([
            {"id": "V8", "kind": "L", "label": "detector-cutoff", "value": 8, "unit": "Hz"},
            {"id": "V2", "kind": "L", "label": "comparison cutoff", "value": 2, "unit": "Hz"},
        ])
        calculation = {"formula": "a - b + a", "operand_refs": ["V8", "V2", "V8"]}
        packet["nodes"][1]["calculation"] = deepcopy(calculation)
        before = deepcopy(inputs)
        output = compile_stage(draft, inputs)
        groups = list(detail_groups(output["paper.reading.json"]["cards"][0]["details"]))
        group = next(g for g in groups if g.get("calculation") == calculation)
        self.assertEqual(group["calculation"], calculation)
        self.assertEqual([r["semantic_refs"][0][1] for r in group["rows"]], ["V8", "V2", "V8"])
        self.assertEqual([r["operand_position"] for r in group["rows"]], [1, 2, 3])
        self.assertEqual([r["value"] for r in group["rows"]], [8, 2, 8])
        self.assertTrue(all(r["unit"] == "Hz" for r in group["rows"]))
        self.assertIn("detector-cutoff (8 Hz)", group["rows"][0]["expression"])
        self.assertEqual(len({r["id"] for r in group["rows"]}), 3)
        self.assertEqual([item["row"] for item in group["order"]], [r["id"] for r in group["rows"]])
        self.assertEqual(before, inputs)

    def test_cross_card_logic_and_relationship_refs_are_visible(self):
        draft, inputs, _ = fixture()
        draft["placements"] = []
        draft["cards"]["M2"] = {
            "title": "Calibrate the measurement", "semantic_front": "sample measurement → calibration",
            "natural": "The researchers calibrated the sample measurement.",
            "title_semantic_refs": [["P1", "F2"]], "front_terms": draft["cards"]["M1"]["front_terms"],
        }
        packet = inputs["semantic"]["blocks"][0]
        packet["nodes"][2]["relationship_ref"] = "F1"
        packet["logic"] = [{"source": "F2", "target": "F1", "relation": "supports", "claim_ids": [cid]}
                           for cid in ("C1", "C2")]
        draft["semantic_connection_reviews"] = [
            {"source": ["P1", "F2"], "target": ["P1", "F1"], "kind": kind, "relation": relation,
             "basis": "The reviewed local relationship connects these two exact statements."}
            for kind, relation in (("frame_argument", "ARG0"), ("relationship_ref", "relationship_ref"),
                                   ("logic", "supports"))
        ]
        output = compile_stage(draft, inputs)
        exported = [e for e in output["paper.reading.json"]["links"] if e.get("origin") == "stage03b"]
        self.assertEqual(len(exported), 4)
        self.assertEqual(len({e["id"] for e in exported}), 4)
        self.assertEqual([e["claim_ids"] for e in exported if e["kind"] == "logic"], [["C1"], ["C2"]])
        self.assertTrue(all(e["source"] == "M2" and e["target"] == "M1" for e in exported))
        # A direction-correct link with a wider endpoint scope is also rejected.
        wider = {**deepcopy(inputs["links"]["links"][1]), "id": "E3", "source": "M2", "target": "M1",
                 "source_semantic_refs": [["P1", "F2"]], "target_semantic_refs": [["P1", "F1"], ["P1", "F2"]]}
        inputs["links"]["links"].append(wider)
        draft["semantic_connection_reviews"][0]["link_id"] = "E3"
        with self.assertRaisesRegex(ValueError, "does not preserve exact endpoint scope"):
            compile_stage(draft, inputs)

    def test_multiframe_internal_subset_gets_exact_scope_detail(self):
        draft, inputs, _ = fixture()
        packet = inputs["semantic"]["blocks"][0]
        for fid in ("F4", "F5"):
            frame = {**deepcopy(packet["nodes"][2]), "id": fid, "args": {}, "label": "Extra " + fid}
            packet["nodes"].append(frame)
            packet["groups"][0]["children"].append(fid)
            inputs["links"]["nodes"][1]["semantic_refs"].append(["P1", fid])
            draft["details"].append({"semantic_ref": ["P1", fid], "expression": frame["label"]})
        inputs["links"]["links"][1]["target_semantic_refs"] = [["P1", "F2"], ["P1", "F4"]]
        output = compile_stage(draft, inputs)
        groups = list(detail_groups(output["paper.reading.json"]["cards"][0]["details"]))
        edge = next(e for g in groups for e in g.get("connections", []) if e["id"] == "E2")
        endpoint = next(g for g in groups if g["id"] == edge["target"])
        self.assertEqual(endpoint["semantic_refs"], [["P1", "F2"], ["P1", "F4"]])
        self.assertEqual([r["semantic_refs"][0] for r in endpoint["rows"]], endpoint["semantic_refs"])
        self.assertTrue(endpoint["exact_endpoint_scope"])
        draft["internal_endpoints"] = {"E2": {"target": ["P1", "F2"]}}
        with self.assertRaisesRegex(ValueError, "single-frame override cannot replace exact scope"):
            compile_stage(draft, inputs)

    def test_portable_validator_and_rank_audit(self):
        draft, inputs, records = fixture()
        output = compile_stage(draft, inputs, records)
        scripts = Path(__file__).resolve().parents[2] / "skills/diana-reading-transfer/scripts/reader"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "paper.reading.json"
            path.write_bytes(encoded(output["paper.reading.json"]))
            for script in ("validate-reading.mjs", "audit-ranked.mjs"):
                command = ["node", str(scripts / script), str(path)]
                if script == "audit-ranked.mjs":
                    command.append(str(Path(directory) / "rank-audit"))
                result = subprocess.run(command, text=True,
                                        capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_portable_preload_escapes_script_content(self):
        draft, inputs, records = fixture()
        reading = compile_stage(draft, inputs, records)["paper.reading.json"]
        template = Path(__file__).resolve().parents[2] / "skills/diana-reading-transfer/assets/reader.html"
        html = render_html(reading, template)
        payload = re.search(r'<script id="diana-preloaded-reading" type="application/json">(.*?)</script>',
                            html, re.DOTALL)[1]
        self.assertEqual(json.loads(payload), json.loads(encoded(reading)))
        self.assertIn(r"\u003c/script\u003e", payload)
        self.assertEqual(html.count("initialPaper:JSON.parse"), 1)


if __name__ == "__main__":
    unittest.main()
