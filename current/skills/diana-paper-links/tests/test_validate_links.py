import copy
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validate_links.py"
_SPEC = importlib.util.spec_from_file_location("validate_links", _SCRIPT)
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)
validate = _MODULE.validate


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "packets").mkdir()
        self.packet = {"block_id":"B1","claims":[{"id":"C1"},{"id":"C2"}],"nodes":[{"id":"F1","kind":"F","claim_ids":["C1","C2"]}]}
        (self.root / "packets" / "B1.json").write_text(json.dumps(self.packet))
        self.semantic = {"format":"diana.semantic-groups.local-semantic-collection","blocks":[{"block_id":"B1","claims":[{"id":"C1"},{"id":"C2"}],"nodes":[{"id":"F1","kind":"F","claim_ids":["C1","C2"]}]}]}
        self.graph = {"format":"diana.paper-links","version":"0.1.0","nodes":[
            {"id":"m1","label":"M1","part":"methods","role":"method","performed":True,"claim_ids":["C1"],"source_refs":["B1"],"semantic_refs":[["B1","F1"]],"children":[],"arrangement":None},
            {"id":"f1","label":"F1","part":"results","role":"finding","performed":False,"claim_ids":["C1","C2"],"source_refs":["B1"],"semantic_refs":[["B1","F1"]],"children":[],"arrangement":None}],
            "roots":{"methods":["m1"],"results":["f1"],"background":[],"discussion":[]},
            "links":[{"id":"l1","source":"m1","target":"f1","kind":"study","relation":"produces","coverage":"produces","direction":"directed","claim_ids":["C1"],"source_refs":["B1"],"basis":"fixture"}],
            "shared_scopes":[],"aliases":[],"issues":[],"inputs":{}}

    def tearDown(self): self.tmp.cleanup()
    def check(self): return validate(self.graph,self.semantic,self.root/"packets",self.root)

    def scoped_method_graph(self):
        self.graph["nodes"] = self.graph["nodes"][:1]
        self.graph["nodes"][0]["claim_ids"] = ["C1", "C2"]
        self.graph["links"] = []
        self.graph["roots"]["results"] = []
        source = {"blocks": [{"id": "B1", "text": "Selected method."}, {"id": "B2", "text": "Other source."}]}
        raw = json.dumps(source).encode("utf-8")
        (self.root / "source.json").write_bytes(raw)
        sha = hashlib.sha256(raw).hexdigest()
        self.graph["inputs"] = {"source": {"path": "source.json", "sha256": sha}}
        declaration = {"format": "diana.pipeline.scope", "mode": "methods", "goal": "Measure activity σ",
                       "source_sha256": sha, "blocks": {"B2": 0, "B1": 1}}
        canonical = (json.dumps(declaration, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
        self.graph["run_scope"] = {**declaration, "scope_sha256": hashlib.sha256(canonical).hexdigest(),
                                   "selected_block_ids": ["B1"], "excluded_block_ids": ["B2"],
                                   "selected_claim_ids": ["C1", "C2"], "whole_selected_paragraphs": True}
        self.graph["scope_boundaries"] = [{"node_id": "m1", "kind": "method_output", "output": "Measured activity",
            "basis": "The method ends at the measurement.", "claim_ids": ["C1"], "source_refs": ["B1"]}]

    def test_scoped_output_requires_complete_source_bound_context(self):
        self.scoped_method_graph()
        valid_report = self.check()
        self.assertEqual(valid_report["errors"], [])
        self.assertIn("m1", valid_report["performed_method_paths"])
        valid = copy.deepcopy(self.graph)
        cases = [
            (lambda g: g["inputs"].pop("source"), "named hash-bound source"),
            (lambda g: g["run_scope"]["blocks"].pop("B2"), "every original source block"),
            (lambda g: g["run_scope"].update(source_sha256="wrong"), "source SHA-256"),
            (lambda g: g["run_scope"].update(scope_sha256="wrong"), "declaration SHA-256"),
            (lambda g: g["run_scope"].update(selected_block_ids=[]), "selected_block_ids"),
            (lambda g: g["run_scope"].update(excluded_block_ids=[]), "excluded_block_ids"),
            (lambda g: g["run_scope"].update(selected_claim_ids=["C1", "C1", "C2"]), "selected claims"),
            (lambda g: g["run_scope"].update(whole_selected_paragraphs=False), "whole_selected_paragraphs"),
            (lambda g: g["run_scope"].update(mode="full"), "full mode requires every block"),
            (lambda g: g.update(run_scope={}), "source SHA-256"),
        ]
        for change, error in cases:
            with self.subTest(error=error):
                self.graph = copy.deepcopy(valid)
                change(self.graph)
                report = self.check()
                self.assertEqual(report["status"], "FAIL")
                self.assertTrue(any(error in message for message in report["errors"]), report["errors"])
                self.assertNotIn("m1", report["performed_method_paths"])

    def test_forged_scope_cannot_turn_missing_method_path_into_pass(self):
        self.scoped_method_graph()
        self.graph["run_scope"] = {"mode": "methods", "blocks": {"B1": 1},
                                   "selected_claim_ids": ["C1", "C2"],
                                   "source_sha256": "wrong", "scope_sha256": "wrong"}
        result = self.check()
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["scope_boundary_paths"], {})
        self.assertIn("m1", result["uncovered_performed_methods"]["unacknowledged"])

    def add_node(self, node_id, role="finding", *, part=None, children=(), performed=False):
        if part is None:
            part = "methods" if role == "method" else "results"
        node = {
            "id": node_id, "label": node_id, "part": part, "role": role,
            "performed": performed, "claim_ids": ["C2"], "source_refs": ["B1"],
            "semantic_refs": [["B1", "F1"]], "children": list(children),
            "arrangement": "independent" if children else None,
        }
        self.graph["nodes"].append(node)
        self.graph["roots"][part].append(node_id)
        for child in children:
            self.graph["roots"][part].remove(child)
        return node

    def add_link(self, link_id, source, target, coverage=None, *, relation="uses"):
        link = {
            "id": link_id, "source": source, "target": target,
            "kind": "study" if coverage else "reasoning", "relation": relation,
            "coverage": coverage, "direction": "directed", "claim_ids": ["C2"],
            "source_refs": ["B1"], "basis": "fixture",
        }
        self.graph["links"].append(link)
        if self.graph["version"] == "0.3.0":
            self.add_scope(link)
        return link

    def add_scope(self, link):
        nodes = {node["id"]: node for node in self.graph["nodes"]}
        for endpoint in ("source", "target"):
            refs = nodes[link[endpoint]]["semantic_refs"]
            link[f"{endpoint}_semantic_refs"] = copy.deepcopy(refs[:1])

    def use_new_graph_version(self):
        self.graph["version"] = "0.3.0"
        for link in self.graph["links"]:
            self.add_scope(link)

    def add_frame(self, frame_id):
        self.semantic["blocks"][0]["nodes"].append({
            "id": frame_id, "kind": "F", "claim_ids": ["C2"],
        })
        return ["B1", frame_id]

    def add_issue(self, *node_ids, status):
        self.graph["issues"].append({
            "id": "i1", "node_ids": list(node_ids), "status": status,
            "reason": "Source omits intervening steps", "claim_ids": ["C1"],
            "source_refs": ["B1"],
        })

    def retain(self, *diagnostics):
        self.graph["review"] = {"graph_checks": [
            {"diagnostic_id": diagnostic["id"], "decision": "retain",
             "basis": "The supplied text supports this structure", "source_refs": ["B1"]}
            for diagnostic in diagnostics
        ]}

    def run_cli(self, *, raw_graph=None):
        graph = self.root / "graph.json"
        semantic = self.root / "semantic.json"
        output = self.root / "validation.json"
        graph.write_text(json.dumps(self.graph) if raw_graph is None else raw_graph, encoding="utf-8")
        semantic.write_text(json.dumps(self.semantic), encoding="utf-8")
        proc = subprocess.run([
            sys.executable, str(_SCRIPT), "--graph", str(graph), "--semantic", str(semantic),
            "--packets", str(self.root / "packets"), "--root", str(self.root),
            "--output", str(output),
        ], capture_output=True, text=True)
        report = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(proc.stdout), report)
        return proc, report

    @staticmethod
    def diagnostics(report, code):
        return [item for item in report["diagnostics"] if item["code"] == code]

    def test_all_claims_and_valid_produces_link(self): self.assertEqual(self.check()["status"],"PASS")
    def test_wrong_part_and_containment_cycle_rejected(self):
        self.graph["nodes"][0]["children"]=["f1"]
        self.assertTrue(any("crosses parts" in x for x in self.check()["errors"]))
        self.graph["nodes"][0]["children"]=[]
        self.graph["nodes"][0]["part"]="results"; self.graph["nodes"][1]["part"]="results"
        self.graph["nodes"][0]["children"]=["f1"]; self.graph["nodes"][1]["children"]=["m1"]
        self.assertTrue(any("containment cycle" in x for x in self.check()["errors"]))
    def test_crosslink_cycle_is_allowed(self):
        self.add_link("l2", "f1", "m1", relation="informs")
        proc, result = self.run_cli()
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        cycle, = self.diagnostics(result, "scientific_cycle")
        self.assertCountEqual(cycle["node_ids"], ["m1", "f1"])
        self.assertCountEqual(cycle["link_ids"], ["l1", "l2"])
        self.retain(cycle)
        proc, result = self.run_cli()
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(self.diagnostics(result, "scientific_cycle")[0]["status"], "retained")

    def test_source_gap_issue_does_not_resolve_an_unrelated_cycle(self):
        self.add_issue("m1", "f1", status="checked_unresolved")
        self.assertEqual(self.check()["status"], "PASS_WITH_UNRESOLVED")
        self.add_link("l2", "f1", "m1", relation="informs")
        result = self.check()
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        self.assertEqual(result["errors"], [])
        cycle, = self.diagnostics(result, "scientific_cycle")
        self.assertEqual(cycle["status"], "pending")
        self.retain(cycle)
        result = self.check()
        self.assertEqual(result["status"], "PASS_WITH_UNRESOLVED")
        self.assertEqual(self.diagnostics(result, "scientific_cycle")[0]["status"], "retained")

    def test_ordinary_reasoning_and_containment_do_not_inherit_sibling_origin(self):
        self.add_node("f2")
        self.add_node("g", "group", children=["f1", "f2"])
        self.add_link("l2", "f1", "f2", relation="derives from")
        result = self.check()
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["uncovered_findings"]["unacknowledged"], ["f2"])
        self.assertEqual(set(result["finding_origins"]), {"f1"})

    def test_unresolved_issue_changes_status(self):
        self.graph["links"].clear()
        self.add_link("l2", "m1", "f1", relation="provides context")
        self.add_issue("m1", "f1", status="checked_unresolved")
        proc, result = self.run_cli()
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(result["status"], "PASS_WITH_UNRESOLVED")
        self.assertEqual(result["uncovered_findings"]["acknowledged"], ["f1"])
        self.assertEqual(result["uncovered_performed_methods"]["acknowledged"], ["m1"])

    def test_duplicate_ids_and_bad_refs_rejected(self):
        self.graph["nodes"][1]["id"]="m1"
        self.graph["nodes"][0]["semantic_refs"]=[["B1","no-frame"]]
        self.assertTrue(any("duplicate IDs" in x for x in self.check()["errors"]))
        self.assertTrue(any("semantic ref" in x for x in self.check()["errors"]))

    def test_method_cycle_does_not_cover_output(self):
        self.graph["nodes"].append({"id":"m2","label":"M2","part":"methods","role":"method","performed":True,"claim_ids":["C2"],"source_refs":["B1"],"semantic_refs":[["B1","F1"]],"children":[],"arrangement":None})
        self.graph["roots"]["methods"].append("m2")
        self.graph["links"].append({"id":"l2","source":"m2","target":"m2","kind":"procedure","relation":"repeats","coverage":"procedure","direction":"directed","claim_ids":["C2"],"source_refs":["B1"],"basis":"fixture"})
        result=self.check()
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["uncovered_performed_methods"]["unacknowledged"], ["m2"])

    def test_indirect_method_path_is_covered_and_not_reported_uncovered(self):
        self.graph["nodes"].append({"id":"m2","label":"M2","part":"methods","role":"method","performed":True,"claim_ids":["C2"],"source_refs":["B1"],"semantic_refs":[["B1","F1"]],"children":[],"arrangement":None})
        self.graph["roots"]["methods"].append("m2")
        self.graph["links"][0]["source"]="m2"
        self.graph["links"].append({"id":"l2","source":"m1","target":"m2","kind":"procedure","relation":"feeds","coverage":"procedure","direction":"directed","claim_ids":["C1"],"source_refs":["B1"],"basis":"fixture"})
        result=self.check()
        self.assertEqual(result["status"],"PASS")
        self.assertEqual(result["uncovered_performed_methods"]["unacknowledged"],[])
        self.assertEqual(result["performed_method_paths"]["m1"]["node_ids"], ["m1", "m2", "f1"])
        self.assertEqual(result["performed_method_paths"]["m1"]["edge_ids"], ["l2", "l1"])

    def test_input_hash_mismatch_and_cli_output(self):
        evidence=self.root/"evidence.json"; evidence.write_text("actual")
        self.graph["inputs"]={"source":{"path":"evidence.json","sha256":"0"*64}}
        self.assertTrue(any("hash mismatch" in x for x in self.check()["errors"]))
        proc, result = self.run_cli()
        self.assertEqual(proc.returncode,1)
        self.assertEqual(result["status"],"FAIL")

    def test_three_parts_and_malformed_input(self):
        self.graph["nodes"].append({"id":"b1","label":"B","part":"background","role":"background","performed":False,"claim_ids":["C2"],"source_refs":["B1"],"semantic_refs":[["B1","F1"]],"children":[],"arrangement":None})
        self.graph["roots"]["background"]=["b1"]
        self.graph["links"].append({"id":"l2","source":"f1","target":"b1","kind":"reasoning","relation":"motivates","coverage":None,"direction":"directed","claim_ids":["C2"],"source_refs":["B1"],"basis":"fixture"})
        self.assertEqual(self.check()["status"],"PASS")
        with self.assertRaises(ValueError): validate([],self.semantic,self.root/"packets",self.root)

    def test_arrangements_and_wrong_format(self):
        self.graph['nodes'].append({'id':'g','label':'Steps','part':'methods','role':'group','performed':False,'claim_ids':[], 'source_refs':[], 'semantic_refs':[], 'children':['m1'],'arrangement':'independent'})
        self.graph['roots']['methods']=['g']
        for arrangement in ('sequence','simultaneous','either','independent'):
            self.graph['nodes'][-1]['arrangement']=arrangement
            self.assertEqual(self.check()['status'],'PASS')
        self.graph['nodes'][-1]['arrangement']='support'
        self.assertTrue(any('arrangement' in e for e in self.check()['errors']))
        self.graph['format']='wrong'
        self.assertTrue(any('format' in e for e in self.check()['errors']))

    def test_explicit_scope_is_not_parent_inheritance(self):
        self.graph['links']=[]
        self.graph['shared_scopes']=[{'id':'s1','method_id':'m1','finding_ids':['f1'],'claim_ids':['C1'],'source_refs':['B1'],'basis':'Explicit applicability'}]
        self.assertEqual(self.check()['status'],'PASS')
        self.graph['shared_scopes'][0]['basis']=''
        self.assertTrue(any('shared scope' in e for e in self.check()['errors']))

    def test_symmetric_production_rejected(self):
        self.graph['links'][0]['direction']='symmetric'
        self.assertTrue(any('directed' in e for e in self.check()['errors']))

    def test_derived_finding_uses_the_earlier_findings_method(self):
        self.use_new_graph_version()
        self.add_node("f2")
        self.add_link("l2", "f1", "f2", "derives", relation="computed from")
        result = self.check()
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["finding_origins"]["f2"]["method_ids"], ["m1"])
        self.assertEqual(result["finding_origins"]["f2"]["input_node_ids"], ["f1"])
        self.assertEqual(result["uncovered_findings"]["unacknowledged"], [])

    def test_two_separately_produced_inputs_ground_the_comparison(self):
        self.use_new_graph_version()
        self.add_node("m2", "method", performed=True)
        self.add_node("f2")
        self.add_node("comparison")
        self.add_link("l2", "m2", "f2", "produces")
        self.add_link("l3", "f1", "comparison", "derives", relation="compares")
        self.add_link("l4", "f2", "comparison", "derives", relation="compares")
        result = self.check()
        self.assertEqual(result["status"], "PASS")
        comparison = result["finding_origins"]["comparison"]
        self.assertCountEqual(comparison["method_ids"], ["m1", "m2"])
        self.assertCountEqual(comparison["input_node_ids"], ["f1", "f2"])

    def test_every_represented_input_needs_an_origin_even_with_a_direct_method(self):
        self.use_new_graph_version()
        self.add_node("f2")
        self.add_node("comparison")
        self.add_link("l2", "f1", "comparison", "derives")
        self.add_link("l3", "f2", "comparison", "derives")
        for direct_origin in (False, True):
            with self.subTest(direct_origin=direct_origin):
                if direct_origin:
                    self.add_link("l4", "m1", "comparison", "produces")
                result = self.check()
                self.assertEqual(result["status"], "FAIL")
                self.assertEqual(set(result["finding_origins"]), {"f1"})
                findings = {tuple(item["node_ids"]): item for item in self.diagnostics(result, "uncovered_finding")}
                self.assertEqual(findings[("comparison",)]["blocked_inputs"], [{"node_id": "f2", "link_id": "l3"}])
        self.add_issue("f2", status="checked_unresolved")
        result = self.check()
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["uncovered_findings"]["unacknowledged"], ["comparison"])

    def test_method_reaches_its_result_even_if_other_result_inputs_lack_origins(self):
        self.use_new_graph_version()
        self.add_node("f2")
        self.add_link("l2", "f2", "f1", "derives")
        self.add_issue("f1", "f2", status="supplement_needed")
        result = self.check()
        self.assertEqual(result["status"], "PASS_WITH_UNRESOLVED")
        self.assertEqual(result["finding_origins"], {})
        self.assertEqual(result["uncovered_findings"]["acknowledged"], ["f1", "f2"])
        self.assertEqual(result["performed_method_paths"]["m1"], {
            "node_ids": ["m1", "f1"], "edge_ids": ["l1"],
        })
        self.assertEqual(result["uncovered_performed_methods"]["unacknowledged"], [])

    def test_derivation_cycle_has_no_origin(self):
        self.use_new_graph_version()
        self.graph["links"].clear()
        self.add_node("f2")
        self.add_link("l2", "f1", "f2", "derives")
        self.add_link("l3", "f2", "f1", "derives")
        result = self.check()
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["finding_origins"], {})
        self.assertEqual(result["uncovered_findings"]["unacknowledged"], ["f1", "f2"])
        cycle, = self.diagnostics(result, "scientific_cycle")
        self.assertCountEqual(cycle["node_ids"], ["f1", "f2"])

    def test_grounded_side_branch_cannot_seed_circular_inputs(self):
        self.use_new_graph_version()
        self.add_node("f2")
        self.add_node("f3")
        self.add_link("l2", "f1", "f2", "derives")
        self.add_link("l3", "f3", "f2", "derives")
        self.add_link("l4", "f2", "f3", "derives")
        result = self.check()
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(set(result["finding_origins"]), {"f1"})
        self.assertEqual(result["uncovered_findings"]["unacknowledged"], ["f2", "f3"])
        findings = {tuple(item["node_ids"]): item for item in self.diagnostics(result, "uncovered_finding")}
        self.assertEqual(findings[("f2",)]["blocked_inputs"], [{"node_id": "f3", "link_id": "l3"}])
        self.assertEqual(findings[("f3",)]["blocked_inputs"], [{"node_id": "f2", "link_id": "l4"}])

    def test_derives_requires_directed_finding_endpoints(self):
        self.use_new_graph_version()
        self.add_node("f2")
        link = self.add_link("l2", "f1", "f2", "derives")
        for source, direction in (("m1", "directed"), ("f1", "symmetric")):
            with self.subTest(source=source, direction=direction):
                link.update(source=source, direction=direction)
                self.add_scope(link)
                result = self.check()
                self.assertEqual(result["status"], "FAIL")
                self.assertNotIn("f2", result["finding_origins"])
                self.assertTrue(any("l2" in error for error in result["errors"]))

    def test_missing_method_output_has_affected_ids_and_cannot_be_retained(self):
        self.use_new_graph_version()
        self.add_node("m2", "method", performed=True)
        self.add_link("l2", "m2", "f1", relation="provides context")
        result = self.check()
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["uncovered_performed_methods"]["unacknowledged"], ["m2"])
        missing, = self.diagnostics(result, "uncovered_performed_method")
        self.assertEqual(missing["node_ids"], ["m2"])
        self.retain(missing)
        self.assertEqual(self.check()["status"], "FAIL")
        self.assertEqual(self.check()["uncovered_performed_methods"]["unacknowledged"], ["m2"])

    def test_diagnostics_distinguish_isolated_nodes_fragments_and_attached_detail(self):
        self.use_new_graph_version()
        self.add_node("detail", "interpretation")
        self.graph["nodes"][1].update(children=["detail"], arrangement="independent")
        self.graph["roots"]["results"].remove("detail")
        self.add_node("m2", "method", performed=True)
        self.add_node("f2")
        self.add_link("l2", "m2", "f2", "produces")
        self.add_node("isolated", "interpretation", part="discussion")
        result = self.check()
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        self.assertEqual(result["errors"], [])
        isolated, = self.diagnostics(result, "unattached_node")
        self.assertEqual(isolated["node_ids"], ["isolated"])
        fragments = self.diagnostics(result, "disconnected_fragment")
        self.assertCountEqual([set(item["node_ids"]) for item in fragments], [{"m1", "f1"}, {"m2", "f2"}])
        self.retain(isolated, *fragments)
        self.assertEqual(self.check()["status"], "PASS")

    def test_exact_link_scope_can_select_one_frame_of_compound_endpoint(self):
        other_frame = self.add_frame("F2")
        self.graph["nodes"][1]["semantic_refs"].append(other_frame)
        self.use_new_graph_version()
        self.graph["links"][0]["target_semantic_refs"] = [other_frame]
        self.assertEqual(self.check()["status"], "PASS")

    def test_exact_link_scope_must_exist_and_belong_to_its_own_endpoint(self):
        other_frame = self.add_frame("F2")
        self.graph["nodes"][1]["semantic_refs"].append(other_frame)
        self.use_new_graph_version()
        link = self.graph["links"][0]
        for invalid in ([other_frame], [["B1", "F1"], other_frame], [["B1", "missing"]],
                        [["B1"]], [["B1", 5]], ["B1", "F1"], "B1", []):
            with self.subTest(scope=invalid):
                link["source_semantic_refs"] = invalid
                result = self.check()
                self.assertEqual(result["status"], "FAIL")
                self.assertTrue(any("l1" in error for error in result["errors"]))

    def test_empty_scope_is_valid_for_endpoint_without_frames(self):
        self.use_new_graph_version()
        group = self.add_node("g", "group", children=["f1"])
        group.update(claim_ids=[], source_refs=[], semantic_refs=[])
        self.add_link("l2", "m1", "g", relation="informs")
        self.assertEqual(self.check()["status"], "PASS")

    def test_disjoint_production_and_derivation_scopes_prompt_source_review(self):
        used_frame = self.add_frame("F2")
        revised_production = self.add_frame("F3")
        self.graph["nodes"][1]["semantic_refs"].extend([used_frame, revised_production])
        self.use_new_graph_version()
        self.add_node("f2")
        derivation = self.add_link("l2", "f1", "f2", "derives")
        derivation["source_semantic_refs"] = [used_frame]
        result = self.check()
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["finding_origins"]["f2"]["method_ids"], ["m1"])
        disjoint, = self.diagnostics(result, "disjoint_derivation_scope")
        self.assertCountEqual(disjoint["node_ids"], ["f1", "f2"])
        self.assertEqual(disjoint["derivation_link_id"], "l2")
        self.assertEqual(disjoint["origin_link_ids"], ["l1"])
        self.retain(disjoint)
        self.assertEqual(self.check()["status"], "PASS")
        self.graph["links"][0]["target_semantic_refs"] = [revised_production]
        result = self.check()
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        revised, = self.diagnostics(result, "disjoint_derivation_scope")
        self.assertNotEqual(revised["id"], disjoint["id"])
        self.graph.pop("review")

        self.graph["shared_scopes"].append({
            "id": "s1", "method_id": "m1", "finding_ids": ["f1"],
            "claim_ids": ["C1"], "source_refs": ["B1"], "basis": "Explicit applicability",
        })
        self.assertEqual(self.check()["status"], "PASS")
        self.graph["shared_scopes"].clear()

        self.add_node("m2", "method", performed=True)
        additional_origin = self.add_link("l3", "m2", "f1", "produces")
        additional_origin["target_semantic_refs"] = [used_frame]
        result = self.check()
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(self.diagnostics(result, "disjoint_derivation_scope"), [])

    def test_new_links_require_both_scope_fields_and_legacy_fields_are_optional(self):
        self.graph["version"] = "0.3.0"
        self.add_scope(self.graph["links"][0])
        link = self.graph["links"][0]
        for endpoint in ("source", "target"):
            field = f"{endpoint}_semantic_refs"
            original_scope = link.pop(field)
            self.assertEqual(self.check()["status"], "FAIL")
            link[field] = original_scope
        for version in ("0.1.0", "0.2.0"):
            with self.subTest(version=version):
                self.graph["version"] = version
                link.pop("source_semantic_refs", None)
                link.pop("target_semantic_refs", None)
                self.assertEqual(self.check()["status"], "PASS")
                link["target_semantic_refs"] = [["missing", "F1"]]
                self.assertEqual(self.check()["status"], "FAIL")

    def test_review_disposition_is_bound_to_current_cycle_scope(self):
        other_frame = self.add_frame("F2")
        self.graph["nodes"][1]["semantic_refs"].append(other_frame)
        self.use_new_graph_version()
        feedback = self.add_link("l2", "f1", "m1", relation="informs")
        previous, = self.diagnostics(self.check(), "scientific_cycle")
        self.retain(previous)
        self.assertEqual(self.check()["status"], "PASS")
        feedback["source_semantic_refs"] = [other_frame]
        result = self.check()
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        now, = self.diagnostics(result, "scientific_cycle")
        self.assertNotEqual(now["id"], previous["id"])
        self.assertEqual(now["status"], "pending")
        self.retain(now)
        self.assertEqual(self.check()["status"], "PASS")
        self.add_issue("f1", "m1", status="checked_unresolved")
        feedback["source_semantic_refs"] = [["B1", "missing"]]
        self.assertEqual(self.check()["status"], "FAIL")

    def test_review_disposition_is_bound_to_relevant_source_and_semantic_evidence(self):
        self.use_new_graph_version()
        self.add_link("l2", "f1", "m1", relation="informs")
        unrelated_block = {
            "block_id": "B2", "claims": [],
            "nodes": [{"id": "F2", "kind": "F", "claim_ids": [], "label": "Other section"}],
        }
        self.semantic["blocks"].append(unrelated_block)
        unrelated_packet = self.root / "packets" / "B2.json"
        unrelated_source = {"id": "S2", "text": "Other source"}
        unrelated_packet.write_text(json.dumps({"block_id": "B2", "blocks": [unrelated_source]}), encoding="utf-8")
        relevant_packet = self.root / "packets" / "B1.json"
        relevant_source = {"id": "S1", "text": "Feedback follows the result."}
        self.packet["blocks"] = [relevant_source]
        relevant_packet.write_text(json.dumps(self.packet), encoding="utf-8")

        previous, = self.diagnostics(self.check(), "scientific_cycle")
        self.retain(previous)
        unrelated_block["nodes"][0]["label"] = "Revised other section"
        unrelated_source["text"] = "Revised other source"
        unrelated_packet.write_text(json.dumps({"block_id": "B2", "blocks": [unrelated_source]}), encoding="utf-8")
        result = self.check()
        self.assertEqual(result["status"], "PASS")
        unchanged, = self.diagnostics(result, "scientific_cycle")
        self.assertEqual(unchanged["id"], previous["id"])

        self.semantic["blocks"][0]["nodes"][0]["label"] = "Revised feedback interpretation"
        result = self.check()
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        revised_semantic, = self.diagnostics(result, "scientific_cycle")
        self.assertNotEqual(revised_semantic["id"], previous["id"])
        self.retain(revised_semantic)
        self.assertEqual(self.check()["status"], "PASS")

        relevant_source["text"] = "Feedback follows a different result."
        relevant_packet.write_text(json.dumps(self.packet), encoding="utf-8")
        result = self.check()
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        revised_source, = self.diagnostics(result, "scientific_cycle")
        self.assertNotEqual(revised_source["id"], revised_semantic["id"])

    def test_review_incomplete_issue_is_pending_even_when_coverage_is_valid(self):
        self.add_issue("f1", status="review_incomplete")
        proc, report = self.run_cli()
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(report["status"], "REVIEW_REQUIRED")
        self.assertEqual(report["errors"], [])

    def test_pending_issue_does_not_report_an_uncovered_path_as_resolved(self):
        self.graph["links"].clear()
        self.add_issue("m1", "f1", status="review_incomplete")
        result = self.check()
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        finding, = self.diagnostics(result, "uncovered_finding")
        method, = self.diagnostics(result, "uncovered_performed_method")
        self.assertEqual(finding["status"], "review_incomplete")
        self.assertEqual(method["status"], "review_incomplete")

    def test_report_is_deterministic_and_does_not_mutate_inputs(self):
        self.use_new_graph_version()
        self.add_link("l2", "f1", "m1", relation="informs")
        self.add_node("unattached", "interpretation", part="discussion")
        original_graph = copy.deepcopy(self.graph)
        original_semantic = copy.deepcopy(self.semantic)
        first = self.check()
        self.assertEqual(json.dumps(self.check()), json.dumps(first))
        self.assertEqual(self.graph, original_graph)
        self.assertEqual(self.semantic, original_semantic)

    def test_cli_reports_malformed_input_without_a_traceback(self):
        invalid_id = copy.deepcopy(self.graph)
        invalid_id["nodes"][0]["id"] = []
        cases = (
            ('[]', "JSON objects"),
            ('{"nodes":', "line 1"),
            (json.dumps(invalid_id), "node IDs"),
        )
        for raw_graph, error_context in cases:
            with self.subTest(raw_graph=raw_graph):
                proc, result = self.run_cli(raw_graph=raw_graph)
                self.assertEqual(proc.returncode, 1)
                self.assertEqual(result["status"], "FAIL")
                self.assertTrue(any(error_context in error for error in result["errors"]))
                self.assertEqual(proc.stderr, "")


if __name__ == "__main__": unittest.main()
