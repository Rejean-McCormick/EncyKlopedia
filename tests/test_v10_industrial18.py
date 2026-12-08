"""Actual ENR export and exact page resolution, synthetic SQLite and mocked compact retrieval."""
import os, unittest
from contextlib import closing
from unittest.mock import patch
from encyk_v9 import sdk,codec
from encyk_v10 import documentary, production as p, human_compact_context as ctx
import test_v10_posts as posts

class NavigationIdentity(unittest.TestCase):
    def setUp(self):
        self.f=posts.PostsTests();self.f.setUp();self.addCleanup(self.f.tearDown)
        with closing(self.f.sa.ro(self.f.cfg['wiki'])) as db, db:
            db.executescript("CREATE TABLE wiki_pages(page_id INTEGER PRIMARY KEY,title TEXT,latest_revision TEXT,ns INT,redirect INT); CREATE INDEX wiki_title ON wiki_pages(title,ns,redirect); CREATE TABLE wiki_qid(page_id INTEGER PRIMARY KEY,qid TEXT); INSERT INTO wiki_pages VALUES(10,'Test_title','20',0,0); INSERT INTO wiki_qid VALUES(10,'Q1');")
    def export(self,phase,enable='1'):
        r=p.load(self.f.folder/'receipt.json');r['phase']=phase;p.write(self.f.folder/'receipt.json',r);rs=p.receipts(self.f.root)
        with patch.dict(os.environ,{'ENCYK_HUMAN_COMPACT_CONTEXT':enable}), patch.object(ctx,'enr',return_value={'groups':{}}) as hook:
            path=documentary.export(self.f.root,rs,self.f.cfg,self.f.sa,'one',0,1)
        m,fs=sdk.read_pack(path);return path,m,fs,hook
    def test_massive_navigation_independent_of_local_facts(self):
        path,m,fs,hook=self.export('MASSIVE');s=codec.loads(fs['preparation.json'])['sources'][0];sid=s['source_id']
        self.assertIsNone(s['primary_qid']);self.assertEqual(s['navigation_primary_qid'],'Q1');self.assertEqual(s['local_fact_count'],0)
        self.assertEqual(hook.call_args.kwargs['primary_by_source'],{sid:'Q1'})
        old=path.read_bytes()
        with patch.object(ctx,'enr',return_value={'groups':{sid:{'relations':[],'truncated':False}}}) as hook:
            result=ctx.preview_mission(self.f.root,path);self.assertEqual(hook.call_args.kwargs['primary_by_source'],{sid:'Q1'});self.assertEqual(result['sources'][0]['primary_qid'],'Q1')
        self.assertEqual(path.read_bytes(),old)
    def test_foundation_and_opt_out(self):
        _,m,fs,hook=self.export('FOUNDATION','0');s=codec.loads(fs['preparation.json'])['sources'][0];self.assertEqual(s['primary_qid'],'Q1');self.assertEqual(s['navigation_primary_qid'],'Q1');hook.assert_not_called();self.assertNotIn('compact_context',codec.loads(fs['human_mesh.json']))
    def test_revision_mismatch_refuses_primary(self):
        with closing(self.f.sa.ro(self.f.cfg['wiki'])) as db, db:db.execute("UPDATE wiki_pages SET latest_revision='21'")
        _,m,fs,hook=self.export('MASSIVE');s=codec.loads(fs['preparation.json'])['sources'][0];self.assertIsNone(s['navigation_primary_qid']);self.assertIsNone(hook.call_args.kwargs['primary_by_source'][s['source_id']])
    def test_invalid_pinned_preparation_refused(self):
        path,m,fs,_=self.export('FOUNDATION');prep=codec.loads(fs['preparation.json']);s=prep['sources'][0];s['navigation_primary_qid']='Q999';fs['preparation.json']=codec.dumps(prep)
        with patch.object(sdk,'read_pack',return_value=(m,fs)),patch.object(ctx,'enr') as hook:
            with self.assertRaisesRegex(ValueError,'Conflicting preparation'):ctx.preview_mission(self.f.root,path)
            hook.assert_not_called()
        s['primary_qid']=None;fs['preparation.json']=codec.dumps(prep)
        with patch.object(sdk,'read_pack',return_value=(m,fs)),patch.object(ctx,'enr') as hook:
            with self.assertRaisesRegex(ValueError,'outside authorized'):ctx.preview_mission(self.f.root,path)
            hook.assert_not_called()
