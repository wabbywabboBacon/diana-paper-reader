import copy
import json
import tempfile
import unittest
from pathlib import Path

from current.pipeline.agent_inputs import decode_packet, encode_packet, verify_inventory, write_agent_inputs
from current.pipeline.common import encoded, load


class PacketTests(unittest.TestCase):
    def setUp(self):
        block = {"id": "B1", "text": "Repeated term, distinct conditions."}
        self.source = {
            "block_id": "B1", "block": block, "blocks": [block], "context_blocks": [],
            "local": [{"entry_id": "E1", "meaning": "sample", "label": "specimen"}],
            "mentions": [
                {"entry_id": "E1", "local_meaning": "sample", "start": 0, "ground_ids": ["G1"]},
                {"entry_id": "E1", "local_meaning": "sample after rest", "start": 15, "ground_ids": ["G2"]},
                {"entry_id": "E1", "context": {"enclosure": "indoor"}},
                {"entry_id": "E1", "local_meaning": None},
            ]}
        self.compact = encode_packet(self.source)

    def test_exact_rebuild_retains_scientific_identity_absence_and_null(self):
        self.assertEqual(self.compact["meanings"], ["sample", "sample after rest"])
        self.assertEqual(self.compact["packet"]["block_ref"], "B1")
        self.assertNotIn("block", self.compact["packet"])
        self.assertEqual(self.source, decode_packet(self.compact))
        self.assertEqual(encoded(self.compact), encoded(encode_packet(decode_packet(self.compact))))
        self.assertNotIn("local_meaning_ref", self.compact["packet"]["mentions"][2])

    def test_different_primary_block_with_same_id_is_not_aliased(self):
        value = copy.deepcopy(self.source)
        value["block"] = {**value["block"], "text": "Another wording"}
        result = encode_packet(value)
        self.assertNotIn("block_ref", result["packet"])
        self.assertEqual(decode_packet(result), value)

    def test_saved_view_has_one_readable_record_or_meaning_per_line(self):
        self.source["mentions"][0]["text"] = 'β "term"\nnext line'
        with tempfile.TemporaryDirectory() as directory:
            index = write_agent_inputs("03b", {}, {}, directory, {"B1": self.source})
            path = Path(directory) / "agent" / index["packets"]["B1"]
            raw = path.read_bytes()
            self.assertEqual(decode_packet(load(path)), self.source)
            lines = [line.strip().removesuffix(",") for line in raw.decode("utf-8").splitlines()]
            compact = encode_packet(self.source)
            for row in compact["packet"]["mentions"] + compact["meanings"]:
                self.assertIn(json.dumps(row, sort_keys=True, ensure_ascii=False), lines)
            write_agent_inputs("03b", {}, {}, directory, {"B1": self.source})
            self.assertEqual(raw, path.read_bytes())

    def test_invalid_indices_forged_references_and_missing_field(self):
        for bad in (-1, True, "0", 3):
            with self.subTest(index=bad):
                invalid = copy.deepcopy(self.compact)
                invalid["packet"]["mentions"][0]["local_meaning_ref"] = bad
                with self.assertRaisesRegex(ValueError, "invalid local_meaning_ref"):
                    decode_packet(invalid)
        for mutation in (lambda row: row.pop("local_meaning_ref"),
                         lambda row: row.update(local_meaning_ref=1),
                         lambda row: row.update(ground_ids=["G2"])):
            invalid = copy.deepcopy(self.compact)
            mutation(invalid["packet"]["mentions"][0])
            with self.assertRaisesRegex(ValueError, "integrity mismatch"):
                decode_packet(invalid)
        invalid = copy.deepcopy(self.compact)
        invalid["packet"]["block_ref"] = "absent"
        with self.assertRaisesRegex(ValueError, "block_ref"):
            decode_packet(invalid)
        self.source["mentions"][2]["local_meaning_ref"] = 0
        with self.assertRaisesRegex(ValueError, "reserved field"):
            encode_packet(self.source)


class InventoryTests(unittest.TestCase):
    def setUp(self):
        source = {"sections": [{"id": "methods"}, {"id": "results"}],
                  "blocks": [{"id": "B1", "section_id": "methods"}, {"id": "B2", "section_id": "results"}]}
        claim = {"id": "C1", "natural": "Rest precedes observation.", "children": ["A1"],
                 "evidence": [{"block_id": "B1"}, {"block_id": "B2"}]}
        atom = {"id": "A1", "natural": "Observation followed rest.", "evidence": [{"block_id": "B2"}]}
        context = {"context": {"condition": "rested"}, "entry_id": "B1.R1", "start": 3, "end": 7, "from": "C1"}
        packet = {"block_id": "B1", "claims": [{"id": "C1", "normalized": claim["natural"]},
                                               {"id": "A1", "normalized": "After rest, observation occurred."}],
                  "labels": {"G1": "rest condition"},
                  "nodes": [{"id": "N1", "kind": "N", "meaning_bindings": [context]},
                            {"id": "F1", "args": {"ARG0": "N1"}, "claim_ids": ["C1"]}],
                  "groups": [{"id": "root", "children": ["sub"]}, {"id": "sub", "children": ["F1"]}],
                  "logic": [{"source": "N1", "target": "F1", "relation": "qualifies", "claim_ids": ["A1"]}],
                  "modifiers": [{"source": "F1", "target": "N1", "role": "ARGM-CND"}]}
        self.inputs = {"source": source, "claims": {"claims": [claim, atom]},
                       "semantic": {"blocks": [packet], "inputs": {"ground": {"path": "frozen-ground.json"}}},
                       "links": {"nodes": [{"id": "method", "part": "methods"}, {"id": "result", "part": "results"}],
                                 "links": [{"source": "method", "target": "result"}]},
                       "structure": {"view_blocks": [{"id": "VB", "members": ["method"]}]}}
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.index = write_agent_inputs("05", self.inputs, {}, self.work)
        self.sections = [load(self.work / "agent" / s["file"]) for s in self.index["sections"]]

    def test_cross_section_evidence_descendants_conditions_and_cross_part_links(self):
        home, other = self.sections
        detail, = home["packets"]
        self.assertEqual(home["claims"], self.inputs["claims"]["claims"])
        self.assertEqual(detail["groups"][1]["children"], ["F1"])
        self.assertEqual(detail["nodes"][0]["binding_contexts"][0]["context"], {"condition": "rested"})
        self.assertEqual(detail["logic"], self.inputs["semantic"]["blocks"][0]["logic"])
        self.assertEqual(other["related_packets"], ["B1"])
        self.assertEqual([row["claim_id"] for row in other["related_claims"]], ["C1", "A1"])
        self.assertEqual(self.index["packet_files"]["B1"], self.index["sections"][0]["file"])
        self.assertEqual(self.index["definition_inputs"]["ground"]["path"], "frozen-ground.json")
        self.assertEqual(self.index["coverage"]["groups"], 2)
        graph = load(self.work / "agent" / self.index["paper_graph"])
        self.assertEqual(graph["graph"]["links"], self.inputs["links"]["links"])
        self.assertEqual(graph["structure"], self.inputs["structure"])

    def test_verifier_rejects_hidden_child_or_altered_edge(self):
        for key in ("nodes", "groups", "claims", "logic", "modifiers"):
            with self.subTest(key=key):
                sections = copy.deepcopy(self.sections)
                sections[0]["packets"][0][key].pop()
                with self.assertRaisesRegex(ValueError, "coverage mismatch"):
                    verify_inventory(self.inputs, sections)
        self.sections[0]["packets"][0]["logic"][0]["target"] = "other"
        with self.assertRaisesRegex(ValueError, "coverage mismatch"):
            verify_inventory(self.inputs, self.sections)

    def test_missing_cross_section_pointer_fails_coverage(self):
        self.sections[1]["related_claims"].pop()
        with self.assertRaisesRegex(ValueError, "cross-section claim coverage mismatch"):
            verify_inventory(self.inputs, self.sections)

    def test_verifier_detects_changed_group_or_argument_endpoint_with_all_ids_present(self):
        changed = copy.deepcopy(self.sections)
        changed[0]["packets"][0]["groups"][0]["children"] = ["F1"]
        with self.assertRaisesRegex(ValueError, "groups differs"):
            verify_inventory(self.inputs, changed)
        self.sections[0]["packets"][0]["nodes"][1]["args"]["ARG0"] = "other"
        with self.assertRaisesRegex(ValueError, "endpoints differ"):
            verify_inventory(self.inputs, self.sections)
