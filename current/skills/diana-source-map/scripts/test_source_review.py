"""Behavioral regression tests for review reuse and acceptance safety."""
import copy
import tempfile
import unittest
from pathlib import Path

import source_review as r


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.d = Path(self.temp.name)
        pdf = self.d / 'input.pdf'
        pdf.write_bytes(b'test evidence identity')
        for name in r.RAW:
            (self.d / name).write_text('immutable evidence', encoding='utf-8')
        r.write(self.d / 'paper.diagnostics.json', {'extraction_errors':[]})
        manifest = {'input_pdf': str(pdf.resolve()), 'input_sha256': r.file_hash(pdf),
                    'total_pdf_pages': 1, 'files': {name:r.file_hash(self.d / name) for name in r.RAW}}
        r.write(self.d / 'bundle.json', manifest)
        source = r.read(Path(__file__).resolve().parents[1] / 'references/minimal-clean.source.json')
        source['source']['input_pdf'] = str(pdf.resolve())
        source['status'] = 'incomplete'
        source['source']['extraction']['quality'] = 'provisional'
        source['blocks'].append({**copy.deepcopy(source['blocks'][0]), 'id':'S01.P003', 'order':3,
            'text':source['references'][0]['raw'], 'citations':[], 'figure_refs':[]})
        source['blocks'].append({**copy.deepcopy(source['blocks'][2]), 'id':'S01.P004', 'order':4, 'text':'Unchanged tail.'})
        r.write(self.d / 'paper.source.json', source)
        r.write(self.d / 'citation_candidates.json', {'citation_style':'bracketed_numeric', 'candidates':[
            {'id':'C1', 'status':'mapped', 'block_id':'S01.P001', 'references':['REF001'],
             'text':'[1]', 'page':1, 'context_before':'claim ', 'reason':'explicit marker'}]})
        r.write(self.d / 'layout_notes.json', {'included_pages':[1], 'exclusions':[], 'findings':[],
            'repairs':[], 'pdf_checks':[], 'reconstruction_events':[], 'ocr_pages':[], 'review':{}})

    def baseline(self):
        r.record(self.d, 'primary', 'reader', 'Sequential raw read complete')
        r.record(self.d, 'source', 'reader', 'All source fields read in sequence')

    def repair(self, components):
        notes = r.read(self.d / 'layout_notes.json')
        notes['repairs'].append({'components':components, 'reason':'test correction', 'evidence':'PDF p1 region', 'recheck':'affected scope read'})
        r.write(self.d / 'layout_notes.json', notes)

    def test_acceptance_requires_both_reads(self):
        with self.assertRaises(ValueError): r.finalize(self.d)
        r.record(self.d, 'primary', 'reader', 'Raw complete')
        with self.assertRaises(ValueError): r.finalize(self.d)
        r.record(self.d, 'source', 'reader', 'Source complete')
        self.assertEqual(r.finalize(self.d)['audit'], 'PASS')
        self.assertEqual(r.audit(self.d)['audit'], 'PASS')

    def test_local_repair_reuses_unchanged_tail(self):
        self.baseline()
        src = r.read(self.d / 'paper.source.json')
        src['blocks'][0]['text'] = 'A corrected example claim [1] (Fig. 1a).'
        r.write(self.d / 'paper.source.json', src)
        scope = r.review_scope(self.d)
        self.assertFalse(scope['full'])
        self.assertEqual(set(scope['components']), {'blocks/S01.P001', 'blocks/F01.CAP'})
        with self.assertRaises(ValueError): r.finalize(self.d)
        with self.assertRaises(ValueError): r.record(self.d, 'bounded', 'reader', 'Read changed block', scope['components'])
        self.repair(['blocks/S01.P001'])
        with self.assertRaises(ValueError): r.record(self.d, 'bounded', 'reader', 'Too narrow', ['blocks/S01.P001'])
        r.record(self.d, 'bounded', 'reader', 'Changed block and adjacent context reread', scope['components'])
        self.assertEqual(r.finalize(self.d)['audit'], 'PASS')

    def test_global_and_ledger_changes_reject_bounded(self):
        self.baseline()
        src = r.read(self.d / 'paper.source.json')
        src['blocks'][2:4] = reversed(src['blocks'][2:4])
        for i, block in enumerate(src['blocks'], 1): block['order'] = i
        r.write(self.d / 'paper.source.json', src)
        self.repair(['ALL'])
        self.assertTrue(r.review_scope(self.d)['full'])
        with self.assertRaises(ValueError): r.record(self.d, 'bounded', 'reader', 'Insufficient', ['ALL'])
        r.record(self.d, 'source', 'reader', 'Complete reread after ordering change')
        ledger = r.read(self.d / 'citation_candidates.json')
        ledger['candidates'][0]['reason'] += ' corrected'
        r.write(self.d / 'citation_candidates.json', ledger)
        self.assertTrue(r.review_scope(self.d)['full'])
        with self.assertRaises(ValueError): r.finalize(self.d)

    def test_raw_tamper_and_claimed_verified_rejected(self):
        self.baseline()
        source = r.read(self.d / 'paper.source.json')
        source['status'] = 'clean'
        source['source']['extraction']['quality'] = 'verified'
        r.write(self.d / 'paper.source.json', source)
        with self.assertRaisesRegex(ValueError, 'acceptance'): r.audit(self.d)
        (self.d / 'paper.pages.md').write_text('changed raw')
        with self.assertRaisesRegex(ValueError, 'Raw evidence changed'): r.audit(self.d)

    def test_reference_change_includes_dependent_block(self):
        self.baseline()
        old = r.snapshot(r.read(self.d / 'paper.source.json'), {})
        src = r.read(self.d / 'paper.source.json')
        src['references'][0]['raw'] += ' correction'
        scope = r.required_scope(old, r.snapshot(src, {}))
        self.assertIn('references/REF001', scope['components'])
        self.assertIn('blocks/S01.P001', scope['components'])

    def test_unresolved_findings_and_ocr_checks(self):
        self.baseline()
        notes = r.read(self.d / 'layout_notes.json')
        notes['ocr_pages'] = [1]
        r.write(self.d / 'layout_notes.json', notes)
        with self.assertRaisesRegex(ValueError, 'visual'): r.audit(self.d)

    def test_supplementary_without_id_and_top_level_reference(self):
        src = r.read(self.d / 'paper.source.json')
        src['supplementary'] = [{'description':'Unnumbered supplementary information'}]
        src['blocks'] = src['blocks'][:2]
        r.write(self.d / 'paper.source.json', src)
        self.baseline()
        self.assertEqual(r.finalize(self.d)['audit'], 'PASS')

    def test_strict_json(self):
        path = self.d / 'bad.json'
        for text in ('{"value":NaN}', '{"value":1,"value":2}'):
            path.write_text(text)
            with self.assertRaises(ValueError): r.read(path)

    def test_declared_global_reconstruction_invalidates_bounded_read(self):
        self.baseline()
        notes = r.read(self.d / 'layout_notes.json')
        notes['reconstruction_events'].append({'scope':'global', 'pages':[1],
            'reason':'Global flow reconstruction', 'evidence':'PDF layout', 'recheck':'Complete source reread'})
        r.write(self.d / 'layout_notes.json', notes)
        self.assertTrue(r.review_scope(self.d)['full'])
        with self.assertRaises(ValueError): r.record(self.d, 'bounded', 'reader', 'Insufficient', ['ALL'])
        r.record(self.d, 'source', 'reader', 'Complete source reread')
        self.assertEqual(r.finalize(self.d)['audit'], 'PASS')


if __name__ == '__main__':
    unittest.main()
