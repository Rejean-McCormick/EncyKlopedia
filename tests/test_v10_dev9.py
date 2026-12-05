"""DEV.9: first-pass orchestration on local fixtures; no partner certification."""
from pathlib import Path
import tempfile, unittest, shutil
from unittest.mock import patch
from encyk_v10 import branch_pilot as pilot, mesh, production as p, campaign, document_selection as sel, station
from encyk_v9 import sdk
from test_v10_cumulative import fixture
from test_v10_dev5 import synthetic_export, complete

BRANCH='unesco.mt2.70'
class PilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=tempfile.TemporaryDirectory();cls.original=Path(cls.source.name);mesh.init(cls.original)
        m=p.load(cls.original/'mesh/manifest.json');cls.keys=[k for k in m['dossiers'] if BRANCH in mesh.reference(cls.original,k,m)['branches']][:3]
        cls.manifest={**m,'dossiers':{k:m['dossiers'][k] for k in cls.keys}}
    @classmethod
    def tearDownClass(cls):cls.source.cleanup()
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.keys=self.__class__.keys
        for k in self.keys:
            f=self.root/'mesh/dossiers'/k;f.mkdir(parents=True);shutil.copy2(self.original/'mesh/dossiers'/k/'reference.json',f/'reference.json')
        p.write(self.root/'mesh/manifest.json',self.manifest);pilot.create(self.root,'bio',BRANCH,2,10,1,1)
    def tearDown(self):self.tmp.cleanup()
    def definition(self,k,ready=False):
        d=mesh.draft(self.root,k);d.update(review_status='REVIEWED_SCOPE_ONLY',intent='Fixture',nature='Fixture',scope='Fixture',dimensions=['Example'],acquisition_reserve='No confirmed QID')
        if ready:
            d.update(review_status='REVIEWED_FOR_PRIVATE_ACQUISITION',archetype_reference='synthetic fixture only',archetype_justification='fixture',seed_evidence={'Q1':'fixture'});d['topic'].update(archetype_id='ARK-01',seeds=['Q1'],max_entities=1)
        return d
    def define(self,k,ready=False):return mesh.store_definition(self.root,k,mesh.validate_definition(self.root,k,self.definition(k,ready)))['definition_sha256']
    def return_file(self,rows):f=self.root/'return.json';p.write(f,rows);return f
    def row(self,k):return next(x for x in pilot.status(self.root,'bio')['dossiers'] if x['dossier_id']==k)
    def acquired(self,k,shared=False):
        h=self.define(k,True);r,f,_=fixture(self.root);r['dossier_definitions']={k:h};
        if shared:r['dossier_definitions'][self.keys[1]]=self.define(self.keys[1],True)
        p.write(f/'receipt.json',r);return r,f
    def test_packet_reuse_exact_return_and_scope_reserve(self):
        a=pilot.advance(self.root,'bio');self.assertEqual(a,pilot.advance(self.root,'bio'));ids=[x['definition']['dossier_id'] for x in a['work_packet']['items']];self.assertEqual(len(ids),2)
        with self.assertRaises(ValueError):pilot.import_packet(self.root,'bio',self.return_file([self.definition(ids[0])]))
        self.assertEqual(self.row(ids[0])['state'],'DEFINE');ret=self.return_file([self.definition(k) for k in ids]);r=pilot.import_packet(self.root,'bio',ret);self.assertEqual(r,pilot.import_packet(self.root,'bio',ret));self.assertEqual(self.row(ids[0])['state'],'SCOPE_ONLY');self.assertEqual(len(pilot.advance(self.root,'bio')['work_packet']['items']),1)
    def test_cancel_and_defer_resumable(self):
        a=pilot.advance(self.root,'bio');pilot.cancel_packet(self.root,'bio','operator request');b=pilot.advance(self.root,'bio');self.assertNotEqual(a['packet_sha256'],b['packet_sha256']);pilot.cancel_packet(self.root,'bio','new context');k=self.keys[0];pilot.set_deferred(self.root,'bio',k,'missing reference');c=pilot.advance(self.root,'bio');self.assertNotIn(k,[x['definition']['dossier_id'] for x in c['work_packet']['items']]);pilot.cancel_packet(self.root,'bio','resume');pilot.set_deferred(self.root,'bio',k,'reference now available',False);self.assertEqual(self.row(k)['state'],'DEFINE')
    def test_stale_return_refused_without_overwrite(self):
        a=pilot.advance(self.root,'bio');ids=[x['definition']['dossier_id'] for x in a['work_packet']['items']];h=self.define(ids[0],True)
        with self.assertRaisesRegex(ValueError,'Stale'):pilot.import_packet(self.root,'bio',self.return_file([self.definition(k) for k in ids]))
        self.assertEqual(mesh.definition(self.root,ids[0])[1],h);self.assertEqual(self.row(ids[1])['state'],'DEFINE')
    def test_acquisition_requires_config_and_delegates_stably(self):
        k=self.keys[0];h=self.define(k,True);self.assertTrue(pilot.advance(self.root,'bio')['requires_partner_config'])
        with patch('encyk_v10.branch_pilot.partner_config',return_value=({},None,None)),patch('encyk_v10.operations.execute_queue',return_value={'completed_now':[]}) as fn:
            a=pilot.advance(self.root,'bio','fixture');b=pilot.advance(self.root,'bio','fixture');self.assertEqual(a,b);args=fn.call_args.args;self.assertEqual(p.load(args[5])['items'][0]['definition_sha256'],h);self.assertEqual(args[6],'pilot'+pilot.batch_identity(k,h)[0][:10])
    def test_sel_enr_first_pass_and_existing_campaign_reuse(self):
        k=self.keys[0];r,f=self.acquired(k);rs=p.receipts(self.root);campaign.create(self.root,rs,'manual-campaign','one',1,1)
        a=pilot.advance(self.root,'bio');self.assertEqual(a['state'],'WAIT_SEL_RETURN');self.assertEqual(a['campaign_id'],'manual-campaign');self.assertEqual(a,pilot.advance(self.root,'bio'))
        m,files=sdk.read_pack(a['mission']);ret=self.root/'sel.zip';ret.write_bytes(sdk.build(m,files,{'decisions':[{'candidate_id':m['candidates'][0]['candidate_id'],'decision':'SELECT','reason':'fixture'}]}));sel.ingest(self.root,rs,a['mission'],ret);self.assertTrue(pilot.advance(self.root,'bio')['requires_partner_config'])
        with patch('encyk_v10.branch_pilot.partner_config',return_value=({},object(),None)),patch('encyk_v10.campaign.documentary.export',side_effect=synthetic_export):b=pilot.advance(self.root,'bio','fixture')
        self.assertEqual(b['state'],'WAIT_ENR_RETURN');complete(self.root,b['mission_id'],'incomplete');self.assertEqual(self.row(k)['state'],'FIRST_PASS_WITH_RESERVES');self.assertEqual(pilot.advance(self.root,'bio')['state'],'WAIT_DEFINITIONS');self.assertEqual(len(list((self.root/'document-campaigns').glob('*/campaign.json'))),1)
    def test_create_campaign_and_no_duplicate_after_restart(self):
        k=self.keys[0];self.acquired(k);a=pilot.advance(self.root,'bio');self.assertEqual(a['state'],'WAIT_SEL_RETURN');self.assertEqual(pilot.advance(self.root,'bio'),a);self.assertEqual(len(list((self.root/'document-campaigns').glob('*/campaign.json'))),1)
    def test_manual_shared_and_pending_reserves(self):
        k=self.keys[0];r,f=self.acquired(k,True);self.assertEqual(self.row(k)['state'],'REVIEW_SHARED_BATCH');self.assertEqual(pilot.advance(self.root,'bio')['state'],'WAIT_DEFINITIONS');pilot.cancel_packet(self.root,'bio','fixture');r['dossier_definitions'].pop(self.keys[1]);p.write(f/'receipt.json',r);sel.export(self.root,p.receipts(self.root),'one');self.assertEqual(self.row(k)['state'],'REVIEW_DOCUMENTARY');key=self.keys[1];h=mesh.definition(self.root,key)[1];pending=self.root/'pending/other';p.write(pending/'selection.json',{});p.write(pending/'plan.json',{'topics':[{'source_evidence':{'encyk_dossier_id':key,'encyk_definition_sha256':h}}]});self.assertEqual(self.row(key)['state'],'REVIEW_OTHER_PENDING_BATCH')
    def test_real_http_pilot_and_audit(self):
        import json, threading, time, urllib.request
        from encyk_v10 import maturation
        c=station.Controller(self.root);server=station.LocalServer(('127.0.0.1',0),c);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url='http://127.0.0.1:'+str(server.server_port)
        def request(path,data=None):
            req=urllib.request.Request(url+path,data=data,headers={'X-EncyK-Token':c.token})
            with urllib.request.urlopen(req,timeout=30) as r:return json.loads(r.read())
        def job(d):
            j=request('/api/start',json.dumps(d).encode())['job_id']
            for _ in range(300):
                st=request('/api/job?id='+j)
                if st['state']!='RUNNING':self.assertEqual(st['exit_code'],0,st['log']);return j
                time.sleep(.05)
            self.fail('Station timeout')
        try:
            j=job({'action':'pilot-next','pilot':'bio'});packet=request('/api/result?id='+j);self.assertEqual(packet['format'],'encyk.v10.mesh-work/1');ids=[x['definition']['dossier_id'] for x in packet['items']];ret=request('/api/upload?kind=json',json.dumps([self.definition(k) for k in ids]).encode())['upload_id'];job({'action':'pilot-import','pilot':'bio','upload_id':ret});j=job({'action':'pilot-status','pilot':'bio'});self.assertEqual(request('/api/result?id='+j)['counts'],{'SCOPE_ONLY':2,'DEFINE':1});audit=maturation.audit(self.root,deep=True);self.assertEqual(audit['branch_pilots'][0]['counts'],{'SCOPE_ONLY':2,'DEFINE':1})
        finally:
            if c.process and c.process.poll() is None:c.process.wait(timeout=30)
            server.shutdown();server.server_close();thread.join(timeout=3)
    def test_cli_station_and_catalogue_pin(self):
        out=self.root/'status.json';self.assertEqual(p.main(['--collection',str(self.root),'pilot-status','--pilot-id','bio','--output',str(out)]),0);self.assertEqual(p.load(out)['counts'],{'DEFINE':3});c=station.Controller(self.root);args=c.command({'action':'pilot-next','pilot':'bio'},self.root/'job');self.assertEqual(args[:3],['pilot-next','--pilot-id','bio']);self.assertIn('--output',args);self.assertRaises(ValueError,c.command,{'action':'pilot-next','pilot':'../bio'},self.root/'job');m=p.load(self.root/'mesh/manifest.json');m['changed']=True;p.write(self.root/'mesh/manifest.json',m);self.assertRaises(ValueError,pilot.status,self.root,'bio')

if __name__=='__main__':unittest.main()
