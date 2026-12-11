import unittest

import source_review as r
import test_source_review


class PaperReviewTests(test_source_review.ReviewTests):
    def set_profile(self):
        profile = {'rules': [
            {'field': 'figure_refs', 'pattern': r'Fig\.\s*(?P<label>\d+[a-z]?)',
             'targets': {'1': ['F01'], '1a': ['F01']}},
            {'field': 'supplement_refs', 'pattern': r'Supplementary Material,\s*Table\s*(?P<label>\d+)',
             'targets': {'1': ['SUPTAB01']}},
        ], 'examples': [
            {'text': 'Fig. 1a', 'figure_refs': ['F01'], 'table_refs': [], 'supplement_refs': []},
            {'text': 'Supplementary Material, Table 1', 'figure_refs': [], 'table_refs': [], 'supplement_refs': ['SUPTAB01']},
        ]}
        notes = r.read(self.d / 'layout_notes.json')
        notes['relationship_rules'] = profile
        r.write(self.d / 'layout_notes.json', notes)
        src = r.read(self.d / 'paper.source.json')
        src['blocks'][0]['text'] += ' Supplementary Material, Table 1.'
        src['blocks'][0]['supplement_refs'] = ['SUPTAB01']
        src['supplementary'] = [{'id': 'SUPTAB01'}]
        r.write(self.d / 'paper.source.json', src)

    def test_paper_profile_accepts_supplementary_wording(self):
        self.set_profile()
        self.baseline()
        self.assertEqual(r.finalize(self.d)['relationship_mode'], 'paper')

    def test_changed_rules_require_new_full_review(self):
        self.set_profile()
        self.baseline()
        r.finalize(self.d)
        notes = r.read(self.d / 'layout_notes.json')
        notes['relationship_rules']['rules'][1]['pattern'] = r'Supplementary\s+Material,\s*Table\s*(?P<label>\d+)'
        r.write(self.d / 'layout_notes.json', notes)
        self.assertTrue(r.review_scope(self.d)['full'])
        with self.assertRaises(ValueError):
            r.audit(self.d)
        with self.assertRaises(ValueError):
            r.record(self.d, 'bounded', 'reader', 'Partial review', ['ALL'])
        self.repair(['relationship_rules'])
        r.record(self.d, 'source', 'reader', 'Full source and rule review')
        self.assertEqual(r.finalize(self.d)['audit'], 'PASS')

    def test_profile_rejects_unknown_object_and_wrong_links(self):
        self.set_profile()
        self.baseline()
        src = r.read(self.d / 'paper.source.json')
        src['supplementary'] = []
        r.write(self.d / 'paper.source.json', src)
        with self.assertRaisesRegex(ValueError, 'Unresolved supplementary'):
            r.audit(self.d)
        src['supplementary'] = [{'id': 'SUPTAB01'}]
        src['blocks'][0]['supplement_refs'] = []
        r.write(self.d / 'paper.source.json', src)
        with self.assertRaisesRegex(ValueError, 'S01.P001 supplement_refs'):
            r.audit(self.d)

    def test_new_run_requires_filled_profile(self):
        notes = r.read(self.d / 'layout_notes.json')
        notes['relationship_rules'] = None
        r.write(self.d / 'layout_notes.json', notes)
        r.record(self.d, 'primary', 'reader', 'Complete raw review')
        with self.assertRaisesRegex(ValueError, 'Fill paper relationship_rules'):
            r.record(self.d, 'source', 'reader', 'Source review')
        with self.assertRaisesRegex(ValueError, 'Fill paper relationship_rules'):
            r.audit(self.d)

    def test_nested_unknown_ordinary_label_is_owned_by_supplement(self):
        from relationship_rules import compile_rules, match_relationships
        profile = {'rules': [
            {'field': 'supplement_refs', 'pattern': r'Supplementary Material, Table (?P<label>\d+)',
             'targets': {'2': ['SUPTAB02']}},
            {'field': 'table_refs', 'pattern': r'Table (?P<label>\d+)',
             'targets': {'1': ['T01']}},
        ], 'examples': [
            {'text': 'Supplementary Material, Table 2', 'figure_refs': [], 'table_refs': [], 'supplement_refs': ['SUPTAB02']},
            {'text': 'Table 1', 'figure_refs': [], 'table_refs': ['T01'], 'supplement_refs': []},
        ]}
        compiled = compile_rules(profile)
        actual = match_relationships('Supplementary Material, Table 2 and Table 1', compiled)
        self.assertEqual(actual, {'figure_refs': [], 'table_refs': ['T01'], 'supplement_refs': ['SUPTAB02']})


if __name__ == '__main__':
    unittest.main()
