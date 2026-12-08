import unittest
from unittest.mock import patch
from encyk_v10 import human_compact_context as ctx, production as p
from encyk_v9 import codec
import test_v10_industrial15 as fixtures

class Focus(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.CompactIndex();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.root=self.f.root;self.db=self.f.db;self.f.f.run_compact();self.f.sync()
        self.epoch=p.load(self.f.f.base/'acquisition/state.json')['settings']['profile_pin']['index_signature']
        patcher=patch.object(ctx,'default_db',return_value=self.db);patcher.start();self.addCleanup(patcher.stop)
    def test_primary_not_incidental(self):
        scope=[{'source_id':'a','nodes':[{'id':'Q5'},{'id':'Q11'},{'id':'Q10'}]}, {'source_id':'b','nodes':[{'id':'Q5'},{'id':'Q10'}]}]
        r=ctx.enr(self.root,scope,self.epoch,primary_by_source={'a':'Q11','b':None})
        self.assertEqual([x['qid'] for x in r['groups']['a']['anchors']],['Q11']);self.assertEqual([x['subject'] for x in r['groups']['a']['relations']],['Q11']);self.assertEqual(r['groups']['b']['relations'],[])
        self.assertEqual(r['groups']['b']['anchor_origin'],'NO_USABLE_PRIMARY');self.assertEqual(len(scope[0]['nodes']),3)
        with self.assertRaisesRegex(ValueError,'outside'):ctx.enr(self.root,scope,self.epoch,primary_by_source={'a':'Q12'})
    def test_round_robin_under_relation_budget(self):
        with patch.dict(ctx.LIMITS,{'relations_total':2}):
            r=ctx.build(self.root,[('a',['Q5']),('b',['Q11'])]);self.assertEqual(len(r['groups']['a']['relations']),1);self.assertEqual(len(r['groups']['b']['relations']),1);self.assertTrue(r['groups']['a']['truncated'])
    def test_generic_primary_and_missing_metadata(self):
        scope=[{'source_id':'a','nodes':[{'id':'Q5'},{'id':'Q10'}]}]
        self.assertFalse(ctx.enr(self.root,scope,self.epoch,primary_by_source={'a':'Q5'})['groups']['a']['relations'])
        self.assertFalse(ctx.enr(self.root,scope,self.epoch)['groups']['a']['relations'])
    def test_historical_pack(self):
        from encyk_v9 import sdk
        scope=[{'source_id':'s','title':'Synthetic','sha256':'hash','nodes':[{'id':'Q10'},{'id':'Q5'}]}]
        m={'kind':'ENR','mission_id':'test','manifest_sha256':'abc','source_scope':scope};fs={'human_mesh.json':codec.dumps({'index_signature':self.epoch}),'preparation.json':codec.dumps({'sources':[{'source_id':'s','source_sha256':'hash','primary_qid':'Q10'}]})}
        with patch.object(sdk,'read_pack',return_value=(m,fs)):
            r=ctx.preview_mission(self.root,'not-written');self.assertEqual(r['sources'][0]['relations'],1);self.assertEqual(r['sources'][0]['primary_qid'],'Q10')
            fs['preparation.json']=codec.dumps({'sources':[{'source_id':'s','source_sha256':'changed','primary_qid':'Q10'}]})
            with self.assertRaisesRegex(ValueError,'scope/hash'):ctx.preview_mission(self.root,'not-written')
