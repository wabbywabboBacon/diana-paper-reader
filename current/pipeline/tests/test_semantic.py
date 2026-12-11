from copy import deepcopy
import json
import unittest

from current.pipeline.semantic import BLOCK_FORMAT, COLLECTION_FORMAT, DRAFT_FORMAT, compile_stage, prepare_packets


def fixture():
    first = {"id": "S1.P1", "section_id": "S1", "text": "Signal and signal differ by 2 ms."}
    second = {"id": "S1.P2", "section_id": "S1", "text": "The comparison had two measures."}
    third = {"id": "S1.P3", "section_id": "S1", "text": "The difference was replicated."}
    fourth = {"id": "S1.P4", "section_id": "S1", "text": "Metadata"}
    source = {"sections": [{"id": "S1", "title": "Results"}], "blocks": [first, second, third, fourth]}
    claims = {
        "claims": [
            {"id": "A1", "natural": first["text"], "evidence": [
                {"block_id": "S1.P2", "pages": [1]}, {"block_id": "S1.P1"}, {"block_id": "S1.P2", "pages": [2]}
            ]},
            {"id": "A2", "natural": third["text"], "evidence": [{"block_id": "S1.P2"}, {"block_id": "S1.P3"}]},
        ],
        "source_blocks": [
            {"block_id": row["id"], "context": {"heading": "Comparison"},
             "zero_claim_reason": "metadata" if row is fourth else None}
            for row in source["blocks"]
        ],
    }
    observed = {"from": "A1", "entry_id": "S1.P1.R1", "start": 0, "end": 6}
    reference = {**observed, "start": 11, "end": 17}
    metadata = {"from": "source", "entry_id": "S1.P4.R1", "block_id": "S1.P4", "start": 0, "end": 8}
    source_replication = {"from": "source", "entry_id": "S1.P3.R1", "block_id": "S1.P3", "start": 19, "end": 29}
    mentions = [
        {**observed, "text": "Signal", "ground_ids": ["G_signal"], "binding": "single", "atom_ids": ["A1"],
         "context": {"condition": "observed"}, "occurrence": 1},
        {**reference, "text": "signal", "ground_ids": [], "binding": "local_only", "atom_ids": ["A1"],
         "context": {"condition": "reference"}, "occurrence": 1},
        {**source_replication, "text": "replicated", "ground_ids": ["G_replication"], "binding": "single"},
        {**metadata, "text": "Metadata", "ground_ids": [], "binding": "local_only"},
    ]
    records = {key: {"path": f"{key}.json", "sha256": str(index) * 64}
               for index, key in enumerate(("source", "claims", "local", "ground"), 1)}
    local = {
        "entries": [
            {"entry_id": identifier, "mentions": [
                {key: value for key, value in row.items() if key != "entry_id"}
                for row in mentions if row["entry_id"] == identifier
            ]} for identifier in ("S1.P1.R1", "S1.P3.R1", "S1.P4.R1")
        ],
        "source_sha256": records["source"]["sha256"], "forest_sha256": records["claims"]["sha256"],
    }
    ground = {"ground": [{"id": "G_signal", "name": "Signal"}, {"id": "G_replication", "name": "Replication"}],
              "mentions": mentions, "atom_flags": {"A1": ["check reference"]}}
    block = {
        "block_id": "S1.P1", "source_block_ids": ["S1.P1", "S1.P2", "S1.P3"],
        "claims": [{"id": "A2", "normalized": third["text"]},
                   {"id": "A1", "normalized": "Observed signal and reference signal differ by 2 ms."}],
        "nodes": [
            {"id": "N_observed", "kind": "N", "label": "Observed signal", "claim_ids": ["A1"], "binding_refs": [observed]},
            {"id": "N_reference", "kind": "N", "label": "Reference signal", "claim_ids": ["A1"], "binding_refs": [reference]},
            {"id": "L_difference", "kind": "L", "label": "2 ms", "claim_ids": ["A1"], "value": 2, "unit": "ms"},
            {"id": "F_difference", "kind": "F", "label": "Difference", "claim_ids": ["A1"],
             "predicate": "SUBTRACTION", "args": {"ARG1": "N_reference", "ARG0": "N_observed"},
             "topology": [["ARG0", "ARG1"]], "detail_groups": ["B_stat"],
             "calculation": {"operator": "subtract", "operand_refs": ["N_observed", "N_reference"]},
             "value_convention": {"example_extension": "preserved"}},
            {"id": "F_replication", "kind": "F", "label": "Replication", "claim_ids": ["A2"],
             "predicate": "REPLICATES", "args": {"ARG0": "F_difference"}, "topology": [["ARG0"]],
             "relationship_ref": "F_difference", "binding_refs": [source_replication]},
        ],
        "groups": [
            {"id": "B_results", "label": "Findings", "owner": None, "arrangement": "independent",
             "children": ["F_replication", "F_difference"], "rank_basis": "Separate stated findings",
             "shared_settings": {"recorded difference": "L_difference"}},
            {"id": "B_stat", "label": "Statistics", "owner": "F_difference", "arrangement": None,
             "children": ["L_difference"], "rank_basis": "One reported value"},
        ],
        "roots": ["B_results"], "claim_frames": {"A1": ["F_difference"], "A2": ["F_replication"]},
        "modifiers": [{"source": "F_difference", "role": "ARGM-EXT", "target": "L_difference"}],
        "logic": [{"source": "F_replication", "relation": "supports", "target": "F_difference", "claim_ids": ["A2"]}],
        "review": {"pending_links": [{"claim_id": "A2", "missing_target": "Independent confirmation"}]},
    }
    draft = {"format": DRAFT_FORMAT, "version": "0.1.0", "blocks": [block]}
    return draft, {"source": source, "claims": claims, "ground": ground, "local": local}, records


class SemanticAssemblyTest(unittest.TestCase):
    def setUp(self):
        self.draft, self.inputs, self.records = fixture()
        self.block = self.draft["blocks"][0]

    def compile(self):
        return compile_stage(self.draft, self.inputs, self.records)

    def test_evidence_packet_preserves_transitive_members_without_authoring_semantics(self):
        packets = prepare_packets(self.inputs, self.records)
        self.assertEqual(list(packets), ["S1.P1"])
        packet = packets["S1.P1"]
        self.assertEqual([row["id"] for row in packet["blocks"]], ["S1.P1", "S1.P2", "S1.P3"])
        self.assertEqual([row["id"] for row in packet["claims"]], ["A1", "A2"])
        self.assertEqual(packet["claims"][0]["evidence"], self.inputs["claims"]["claims"][0]["evidence"])
        self.assertEqual(packet["atom_flags"], {"A1": ["check reference"]})
        self.assertTrue({"nodes", "groups", "logic", "arrangement"}.isdisjoint(packet))
        del self.block["groups"][0]["arrangement"]
        with self.assertRaisesRegex(ValueError, "B_results.*missing arrangement"):
            self.compile()

    def test_exact_claim_and_node_bindings_survive_compilation(self):
        original_inputs = deepcopy(self.inputs)
        original_draft = deepcopy(self.draft)
        outputs = self.compile()
        self.assertEqual(self.inputs, original_inputs)
        self.assertEqual(self.draft, original_draft)
        self.assertEqual(outputs, self.compile())
        json.dumps(outputs, allow_nan=False)
        collection = outputs["paper.semantic.json"]
        self.assertEqual(collection["format"], COLLECTION_FORMAT)
        self.assertEqual(collection["inputs"], self.records)
        block = collection["blocks"][0]
        self.assertEqual(block, outputs["outputs/S1.P1.json"])
        self.assertEqual(block["format"], BLOCK_FORMAT)
        atoms = {claim["id"]: claim for claim in block["claims"]}
        self.assertEqual(atoms["A1"]["original"], self.inputs["claims"]["claims"][0]["natural"])
        self.assertEqual(atoms["A1"]["bindings"], self.inputs["ground"]["mentions"][:2])
        self.assertEqual(atoms["A2"]["bindings"], [])
        observed, reference, literal, frame, replication = block["nodes"]
        self.assertEqual(observed["ground_ids"], ["G_signal"])
        self.assertEqual(reference["ground_ids"], [])
        self.assertEqual(reference["local_entry_ids"], observed["local_entry_ids"])
        self.assertEqual(reference["meaning_bindings"][0]["context"], {"condition": "reference"})
        self.assertEqual(replication["meaning_bindings"], [self.inputs["ground"]["mentions"][2]])
        self.assertEqual(literal["value"], 2)
        self.assertEqual(frame["calculation"]["operand_refs"], ["N_observed", "N_reference"])
        self.assertEqual(frame["value_convention"], {"example_extension": "preserved"})
        self.assertEqual(block["groups"][0]["children"], ["F_replication", "F_difference"])
        self.assertEqual(block["logic"], original_draft["blocks"][0]["logic"])
        self.assertEqual(collection["pending_links"]["S1.P1"], block["review"]["pending_links"])
        inventory = outputs["validation.json"]["source_block_inventory"]
        self.assertEqual(inventory[-1]["unassigned_source_only_mentions"], [self.inputs["ground"]["mentions"][3]])
        self.assertEqual(outputs["validation.json"]["scientific_review"], "required")

    def test_review_views_keep_participants_and_distinguish_the_link_types(self):
        review = self.compile()["review/S1.P1.json"]
        self.assertIn("ARG0 Observed signal, ARG1 Reference signal", review["tree"])
        self.assertNotIn("ARGM-EXT", review["tree"])
        self.assertIn("ARGM-EXT", review["full_tree"])
        self.assertIn("==>|details|", review["mermaid"])
        self.assertIn("-->|ARG0|", review["mermaid"])
        self.assertIn("-.->|operand 2|", review["mermaid"])
        self.assertIn("-.->|supports|", review["mermaid"])

    def test_preassembled_portable_documents_are_verified_and_reusable(self):
        outputs = self.compile()
        portable = deepcopy(outputs["outputs/S1.P1.json"])
        for node in portable["nodes"]:
            node.pop("binding_refs", None)
            node.pop("meaning_bindings", None)
        replay = compile_stage(portable, self.inputs, self.records)
        self.assertEqual(replay["outputs/S1.P1.json"], portable)
        collection = outputs["paper.semantic.json"]
        self.assertEqual(compile_stage(collection, self.inputs, self.records), outputs)
        portable["claims"][0]["bindings"][0]["context"] = {}
        with self.assertRaisesRegex(ValueError, "A1.*bindings differs"):
            compile_stage(portable, self.inputs, self.records)

    def test_rejects_omitted_claim_and_changed_number(self):
        missing = self.block["claims"].pop(0)
        with self.assertRaisesRegex(ValueError, "S1.P1.*missing claims.*A2"):
            self.compile()
        self.block["claims"].append(missing)
        self.block["claims"][0]["normalized"] = "Observed and reference signal differ by 3 ms."
        with self.assertRaisesRegex(ValueError, "A1.*numeric tokens"):
            self.compile()

    def test_unchanged_normalization_expands_exactly_and_preserves_bindings(self):
        for row in self.block["claims"]:
            row["normalized"] = next(claim["natural"] for claim in self.inputs["claims"]["claims"]
                                     if claim["id"] == row["id"])
        expected = self.compile()
        for row in self.block["claims"]:
            del row["normalized"]
            row["normalized_unchanged"] = True
        authored = deepcopy(self.draft)
        actual = self.compile()
        self.assertEqual(actual, expected)
        self.assertEqual(self.draft, authored)
        for row in actual["outputs/S1.P1.json"]["claims"]:
            self.assertEqual(row["normalized"], row["original"])
            self.assertNotIn("normalized_unchanged", row)
        self.assertEqual(compile_stage(actual["paper.semantic.json"], self.inputs, self.records), actual)

    def test_unchanged_normalization_preserves_whitespace_and_unicode(self):
        original = "  The difference was replicated.\n\tΔ = −2.50 ms.  "
        self.inputs["claims"]["claims"][1]["natural"] = original
        self.block["claims"][0] = {"id": "A2", "normalized_unchanged": True}
        row = self.compile()["outputs/S1.P1.json"]["claims"][1]
        self.assertEqual(row["original"], original)
        self.assertEqual(row["normalized"], original)

    def test_normalization_requires_exactly_one_explicit_form(self):
        for fields in ({}, {"normalized": None, "normalized_unchanged": True},
                       {"normalized": "The difference was replicated.", "normalized_unchanged": True},
                       {"normalized": "The difference was replicated.", "normalized_unchanged": False}):
            with self.subTest(fields=fields):
                self.block["claims"][0] = {"id": "A2", **fields}
                with self.assertRaisesRegex(ValueError, "A2.*exactly one"):
                    self.compile()

    def test_unchanged_normalization_rejects_non_true_markers(self):
        for marker in (False, None, 0, 1, "true", [], {}):
            with self.subTest(marker=marker):
                self.block["claims"][0] = {"id": "A2", "normalized_unchanged": marker}
                with self.assertRaisesRegex(ValueError, "A2.*normalized_unchanged must be true"):
                    self.compile()

    def test_rejects_invalid_source_selection_and_hash(self):
        self.block["source_block_ids"].pop()
        with self.assertRaisesRegex(ValueError, "S1.P3.*source_block_ids"):
            self.compile()
        self.block["source_block_ids"].append("S1.P3")
        self.records["source"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "source_sha256"):
            self.compile()

    def test_rejects_altered_or_unknown_frozen_binding(self):
        node = self.block["nodes"][0]
        node["ground_ids"] = ["G_replication"]
        with self.assertRaisesRegex(ValueError, "N_observed.*ground_ids differs"):
            self.compile()
        del node["ground_ids"]
        node["binding_refs"][0]["start"] = 4
        with self.assertRaisesRegex(ValueError, "N_observed.*unknown.*S1.P1.R1"):
            self.compile()

    def test_rejects_dangling_frame_or_operand_and_argument_cycle(self):
        frame = self.block["nodes"][3]
        frame["calculation"]["operand_refs"].append("N_absent")
        with self.assertRaisesRegex(ValueError, "F_difference.*operand.*N_absent"):
            self.compile()
        frame["calculation"]["operand_refs"].pop()
        frame["args"]["ARG1"] = "L_difference"
        with self.assertRaisesRegex(ValueError, "F_difference.*ARG1.*L_difference"):
            self.compile()
        frame["args"]["ARG1"] = "F_replication"
        with self.assertRaisesRegex(ValueError, "frame argument/relationship.*cycle.*F_difference"):
            self.compile()

    def test_rejects_invalid_occurrence_and_wrong_group_ownership(self):
        self.inputs["ground"]["mentions"][0]["end"] += 1
        with self.assertRaisesRegex(ValueError, "S1.P1.R1.*absent from frozen local"):
            self.compile()
        self.inputs["ground"]["mentions"][0]["end"] -= 1
        self.block["groups"][1]["owner"] = "F_replication"
        with self.assertRaisesRegex(ValueError, "F_difference.*ownership.*B_stat"):
            self.compile()

    def test_pending_arrangement_requires_review_and_stays_pending(self):
        self.block["groups"][0]["arrangement"] = None
        self.block["review"] = {}
        with self.assertRaisesRegex(ValueError, "unresolved arrangements.*B_results"):
            self.compile()
        self.block["review"]["limitations"] = ["B_results arrangement lacks context"]
        outputs = self.compile()
        self.assertIsNone(outputs["outputs/S1.P1.json"]["groups"][0]["arrangement"])
        self.assertEqual(outputs["validation.json"]["packets"][0]["unresolved_arrangement_groups"], ["B_results"])


if __name__ == "__main__":
    unittest.main()
