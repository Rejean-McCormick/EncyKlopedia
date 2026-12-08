"""Independent acquisition: real feed intent, simulated partner builds."""
import tempfile, sqlite3, unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from encyk_v10 import foundation_feed as f, production as p, station, posts

class Independent(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.cfg=self.root/'config.json';self.idx=self.root/'index.sqlite'
        p.write(self.cfg,{'index':str(self.idx)})
        with closing(sqlite3.connect(self.idx)) as db,db:
            db.executescript('CREATE TABLE entity_edge(subject_id INTEGER,property_id INTEGER,target_id INTEGER,best_rank INTEGER);CREATE INDEX existing_reverse ON entity_edge(target_id,property_id,subject_id);INSERT INTO entity_edge VALUES(1,31,5,1);')
        self.backend=(p.load(self.cfg),None,None);self.rs=[]
    def tearDown(self):self.tmp.cleanup()
    def build(self,a,*args):
        r={'batch_id':a.batch_id,'phase':'FOUNDATION','qids':['Q'+str(len(self.rs)+1)],'documents':1}
        self.rs.append(r);return r
    def run_acquire(self,**kw):
        with patch.object(p,'config',return_value=self.backend),patch.object(p,'receipts',side_effect=lambda root:list(self.rs)),patch.object(p,'summarize') as summary:
            result=f.acquire(self.root,self.cfg,**kw)
            self.assertEqual(summary.call_count,sum(x['batch_id'] is not None for x in result['results']))
            return result
    def test_independent_budget_posts_untouched(self):
        # Do not even consult the scheduling state (whether full or paused).
        with patch.object(posts,'state',side_effect=AssertionError('AI state consulted')),patch.object(posts,'fill',side_effect=AssertionError('AI renewed')),patch.object(posts,'enroll_batches',side_effect=AssertionError('campaign enrolled')),patch.object(p,'batch',side_effect=self.build) as b:
            result=self.run_acquire(entity_limit=1,batch_count=3)
            self.assertEqual(b.call_count,3);self.assertEqual(result['new_subjects'],3)
            self.assertEqual([r['batch_id'] for r in result['results']],[f'foundation-auto-{n:08d}' for n in range(1,4)])
            self.assertTrue(result['ai_posts_unchanged']);self.assertIsNone(f.state(self.root)['pending'])
    def test_stop_on_failure_resume_same_intent(self):
        with patch.object(p,'batch',side_effect=OSError('unavailable')) as b:
            with self.assertRaises(OSError):self.run_acquire(entity_limit=1,batch_count=3)
            self.assertEqual(b.call_count,1)
        pending=f.state(self.root)['pending'];self.assertIsNotNone(pending)
        with patch.object(p,'batch',side_effect=self.build) as b:
            with self.assertRaisesRegex(ValueError,'original entity limit'):self.run_acquire(entity_limit=2)
            b.assert_not_called()
            result=self.run_acquire(entity_limit=1)
            self.assertEqual(result['results'][0]['batch_id'],pending['batch_id'])
    def test_exhaustion_and_bounds(self):
        with patch.object(p,'batch',side_effect=p.FoundationExhausted('end')) as b:
            result=self.run_acquire(batch_count=10)
            self.assertEqual(result['state'],'INDEX_EXHAUSTED');self.assertEqual(b.call_count,1)
            self.assertEqual(self.run_acquire(batch_count=3)['new_batches'],0);self.assertEqual(b.call_count,1)
        for kw in ({'batch_count':0},{'batch_count':11},{'entity_limit':0},{'entity_limit':True}):
            with self.assertRaises(ValueError):self.run_acquire(**kw)
    def test_cli_and_station(self):
        collection=self.root/'collection';collection.mkdir()
        c=station.Controller(collection,self.cfg);args=c.command({'action':'foundation-acquire','entity_limit':1000,'batch_count':2},self.root)
        self.assertIn('--batch-count',args);self.assertEqual(args[args.index('--batch-count')+1],'2')
        with self.assertRaises(ValueError):c.command({'action':'foundation-acquire','batch_count':11},self.root)
        with patch.object(f,'acquire',return_value={'state':'BUDGET_COMPLETED'}) as a:
            self.assertEqual(p.main(['--collection',str(collection),*args]),0)
            self.assertEqual(a.call_args.kwargs,{'entity_limit':1000,'batch_count':2})
            self.assertTrue((self.root/'result.json').exists())
        self.assertIn('data-action="foundation-acquire"',Path(station.__file__).with_name('station.html').read_text(encoding='utf8'))
