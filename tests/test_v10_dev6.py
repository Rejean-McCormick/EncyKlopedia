import tempfile, unittest, sqlite3, shutil
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
from encyk_v10 import campaign
from encyk_v9 import sdk, codec
from encyk_v10 import discovery, dossier_progress, mesh, production as p, station
from test_v10_cumulative import fixture
from test_v10_dev5 import synthetic_export, complete

class Dev6(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name);mesh.init(cls.root)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def indexes(self,folder):
        w=folder/'wiki.sqlite';wd=folder/'wd.sqlite'
        c=sqlite3.connect(w);c.executescript('CREATE TABLE wiki_pages(page_id INTEGER PRIMARY KEY,title TEXT,latest_revision INT,ns INT,redirect INT);CREATE INDEX titles ON wiki_pages(title);CREATE TABLE wiki_qid(page_id INT,qid TEXT);CREATE INDEX page_qid ON wiki_qid(page_id,qid);CREATE INDEX qid_page ON wiki_qid(qid,page_id);INSERT INTO wiki_pages VALUES(1,"Example",7,0,0),(2,"Example",8,0,0),(3,"Other",9,0,0);INSERT INTO wiki_qid VALUES(1,"Q10"),(2,"Q10"),(3,"Q10");');c.commit();c.close()
        c=sqlite3.connect(wd);c.executescript("CREATE TABLE meta(key,value);INSERT INTO meta VALUES('complete','1');CREATE TABLE entity_edge(subject_id INT,property_id INT,target_id INT,best_rank INT);CREATE INDEX incoming ON entity_edge(target_id,property_id,subject_id);CREATE INDEX outgoing ON entity_edge(subject_id,property_id,target_id);INSERT INTO entity_edge VALUES(11,31,10,1),(12,31,10,1),(13,106,10,1),(14,106,10,1),(13,31,5,1),(99,31,10,0);");c.commit();c.close();return w,wd
    def test_discovery_cursor_all_routes(self):
        with tempfile.TemporaryDirectory() as td:
            w,wd=self.indexes(Path(td));ref={'documentary_reference':{'label_en':'Example'},'aliases':[],'mapping_candidates':[{'qid':'Q10'}]}
            with patch('encyk_v10.discovery.mesh.reference',return_value=ref):
                result=discovery.window(self.root,'concept10',w,wd,1);allrows=list(result['candidates']);n=0
                while not result['complete']:
                    result=discovery.window(self.root,'concept10',w,wd,1,result['cursor']);allrows+=result['candidates'];n+=1;self.assertLess(n,30)
                self.assertEqual([r['page_id'] for r in allrows if r['route']['family']=='TITLE'],['1','2'])
                self.assertEqual([r['page_id'] for r in allrows if r['route']['family']=='DIRECT'],['1','2','3'])
                self.assertEqual([r['qid'] for r in allrows if r['route']['family']=='GRAPH'],['Q11','Q12'])
                self.assertEqual([r['qid'] for r in allrows if r['route']['family']=='HUMAN'],['Q13'])
                self.assertTrue(all(r['state']=='DISCOVERY_CANDIDATE' for r in allrows));self.assertFalse(result['publication_authorized'])
                with closing(sqlite3.connect(w)) as c:c.execute('INSERT INTO wiki_pages VALUES(4,"Example",10,0,0)');c.commit()
                with self.assertRaises(ValueError):discovery.window(self.root,'concept10',w,wd,1,result['cursor'])
    def test_discovery_missing_index_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            w,wd=self.indexes(Path(td));ref={'documentary_reference':{'label_en':'Example'},'aliases':[],'mapping_candidates':[]}
            with closing(sqlite3.connect(w)) as c:c.execute('DROP INDEX titles');c.commit()
            with patch('encyk_v10.discovery.mesh.reference',return_value=ref):
                with self.assertRaises(ValueError):discovery.window(self.root,'concept10',w,wd)
    def test_work_packet_optimistic_lock(self):
        key='concept10';ref=mesh.reference(self.root,key);packet=mesh.work(self.root,ref['branches'][0],100)
        item=next(x for x in packet['items'] if x['definition']['dossier_id']==key)
        self.assertIn('documentary_context',item);self.assertIsNone(item['base_definition_sha256'])
        d=item['definition'];d.update(review_status='REVIEWED_SCOPE_ONLY',intent='fixture',nature='fixture',scope='fixture',dimensions=['A'],acquisition_reserve='missing verified identity')
        f=self.root/'return6.json';wp=self.root/'work6.json';p.write(wp,packet);p.write(f,[d]);first=mesh.import_definitions(self.root,f,wp);self.assertEqual(mesh.import_definitions(self.root,f,wp),first)
        d['dimensions']=['B'];p.write(f,[d]);
        with self.assertRaises(ValueError):mesh.import_definitions(self.root,f,wp)
        self.assertEqual(mesh.definition(self.root,key)[0]['dimensions'],['A'])
        shutil.rmtree(self.root/'mesh/dossiers'/key/'definitions');(self.root/'mesh/dossiers'/key/'head.json').unlink()
    def test_progress_no_definition(self):
        r=dossier_progress.report(self.root,'concept1000');self.assertIn('DEFINE_SCOPE_AND_REVIEW_ARKETYPE',r['recommended_actions']);self.assertFalse(r['publication_authorized'])
    def test_progress_exact_source_tracking(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);fixture(root);folder=root/'batches/one';r=p.load(folder/'receipt.json');r['dossier_definitions']={'concept1':'a'*64};p.write(folder/'receipt.json',r)
            p.write(root/'mesh/dossiers/concept1/head.json',{'sha256':'a'*64});d={'review_status':'REVIEWED_FOR_PRIVATE_ACQUISITION','dimensions':['test']}
            with patch('encyk_v10.dossier_progress.mesh.reference',return_value={}),patch('encyk_v10.dossier_progress.mesh.definition',return_value=(d,'a'*64)):
                report=dossier_progress.report(root,'concept1');self.assertIn('REVIEW_REMAINING_SOURCES_AND_SEL_DECISIONS',report['recommended_actions']);self.assertEqual(report['documentary_page_revisions'],1)
                mid='ENR-'+'1'*32;synthetic_export(root,p.receipts(root),{},object(),'one',0,1,None,mission_id=mid,campaign_sha256='a'*64);report=dossier_progress.report(root,'concept1');self.assertEqual(report['enr_pending_source_ids'],['wiki-en:10:20']);complete(root,mid);report=dossier_progress.report(root,'concept1');self.assertEqual(report['enr_returned_source_ids'],['wiki-en:10:20']);self.assertEqual(report['enr_validated_source_ids'],['wiki-en:10:20']);self.assertEqual(len(report['sources_without_enr_return_or_pending']),0);self.assertEqual(report['dimensions'][0]['status'],'REVIEW_REQUIRED_NOT_MEASURED')
    def test_campaign_noise_pinned_and_visible(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);fixture(root);_,wd=self.indexes(root);rules=root/'rules.json';p.write(rules,[])
            rs=p.receipts(root);a=campaign.create(root,rs,'screened','one',1,1,wd,rules)
            self.assertEqual(a['state'],'PREPARE_SEL');r=campaign.advance(root,rs,'screened')
            m,files=sdk.read_pack(r['mission']);self.assertIn('noise-preview.json',files)
            self.assertTrue(codec.loads(files['noise-preview.json'])['preview_only'])
            self.assertEqual(campaign.advance(root,rs,'screened'),r)
            p.write(root/'document-campaigns/screened/noise-rules.json',[{'tamper':True}])
            with self.assertRaises(ValueError):campaign.status(root,rs,'screened')
    def test_station_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);f=root/'config.json';p.write(f,{});c=station.Controller(root,f);self.assertIn('--config',c.command({'action':'dossier-discover','dossier':'concept10'},root));self.assertEqual(c.command({'action':'dossier-progress','dossier':'concept10'},root)[0],'dossier-progress')

if __name__=='__main__':unittest.main()
