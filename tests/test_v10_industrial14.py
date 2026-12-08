import contextlib,json,os,unittest
from pathlib import Path
from unittest.mock import patch
from encyk_v10 import human_global as h, human_compact_campaign as cc, human_compact as c, production as p
import test_v10_industrial12 as fixtures

class CompactCampaign(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.GlobalHuman();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.root=self.f.root;self.cfg=self.f.cfg;self.base=self.root/h.REL;self.dest=self.base/cc.REL
        self.f.profile()
        @contextlib.contextmanager
        def reader():
            def records(ids):
                for q in reversed(ids):
                    qid='Q'+str(q)
                    snak={'snaktype':'value','property':'P31','datatype':'wikibase-item','datavalue':{'type':'wikibase-entityid','value':{'id':'Q5','entity-type':'item','numeric-id':5}}}
                    obj={'id':qid,'type':'item','labels':{'en':{'language':'en','value':'Human '+qid}},'claims':{'P31':[{'id':qid+'$test','type':'statement','rank':'normal','mainsnak':snak}]}}
                    yield q,json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode()
            yield records
        with patch.object(h,'_skope_raw',return_value=({'test':'fixture'},lambda:None,reader)):
            self.acq=h.acquire(self.root,self.cfg,shard_size=1,min_free_gib=0)
        partner=os.environ.get('ENCYK_TEST_PARTNERS')
        if not partner:self.skipTest('Set ENCYK_TEST_PARTNERS to parent of real partner repositories')
        partner=Path(partner);cfg=p.load(self.cfg);cfg.update(kristalizer=str(partner/'Kristalizer'),arketype=str(partner/'Arketype/arketype'),framework=str(partner/'Kristal-Framework'));p.write(self.cfg,cfg)
    def run_compact(self,**kw):return cc.run(self.root,self.cfg,min_free_gib=0,**kw)
    def test_resume_restore_and_no_legacy_mutation(self):
        legacy=self.base/'projection-v1';legacy.mkdir();(legacy/'sentinel').write_bytes(b'keep')
        r=self.run_compact(max_shards=1);self.assertEqual(r['humans'],1);self.assertEqual(r['assertions'],1)
        saved=p.digest(self.dest/'part-00000001/compact.json');r=self.run_compact();self.assertEqual(r['state'],'COMPLETE');self.assertEqual(r['humans'],2);self.assertEqual(r['assertions'],2);self.assertEqual(saved,p.digest(self.dest/'part-00000001/compact.json'))
        self.assertEqual(r['source_bytes'],self.acq['bytes']);self.assertEqual((legacy/'sentinel').read_bytes(),b'keep')
        out=self.f.base/'restored';x=cc.restore(self.root,1,out,min_free_gib=0);self.assertEqual(x['files_identical_including_receipt'],15)
        self.assertEqual(self.run_compact()['humans'],2)
        with self.assertRaisesRegex(ValueError,'generation'):self.run_compact(level=4)
    def test_recover_after_commit_before_checkpoint(self):
        with patch.object(p,'write',side_effect=self.interrupt_commit):
            with self.assertRaisesRegex(RuntimeError,'simulated'):self.run_compact(max_shards=1)
        self.assertTrue((self.dest/'part-00000001').is_dir());self.assertEqual(p.load(self.dest/'state.json')['shards'],0)
        r=self.run_compact();self.assertEqual(r['humans'],2);self.assertEqual(r['assertions'],2)
    def test_corruption_refused(self):
        self.run_compact(max_shards=1);f=self.dest/'part-00000001/candidate/graph.json.gz';f.write_bytes(f.read_bytes()+b'x')
        with self.assertRaisesRegex(ValueError,'Compressed hash mismatch'):self.run_compact()
        self.assertEqual(p.load(self.dest/'state.json')['humans'],1)
        self.assertFalse((self.dest/'part-00000002').exists())
    def test_source_corruption_refused_on_restore(self):
        self.run_compact(max_shards=1);f=self.base/'acquisition/part-00000001/entities.jsonl.gz';f.write_bytes(f.read_bytes()+b'x')
        out=self.f.base/'restored'
        with self.assertRaisesRegex(ValueError,'Source gzip changed'):cc.restore(self.root,1,out,min_free_gib=0)
        self.assertFalse(out.exists())
    def test_cli(self):
        args=['--collection',str(self.root),'human-global-project-compact','--config',str(self.cfg),'--max-shards','1','--min-free-gib','0']
        self.assertEqual(p.main(args),0);self.assertEqual(p.load(self.dest/'state.json')['humans'],1)
    def interrupt_commit(self,path,value):
        if Path(path)==self.dest/'state.json' and value['shards']==1:raise RuntimeError('simulated interruption')
        return self.real_write(path,value)
    real_write=staticmethod(p.write)
