import copy
import unittest

from current.pipeline.common import digest
from current.pipeline.review_scope import compare, validate


class ScopedReviewTests(unittest.TestCase):
    def setUp(self):
        self.original = {'output/paper.semantic.json': {'blocks': [
            {'block_id': 'P1', 'nodes': [
                {'id': 'N1', 'label': 'mentalizing'},
                {'id': 'F1', 'args': {'ARG0': 'N1'}},
                {'id': 'F2', 'args': {'ARG0': 'F1'}},
                {'id': 'N2', 'label': 'unrelated'}]},
            {'block_id': 'P2', 'nodes': [{'id': 'Z', 'label': 'other paragraph'}]}
        ]}}

    def test_meaning_change_follows_transitive_consumers(self):
        changed = copy.deepcopy(self.original)
        changed['output/paper.semantic.json']['blocks'][0]['nodes'][0]['label'] = 'metacognition'
        plan = compare(self.original, changed)
        affected = {plan['units'][key]['id'] for key in plan['review_required']}
        self.assertTrue({'P1:N1', 'P1:F1', 'P1:F2'}.issubset(affected))
        self.assertNotIn('P1:N2', affected)
        self.assertNotIn('P2:Z', affected)

    def test_parent_setting_change_reopens_descendants(self):
        changed = copy.deepcopy(self.original)
        changed['output/paper.semantic.json']['blocks'][0]['condition'] = 'placebo'
        plan = compare(self.original, changed)
        affected = {plan['units'][key]['id'] for key in plan['review_required']}
        self.assertIn('P1:N2', affected)
        self.assertNotIn('P2:Z', affected)

    def test_removed_and_missing_use_review_are_required(self):
        changed = copy.deepcopy(self.original)
        changed['output/paper.semantic.json']['blocks'][0]['nodes'].pop()
        plan = {'mode': 'scoped', 'base_revision': 'old', **compare(self.original, changed)}
        declaration = {'base_revision': 'old', 'plan_sha256': digest(plan),
                       'reviewed': plan['review_required']}
        with self.assertRaisesRegex(ValueError, 'missing-use'):
            validate(plan, declaration)
        declaration.update(source_scope_reviewed=True, missing_uses_reviewed=True)
        with self.assertRaisesRegex(ValueError, 'removed'):
            validate(plan, declaration)
        declaration['removed_units_reviewed'] = True
        result = validate(plan, declaration)
        self.assertEqual(result['removed_units'], plan['removed'])
        declaration['plan_sha256'] = 'stale'
        with self.assertRaisesRegex(ValueError, 'stale'):
            validate(plan, declaration)

    def test_partial_coverage_cannot_be_accepted(self):
        changed = copy.deepcopy(self.original)
        changed['output/paper.semantic.json']['blocks'][0]['nodes'][0]['label'] = 'new'
        plan = {'mode': 'scoped', 'base_revision': 'old', **compare(self.original, changed)}
        with self.assertRaisesRegex(ValueError, 'cover'):
            validate(plan, {'base_revision': 'old', 'plan_sha256': digest(plan), 'reviewed': []})

    def test_inherited_setting_and_ground_definition_dependencies(self):
        old = {'semantic': {'block_id': 'P1', 'nodes': [
            {'id': 'F1'}, {'id': 'F2'}, {'id': 'V1', 'value': 5}],
            'groups': [{'id': 'B1', 'children': ['F1', 'F2'], 'shared_settings': {'time': 'V1'}}]},
            'ground': {'grounds': [{'id': 'G1', 'definition': 'old'},
                                  {'id': 'G2', 'definition_refs': [{'ground_id': 'G1'}]}]}}
        new = copy.deepcopy(old)
        new['semantic']['nodes'][2]['value'] = 6
        new['ground']['grounds'][0]['definition'] = 'new'
        plan = compare(old, new)
        affected = {plan['units'][key]['id'] for key in plan['review_required']}
        self.assertTrue({'P1:F1', 'P1:F2', 'P1:B1', 'G2'}.issubset(affected))

    def test_qualified_local_dependencies_do_not_cross_packets_with_the_same_ids(self):
        self.original['output/paper.semantic.json']['blocks'][1]['nodes'] = [
            {'id': 'N1', 'label': 'other paragraph'}, {'id': 'F1', 'args': {'ARG0': 'N1'}}]
        self.original['output/paper.links.json'] = {'links': [
            {'id': 'E1', 'source_semantic_refs': [['P1', 'F1']]},
            {'id': 'E2', 'source_semantic_refs': [['P2', 'F1']]},
        ]}
        changed = copy.deepcopy(self.original)
        changed['output/paper.semantic.json']['blocks'][0]['nodes'][0]['label'] = 'new meaning'
        plan = compare(self.original, changed)
        affected = {plan['units'][key]['id'] for key in plan['review_required']}
        self.assertTrue({'P1:N1', 'P1:F1', 'E1'}.issubset(affected))
        self.assertTrue(affected.isdisjoint({'P2:N1', 'P2:F1', 'E2'}))

    def test_modifier_target_logic_endpoint_and_nested_detail_group_reopen_actual_uses(self):
        packet = self.original['output/paper.semantic.json']['blocks'][0]
        packet['nodes'] += [{'id': 'V1', 'value': 5}, {'id': 'F3'}, {'id': 'F4'}]
        packet['modifiers'] = [{'source': 'F1', 'role': 'ARGM-EXT', 'target': 'V1'}]
        packet['logic'] = [{'source': 'F1', 'relation': 'evidences', 'target': 'F3'}]
        packet['groups'] = [{'id': 'B1', 'children': ['F3'], 'detail_groups': ['B2']},
                            {'id': 'B2', 'owner': 'B1', 'children': ['F4']}]
        changed = copy.deepcopy(self.original)
        changed['output/paper.semantic.json']['blocks'][0]['nodes'][4]['value'] = 6
        plan = compare(self.original, changed)
        affected = {plan['units'][key]['id'] for key in plan['review_required']}
        self.assertTrue({'P1:V1', 'P1:F1', 'P1:F2', 'P1:F3', 'P1:B1', 'P1:B2', 'P1:F4'}.issubset(affected))
        self.assertTrue(affected.isdisjoint({'P1:N2', 'P2:Z'}))

    def test_binding_change_reopens_only_uses_of_its_exact_occurrence(self):
        first = {'from': 'source', 'block_id': 'P1', 'entry_id': 'L1', 'start': 1, 'end': 3}
        second = {**first, 'block_id': 'P2'}
        self.original['input/ground'] = {'mentions': [first, second]}
        p1, p2 = self.original['output/paper.semantic.json']['blocks']
        p1['nodes'][0]['binding_refs'] = [copy.deepcopy(first)]
        p2['nodes'][0]['binding_refs'] = [copy.deepcopy(second)]
        changed = copy.deepcopy(self.original)
        changed['input/ground']['mentions'][0]['context'] = {'meaning': 'corrected interpretation'}
        plan = compare(self.original, changed)
        affected = {plan['units'][key]['id'] for key in plan['review_required']}
        self.assertTrue({'P1:N1', 'P1:F1'}.issubset(affected))
        self.assertNotIn('P2:Z', affected)

        changed = copy.deepcopy(self.original)
        changed['output/paper.semantic.json']['blocks'][0]['nodes'][0]['label'] = 'corrected display label'
        plan = compare(self.original, changed)
        self.assertTrue(all(plan['units'][key]['document'] != 'input/ground' for key in plan['review_required']))

    def test_link_endpoint_reassignment_reopens_old_and_new_statements(self):
        self.original['output/paper.links.json'] = {
            'nodes': [{'id': key} for key in ('M1', 'R1', 'R2', 'R3')],
            'links': [{'id': 'E1', 'source': 'M1', 'target': 'R1'}],
        }
        changed = copy.deepcopy(self.original)
        changed['output/paper.links.json']['links'][0]['target'] = 'R2'
        plan = compare(self.original, changed)
        affected = {plan['units'][key]['id'] for key in plan['review_required']}
        self.assertTrue({'E1', 'M1', 'R1', 'R2'}.issubset(affected))
        self.assertNotIn('R3', affected)

    def test_changed_claim_propagates_downstream_without_reopening_its_cited_input(self):
        graph = {'nodes': [{'id': key} for key in ('R1', 'R2', 'R3', 'R4')], 'links': [
            {'id': 'E1', 'source': 'R1', 'target': 'R2', 'direction': 'directed'},
            {'id': 'E2', 'source': 'R2', 'target': 'R3', 'direction': 'directed'},
        ]}
        self.original['output/paper.links.json'] = graph
        changed = copy.deepcopy(self.original)
        changed['output/paper.links.json']['nodes'][1]['label'] = 'revised finding'
        plan = compare(self.original, changed)
        affected = {plan['units'][key]['id'] for key in plan['review_required']}
        self.assertTrue({'R2', 'R3', 'E1', 'E2'}.issubset(affected))
        self.assertTrue(affected.isdisjoint({'R1', 'R4'}))


if __name__ == '__main__':
    unittest.main()
