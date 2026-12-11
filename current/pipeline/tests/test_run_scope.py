"""Regression checks for exhaustive scope and exact joint-review candidate binding."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from current.pipeline import native, runtime, run_scope
from current.pipeline.common import load, write, file_hash
from current.pipeline.tests.test_native import SKILLS, SOURCE_FIXTURE

class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name); self.run = self.base / 'run'; runtime.init(self.run)
        self.source = self.base / 'source.json'; write(self.source, load(SOURCE_FIXTURE))
        self.value = {'format': run_scope.FORMAT, 'source_sha256': file_hash(self.source),
                      'mode': 'methods', 'goal': 'Extract the marker measurement',
                      'blocks': {'S01.P001': 1, 'F01.CAP': 0}}
        # Fixture acceptance only; production Stage01 still uses native audited registration.
        directory = self.run / '01/revisions/source'
        write(directory / 'paper.source.json', load(self.source))
        record = {'revision': 'source', 'directory': '01/revisions/source', 'inputs': {},
                  'authored': {'path': str(self.source), 'sha256': file_hash(self.source)},
                  'tool_sha256': runtime.tool_hash(SKILLS, '01'), 'rule_sha256': runtime.rule_hash(SKILLS, '01'),
                  'options': {}, 'upstream': {}, 'artifacts': {'paper.source.json': file_hash(self.source)},
                  'status': 'review_required', 'validation': {'status': 'PASS'}}
        write(directory / 'revision.json', record)
        state=runtime.state_at(self.run);state['stages']['01']={'candidate':'source'};write(self.run/'run.json',state)
        self.accept('01', 'source', raw_bundle_reviewed=True)
        self.scope_file=self.base/'scope.json';write(self.scope_file,self.value)

    def accept(self, stage, revision, **extras):
        path=self.base/(stage+'-review.json')
        write(path, {'revision':revision,'status':'accepted','reviewer':'test reviewer',
                     'source_reviewed':True,'whole_stage_reviewed':True, **extras})
        return runtime.accept(self.run, stage, path, SKILLS)

    def claims(self):
        runtime.set_scope(self.run,self.source,self.scope_file,SKILLS)
        self.draft=self.base/'claims.json'
        write(self.draft, {'source_sha256':file_hash(self.source), 'blocks':[
            {'block_id':'S01.P001','roots':[{'natural':'The marker was measured.', 'role':'method',
                                          'evidence':[{'block_id':'S01.P001'}]}]}]})
        record=runtime.compile_run(self.run,'02',{'source':self.source},self.draft,SKILLS)
        return record, self.run/record['directory']/'paper.claims.json'

    def test_exhaustive_integer_tags_and_hash(self):
        for change in ({'blocks':{'S01.P001':1}}, {'blocks':{'S01.P001':True,'F01.CAP':0}},
                       {'blocks':{'S01.P001':1.0,'F01.CAP':0}}, {'source_sha256':'0'*64},
                       {'mode':'full'}, {'blocks':{'S01.P001':0,'F01.CAP':0}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                run_scope.validate({**self.value, **change},load(self.source),file_hash(self.source))
        validated=run_scope.validate(self.value,load(self.source),file_hash(self.source))
        self.assertEqual(run_scope.selected_view(load(self.source),validated)['blocks'],load(self.source)['blocks'][:1])

    def test_selected_whole_blocks_keep_complete_source_and_denominator(self):
        record,path=self.claims();output=load(path)
        self.assertEqual(output['source']['sha256'],file_hash(self.source))
        self.assertEqual(len(output['source_blocks']),2)
        scope=load(self.run/record['directory']/'run-scope.json')
        self.assertEqual(scope['selected_claim_ids'],[c['id'] for c in output['claims']])
        self.assertEqual(scope['excluded_block_ids'],['F01.CAP'])
        self.assertEqual(len(load(self.source)['blocks']),2)
        broken=deepcopy(output);broken['source_blocks'].pop()
        with self.assertRaisesRegex(ValueError,'inventory'):
            run_scope.context(self.value,broken)
        broken=deepcopy(output);broken['claims'][0]['evidence'][0]['block_id']='F01.CAP'
        with self.assertRaisesRegex(ValueError,'excluded'):
            run_scope.context(self.value,broken)

    def test_author_cannot_supply_derived_scope_context(self):
        for key in run_scope.DERIVED_FIELDS:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'must not author derived'):
                run_scope.validate({**self.value, key: []}, load(self.source), file_hash(self.source))

    def test_joint_candidate_prepare_compile_acceptance_and_later_change(self):
        record,path=self.claims();paths={'source':self.source,'claims':path}
        work=runtime.prepare(self.run,'03a-local',paths,SKILLS,record['revision'])
        draft=Path(work['work'])/'decisions.json';rows=load(draft)
        self.assertEqual([r['block_id'] for r in rows],['S01.P001'])
        packet=load(Path(work['work'])/'packets/S01.P001.json')
        self.assertEqual(packet['context']['next']['id'], 'F01.CAP')
        rows[0]['review_note']='Source reviewed; no term definitions required in this fixture.'
        write(draft,rows)
        local=runtime.compile_run(self.run,'03a-local',paths,draft,SKILLS,claims_candidate=record['revision'])
        self.assertEqual(runtime.status(self.run,SKILLS)['03a-local']['status'],'review_required')
        with self.assertRaisesRegex(ValueError,'no accepted'):
            self.accept('03a-local',local['revision'])
        self.accept('02',record['revision']); self.accept('03a-local',local['revision'])
        self.assertEqual(runtime.status(self.run,SKILLS)['03a-local']['status'],'accepted')
        # A later02 draft must invalidate exact joint binding, while old revisions survive.
        revised=self.base/'revised.json';value=load(self.draft);value['blocks'][0]['roots'][0]['natural']='A marker was measured.';write(revised,value)
        runtime.compile_run(self.run,'02',{'source':self.source},revised,SKILLS)
        self.assertTrue(runtime.status(self.run,SKILLS)['03a-local']['needs_rebuild'])
        with self.assertRaisesRegex(ValueError,'candidate changed'):
            runtime.prepare(self.run,'03a-local',paths,SKILLS,record['revision'])
        self.assertTrue((self.run/local['directory']/'local.meanings.json').is_file())

    def test_scope_change_invalidates_previous_work_and_preserves_revisions(self):
        record,path=self.claims();self.accept('02',record['revision'])
        changed=self.base/'expanded-scope.json';value=deepcopy(self.value);value['blocks']['F01.CAP']=1;write(changed,value)
        runtime.set_scope(self.run,self.source,changed,SKILLS)
        self.assertIn('run scope changed',runtime.status(self.run,SKILLS)['02']['reasons'])
        self.assertTrue(path.is_file())
        # Editing a bound declaration is detected too.
        value['goal']='Changed goal';write(changed,value)
        self.assertTrue(runtime.status(self.run,SKILLS)['02']['needs_rebuild'])

    def test_unaccepted_candidate_never_available_to_ground_or_semantics(self):
        record,path=self.claims()
        for stage in ('03a-ground','03b','04','05'):
            with self.subTest(stage=stage),self.assertRaisesRegex(ValueError,'only allowed'):
                runtime.candidate_claims(self.run,runtime.state_at(self.run),stage,path,SKILLS,record['revision'])
        with self.assertRaisesRegex(ValueError,'no accepted'):
            runtime.require_inputs(self.run,runtime.state_at(self.run),'03b',{'source':self.source,'claims':path},SKILLS)

if __name__=='__main__': unittest.main()
