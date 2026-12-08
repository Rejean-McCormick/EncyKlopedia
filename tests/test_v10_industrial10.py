import unittest
from encyk_v9 import codec
from encyk_v10 import progress, posts, production as p, document_selection as sel, station
import test_v10_posts as fixtures
from test_v10_dev5 import complete

class Progress(unittest.TestCase):
    def setUp(self):self.fx=fixtures.PostsTests();self.fx.setUp();self.root=self.fx.root
    def tearDown(self):self.fx.tearDown()
    def prepare(self):
        f=self.fx;f.start(sel_limit=12);posts.fill(self.root,f.rs);mid=posts.report(self.root,f.rs)['lanes'][0]['mission']['mission_id'];pack,ret=f.ret(mid);sel.ingest(self.root,f.rs,pack,ret);posts.fill(self.root,f.rs,lambda:(f.cfg,f.sa));return [x['mission']['mission_id'] for x in posts.report(self.root,f.rs)['lanes']]
    def test_parallel_progress_and_reserves(self):
        mids=self.prepare();complete(self.root,mids[-1],'incomplete');complete(self.root,mids[3]);r=progress.report(self.root);b=r['batches'][0];self.assertEqual((b['selected'],b['selected_returned'],b['selected_prepared_not_returned'],b['selected_not_prepared_or_returned']),(12,2,8,2));self.assertEqual(r['original_documentary']['facts'],2);self.assertEqual(r['original_documentary']['declared_coverage'],{'processed':1,'incomplete':1});self.assertIsNone(r['phases']['FOUNDATION']['global_total']);self.assertEqual(r['phases']['FOUNDATION']['unique_subjects'],2)
    def test_alternative_versions_not_additive(self):
        mid=self.prepare()[0];orig=complete(self.root,mid);h=p.digest(self.root/'documentary-candidates'/mid/'receipt.json')
        for n in (2,3):
            pins={'test':str(n)};v=codec.sha(codec.dumps({'source_receipt_sha256':h,'partner_files':pins,'procedure':'encyk.v10.reprojection/1'}));d=self.root/'documentary-reprojections'/mid/v;p.write(d/'native-report.json',{'cases':[{'id':mid,'status':'PASS_NATIVE_CHECK'}]});p.write(d/'receipt.json',{'format':'encyk.v10.reprojection/1','mission_id':mid,'version_sha256':v,'original_receipt_sha256':h,'original_assertions':orig['assertions'],'reprojected_assertions':n,'reprojected_deferred':0,'partner_files':pins,'native_checks':'PASS','publication_authorized':False,'canonical_admission':False,'accumulation_semantics':'ALTERNATIVE_VERSION_NOT_ADDITIVE','files':{'native-report.json':p.digest(d/'native-report.json')}})
        r=progress.report(self.root);self.assertEqual(r['original_documentary']['original_assertions'],1);self.assertEqual(r['alternative_missions'],1);self.assertEqual(sorted(x['delta'] for x in r['alternative_versions']),[1,2]);(d/'native-report.json').write_text('{}');self.assertRaises(ValueError,progress.report,self.root)
    def test_reason_and_station(self):
        self.prepare();r=posts.report(self.root,self.fx.rs);self.assertTrue(all(x['reason']=='MISSION_OPEN' for x in r['lanes']));c=station.Controller(self.root,None);self.assertEqual(c.command({'action':'industrial-progress'},self.root)[0],'industrial-progress')

if __name__=='__main__':unittest.main()
