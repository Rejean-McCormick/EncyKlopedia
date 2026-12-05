import json, sqlite3, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from contextlib import contextmanager
from encyk_v10 import mesh,production as p

class MeshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name);cls.report=mesh.init(cls.root)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def test_catalogue_and_reuse(self):
        self.assertEqual((self.report['domains'],self.report['branches'],self.report['referenced']),(7,88,4500))
        self.assertEqual((self.report['with_mapping_candidates'],self.report['without_mapping_candidates']),(4289,211))
        self.assertEqual(len(list((self.root/'mesh/dossiers').iterdir())),4500)
        self.assertEqual(mesh.init(self.root)['referenced'],4500)
        cat=p.load(mesh.BASE/'references/catalogue.json');r=mesh.reference(self.root,'concept10');orig=next(x for x in cat['concepts'] if x['concept_id']=='concept10')
        self.assertEqual(r['documentary_relations']['related'],json.loads(orig['related_json']));self.assertIsNone(r['native_identity']);self.assertIsNone(r['archetype_id'])
    def test_draft_and_definition(self):
        key='concept10';draft=mesh.draft(self.root,key);f=self.root/'user.json';p.write(f,draft)
        with self.assertRaises(ValueError):mesh.save_definition(self.root,key,f)
        # Synthetic review, not a real semantic assignment. The external parser is tested separately.
        draft.update(review_status='REVIEWED_FOR_PRIVATE_ACQUISITION',intent='Test',nature='Test',scope='Test',dimensions=['A','B'],archetype_reference='synthetic fixture',archetype_justification='fixture',seed_evidence={'Q1':'fixture only'})
        draft['topic'].update(archetype_id='ARK-01',seeds=['Q1'],max_entities=1)
        p.write(f,draft);first=mesh.save_definition(self.root,key,f);self.assertEqual(mesh.save_definition(self.root,key,f),first)
        plan,pins=mesh.plan(self.root,[key]);self.assertEqual(plan['topics'][0]['slug'],'unesco-concept10');self.assertEqual(pins[key],first['definition_sha256'])
        draft['dimensions'].append('C');p.write(f,draft);second=mesh.save_definition(self.root,key,f);self.assertNotEqual(first,second)
        self.assertEqual(len(list((self.root/'mesh/dossiers'/key/'definitions').glob('*.json'))),2)
    def test_missing_mapping_retained(self):
        m=p.load(self.root/'mesh/manifest.json');key=next(k for k in m['dossiers'] if not mesh.reference(self.root,k,m)['mapping_candidates'])
        self.assertEqual(mesh.draft(self.root,key)['topic']['seeds'],[])
    def test_work_packet_unreviewed_not_imported(self):
        packet=mesh.work(self.root,'unesco.mt2.70',3);self.assertEqual(len(packet['items']),3)
        self.assertTrue(all('unesco.mt2.70' in x['reference']['branches'] for x in packet['items']))
        f=self.root/'work-return.json';p.write(f,[x['definition'] for x in packet['items']])
        with self.assertRaises(ValueError):mesh.import_definitions(self.root,f)
        self.assertTrue(all(not (self.root/'mesh/dossiers'/x['definition']['dossier_id']/'head.json').exists() for x in packet['items']))
    def test_path_traversal(self):
        with self.assertRaises(ValueError):mesh.reference(self.root,'../concept10')
    def test_reference_integrity(self):
        key='concept1000';f=self.root/'mesh/dossiers'/key/'reference.json';raw=f.read_bytes()
        try:
            f.write_bytes(raw+b' ')
            with self.assertRaises(ValueError):mesh.reference(self.root,key)
        finally:f.write_bytes(raw)

class ProductionTests(unittest.TestCase):
    def test_multiple_memberships_and_topic_history(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);plan=root/'plan.json';topics=[p.topic('a','A',['Q10','Q20']),p.topic('b','B',['Q10','Q20'])];p.write(plan,{'topics':topics})
            @contextmanager
            def graph(index):yield None
            sa=SimpleNamespace(WikidataGraph=graph);kt=SimpleNamespace(read_plan=lambda *a:({'topics':topics},None,None),discover=lambda t,g:(t['seeds'],[],{}))
            a=SimpleNamespace(phase='MASSIVE',batch_id='one',limit=4,plan=str(plan),reuse_campaign=None)
            rs=[{'qids':['Q10'],'logical_topic_qids':{'a':['Q10']}}]
            ts,_,_=p.selection(a,{'index':'x','dump':'y','arketype':'z'},sa,kt,root,rs)
            self.assertEqual(ts[0]['seeds'],['Q20']);self.assertEqual(ts[1]['seeds'],['Q10','Q20']);self.assertEqual(ts[1]['source_evidence']['logical_topic_slug'],'b')
    def test_foundation_no_legacy(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);db=root/'wd.sqlite';c=sqlite3.connect(db);c.executescript('CREATE TABLE entity_edge(subject_id INT,property_id INT,target_id INT,best_rank INT);INSERT INTO entity_edge VALUES(10,31,5,1),(20,31,5,1),(30,31,4,1);');c.commit();c.close()
            a=SimpleNamespace(phase='FOUNDATION',batch_id='one',limit=2,reuse_campaign=None)
            sa=SimpleNamespace(db=SimpleNamespace(connect=sqlite3.connect));ts,_,_=p.selection(a,{'index':str(db),'dump':'x'},sa,None,root,[]);self.assertEqual(ts[0]['seeds'],['Q10','Q20'])
    def test_native_report_refuses_empty_or_failure(self):
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'report.json'
            for rows in ([],[{'id':'a','status':'FAIL'}],[{'id':'b','status':'PASS_NATIVE_CHECK'}]):
                p.write(f,{'cases':rows})
                with self.assertRaises(ValueError):p.assert_native(f,{'a'})
            p.write(f,{'cases':[{'id':'a','status':'PASS_NATIVE_CHECK'}]});p.assert_native(f,{'a'})
if __name__=='__main__':unittest.main()
