import unittest,sqlite3
from pathlib import Path
from contextlib import closing
from encyk_v10 import workload, documentary, production as p, mission_support
from encyk_v9 import sdk
import test_v10_posts as fixtures

class WindowsBudget(unittest.TestCase):
    def test_full_prefix_and_limits(self):
        self.assertEqual(len(workload.plan([(71000,300000),(5000,20000)],60,legacy=True)),2)
        self.assertEqual(len(workload.plan([(71000,300000),(5000,20000)],60)),1)
        xs=[(71000,300000),(5000,20000),(6000,30000),(90000,400000),(1,5)]
        self.assertEqual([x['count'] for x in workload.plan(xs,60,legacy=True)],[1,2,1,1])
        self.assertEqual([x['count'] for x in workload.plan(xs,60)],[2,1,1,1])
        self.assertEqual(len(workload.plan([(1,5)]*61,60)),2)
        cap=workload.CORPUS_BYTE_CAP
        self.assertEqual(len(workload.plan([(1,cap),(1,1)],60)),2)
        with self.assertRaises(ValueError):workload.plan([(1,cap+1)],60)
        self.assertFalse(workload.fits_next(1,90000,1,0,0))
    def test_real_export_unchanged_source_offsets(self):
        f=fixtures.PostsTests();f.setUp()
        try:
            d=p.load(f.folder/'documentary-sources.json');r=p.load(f.folder/'receipt.json');d['documents']=d['documents'][:3]
            for row,n in zip(d['documents'],[71000,5000,6000]):
                body=f.folder/row['file'];body.write_bytes(b'word '*n);row['body_sha256']=p.digest(body);r['files'][row['file']]=p.digest(body)
            p.write(f.folder/'documentary-sources.json',d);r['files']['documentary-sources.json']=p.digest(f.folder/'documentary-sources.json');r['documents']=3;p.write(f.folder/'receipt.json',r);f.rs=p.receipts(f.root)
            a=documentary.export(f.root,f.rs,f.cfg,f.sa,'one',0,60);ma,fa=sdk.read_pack(a);before=a.read_bytes()
            self.assertEqual(ma['source_words'],76000);self.assertEqual(ma['next_offset'],2);self.assertEqual(ma['source_word_budget']['policy'],workload.WINDOW_POLICY)
            b=documentary.export(f.root,f.rs,f.cfg,f.sa,'one',2,60);mb,fb=sdk.read_pack(b);self.assertEqual(mb['next_offset'],3)
            report=workload.mission_report(f.root,[ma['mission_id'],mb['mission_id']]);self.assertEqual(report['corpus_words_occurrences'],82000);self.assertEqual(report['unique_source_revisions_with_hash'],3);self.assertEqual(a.read_bytes(),before)
            dest=f.root/'workload-report.json';self.assertEqual(p.main(['--collection',str(f.root),'enr-workload','--mission-id',ma['mission_id'],'--mission-id',mb['mission_id'],'--output',str(dest)]),0);self.assertEqual(p.load(dest),report)
            for m,fs in [(ma,fa),(mb,fb)]:
                for s in m['source_scope']:self.assertEqual(fs[s['file']],(f.folder/s['batch_document']).read_bytes())
        finally:f.tearDown()
    def test_mesh_query_cache_preserves_observations(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.executescript('CREATE TABLE entity_edge(subject_id,property_id,target_id,best_rank);CREATE INDEX a ON entity_edge(subject_id,property_id,target_id);CREATE INDEX b ON entity_edge(target_id,property_id,subject_id);')
            prop=int(sorted(p.MESH_PROPS)[0][1:]);db.execute('INSERT INTO entity_edge VALUES(1,?,2,1)',(prop,))
            traces=[];db.set_trace_callback(traces.append)
            r=mission_support.human_context(db,[{'phase':'FOUNDATION','qids':['Q1']}],[{'source_id':x,'nodes':[{'id':'Q1'}]} for x in ('a','b','c')])
            self.assertEqual(r['sources']['a'],r['sources']['b']);self.assertEqual(r['sources']['b'],r['sources']['c']);self.assertTrue(r['sources']['a']['relations']);self.assertEqual(sum('SELECT property_id,' in s for s in traces),2)
