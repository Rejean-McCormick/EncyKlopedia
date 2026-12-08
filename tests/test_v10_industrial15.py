import sqlite3, unittest
from contextlib import closing
from encyk_v10 import human_compact_index as ix, production as p
from encyk_v9.lock import writer_lock
import test_v10_industrial14 as fixtures

class CompactIndex(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.CompactCampaign();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.root=self.f.root;self.db=self.f.f.base/'read-index/index.sqlite';self.sp=self.f.dest/'state.json'
    def sync(self,**kw):return ix.sync(self.root,self.db,min_free_gib=0,**kw)
    def query(self,q,**kw):return ix.query(self.root,self.db,q,**kw)
    def test_partial_resume_and_proof(self):
        self.f.run_compact(max_shards=1);before=p.digest(self.sp)
        with writer_lock(self.f.base/'profile.sqlite'):
            r=self.sync();self.assertEqual(r['state'],'INDEX_PARTIAL');self.assertEqual(r['indexed_humans'],1)
            self.assertEqual(p.digest(self.sp),before)
            out=self.query('Q10');self.assertEqual(out['membership'],'INDEXED_SOURCE_SUBJECT');row=out['relations']['outgoing']['items'][0]
            self.assertEqual(row['target_qid'],'Q5');self.assertEqual(row['assertion']['id'],row['proof']['KA']);self.assertEqual(row['assertion']['sources'],[row['proof']['KS']])
            self.assertEqual(self.query('Q11')['membership'],'NOT_FOUND_IN_INDEXED_SOURCE_SUBJECTS')
        self.f.run_compact();r=self.sync();self.assertEqual(r['state'],'INDEX_COMPLETE');self.assertEqual(r['indexed_assertions'],2)
        self.assertEqual(len(self.query('Q5')['relations']['incoming']['items']),2)
        self.assertTrue(self.query('Q5',limit=1)['relations']['incoming']['truncated'])
        self.assertTrue(self.query('Q5',max_proof_shards=1)['relations']['incoming']['truncated'])
        self.assertEqual(self.sync()['indexed_assertions'],2)
        self.assertEqual(ix.status(self.root,self.db)['indexed_shards'],2)
    def test_uncommitted_directory_ignored(self):
        self.f.run_compact(max_shards=1);first=p.load(self.sp);self.f.run_compact();complete=p.load(self.sp);p.write(self.sp,first)
        self.assertEqual(self.sync()['indexed_shards'],1)
        p.write(self.sp,complete);self.assertEqual(self.sync()['indexed_shards'],2)
    def test_corruption_retains_checkpoint(self):
        self.f.run_compact();f=self.f.dest/'part-00000002/candidate/graph.json.gz';original=f.read_bytes();f.write_bytes(original+b'x')
        with self.assertRaisesRegex(ValueError,'Compressed hash mismatch'):self.sync()
        self.assertEqual(ix.status(self.root,self.db)['indexed_shards'],1)
        f.write_bytes(original);self.assertEqual(self.sync()['indexed_shards'],2)
    def test_query_refuses_changed_proof_or_source(self):
        self.f.run_compact(max_shards=1);self.sync();f=self.f.dest/'part-00000001/candidate/statement-proofs.json.gz';original=f.read_bytes();f.write_bytes(original+b'x')
        with self.assertRaisesRegex(ValueError,'Compressed hash mismatch'):self.query('Q10')
        f.write_bytes(original);f=self.f.base/'acquisition/part-00000001/entities.jsonl.gz';f.write_bytes(f.read_bytes()+b'x')
        with self.assertRaisesRegex(ValueError,'Source gzip changed'):self.query('Q10')
    def test_prefix_change_refused(self):
        self.f.run_compact(max_shards=1);self.sync();s=p.load(self.sp);s['manifests']['part-00000001']='0'*64;p.write(self.sp,s)
        with self.assertRaisesRegex(ValueError,'prefix'):self.sync()
        with self.assertRaisesRegex(ValueError,'prefix'):self.query('Q10')
    def test_unrelated_database_and_bounds(self):
        self.f.run_compact(max_shards=1);self.db.parent.mkdir()
        with closing(sqlite3.connect(self.db)) as d:d.execute('CREATE TABLE unrelated(x)');d.commit()
        before=p.digest(self.db)
        with self.assertRaisesRegex(ValueError,'unrelated'):self.sync()
        self.assertEqual(p.digest(self.db),before)
        with self.assertRaisesRegex(ValueError,'bounds'):self.sync(max_shards=0)
        with self.assertRaisesRegex(ValueError,'outside'):ix.sync(self.root,self.f.dest/'index.sqlite',min_free_gib=0)
