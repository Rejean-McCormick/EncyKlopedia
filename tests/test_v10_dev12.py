"""Review-directed complements on explicit local fixtures."""
import tempfile, unittest, sqlite3
from contextlib import closing, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
import io
from encyk_v10 import production as p, mesh, intellectual_review as ir, intellectual_followup as f, campaign, station, document_selection as sel
from encyk_v9 import sdk, codec
from test_v10_cumulative import fixture
from test_v10_dev5 import complete

class Dev12(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.key='concept1';self.branch='unesco.mt2.70'
        ref=self.root/'mesh/dossiers'/self.key/'reference.json';p.write(ref,{'dossier_id':self.key,'branches':[self.branch],'documentary_reference':{'label_fr':'Test','label_en':'Test'},'mapping_candidates':[],'historical_plan_references':[],'documentary_relations':{}})
        p.write(self.root/'mesh/manifest.json',{'branches':{self.branch:{'title':'Biology'}},'dossiers':{self.key:p.digest(ref)}})
        d=mesh.draft(self.root,self.key);d.update(intent='fixture',nature='fixture',scope='fixture',dimensions=['Mechanism','History'],review_status='REVIEWED_SCOPE_ONLY',acquisition_reserve='fixture');self.d=d
        self.h=mesh.store_definition(self.root,self.key,mesh.validate_definition(self.root,self.key,d))['definition_sha256']
        r,folder,_=fixture(self.root);r['dossier_definitions']={self.key:self.h};r['topic_slugs']=['test'];p.write(folder/'candidate/topics/test/graph.json',{'properties':{'KP1':{}}});r['files']['candidate/topics/test/graph.json']=p.digest(folder/'candidate/topics/test/graph.json');p.write(folder/'receipt.json',r);self.rs=p.receipts(self.root);self.sid='wiki-en:10:20'
    def tearDown(self):self.tmp.cleanup()
    def review(self):
        w=ir.packet(self.root,self.key);ret=self.root/'review.json';p.write(ret,{'dossier_id':self.key,'packet_sha256':w['packet_sha256'],'dimensions':[{'index':0,'state':'NO_EVIDENCE_IDENTIFIED','reason':'No relevant proposal yet','proposal_sha256':[]},{'index':1,'state':'NOT_ASSESSED','reason':'Not reviewed','proposal_sha256':[]}]});return ir.store(self.root,self.key,ret)
    def ctx(self):self.review();return f.context(self.root,self.rs,self.key,'one',[self.sid],[0])
    def create(self):return campaign.create(self.root,self.rs,'complement','one',intellectual_context=self.ctx())
    def test_plan_and_explicit_selection(self):
        self.assertEqual(f.plan(self.root,self.rs,self.key)['state'],'REVIEW_REQUIRED');self.review();plan=f.plan(self.root,self.rs,self.key);self.assertEqual(plan['state'],'SOURCE_SELECTION_REQUIRED');self.assertEqual(plan['unassessed_dimension_indices'],[1]);self.assertEqual(plan['batches'][0]['sources'][0]['source_id'],self.sid)
        for sources,indices in [([self.sid],[1]),([self.sid],[0,0]),(['wiki-en:99:1'],[0]),([], [0]),([self.sid],[])]:self.assertRaises(ValueError,f.context,self.root,self.rs,self.key,'one',sources,indices)
    def test_campaign_actual_sel_enr_and_stale_review(self):
        self.create();a=campaign.advance(self.root,self.rs,'complement');m,files=sdk.read_pack(a['mission']);self.assertEqual(codec.loads(files['intellectual-context.json'])['dimensions'][0]['label'],'Mechanism');self.assertEqual(a,campaign.advance(self.root,self.rs,'complement'))
        ret=self.root/'sel.zip';ret.write_bytes(sdk.build(m,files,{'decisions':[{'candidate_id':self.sid,'decision':'SELECT','reason':'fixture'}]}));sel.ingest(self.root,self.rs,a['mission'],ret)
        idx=self.root/'index.sqlite';db=sqlite3.connect(idx);db.executescript("CREATE TABLE entity(id,wid,label_en,label_fr);INSERT INTO entity VALUES(1,'Q1','One','Un'),(2,'Q2','Two','Deux'),(1000000001,'P1','Test','Test');");db.commit();db.close()
        def connect(path):
            db=sqlite3.connect(path);db.row_factory=sqlite3.Row;return db
        sa=SimpleNamespace(ro=connect,db=SimpleNamespace(connect=connect));a=campaign.advance(self.root,self.rs,'complement',{'wiki':idx,'index':idx},sa);m,files=sdk.read_pack(a['mission']);self.assertIn('intellectual-context.json',files);self.assertEqual(codec.loads(files['intellectual-context.json'])['sources'][0]['source_id'],self.sid);complete(self.root,a['mission_id']);self.assertEqual(ir.status(self.root,self.key)['state'],'REVIEW_STALE');self.assertEqual(campaign.status(self.root,self.rs,'complement')['state'],'FIRST_PASS_COMPLETE');self.assertEqual(f.plan(self.root,self.rs,self.key)['state'],'REVIEW_REQUIRED')
    def test_reserve_followup_retains_review_context(self):
        self.create();a=campaign.advance(self.root,self.rs,'complement');m,files=sdk.read_pack(a['mission']);ret=self.root/'hold.zip';ret.write_bytes(sdk.build(m,files,{'decisions':[{'candidate_id':self.sid,'decision':'HOLD','reason':'fixture'}]}));sel.ingest(self.root,self.rs,a['mission'],ret);self.assertEqual(campaign.status(self.root,self.rs,'complement')['state'],'FIRST_PASS_COMPLETE_WITH_RESERVES');campaign.create(self.root,self.rs,'retry','one',followup='complement');a=campaign.advance(self.root,self.rs,'retry');m,files=sdk.read_pack(a['mission']);self.assertIn('followup.json',files);self.assertEqual(codec.loads(files['intellectual-context.json'])['dimensions'][0]['index'],0)
    def test_tampering_and_definition_change(self):
        self.create();path=self.root/'document-campaigns/complement/intellectual-context.json';ctx=p.load(path);ctx['dimensions'][0]['reason']='altered';p.write(path,ctx);self.assertRaises(ValueError,campaign.status,self.root,self.rs,'complement')
        self.d['scope']='New scope';mesh.store_definition(self.root,self.key,mesh.validate_definition(self.root,self.key,self.d));self.assertRaises(ValueError,f.context,self.root,self.rs,self.key,'one',[self.sid],[0])
    def test_shared_batch_not_selected(self):
        self.review();r=self.rs[0];r['dossier_definitions']['concept2']='a'*64;p.write(self.root/'batches/one/receipt.json',r);self.rs=p.receipts(self.root);self.review();self.assertEqual(f.plan(self.root,self.rs,self.key)['state'],'NEW_ACQUISITION_REQUIRED')
    def test_cli_station(self):
        self.review();out=self.root/'plan.json';args=['--collection',str(self.root)];ctl=station.Controller(self.root)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(p.main(args+['intellectual-followup','--dossier',self.key,'--output',str(out)]),0);self.assertEqual(p.load(out)['state'],'SOURCE_SELECTION_REQUIRED');cmd=ctl.command({'action':'intellectual-campaign','dossier':self.key,'campaign':'complement','batch':'one','sources':self.sid,'dimensions':'0'},self.root);self.assertEqual(p.main(args+cmd),0)
        self.assertEqual(campaign.status(self.root,self.rs,'complement')['state'],'PREPARE_SEL')

    def test_deep_audit_review_and_global(self):
        from encyk_v10 import maturation, global_pilot
        self.review();global_pilot.create(self.root,'all',[self.branch]);a=maturation.audit(self.root);self.assertEqual(a['intellectual_reviews'][0]['state'],'NOT_CHECKED');self.assertEqual(a['global_pilots'][0]['state'],'NOT_CHECKED')
        a=maturation.audit(self.root,deep=True);self.assertEqual(a['intellectual_reviews'][0]['state'],'REVIEW_CURRENT');self.assertEqual(a['global_pilots'][0]['state'],'PENDING');self.d['scope']='New scope';mesh.store_definition(self.root,self.key,mesh.validate_definition(self.root,self.key,self.d));a=maturation.audit(self.root,deep=True);self.assertEqual(a['intellectual_reviews'][0]['state'],'REVIEW_STALE');self.assertIn('INTELLECTUAL_REVIEW_STALE',{x['kind'] for x in a['issues']})
    def test_terrain_preflight_paths_and_schemas(self):
        from encyk_v10 import terrain
        root=self.root/'future';self.assertEqual(terrain.report(root)['state'],'LOCAL_ONLY');self.assertFalse(root.exists());cfg=self.root/'config.json';p.write(cfg,{});self.assertEqual(terrain.report(root,cfg)['state'],'BLOCKED')
        c={}
        for k,names in terrain.PARTNERS.items():
            dest=self.root/k;dest.mkdir();c[k]=str(dest)
            for name in names:
                file=dest/name;file.parent.mkdir(parents=True,exist_ok=True);file.write_text('fixture')
        for k,schemas in terrain.SCHEMAS.items():
            path=self.root/(k+'.sqlite');c[k]=str(path)
            with closing(sqlite3.connect(path)) as db:
                for table,cols in schemas.items():db.execute('CREATE TABLE '+table+'('+','.join(sorted(cols))+')')
                if k=='index':db.execute("INSERT INTO meta VALUES('complete','1')")
                db.commit()
        for k in ('dump','xml'):
            path=self.root/(k+'.txt');path.write_text('fixture');c[k]=str(path)
        p.write(cfg,c);before={k:p.digest(v) for k,v in c.items() if Path(v).is_file()};self.assertEqual(terrain.report(root,cfg)['state'],'PREFLIGHT_PASSED');self.assertFalse(root.exists());self.assertEqual(before,{k:p.digest(v) for k,v in c.items() if Path(v).is_file()})
        with closing(sqlite3.connect(c['index'])) as db:db.execute("UPDATE meta SET value='0'");db.commit()
        self.assertEqual(terrain.report(root,cfg)['state'],'BLOCKED')
    def test_verified_receipts_reused_in_review(self):
        from unittest.mock import patch
        self.review();expected=ir.status(self.root,self.key)
        with patch('encyk_v10.dossier_evidence.receipts',side_effect=AssertionError('Repeated full batch verification')),patch('encyk_v10.dossier_evidence.documentary_receipts',side_effect=AssertionError('Repeated full documentary verification')):
            self.assertEqual(ir.status(self.root,self.key,rs=self.rs,ds=[]),expected)

if __name__=='__main__':unittest.main()
