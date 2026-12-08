import contextlib,gzip,json,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from encyk_v10 import human_global as h,production as p

class GlobalHuman(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name);self.root=self.base/'collection';self.root.mkdir();self.index=self.base/'idx.db';self.cfg=self.base/'config.json'
        p.write(self.cfg,{'index':str(self.index)})
        with contextlib.closing(sqlite3.connect(self.index)) as d, d:
            d.executescript('CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT); INSERT INTO meta VALUES (\'complete\',\'1\'); CREATE TABLE entity_edge(subject_id INTEGER,property_id INTEGER,target_id INTEGER,best_rank INTEGER,statement_count INTEGER,PRIMARY KEY(subject_id,property_id,target_id)); CREATE INDEX reverse ON entity_edge(target_id,property_id,subject_id);')
            rows=[(10,31,5,1,1),(11,31,5,2,1),(12,31,5,0,1),(13,31,5,1,1),(1000000001,31,5,1,1),(99,50,10,1,4),(99,170,10,2,1),(98,31,10,0,1),(97,50,11,1,1),(10,106,30,1,1),(10,101,30,1,1),(10,106,31,1,1),(10,106,10,1,1),(13,19,60,1,1),(13,106,1000000010,1,1)]
            d.executemany('INSERT INTO entity_edge VALUES (?,?,?,?,?)',rows)
    def profile(self,**kwargs):return h.profile(self.root,self.cfg,min_free_gib=0,window=2,**kwargs)
    def test_resume_and_distinct(self):
        original=p.digest(self.index);r=self.profile(max_windows=1);self.assertEqual(r['profiled_humans'],2);self.assertEqual(r['state'],'PROFILING')
        r=self.profile();self.assertEqual(r['profiled_humans'],3);self.assertEqual(r['priority_humans'],2);self.assertEqual(r['reserve_humans'],1);self.assertEqual(r['state'],'PROFILE_COMPLETE');self.assertEqual(p.digest(self.index),original)
        with contextlib.closing(sqlite3.connect(self.root/h.REL/'profile.sqlite')) as db:self.assertEqual(db.execute('SELECT * FROM humans ORDER BY qid').fetchall(),[(10,1,2,1,2),(11,1,0,1,0),(13,0,0,0,0)])
        self.assertEqual(self.profile()['profiled_humans'],3)
    def test_no_rebuild_and_stale(self):
        self.profile(max_windows=1)
        with contextlib.closing(sqlite3.connect(self.index)) as d, d:d.execute('INSERT INTO entity_edge VALUES (15,31,5,1,1)')
        with self.assertRaisesRegex(ValueError,'generation'):self.profile()
    def test_no_reverse_index(self):
        with contextlib.closing(sqlite3.connect(self.index)) as d, d:d.execute('DROP INDEX reverse')
        with self.assertRaisesRegex(ValueError,'keyset'):self.profile()
        self.assertFalse((self.root/h.REL/'profile.sqlite').exists())
    def test_reselection(self):
        r=self.profile();self.assertEqual(h.status(self.root,self.cfg,incoming=1,outgoing=1)['priority_humans'],2);self.assertEqual(r['threshold_distributions']['outgoing']['1'],1)
    def test_acquire_resume(self):
        self.profile()
        @contextlib.contextmanager
        def reader():
            yield lambda ids: ((q,json.dumps({'id':'Q'+str(q),'type':'item','claims':{'P31':[{'rank':'normal','mainsnak':{'datavalue':{'value':{'id':'Q5'}}}}]}},separators=(',',':')).encode()) for q in reversed(ids))
        with patch.object(h,'_skope_raw',return_value=({'test':'fixture'},lambda:None,reader)):
            r=h.acquire(self.root,self.cfg,shard_size=1,max_shards=1,min_free_gib=0);self.assertEqual(r['acquired'],1)
            # Simulate crash after rename and before persisted state update.
            work=self.root/h.REL/'acquisition';p.write(work/'state.json',{**r,'after':0,'shards':0,'acquired':0,'bytes':0})
            r=h.acquire(self.root,self.cfg,shard_size=1,min_free_gib=0);self.assertEqual(r['acquired'],2);self.assertEqual(r['state'],'ACQUISITION_COMPLETE')
            self.assertEqual(len(list(work.glob('part-*'))),2)
            with gzip.open(work/'part-00000001/entities.jsonl.gz','rt') as f:self.assertEqual(json.loads(f.read())['id'],'Q10')
            with self.assertRaisesRegex(ValueError,'policy'):h.acquire(self.root,self.cfg,shard_size=1,incoming=3,min_free_gib=0)
    def test_incomplete_raw_not_committed(self):
        self.profile()
        @contextlib.contextmanager
        def reader():yield lambda ids: iter([])
        with patch.object(h,'_skope_raw',return_value=({'test':'fixture'},lambda:None,reader)):
            with self.assertRaisesRegex(ValueError,'Incomplete Skope'):h.acquire(self.root,self.cfg,min_free_gib=0)
        work=self.root/h.REL/'acquisition';self.assertEqual(p.load(work/'state.json')['acquired'],0);self.assertFalse(list(work.glob('part-*')))
    def test_station_and_independent_lock(self):
        from encyk_v10.station import Controller
        ctl=Controller(self.root,self.cfg)
        args=ctl.command({'action':'human-global-profile','pilot':True},self.base)
        self.assertIn('--max-windows',args)
        with self.assertRaisesRegex(ValueError,'approval'):ctl.command({'action':'human-global-acquire'},self.base)
        with p.lock(self.root):self.assertEqual(self.profile(max_windows=1)['profiled_humans'],2)
