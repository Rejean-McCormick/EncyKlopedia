"""DEV.7: local, synthetic indexed data. No partner qualification claimed."""
import sqlite3, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from contextlib import contextmanager, closing

@contextmanager
def connected(path):
    with closing(sqlite3.connect(path)) as db, db:
        yield db

from encyk_v10 import foundation, branch_discovery as bd, link_discovery as ld, consolidation_handoff as ch, production as p, station
from test_v10_cumulative import fixture

class Dev7(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.wiki=self.root/'wiki.sqlite';self.wd=self.root/'wd.sqlite'
        with connected(self.wiki) as c:
            c.executescript("CREATE TABLE wiki_pages(page_id INTEGER PRIMARY KEY,title TEXT,latest_revision INT,ns INT,redirect INT);CREATE INDEX titles ON wiki_pages(title);CREATE TABLE wiki_qid(page_id INT,qid TEXT);CREATE INDEX page_qid ON wiki_qid(page_id,qid);CREATE INDEX qid_page ON wiki_qid(qid,page_id);INSERT INTO wiki_pages VALUES(1,'Example',7,0,0),(2,'Other',8,0,0),(3,'Ambiguous',9,0,0),(4,'Ambiguous',10,0,0);INSERT INTO wiki_qid VALUES(1,'Q10'),(2,'Q20');")
        with connected(self.wd) as c:
            c.executescript("CREATE TABLE meta(key,value);INSERT INTO meta VALUES('complete','1');CREATE TABLE entity_edge(subject_id INT,property_id INT,target_id INT,best_rank INT);CREATE INDEX incoming ON entity_edge(target_id,property_id,subject_id);CREATE INDEX outgoing ON entity_edge(subject_id,property_id,target_id);INSERT INTO entity_edge VALUES(10,31,5,1),(20,31,5,1),(30,31,5,1),(40,31,5,1),(50,31,5,0);")
    def tearDown(self):self.tmp.cleanup()
    def small_mesh(self):
        m={'branches':{'unesco.mt2.70':{}},'dossiers':{}}
        for k,title in (('concept1','Example'),('concept2','Other')):
            dest=self.root/'mesh/dossiers'/k/'reference.json';p.write(dest,{'branches':['unesco.mt2.70'],'documentary_reference':{'label_en':title},'aliases':[],'mapping_candidates':[]});m['dossiers'][k]=p.digest(dest)
        p.write(self.root/'mesh/manifest.json',m)
    def test_foundation_committed_frontier_and_index_change(self):
        with connected(self.wd) as db:
            ids=[];a=foundation.fill(db,self.root,[],self.wd,set(),ids,2);self.assertEqual(ids,['Q10','Q20']);self.assertEqual(a['mode'],'INDEXED_KEYSET');self.assertEqual(a['after'],20)
            f=self.root/'batches/f1/selection.json';p.write(f,{'foundation_scan':a});rs=[{'phase':'FOUNDATION','batch_id':'f1','files':{'selection.json':p.digest(f)}}]
            ids=[];b=foundation.fill(db,self.root,rs,self.wd,{'Q10','Q20'},ids,1);self.assertEqual(ids,['Q30']);self.assertEqual(b['start_after'],20);self.assertEqual(b['examined'],1)
            db.execute('INSERT INTO entity_edge VALUES(5,31,5,1)');db.commit()
            ids=[];c=foundation.fill(db,self.root,rs,self.wd,{'Q10','Q20'},ids,1);self.assertEqual(ids,['Q5']);self.assertEqual(c['start_after'],0)
    def test_foundation_priority_does_not_skip_lower_ids(self):
        with connected(self.wd) as db:
            ids=['Q40'];r=foundation.fill(db,self.root,[],self.wd,set(),ids,2);self.assertEqual(ids,['Q40','Q10']);self.assertEqual(r['after'],10)
    def test_branch_resume_and_journal(self):
        self.small_mesh();a=bd.create(self.root,'b','unesco.mt2.70',self.wiki,self.wd,1);self.assertEqual(a['dossiers_total'],2)
        self.assertEqual(bd.create(self.root,'b','unesco.mt2.70',self.wiki,self.wd,1),a)
        x=bd.advance(self.root,'b',1);self.assertEqual(x['dossiers_completed'],1);self.assertEqual(x['next_dossier'],'concept2')
        y=bd.advance(self.root,'b',10);self.assertTrue(y['complete']);self.assertEqual(y['windows'],2);self.assertEqual(y['candidate_occurrences'],2);self.assertEqual(bd.advance(self.root,'b'),y);self.assertEqual(bd.status(self.root,'b',True),y)
        f=self.root/'discovery-campaigns/b/windows/000000001.json';v=p.load(f);v['candidate_occurrences']=99;p.write(f,v)
        with self.assertRaises(ValueError):bd.status(self.root,'b',True)
    def test_branch_refuses_changed_definition_or_source(self):
        self.small_mesh();bd.create(self.root,'b','unesco.mt2.70',self.wiki,self.wd);bd.advance(self.root,'b');
        with patch('encyk_v10.branch_discovery.pins',return_value={'dossier_id':'concept2','reference_sha256':'different','definition_sha256':None}):
            with self.assertRaises(ValueError):bd.advance(self.root,'b')
        with connected(self.wiki) as db:db.execute("INSERT INTO wiki_pages VALUES(5,'New',11,0,0)")
        with self.assertRaises(ValueError):bd.advance(self.root,'b')
    def test_discovery_review_context_is_candidate_only(self):
        self.small_mesh();bd.create(self.root,'b','unesco.mt2.70',self.wiki,self.wd,1);bd.advance(self.root,'b',10)
        r=bd.dossier_report(self.root,'b','concept1');self.assertTrue(r['complete']);self.assertFalse(r['stale']);self.assertEqual(r['candidates'][0]['coordinate']['qid'],'Q10');self.assertFalse(r['publication_authorized']);self.assertEqual(r['returned_occurrences'],1)
        with connected(self.wiki) as db:db.execute("INSERT INTO wiki_pages VALUES(5,'New',11,0,0)")
        self.assertTrue(bd.dossier_report(self.root,'b','concept1')['stale'])
    def test_mesh_packet_receives_discovery_context(self):
        from encyk_v10 import mesh
        self.small_mesh();mf=self.root/'mesh/manifest.json';m=p.load(mf);m['catalogue_sha256']='fixture';m['sciences_sha256']=p.digest(mesh.BASE/'encyk_v10/sciences-extension.json')
        for key in m['dossiers']:
            f=self.root/'mesh/dossiers'/key/'reference.json';r=p.load(f);r['documentary_reference']['label_fr']='fixture';r['historical_plan_references']=[];r['documentary_relations']={'broader':[],'related':[]};p.write(f,r);m['dossiers'][key]=p.digest(f)
        p.write(mf,m);bd.create(self.root,'b','unesco.mt2.70',self.wiki,self.wd,1);bd.advance(self.root,'b',10)
        work=mesh.work(self.root,'unesco.mt2.70',2,'new','b');self.assertEqual(len(work['items']),2);self.assertEqual(work['items'][0]['discovery_context']['candidates'][0]['coordinate']['qid'],'Q10');self.assertEqual(work['items'][0]['definition']['topic']['seeds'],[])
    def test_foundation_selection_integration(self):
        a=SimpleNamespace(phase='FOUNDATION',batch_id='first',limit=2,reuse_campaign=None)
        sa=SimpleNamespace(db=SimpleNamespace(connect=sqlite3.connect))
        ts,_,_=p.selection(a,{'index':str(self.wd),'dump':'fixture'},sa,None,self.root,[]);self.assertEqual(ts[0]['seeds'],['Q10','Q20']);self.assertEqual(a._foundation_scan['after'],20)
    def test_link_windows_exact_revision_and_reserves(self):
        r,f,_=fixture(self.root);path=f/'documents/10-20.txt';path.write_text('[[Example|x]] [[Other#Part]] [[Example]] [[Ambiguous]] [[Missing]] [[File:Ignore]]',encoding='utf-8');h=p.digest(path);m=p.load(f/'documentary-sources.json')
        for x in m['documents']:x['body_sha256']=h
        p.write(f/'documentary-sources.json',m);r['files']['documents/10-20.txt']=h;r['files']['documentary-sources.json']=p.digest(f/'documentary-sources.json');p.write(f/'receipt.json',r)
        rs=p.receipts(self.root);a=ld.window(self.root,rs,'one','10','20',self.wiki,2);self.assertEqual([x['qid'] for x in a['candidates']],['Q10','Q20']);self.assertFalse(a['complete']);b=ld.window(self.root,rs,'one','10','20',self.wiki,2,a['cursor']);self.assertTrue(b['complete']);self.assertEqual([g['reason'] for g in b['gaps']],['AMBIGUOUS_OR_UNVERSIONED_PAGE','NO_EXACT_PAGE']);self.assertFalse(b['publication_authorized']);self.assertEqual(b['targets_total'],4)
        path.write_text('modified');
        with self.assertRaises(ValueError):ld.window(self.root,rs,'one','10','20',self.wiki)
    def test_handoff_pinned_native_artifacts(self):
        self.small_mesh();r,f,_=fixture(self.root);r['topic_slugs']=['example'];r['dossier_definitions']={'concept1':'a'*64};
        for name in ('registry','graph','crosswalk','catalog'):
            dest=f/'candidate/topics/example'/(name+'.json');p.write(dest,{});r['files'][dest.relative_to(f).as_posix()]=p.digest(dest)
        p.write(f/'receipt.json',r);a=ch.prepare(self.root,'concept1',True);self.assertEqual(len(a['candidates']),1);self.assertEqual(len(a['candidates'][0]['files']),4);self.assertFalse(a['canonical_admission']);self.assertEqual(ch.prepare(self.root,'concept1')['candidates'],[])
        (f/'candidate/topics/example/graph.json').write_text('changed');
        with self.assertRaises(ValueError):ch.prepare(self.root,'concept1',True)
    def test_station_dispatch(self):
        cfg=self.root/'config.json';p.write(cfg,{});c=station.Controller(self.root,cfg)
        self.assertIn('--config',c.command({'action':'discovery-create','campaign':'b','branch':'unesco.mt2.70'},self.root));self.assertEqual(c.command({'action':'discovery-next','campaign':'b','take':3},self.root)[-1],'3');self.assertIn('--page',c.command({'action':'link-discover','batch':'one','page':'10','revision':'20'},self.root));self.assertIn('--include-history',c.command({'action':'consolidation-handoff','dossier':'concept1','include_history':True},self.root))

if __name__=='__main__':unittest.main()
