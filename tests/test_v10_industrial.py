import tempfile, unittest, sqlite3
from pathlib import Path
from contextlib import closing
from encyk_v9 import codec, sdk
from encyk_v10 import semantic_stock as stock, production as p, documentary, campaign
import test_v10_posts as fixtures

class IndustrialTests(unittest.TestCase):
    def test_stock_preserves_all_and_snapshot_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);mid='ENR-'+'a'*32;scope=[{'source_id':'wiki-en:1:2','sha256':codec.sha(b'A child of B. Later a parent.'),'file':'corpus/a.txt','nodes':[{'id':'Q1'},{'id':'Q2'}]}]
            files={'corpus/a.txt':b'A child of B. Later a parent.','properties.json':codec.dumps({'P22':{}})}
            m={'format':'encyk.v9.pack/1','kind':'ENR','generation_id':'fixture','mission_id':mid,'batch_id':'one','facets':[['FOUNDATION','one']],'source_scope':scope,'files':{k:codec.sha(v) for k,v in files.items()}}
            m['manifest_sha256']=codec.sha(codec.dumps(m));files['manifest.json']=codec.dumps(m);codec.atomic(root/'missions'/mid/'mission.zip',codec.pack(files))
            f={'source_id':scope[0]['source_id'],'subject_id':'Q1','predicate':'P22','object':{'type':'entity','value':'Q2'},'context':{'role':'biological'},'statement':'a child of B','quote':'A child of B','start_offset':0,'facets':m['facets']}
            # Two contradictory candidates preserved, including their qualifications.
            data={'manifest_sha256':m['manifest_sha256'],'facts':[f,{**f,'context':{'role':'disputed'}},{**f,'quote':'Absent citation'}],'proposals':[{'source_id':scope[0]['source_id'],'statement':'a new concept','quote':'Later a parent'},{'statement':'unscoped'}]}
            dest=root/'documentary-candidates'/mid;p.write(dest/'return.json',data);p.write(dest/'receipt.json',{'mission_id':mid,'batch_id':'one','assertions':0,'deferred':3,'return_logical_sha256':codec.sha(codec.dumps(data)),'publication_authorized':False,'files':{'return.json':p.digest(dest/'return.json')}})
            before=p.digest(dest/'receipt.json');r=stock.report(root);self.assertEqual((r['facts'],r['proposals'],r['newly_indexed']),(3,2,1));self.assertEqual(stock.report(root)['newly_indexed'],0)
            s=stock.snapshot(root,[{'source_id':'new','nodes':[{'id':'Q2'}]}]);rows=s['sources']['new']['relations'];self.assertEqual({x['context']['role'] for x in rows},{'biological','disputed'});self.assertEqual(len(rows),2);self.assertEqual(s['state'],'CANDIDATES_NOT_CANONICAL');self.assertEqual(before,p.digest(dest/'receipt.json'))
            with closing(stock.connect(root)) as db:self.assertEqual(db.execute('SELECT count(*) FROM occurrence').fetchone()[0],5)
            self.assertEqual(len(stock.snapshot(root,[{'source_id':'new','nodes':[{'id':'Q2'}]}],max_per_source=1)['sources']['new']['relations']),1)
            rec=p.load(dest/'receipt.json');rec['assertions']=1;p.write(dest/'receipt.json',rec)
            with self.assertRaises(ValueError):stock.report(root)
    def test_new_pack_pins_snapshot_and_new_campaign_window(self):
        fx=fixtures.PostsTests();fx.setUp()
        try:
            c=campaign.create(fx.root,fx.rs,'new','one');self.assertEqual(p.load(campaign.location(fx.root,'new'))['enr_limit'],60)
            path=documentary.export(fx.root,fx.rs,fx.cfg,fx.sa,'one',0,60);m,files=sdk.read_pack(path);h=codec.loads(files['human_mesh.json']);self.assertEqual(m['human_mesh_snapshot_sha256'],codec.sha(files['human_mesh.json']));self.assertEqual(m['human_mesh_generation_sha256'],h['documentary_arteries']['generation_sha256']);self.assertNotIn('prior_claims.json',files);self.assertEqual(len(m['source_scope']),12)
        finally:fx.tearDown()

    def test_noise_family_sampling_filter_and_recovery(self):
        from encyk_v10 import noise_industrial as ni, noise_lifecycle as nl, document_selection as sel
        fx=fixtures.PostsTests();fx.setUp()
        try:
            rows=p.load(fx.folder/'documentary-sources.json');r=p.load(fx.folder/'receipt.json')
            for i,row in enumerate(rows['documents'],1):row['qid']='Q'+str(i)
            r['qids']=[row['qid'] for row in rows['documents']];p.write(fx.folder/'documentary-sources.json',rows);r['files']['documentary-sources.json']=p.digest(fx.folder/'documentary-sources.json');p.write(fx.folder/'receipt.json',r);fx.rs=p.receipts(fx.root)
            idx=fx.cfg['index']
            with closing(sqlite3.connect(idx)) as db,db:
                db.executescript("CREATE TABLE meta(key,value);INSERT INTO meta VALUES('complete','1');CREATE TABLE entity_edge(subject_id INT,property_id INT,target_id INT);CREATE INDEX edges ON entity_edge(subject_id,property_id,target_id);")
                db.executemany('INSERT INTO entity_edge VALUES(?,31,?)',[(i,5 if i>3 else 99) for i in range(1,13)])
            sample=fx.root/'sample.zip';ni.export(fx.root,fx.rs,['one'],idx,sample,3);f=codec.unpack(sample.read_bytes());self.assertEqual(len(codec.loads(f['one.json'])['sample']),3)
            rule=fx.root/'rules.json';p.write(rule,[{'batch_id':'one','scope':'BATCH_TYPE_FAMILY','anchor':'*','p31':['Q99'],'witnesses':['wiki-en:10:20','wiki-en:11:20','wiki-en:12:20'],'reason':'reviewed family'}]);c=nl.calibration(fx.root,fx.rs,'one',idx,rule);self.assertEqual(c['review_noise'],3);nl.activate(fx.root,fx.rs,'one',c['calibration_sha256'],'reviewed');campaign.create(fx.root,fx.rs,'filtered','one',apply_noise=True)
            st=campaign.advance(fx.root,fx.rs,'filtered');m,fs=sdk.read_pack(st['mission']);self.assertEqual(len(m['candidates']),9);ret=fx.root/'ret.zip';ret.write_bytes(sdk.build(m,fs,{'decisions':[{'candidate_id':x['candidate_id'],'decision':'REJECT','reason':'test'} for x in m['candidates']]}));sel.ingest(fx.root,fx.rs,Path(st['mission']),ret)
            self.assertEqual(campaign.status(fx.root,fx.rs,'filtered')['counts']['noise_filtered'],3)
            with self.assertRaises(ValueError):campaign.create(fx.root,fx.rs,'restored','one',recover_noise_from='filtered')
            nl.deactivate(fx.root,'one','recovery');campaign.create(fx.root,fx.rs,'restored','one',recover_noise_from='filtered');st=campaign.advance(fx.root,fx.rs,'restored');m,_=sdk.read_pack(st['mission']);self.assertEqual([x['candidate_id'] for x in m['candidates']],['wiki-en:10:20','wiki-en:11:20','wiki-en:12:20']);self.assertEqual(len(rows['documents']),12)
        finally:fx.tearDown()
    def test_noise_learning_conservative(self):
        from encyk_v10.noise_industrial import suggestions
        rows=[{'source_id':str(i),'routes':[{'qid':'Q'+str(i),'p31':['Q9']}],'decisions':[{'state':'REJECT'}]} for i in range(1,4)]
        self.assertEqual(len(suggestions('one',rows)),1)
        rows.append({'source_id':'4','routes':[{'qid':'Q4','p31':['Q9']}],'decisions':[{'state':'HOLD'}]});self.assertFalse(suggestions('one',rows))

    def test_local_wiki_accounting(self):
        from encyk_v10.corpus_accounting import inventory
        fx=fixtures.PostsTests();fx.setUp()
        try:
            w=fx.root/'wiki.sqlite'
            with closing(sqlite3.connect(w)) as db,db:
                db.executescript('CREATE TABLE wiki_pages(page_id INTEGER PRIMARY KEY,latest_revision INTEGER,ns INTEGER,redirect INTEGER);CREATE TABLE wiki_qid(page_id INTEGER,qid TEXT);CREATE INDEX wiki_by_page ON wiki_qid(page_id);INSERT INTO wiki_pages VALUES(10,20,0,0),(11,21,0,0),(99,1,0,0),(100,1,0,1),(101,1,1,0);INSERT INTO wiki_qid VALUES(10,"Q1"),(11,"Q1"),(11,"Q2");')
            r=inventory(fx.root,fx.rs,w,measure_missing=True);self.assertEqual((r['indexed_main_nonredirect_pages'],r['indexed_pages_with_qid'],r['indexed_pages_without_qid'],r['current_revisions_acquired'],r['current_revisions_not_acquired']),(3,2,1,1,2))
        finally:fx.tearDown()

    def test_reprojection_input_preserves_unstructured_and_invalid(self):
        from encyk_v10.reprojection import replay_inputs
        m={'mission_id':'ENR-'+'a'*32,'facets':[['FOUNDATION','one']],'source_scope':[{'source_id':'s','sha256':codec.sha(b'Source passage.'),'file':'s.txt','nodes':[{'id':'Q1'}]}]}
        fs={'s.txt':b'Source passage.','properties.json':codec.dumps({'P569':{}})}
        f={'source_id':'s','subject_id':'Q1','predicate':'P569','object':{'type':'date','value':'1900'},'statement':'birth','quote':'Source passage','facets':m['facets'],'context':{'uncertainty':'approximate'}}
        proposal={'source_id':'s','quote':'Source passage','statement':'Other statement'}
        approved,reserves,mapping=replay_inputs(m,fs,{'facts':[f,{**f,'quote':'Not here'}],'proposals':[proposal]});self.assertEqual(len(approved),1);self.assertEqual(approved[0]['object'],f['object']);self.assertEqual(approved[0]['context'],f['context']);self.assertEqual(len(reserves),2);self.assertEqual(reserves[-1]['original'],proposal);self.assertEqual(len(mapping),1)

    def test_inbox_import_respects_mission_and_preserves_original(self):
        from encyk_v10 import industrial_tick as it, posts
        fx=fixtures.PostsTests();fx.setUp()
        try:
            fx.start(sel_limit=1);posts.fill(fx.root,fx.rs);mid=posts.report(fx.root,fx.rs)['lanes'][0]['mission']['mission_id'];pack,ret=fx.ret(mid,'REJECT')
            with tempfile.TemporaryDirectory() as incoming:
                target=Path(incoming)/ret.name;target.write_bytes(ret.read_bytes());h=p.digest(target);result=it.inbox(fx.root,incoming,None);self.assertEqual(result['failed'],0);self.assertEqual(len(result['results']),1);self.assertEqual(p.digest(target),h);self.assertEqual(posts.report(fx.root,fx.rs)['open_count'],9);self.assertEqual(it.inbox(fx.root,incoming,None)['results'],[])
                r=it.tick(fx.root,None);self.assertEqual(r['posts']['open_count'],10)
        finally:fx.tearDown()

    def test_residual_and_foundation_count(self):
        from encyk_v10.corpus_accounting import residual_window,foundation_count
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);root=base/'collection';root.mkdir();w=base/'wiki.sqlite'
            with closing(sqlite3.connect(w)) as db,db:
                db.executescript('CREATE TABLE wiki_pages(page_id INTEGER PRIMARY KEY,latest_revision INTEGER,ns INTEGER,redirect INTEGER,title TEXT);CREATE TABLE wiki_qid(page_id INTEGER,qid TEXT);CREATE INDEX wiki_by_page ON wiki_qid(page_id);INSERT INTO wiki_pages VALUES(1,2,0,0,"A"),(2,3,0,0,"B"),(3,4,0,1,"C");INSERT INTO wiki_qid VALUES(1,"Q1");CREATE TABLE meta(key,value);INSERT INTO meta VALUES("complete","1");CREATE TABLE entity_edge(subject_id INTEGER,property_id INTEGER,target_id INTEGER,best_rank INTEGER);CREATE INDEX reverse ON entity_edge(target_id,property_id,subject_id);INSERT INTO entity_edge VALUES(1,31,5,1),(1,31,5,1),(2,31,5,0);')
            a=residual_window(root,w,1);self.assertEqual(a['candidates'][0]['qids'],['Q1']);b=residual_window(root,w,1,a['next_after_page_id'],a['index_signature']);self.assertEqual(b['candidates'][0]['route'],'NO_QID_REQUIRES_PAGE_ACQUISITION_CONTRACT');self.assertEqual(foundation_count(w,measure_missing=True)['indexed_human_subjects'],1)
            with self.assertRaises(ValueError):residual_window(root,w,1,a['next_after_page_id'],'wrong')
