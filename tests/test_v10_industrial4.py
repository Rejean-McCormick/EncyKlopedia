import unittest
from encyk_v9 import codec, sdk, enr_contract
from encyk_v10 import documentary, semantic_stock
import test_v10_posts as fixtures

class QualifiedContractTests(unittest.TestCase):
    def setUp(self):
        self.m={'format':'encyk.v9.pack/1','kind':'ENR','generation_id':'g','mission_id':'ENR-'+'a'*32,'manifest_sha256':'m','facets':[['FOUNDATION','one']], 'enr_input_contract':enr_contract.VERSION,'source_scope':[{'source_id':'s','file':'s.txt','sha256':codec.sha(b'Held office from 1990 to 1991.'),'nodes':[{'id':'Q1'},{'id':'Q2'}]}]}
        self.fs={'s.txt':b'Held office from 1990 to 1991.','properties.json':b'{"P39":{},"P580":{},"P582":{}}'}
        self.f={'source_id':'s','subject_id':'Q1','predicate':'P39','object':{'type':'entity','value':'Q2'},'statement':'Held office from 1990 to 1991','quote':'Held office from 1990 to 1991','context':{'qualifiers':[{'predicate':'P580','object':{'type':'date','value':'1990'}},{'predicate':'P582','object':{'type':'date','value':'1991'}}]}}
    def build(self,f):
        d={'facts':[f],'coverage':{'s':{'state':'incomplete','note':''}}}
        return codec.loads(codec.unpack(sdk.build(self.m,self.fs,d))['return.json'])
    def test_partial_dates_and_context_preserved(self):
        f={**self.f,'context':{**self.f['context'],'uncertainty':'approximate'}}
        d=self.build(f);self.assertEqual(d['facts'][0]['context'],f['context']);self.assertEqual(d['facts'][0]['start_offset'],0)
        self.assertEqual(list(semantic_stock.occurrences(self.m,self.fs,d))[0]['evidence_state'],'VALIDATED_CANDIDATE')
    def test_reject_unattested_qualifiers_only_in_new_pack(self):
        for row in [{'predicate':'P999','object':{'type':'date','value':'1990'}},{'predicate':'P580','object':{'type':'entity','value':'Q9'}},{'predicate':'P580','object':{'type':'date','value':'1990-02-30'}},{'predicate':'P580','object':{'type':'number','value':True}}]:
            f={**self.f,'context':{'qualifiers':[row]}}
            with self.subTest(row=row),self.assertRaises(ValueError):self.build(f)
        f={**self.f,'context':{'qualifiers':[{'predicate':'P999','object':{'type':'date','value':'1990'}}]}}
        self.m['enr_input_contract']=enr_contract.LEGACY_VERSION
        d=self.build(f);self.assertEqual(d['facts'][0]['context'],f['context']);self.assertEqual(list(semantic_stock.occurrences(self.m,self.fs,d))[0]['evidence_state'],'VALIDATED_CANDIDATE')
    def test_new_pack_has_guidance_and_old_pack_unchanged(self):
        fx=fixtures.PostsTests();fx.setUp()
        try:
            pack=documentary.export(fx.root,fx.rs,fx.cfg,fx.sa,'one',0,1);before=pack.read_bytes();m,fs=sdk.read_pack(pack)
            self.assertEqual(m['enr_input_contract'],enr_contract.VERSION);self.assertIn(b'qualifiers',fs['FORMAT_RETOUR.md']);self.assertIn(b'P580',fs['FORMAT_RETOUR.md']);self.assertNotIn(b'P580',fs['LIRE_MOI.md'])
            documentary.export(fx.root,fx.rs,fx.cfg,fx.sa,'one',1,1);self.assertEqual(pack.read_bytes(),before)
        finally:fx.tearDown()

class StorageBoundaryTests(unittest.TestCase):
    def test_disappearance_stops_group_without_attempting_following_returns(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from encyk_v10 import transfer, production
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/'collection';root.mkdir();renamed=root.with_name('offline')
            def lose_storage(args):
                root.rename(renamed);return 2
            with patch.object(transfer,'return_target',return_value=('import-sel','SEL-'+'a'*32,root/'mission.zip')) as route,patch.object(production,'main',side_effect=lose_storage) as imp:
                report=transfer.import_many(root,['first.zip','second.zip','third.zip'])
            self.assertEqual(imp.call_count,1);self.assertEqual(route.call_count,1);self.assertTrue(report['storage_interrupted']);self.assertEqual(report['failed'],3)
            self.assertEqual([x['state'] for x in report['results']],['OUTCOME_UNCONFIRMED_STORAGE','NOT_ATTEMPTED_STORAGE','NOT_ATTEMPTED_STORAGE'])
    def test_tick_does_not_renew_after_outage(self):
        from pathlib import Path
        from unittest.mock import patch
        from encyk_v10 import industrial_tick
        with patch.object(industrial_tick,'inbox',return_value={'storage_interrupted':True,'failed':1}),patch.object(industrial_tick,'lock',side_effect=AssertionError('must not write')):
            result=industrial_tick.tick(Path('collection'),None,directory='inbox')
        self.assertEqual(result['reason'],'STORAGE_INTERRUPTED')
