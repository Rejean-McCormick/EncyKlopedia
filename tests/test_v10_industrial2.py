import tempfile, unittest, sqlite3
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from encyk_v9 import codec,sdk
from encyk_v10 import industrial_tick as it, posts, production as p, documentary, campaign
from encyk_v10.corpus_accounting import inventory
from encyk_v10.workload import profile
import test_v10_posts as fixtures
from test_v10_dev5 import complete

class Industrial2(unittest.TestCase):
    def setUp(self):self.fx=fixtures.PostsTests();self.fx.setUp()
    def tearDown(self):self.fx.tearDown()
    def test_inbox_renamed_json_zip_and_conflicts(self):
        f=self.fx;f.start();posts.fill(f.root,f.rs);lanes=posts.report(f.root,f.rs)['lanes'];ids=[x['mission']['mission_id'] for x in lanes[:3]]
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            for i,mid in enumerate(ids):
                _,ret=f.ret(mid,'REJECT');raw=ret.read_bytes()
                if i==0:(d/'renamed.zip').write_bytes(raw)
                elif i==1:(d/'renamed.json').write_bytes(codec.unpack(raw)['return.json'])
                else:
                    (d/'a.zip').write_bytes(raw);_,other=f.ret(mid,'SELECT');(d/'b.zip').write_bytes(other.read_bytes())
            (d/'broken.zip').write_bytes(b'not a zip')
            before={x.name:p.digest(x) for x in d.iterdir()};self.assertFalse(it.inbox(f.root,d,None)['results'])
            result=it.inbox(f.root,d,None,scan_renamed=True);self.assertEqual(result['failed'],0);self.assertEqual({r['mission_id'] for r in result['results']},set(ids[:2]));self.assertEqual(result['conflicting_missions'][0]['mission_id'],ids[2]);self.assertEqual(len(result['invalid_files']),1);self.assertEqual(before,{x.name:p.digest(x) for x in d.iterdir()});self.assertEqual(posts.report(f.root,f.rs)['open_count'],8)
    def test_noise_enrollment_explicit_and_existing_campaign_pinned(self):
        f=self.fx
        from encyk_v10 import noise_lifecycle as nl
        rows=p.load(f.folder/'documentary-sources.json');r=p.load(f.folder/'receipt.json')
        for i,row in enumerate(rows['documents'],1):row['qid']='Q'+str(i)
        r['qids']=[x['qid'] for x in rows['documents']];p.write(f.folder/'documentary-sources.json',rows);r['files']['documentary-sources.json']=p.digest(f.folder/'documentary-sources.json');p.write(f.folder/'receipt.json',r);f.rs=p.receipts(f.root)
        with closing(sqlite3.connect(f.cfg['index'])) as db,db:
            db.executescript("CREATE TABLE meta(key,value);INSERT INTO meta VALUES('complete','1');CREATE TABLE entity_edge(subject_id INT,property_id INT,target_id INT);CREATE INDEX edges ON entity_edge(subject_id,property_id,target_id);")
            db.executemany('INSERT INTO entity_edge VALUES(?,31,?)',[(i,99 if i<=3 else 5) for i in range(1,13)])
        rule=f.root/'rules.json';p.write(rule,[{'batch_id':'one','scope':'BATCH_TYPE_FAMILY','anchor':'*','p31':['Q99'],'witnesses':['wiki-en:10:20','wiki-en:11:20','wiki-en:12:20'],'reason':'reviewed family'}]);c=nl.calibration(f.root,f.rs,'one',f.cfg['index'],rule);nl.activate(f.root,f.rs,'one',c['calibration_sha256'],'reviewed')
        result=posts.enroll_batches(f.root,f.rs,'FOUNDATION',apply_active_noise=True);cid=result['one'];path=campaign.location(f.root,cid);before=p.digest(path);spec=p.load(path);self.assertEqual(len(spec['source_ids']),9);self.assertEqual(len(spec['noise_application']['excluded_source_ids']),3);self.assertEqual(posts.enroll_batches(f.root,f.rs,'FOUNDATION'),{});self.assertEqual(p.digest(path),before)
    def test_coverage_distinguishes_mixed_and_incomplete(self):
        f=self.fx
        # No change to original acquired body; separate ENR missions with distinct declarations.
        ids=['ENR-'+'a'*32,'ENR-'+'b'*32,'ENR-'+'c'*32]
        for mid,offset,state in zip(ids,(0,0,1),('processed','incomplete','blocked')):
            documentary.export(f.root,f.rs,f.cfg,f.sa,'one',offset,1,mission_id=mid);complete(f.root,mid,state)
        w=f.root/'wiki.sqlite'
        with closing(sqlite3.connect(w)) as db,db:
            db.executescript('CREATE TABLE wiki_pages(page_id INTEGER PRIMARY KEY,latest_revision INTEGER,ns INTEGER,redirect INTEGER);CREATE TABLE wiki_qid(page_id INTEGER,qid TEXT);CREATE INDEX wiki_by_page ON wiki_qid(page_id);INSERT INTO wiki_pages VALUES(10,20,0,0),(11,20,0,0),(99,1,0,0);')
        r=inventory(f.root,f.rs,w,measure_missing=True);self.assertEqual(r['current_revision_coverage_declarations'],{'mixed_declarations':1,'blocked':1});self.assertEqual(r['current_revisions_with_enr_return'],2);self.assertEqual(r['current_revisions_without_enr_return'],1)
    def test_workload_actual_bytes_and_pinned_pack(self):
        f=self.fx;path=documentary.export(f.root,f.rs,f.cfg,f.sa,'one',0,2);m,files=sdk.read_pack(path);files.pop('manifest.json');r=profile(files,m['source_scope']);self.assertEqual(m['workload'],r);self.assertEqual(r['corpus_words'],m['source_words']);self.assertEqual(r['payload_utf8_bytes_by_group']['corpus'],m['source_utf8_bytes']);self.assertIsNone(r['token_estimate']);self.assertGreater(r['token_scenarios_by_bytes_per_token']['3'],r['token_scenarios_by_bytes_per_token']['5'])
        q=profile({'a':'é abc'},[{'file':'a'}],tokenizer=('test',lambda text:text.split()));self.assertEqual(q['token_estimate'],2);self.assertEqual(q['payload_uncompressed_bytes'],6)

    def test_station_noise_opt_in(self):
        from encyk_v10.station import Controller
        f=self.fx;c=Controller(f.root,None)
        d={'action':'posts-enroll-batches','scope':'FOUNDATION','apply_active_noise':True}
        self.assertIn('--apply-active-noise',c.command(d,f.root))
        d['apply_active_noise']=False;self.assertNotIn('--apply-active-noise',c.command(d,f.root))
