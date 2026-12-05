"""DEV.11 tests on local fixtures; no external native qualification."""
import tempfile, unittest
from pathlib import Path
from encyk_v10 import mesh, production as p, branch_pilot as bp, global_pilot as gp, intellectual_review as ir, station
from test_v10_cumulative import fixture
from test_v10_dev5 import synthetic_export, complete

class Dev11(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.a='unesco.mt2.70';self.b='unesco.mt2.71';self.key='concept1'
        m={'branches':{self.a:{'branch_id':self.a},self.b:{'branch_id':self.b}},'dossiers':{},'catalogue_sha256':p.digest(mesh.BASE/'references/catalogue.json'),'sciences_sha256':p.digest(mesh.BASE/'encyk_v10/sciences-extension.json')}
        for key,branch in [('concept1',self.a),('concept2',self.b)]:
            f=self.root/'mesh/dossiers'/key/'reference.json';p.write(f,{'dossier_id':key,'branches':[branch],'documentary_reference':{'label_fr':key,'label_en':key},'mapping_candidates':[],'historical_plan_references':[],'documentary_relations':{}});m['dossiers'][key]=p.digest(f)
        p.write(self.root/'mesh/manifest.json',m)
    def tearDown(self):self.tmp.cleanup()
    def definition(self,key='concept1',ready=False):
        d=mesh.draft(self.root,key);d.update(intent='fixture',nature='fixture',scope='fixture',dimensions=['Dimension A','Dimension B'],review_status='REVIEWED_SCOPE_ONLY',acquisition_reserve='Unresolved source')
        if ready:
            d.update(review_status='REVIEWED_FOR_PRIVATE_ACQUISITION',archetype_reference='fixture only',archetype_justification='fixture',seed_evidence={'Q1':'fixture'});d['topic'].update(archetype_id='ARK-01',seeds=['Q1'],max_entities=1)
        return d
    def define(self,ready=False):return mesh.store_definition(self.root,self.key,mesh.validate_definition(self.root,self.key,self.definition(ready=ready)))['definition_sha256']
    def file(self,d):f=self.root/'return.json';p.write(f,d);return f
    def test_global_reuse_order_and_reserves(self):
        bp.create(self.root,'bio',self.a);gp.create(self.root,'main',[self.a,self.b]);x=gp.advance(self.root,'main');self.assertEqual(x,gp.advance(self.root,'main'));self.assertEqual(x['pilot_id'],'bio');self.assertEqual(x['state'],'WAIT_DEFINITIONS');self.assertFalse(x['publication_authorized'])
        with self.assertRaisesRegex(ValueError,'pin mismatch'):gp.import_packet(self.root,'main','bio','0'*64,self.file([self.definition()]))
        gp.import_packet(self.root,'main','bio',x['packet_sha256'],self.file([self.definition()]));y=gp.advance(self.root,'main');self.assertEqual(y['counts'],{'SCOPE_ONLY':1});self.assertEqual(y['next']['branch'],self.b);z=gp.advance(self.root,'main');self.assertEqual(z['branch'],self.b);self.assertNotEqual(z['pilot_id'],'bio');gp.import_packet(self.root,'main',z['pilot_id'],z['packet_sha256'],self.file([self.definition('concept2')]));gp.advance(self.root,'main');self.assertEqual(gp.status(self.root,'main')['first_passes_recorded'],2);self.assertEqual(gp.advance(self.root,'main')['next']['state'],'NO_AUTOMATIC_WORK_REMAINING')
    def test_global_ambiguous_and_manifest_pin(self):
        bp.create(self.root,'bio',self.a);bp.create(self.root,'other',self.a);gp.create(self.root,'main',[self.a]);self.assertRaisesRegex(ValueError,'Multiple',gp.advance,self.root,'main');m=p.load(self.root/'mesh/manifest.json');m['changed']=True;p.write(self.root/'mesh/manifest.json',m);self.assertRaises(ValueError,gp.status,self.root,'main')
    def test_global_no_mutation_on_status(self):
        gp.create(self.root,'main');self.assertFalse((self.root/'branch-pilots').exists());self.assertEqual(gp.status(self.root,'main')['next']['branch'],self.a);self.assertFalse((self.root/'branch-pilots').exists());self.assertRaises(ValueError,gp.create,self.root,'main',[self.b])
    def test_review_no_evidence_and_stale(self):
        self.define();w=ir.packet(self.root,self.key);self.assertEqual(ir.status(self.root,self.key)['state'],'NOT_REVIEWED');d={'dossier_id':self.key,'packet_sha256':w['packet_sha256'],'dimensions':[{'index':i,'state':'NO_EVIDENCE_IDENTIFIED','reason':'No documentary proposal','proposal_sha256':[]} for i in range(2)]};r=ir.store(self.root,self.key,self.file(d));self.assertEqual(r,ir.store(self.root,self.key,self.file(d)));self.assertEqual(ir.status(self.root,self.key)['state'],'REVIEW_CURRENT');self.define(True);self.assertEqual(ir.status(self.root,self.key)['state'],'REVIEW_STALE');self.assertRaises(ValueError,ir.store,self.root,self.key,self.file(d))
    def test_review_requires_real_proposal(self):
        self.define();w=ir.packet(self.root,self.key);d={'dossier_id':self.key,'packet_sha256':w['packet_sha256'],'dimensions':[{'index':i,'state':'COVERED_BY_REVIEW','reason':'fixture','proposal_sha256':[]} for i in range(2)]};self.assertRaises(ValueError,ir.store,self.root,self.key,self.file(d));d['dimensions'][0]['proposal_sha256']=['0'*64];self.assertRaises(ValueError,ir.store,self.root,self.key,self.file(d));self.assertFalse((self.root/'intellectual-reviews').exists())
    def test_review_documentary_evidence(self):
        h=self.define(True);r,f,_=fixture(self.root);r['dossier_definitions']={self.key:h};p.write(f/'receipt.json',r);mid='ENR-'+'a'*32;synthetic_export(self.root,p.receipts(self.root),{},None,'one',0,1,None,mission_id=mid,campaign_sha256='fixture');complete(self.root,mid);w=ir.packet(self.root,self.key);g=w['evidence']['groups'][0]['proposal_sha256'];d={'dossier_id':self.key,'packet_sha256':w['packet_sha256'],'dimensions':[{'index':0,'state':'PARTIAL','reason':'Review of fixture','proposal_sha256':[g]},{'index':1,'state':'NOT_ASSESSED','reason':'Not examined','proposal_sha256':[]}]};r=ir.store(self.root,self.key,self.file(d));self.assertEqual(r['dimensions'][0]['label'],'Dimension A');self.assertEqual(r['independent_qualification'],'NOT_ESTABLISHED');self.assertEqual(ir.status(self.root,self.key)['state'],'REVIEW_CURRENT');self.assertEqual(p.digest(f/'receipt.json'),w['evidence']['batches'][0]['receipt_sha256'])
    def test_cli_and_station(self):
        out=self.root/'out.json';self.assertEqual(p.main(['--collection',str(self.root),'global-create','--global-id','main','--branch',self.a,'--output',str(out)]),0);self.assertEqual(p.load(out)['total_branches'],1);self.define();c=station.Controller(self.root);self.assertEqual(c.command({'action':'global-next','global_id':'main'},self.root/'job')[0],'global-next');self.assertEqual(c.command({'action':'intellectual-work','dossier':self.key},self.root/'job')[0],'intellectual-work');self.assertRaises(ValueError,c.command,{'action':'global-next','global_id':'../main'},self.root/'job')

if __name__=='__main__':unittest.main()
