import os,unittest
from unittest.mock import patch
from encyk_v10 import human_compact_context as ctx, production as p
import test_v10_industrial15 as fixtures

class CompactContext(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.CompactIndex(); self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.root=self.f.root;self.db=self.f.db
        self.f.f.run_compact();self.f.sync()
    def test_context_read_only_and_proof(self):
        before=(p.digest(self.db),p.digest(self.f.sp));r=ctx.build(self.root,[('a',['Q10']),('b',['Q5']),('c',['Q999'])],db_path=self.db)
        self.assertEqual(r['coverage']['indexed_humans'],2);self.assertEqual(len(r['groups']['b']['relations']),2);self.assertEqual(r['proof_shards_read'],2)
        self.assertEqual(r['groups']['a']['relations'][0]['object'],'Q5');self.assertTrue(r['groups']['a']['relations'][0]['locator']['statement_sha256']);self.assertFalse(r['groups']['c']['relations'])
        self.assertEqual(before,(p.digest(self.db),p.digest(self.f.sp)));self.assertFalse(r['canonical_admission'])
    def test_budget_and_epoch(self):
        with patch.dict(ctx.LIMITS,{'proof_shards':1}):
            r=ctx.build(self.root,[('a',['Q5'])],db_path=self.db);self.assertEqual(len(r['groups']['a']['relations']),1);self.assertTrue(r['groups']['a']['truncated'])
        with self.assertRaisesRegex(ValueError,'epoch'):ctx.build(self.root,[('a',['Q5'])],db_path=self.db,index_epoch='wrong')
    def test_corruption_refused(self):
        f=self.f.f.dest/'part-00000001/candidate/statement-proofs.json.gz';f.write_bytes(f.read_bytes()+b'x')
        with self.assertRaisesRegex(ValueError,'Compressed hash mismatch'):ctx.build(self.root,[('a',['Q10'])],db_path=self.db)
    def test_adapters_do_not_modify_scope_or_seeds(self):
        scope=[{'source_id':'s','nodes':[{'id':'Q10'}]}];rows=[{'reference':{'mapping_candidates':[{'qid':'Q5'}]},'definition':{'dossier_id':'d','topic':{'seeds':[]}}}]
        epoch=p.load(self.f.f.base/'acquisition/state.json')['settings']['profile_pin']['index_signature']
        with patch.object(ctx,'default_db',return_value=self.db):
            self.assertEqual(ctx.enr(self.root,scope,epoch)['groups']['s']['relations'][0]['subject'],'Q10');self.assertEqual(len(ctx.mesh(self.root,rows)['groups']['d']['relations']),2)
        self.assertEqual(scope[0]['nodes'],[{'id':'Q10'}]);self.assertEqual(rows[0]['definition']['topic']['seeds'],[])

class ContextActivation(unittest.TestCase):
    def test_opt_in(self):
        with patch.dict(os.environ,{'ENCYK_HUMAN_COMPACT_CONTEXT':'0'}):self.assertFalse(ctx.enabled())
        with patch.dict(os.environ,{'ENCYK_HUMAN_COMPACT_CONTEXT':'1'}):self.assertTrue(ctx.enabled())
        with patch.dict(os.environ,{'ENCYK_HUMAN_COMPACT_CONTEXT':'oops'}):
            with self.assertRaises(ValueError):ctx.enabled()
    def test_real_enr_export_hook(self):
        from encyk_v10 import documentary
        from encyk_v9 import sdk,codec
        import test_v10_posts as posts
        f=posts.PostsTests();f.setUp()
        try:
            with patch.dict(os.environ,{'ENCYK_HUMAN_COMPACT_CONTEXT':'0'}):
                old=documentary.export(f.root,f.rs,f.cfg,f.sa,'one',0,1);m,fs=sdk.read_pack(old);original=old.read_bytes()
            with patch.dict(os.environ,{'ENCYK_HUMAN_COMPACT_CONTEXT':'1'}),patch.object(ctx,'enr',return_value={'groups':{},'authority':ctx.AUTHORITY}) as hook:
                new=documentary.export(f.root,f.rs,f.cfg,f.sa,'one',0,1);nm,nf=sdk.read_pack(new)
                hook.assert_called_once();self.assertEqual(m['source_scope'],nm['source_scope']);self.assertIn('compact_context',codec.loads(nf['human_mesh.json']));self.assertNotIn('compact_context',codec.loads(fs['human_mesh.json']));self.assertEqual(original,old.read_bytes())
        finally:f.tearDown()
    def test_real_mesh_work_hook(self):
        import tempfile
        from pathlib import Path
        from encyk_v10 import mesh
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);mesh.init(root)
            with patch.dict(os.environ,{'ENCYK_HUMAN_COMPACT_CONTEXT':'0'}):old=mesh.work(root,'unesco.mt2.70',2)
            with patch.dict(os.environ,{'ENCYK_HUMAN_COMPACT_CONTEXT':'1'}),patch.object(ctx,'mesh',return_value={'groups':{},'authority':ctx.AUTHORITY}) as hook:
                new=mesh.work(root,'unesco.mt2.70',2);hook.assert_called_once();self.assertEqual(old['items'],new['items']);self.assertIn('human_compact_context',new);self.assertNotIn('human_compact_context',old)
