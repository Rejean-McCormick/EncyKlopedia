import contextlib,json,sqlite3,unittest
from unittest.mock import patch
from pathlib import Path
from encyk_v10 import human_global as h,human_materialize as m,mission_support as ms,production as p
import test_v10_industrial12 as fixtures

# Composition avoids rerunning the inherited tests.
class Materialization(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.GlobalHuman();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.root=self.f.root;self.cfg=self.f.cfg;self.index=self.f.index
        self.f.profile()
        @contextlib.contextmanager
        def reader():
            yield lambda ids: ((q,json.dumps({'id':'Q'+str(q),'type':'item','claims':{'P31':[{'rank':'normal','mainsnak':{'datavalue':{'value':{'id':'Q5'}}}}]}},separators=(',',':')).encode()) for q in reversed(ids))
        with patch.object(h,'_skope_raw',return_value=({'test':'fixture'},lambda:None,reader)):
            self.acq=h.acquire(self.root,self.cfg,shard_size=1,min_free_gib=0)
    def run_audit(self,**kw):return m.run(self.root,self.cfg,min_free_gib=0,**kw)
    def test_resume_audit(self):
        r=self.run_audit(max_shards=1);self.assertEqual(r['humans'],1)
        path=self.root/h.REL/'audit-v1/state.json';s=p.load(path);p.write(path,{**s,'shards':0,'after':0,'humans':0,'source_bytes':0})
        r=self.run_audit();self.assertEqual(r['humans'],2);self.assertEqual(r['source_bytes'],self.acq['bytes']);self.assertEqual(r['state'],'COMPLETE');self.assertEqual(self.run_audit()['humans'],2)
    def test_corrupted_shard_refused(self):
        path=self.root/h.REL/'acquisition/part-00000002/entities.jsonl.gz';path.write_bytes(path.read_bytes()+b'x')
        with self.assertRaisesRegex(ValueError,'manifest mismatch'):self.run_audit()
        self.assertEqual(p.load(self.root/h.REL/'audit-v1/state.json')['humans'],1)
    def test_projection_separate_and_recovery(self):
        def project(records,rec,num,stage):
            p.write(stage/'graph.json',{'ids':list(records)});return {'assertions':3,'deferred':2,'filtered_statements':1,'namespace_id':'candidate:'+str(num)}
        with patch.object(m,'_projector',return_value=({'test':'native fixture'},lambda:None,project)):
            r=self.run_audit(project=True,max_shards=1);self.assertEqual(r['assertions'],3);r=self.run_audit(project=True);self.assertEqual(r['assertions'],6);self.assertEqual(r['humans'],2);self.assertEqual(r['state'],'COMPLETE')
        self.assertEqual(self.run_audit()['assertions'],0)
    def test_context_global_membership_and_stale(self):
        scope=[{'source_id':'a','nodes':[{'id':'Q99'}]},{'source_id':'b','nodes':[{'id':'Q13'}]}]
        with contextlib.closing(h.open_ro(self.index)) as db:
            r=ms.human_context(db,[],scope,root=self.root,index_epoch=self.acq['settings']['profile_pin']['index_signature']);self.assertEqual(r['global_reference']['selected'],2);self.assertIn('Q10',r['sources']['a']['people']);self.assertNotIn('Q13',r['sources']['b']['people']);self.assertEqual(scope[0]['nodes'],[{'id':'Q99'}])
            with self.assertRaisesRegex(ValueError,'stale'):ms.human_context(db,[],scope,root=self.root,index_epoch='bad')
    def test_record_hash_mismatch(self):
        path=self.root/h.REL/'acquisition/part-00000001/manifest.json';rec=p.load(path);rec['records'][0]['sha256']='0'*64;p.write(path,rec)
        with self.assertRaisesRegex(ValueError,'Invalid source record'):self.run_audit()
