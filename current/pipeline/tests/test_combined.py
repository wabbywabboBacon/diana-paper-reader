from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from current.pipeline import combined,native,run_scope
from current.pipeline.common import load,write,file_hash
from current.pipeline.tests.test_native import SKILLS,SOURCE_FIXTURE


def forest(rows):
    children={child for row in rows for child in row.get('children',[])}
    blocks={e['block_id'] for row in rows for e in row['evidence']}
    return {'source':{'sha256':'a'*64},'claims':rows,'source_blocks':[
        {'block_id':b,'root_ids':[r['id'] for r in rows if r['id'] not in children and any(e['block_id']==b for e in r['evidence'])]}
        for b in blocks]}


def claim(cid,block='P1',text='Signal was measured.',children=None):
    return {'id':cid,'natural':text,'role':'method','status':'claim','evidence':[{'block_id':block,'pages':[1]}],'children':children or []}


class ClaimMappingTests(unittest.TestCase):
    def test_exact_number_shift_preserves_all_declared_claim_references_and_spans(self):
        old=forest([claim('A1')]);new=forest([claim('A8')])
        mapping=combined.claim_map(old,new,['P1'])
        drafts=[{'block_id':'P1','reviewed_atom_ids':['A1'],'entries':[{'mentions':[
            ['A1','Signal',1,{'start':0,'end':6,'reason':'reviewed'}],['source','Signal']],
            'affected_atom_ids':['A1'],'context_atom_ids':['A1']}],
            'exclusions':[{'from':'A1','text':'was','reason':'grammar'}]}]
        result=combined.rebind_decisions(drafts,mapping)
        self.assertEqual(result[0]['reviewed_atom_ids'],['A8'])
        e=result[0]['entries'][0]
        self.assertEqual(e['mentions'][0],['A8','Signal',1,{'start':0,'end':6,'reason':'reviewed'}])
        self.assertEqual(e['mentions'][1],['source','Signal'])
        self.assertEqual(e['affected_atom_ids'],['A8']);self.assertEqual(e['context_atom_ids'],['A8'])
        self.assertEqual(result[0]['exclusions'][0]['from'],'A8')
        self.assertEqual(drafts[0]['reviewed_atom_ids'],['A1'])

    def test_compatible_final_merge_accumulates_only_outside_batch_evidence(self):
        old=forest([claim('A1')]);merged=claim('A7');merged['evidence'].append({'block_id':'P2','pages':[2]})
        self.assertEqual(combined.claim_map(old,forest([merged]),['P1']),{'A1':'A7'})
        with self.assertRaisesRegex(ValueError,'one final match'):
            combined.claim_map(old,forest([merged]),['P1','P2'])

    def test_text_role_status_evidence_and_ancestry_changes_fail(self):
        old=forest([claim('A1')])
        for field,value in [('natural','Signal was not measured.'),('role','result'),('status','tentative'),
                            ('evidence',[{'block_id':'P1','pages':[2]}])]:
            candidate=claim('A2');candidate[field]=value
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'one final match'):
                combined.claim_map(old,forest([candidate]),['P1'])
        with self.assertRaisesRegex(ValueError,'one final match'):
            combined.claim_map(old,forest([claim('A2'),claim('C1',text='Procedure.',children=['A2'])]),['P1'])
        with self.assertRaisesRegex(ValueError,'one final match'):
            combined.claim_map(old,forest([claim('A2',block='P2')]),['P1'])

    def test_ambiguous_missing_and_changed_source_fail_closed(self):
        old=forest([claim('A1')])
        for new in (forest([claim('A2'),claim('A3')]),forest([])):
            with self.assertRaisesRegex(ValueError,'one final match'):
                combined.claim_map(old,new,['P1'])
        new=forest([claim('A2')]);new['source']['sha256']='b'*64
        with self.assertRaisesRegex(ValueError,'different complete sources'):
            combined.claim_map(old,new,['P1'])

    def test_hierarchy_maps_exact_endpoints(self):
        old=forest([claim('C1',text='Procedure.',children=['A1']),claim('A1')])
        new=forest([claim('A7'),claim('C4',text='Procedure.',children=['A7'])])
        self.assertEqual(combined.claim_map(old,new,['P1']),{'C1':'C4','A1':'A7'})
        new['claims'].append(claim('A8',text='Added operation.'));new['claims'][1]['children'].append('A8')
        with self.assertRaisesRegex(ValueError,'one final match'):
            combined.claim_map(old,new,['P1'])


class BatchIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.source=self.root/'source.json';write(self.source,load(SOURCE_FIXTURE));self.sha=file_hash(self.source)
        self.scope=self.root/'scope.json';write(self.scope,{'format':run_scope.FORMAT,'mode':'full','goal':'Read complete fixture',
            'source_sha256':self.sha,'blocks':{b['id']:1 for b in load(self.source)['blocks']}})

    def draft(self,name,blocks):
        path=self.root/name;write(path,{'source_sha256':self.sha,'blocks':blocks});return path

    def block(self,b,text):
        return {'block_id':b,'roots':[{'natural':text,'role':'method','evidence':[{'block_id':b}]}]}

    def test_native_batch_then_final_rebind_compiles_without_changing_full_source(self):
        partial=self.draft('partial.json',[self.block('F01.CAP','Example caption describes the marker.')])
        batch=self.root/'batch'
        combined.compile_batch(self.source,self.scope,['F01.CAP'],partial,batch,SKILLS,prepare_local=True)
        local=batch/'local-work/decisions.json';rows=load(local);oldid=rows[0]['reviewed_atom_ids'][0]
        rows[0]['entries']=[{'id':'R1','label':'caption example','kind':'object','meaning':'The fixture caption example.',
                             'mentions':[['source','Example'],[oldid,'Example']],'affected_atom_ids':[oldid],'context_atom_ids':[oldid]}]
        write(local,rows)
        full=self.draft('full.json',[self.block('S01.P001','A distinct example claim.'),self.block('F01.CAP','Example caption describes the marker.')])
        native.compile_native(SKILLS,'02',{'source':self.source},full,self.root/'final')
        final=self.root/'final/paper.claims.json';out=self.root/'rebound'
        report=combined.rebind_batch(self.source,self.scope,batch,local,final,out,SKILLS)
        self.assertEqual(report['claim_mapping'],{'A001':'A002'})
        compiled=load(out/'local/local.meanings.json')
        self.assertEqual(compiled['forest_sha256'],file_hash(final))
        self.assertEqual(compiled['entries'][0]['atom_ids'],['A002'])
        self.assertEqual(file_hash(self.source),self.sha)
        self.assertEqual(len(load(batch/'02/paper.claims.json')['source_blocks']),2)
        self.assertEqual(load(out/'decisions.json')[0]['entries'][0]['context_atom_ids'],['A002'])

    def test_native_true_merge_retains_source_owned_identity(self):
        text='Example describes the marker.'
        partial=self.draft('partial.json',[self.block('F01.CAP',text)]);batch=self.root/'batch'
        combined.compile_batch(self.source,self.scope,['F01.CAP'],partial,batch,SKILLS,prepare_local=True)
        local=batch/'local-work/decisions.json';rows=load(local);rows[0]['review_note']='Fixture contains no independent scientific noun meaning.';write(local,rows)
        full=self.draft('full.json',[self.block('S01.P001',text),self.block('F01.CAP',text)])
        native.compile_native(SKILLS,'02',{'source':self.source},full,self.root/'final')
        final=self.root/'final/paper.claims.json';self.assertEqual(len(load(final)['claims']),1)
        report=combined.rebind_batch(self.source,self.scope,batch,local,final,self.root/'rebound',SKILLS)
        self.assertEqual(report['claim_mapping'],{'A001':'A001'})

    def test_batch_rejects_outside_parent_scope(self):
        value=load(self.scope);value['mode']='methods';value['blocks']['F01.CAP']=0;write(self.scope,value)
        partial=self.draft('partial.json',[self.block('F01.CAP','Example.')])
        with self.assertRaisesRegex(ValueError,'selected by the parent scope'):
            combined.compile_batch(self.source,self.scope,['F01.CAP'],partial,self.root/'bad',SKILLS)
        self.assertFalse((self.root/'bad').exists())

    def test_rebind_rejects_tampered_provisional_forest(self):
        partial=self.draft('partial.json',[self.block('F01.CAP','Example.')]);batch=self.root/'batch'
        combined.compile_batch(self.source,self.scope,['F01.CAP'],partial,batch,SKILLS,prepare_local=True)
        claims=batch/'02/paper.claims.json';value=load(claims);value['claims'][0]['natural']='Changed example.';write(claims,value)
        with self.assertRaisesRegex(ValueError,'changed after compilation'):
            combined.rebind_batch(self.source,self.scope,batch,batch/'local-work/decisions.json',claims,self.root/'bad',SKILLS)
        self.assertFalse((self.root/'bad').exists())

if __name__=='__main__':unittest.main()
