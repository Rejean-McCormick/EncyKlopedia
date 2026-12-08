"""Feed intent and orchestration tests; partner acquisition is a stub here."""
import sqlite3, tempfile, unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from types import SimpleNamespace
from encyk_v10 import foundation_feed as f, foundation, industrial_tick as it, production as p, posts, station
import test_v10_posts as fixtures

class Feed(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.index=self.root/'index.sqlite';self.cfg=self.root/'config.json';p.write(self.cfg,{'index':str(self.index)})
        with closing(sqlite3.connect(self.index)) as db,db:
            db.executescript('CREATE TABLE entity_edge(subject_id INTEGER,property_id INTEGER,target_id INTEGER,best_rank INTEGER);CREATE INDEX existing_reverse ON entity_edge(target_id,property_id,subject_id);INSERT INTO entity_edge VALUES(1,31,5,1),(2,31,5,1);')
        self.backend=(p.load(self.cfg),None,None)
    def tearDown(self):self.tmp.cleanup()
    def check(self):pass
    def step(self,rs=(),limit=1000):return f.step(self.root,rs,self.cfg,self.backend,limit,self.check)
    def receipt(self,a,*args):return {'phase':'FOUNDATION','batch_id':a.batch_id,'qids':['Q1'],'documents':1}
    def test_resume_same_intent_after_interruption_and_next_id(self):
        with patch.object(p,'batch',side_effect=OSError('disk lost')):
            with self.assertRaises(OSError):self.step()
        intent=f.state(self.root)['pending'];self.assertEqual(intent['batch_id'],'foundation-auto-00000001')
        with patch.object(p,'batch',side_effect=self.receipt) as b:
            with self.assertRaises(ValueError):self.step(limit=2)
            self.assertEqual(b.call_count,0)
            self.assertEqual(self.step()['batch_id'],intent['batch_id']);self.assertIsNone(f.state(self.root)['pending']);self.assertTrue(b.call_args.args[0]._require_indexed_foundation)
            self.assertEqual(self.step()['batch_id'],'foundation-auto-00000002')
    def test_commit_before_intent_finalization_and_manual_conflict(self):
        with patch.object(p,'batch',side_effect=OSError('lost')):
            with self.assertRaises(OSError):self.step()
        bid=f.state(self.root)['pending']['batch_id'];r={'phase':'FOUNDATION','batch_id':bid,'qids':['Q1'],'documents':1}
        p.write(self.root/'pending/manual/selection.json',{'pin':{'phase':'FOUNDATION'}})
        with patch.object(p,'batch',return_value=r) as b:
            with self.assertRaisesRegex(ValueError,'manual'):self.step([r])
            self.assertEqual(b.call_count,0)
            (self.root/'pending/manual/selection.json').unlink()
            result=self.step([r]);self.assertEqual(result['state'],'REUSED_COMMITTED');self.assertFalse(result['acquired'])
    def test_exhaustion_cached_until_source_change(self):
        with patch.object(p,'batch',side_effect=p.FoundationExhausted('end')) as b:
            self.assertEqual(self.step()['state'],'INDEX_EXHAUSTED');self.assertEqual(self.step()['state'],'INDEX_EXHAUSTED');self.assertEqual(b.call_count,1)
            with closing(sqlite3.connect(self.index)) as db,db:db.execute('INSERT INTO entity_edge VALUES(3,31,5,1)')
            self.assertEqual(self.step()['state'],'INDEX_EXHAUSTED');self.assertEqual(b.call_count,2)
    def test_keyset_required_and_real_index_traversal(self):
        with closing(sqlite3.connect(self.index)) as db:
            ids=[];r=foundation.fill(db,self.root,[],self.index,set(),ids,3,require_keyset=True);self.assertEqual(ids,['Q1','Q2']);self.assertTrue(r['exhausted_observed'])
            db.execute('DROP INDEX existing_reverse');db.commit();db.close()
        with closing(sqlite3.connect(self.index)) as db:
            with self.assertRaisesRegex(ValueError,'no scan started'):foundation.fill(db,self.root,[],self.index,set(),[],3,require_keyset=True)
    def test_status_no_count_no_write(self):
        report=f.status(self.root,self.cfg);self.assertTrue(report['keyset_available']);self.assertFalse((self.root/f.FILE).exists())
        collection=self.root/'collection';collection.mkdir()
        self.assertEqual(p.main(['--collection',str(collection),'foundation-feed-status','--config',str(self.cfg)]),0)
    def test_config_change_refuses_pending(self):
        with patch.object(p,'batch',side_effect=OSError('lost')):
            with self.assertRaises(OSError):self.step()
        p.write(self.cfg,{'index':str(self.index),'new':True})
        with patch.object(p,'batch') as b:
            with self.assertRaisesRegex(ValueError,'inputs changed'):self.step()
            b.assert_not_called()

class Orchestration(unittest.TestCase):
    def test_no_acquisition_full_or_paused_and_at_most_one_on_free(self):
        fx=fixtures.PostsTests();fx.setUp()
        try:
            cfg=fx.root/'config.json';p.write(cfg,{})
            fx.start(sel_limit=1);posts.fill(fx.root,fx.rs)
            with patch.object(f,'step',return_value={'state':'INDEX_EXHAUSTED','batch_id':None,'acquired':False}) as step,patch.object(it,'config',return_value=(fx.cfg,fx.sa,None)):
                self.assertEqual(it.tick(fx.root,cfg,auto_foundation=True)['foundation_feed']['state'],'POSTS_FULL');step.assert_not_called()
                s=posts.state(fx.root);s['active']=False;posts.save(fx.root,s);self.assertEqual(it.tick(fx.root,cfg,auto_foundation=True)['reason'],'PAUSED');step.assert_not_called()
                s=posts.state(fx.root);s['active']=True;posts.save(fx.root,s)
                # Complete all 12 actual SEL packets without ENR; then one acquisition is allowed.
                for _ in range(2):
                    for lane in posts.report(fx.root,fx.rs)['lanes']:
                        if lane['mission']:
                            pack,ret=fx.ret(lane['mission']['mission_id'],'REJECT');from encyk_v10 import document_selection;document_selection.ingest(fx.root,fx.rs,pack,ret)
                    posts.fill(fx.root,fx.rs)
                self.assertEqual(it.tick(fx.root,cfg,auto_foundation=True)['foundation_feed']['state'],'INDEX_EXHAUSTED');self.assertEqual(step.call_count,1)
                with self.assertRaises(ValueError):it.tick(fx.root,cfg,auto_foundation=True,acquire_batch='manual')
        finally:fx.tearDown()
    def test_station_explicit_bounded_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);cfg=root/'config.json';p.write(cfg,{});c=station.Controller(root,cfg)
            self.assertNotIn('--auto-foundation',c.command({'action':'production-tick'},root))
            cmd=c.command({'action':'production-tick','auto_foundation':True,'entity_limit':123},root);self.assertIn('--auto-foundation',cmd);self.assertEqual(cmd[cmd.index('--entity-limit')+1],'123')
            with self.assertRaises(ValueError):c.command({'action':'production-tick','auto_foundation':True,'entity_limit':0},root)

if __name__=='__main__':unittest.main()
