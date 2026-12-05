"""Recovery of V9 capabilities; synthetic data, actual offline transport and SQLite."""
import os, sqlite3, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from encyk_v9 import codec, sdk
from encyk_v10 import production as p, document_selection as sel, campaign, noise_lifecycle as nl, mission_support, refill, audit_operations, maturation, station, documentary
from test_v10_cumulative import fixture


class RC4(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.r,self.folder,_=fixture(self.root);self.rs=p.receipts(self.root)
    def tearDown(self):self.temp.cleanup()
    def test_sdk_portable_actual_subprocess(self):
        path=Path(sel.export(self.root,self.rs,'one')['mission']);m,fs=sdk.read_pack(path)
        target=self.root/'offline';target.mkdir()
        with zipfile.ZipFile(path) as z:z.extractall(target)
        for k in ('__init__.py','codec.py','sdk.py','validation.py'):
            self.assertIn('encyk_v9/'+k,fs)
        data=target/'data.json';p.write(data,{'decisions':[{'candidate_id':m['candidates'][0]['candidate_id'],'decision':'SELECT','reason':'fixture'}]})
        out=target/'return.zip';env={k:v for k,v in os.environ.items() if k!='PYTHONPATH'}
        subprocess.run([sys.executable,'-m','encyk_v9.sdk','build',str(path),'--data',str(data),'--out',str(out)],cwd=target,env=env,check=True,capture_output=True)
        self.assertEqual(sel.ingest(self.root,self.rs,path,out)['counts'],{'SELECT':1})
    def test_human_mesh_bounded_indexed(self):
        with sqlite3.connect(':memory:',cached_statements=0) as db:
            db.executescript('CREATE TABLE entity_edge(subject_id INT,property_id INT,target_id INT,best_rank INT);CREATE INDEX incoming ON entity_edge(target_id,property_id,subject_id);CREATE INDEX outgoing ON entity_edge(subject_id,property_id,target_id);INSERT INTO entity_edge VALUES(99,800,1,1),(1,106,98,1),(100,800,1,1);')
            scope=[{'source_id':'s','nodes':[{'id':'Q1'}]}]
            report=mission_support.human_context(db,[{'phase':'FOUNDATION','qids':['Q99','Q98']}],scope)
            self.assertEqual(report['sources']['s']['people'],['Q98','Q99']);self.assertEqual(len(report['sources']['s']['relations']),2);self.assertEqual(scope[0]['nodes'],[{'id':'Q1'}])
            self.assertEqual(mission_support.human_context(db,[],scope)['state'],'NO_FOUNDATION_BATCH')
            db.executescript('DROP INDEX incoming;DROP INDEX outgoing;')
            self.assertTrue(mission_support.human_context(db,[{'phase':'FOUNDATION','qids':['Q99']}],scope)['sources']['s']['index_route_unavailable'])
    def test_actual_enr_sdk_and_context(self):
        g=self.folder/'candidate/topics/test/graph.json';p.write(g,{'properties':{'KP1':{}}});self.r['topic_slugs']=['test'];self.r['files'][g.relative_to(self.folder).as_posix()]=p.digest(g);p.write(self.folder/'receipt.json',self.r);self.rs=p.receipts(self.root)
        idx=self.root/'idx.sqlite';db=sqlite3.connect(idx);db.executescript("CREATE TABLE entity(id,wid,label_en,label_fr);INSERT INTO entity VALUES(1,'Q1','One','Un'),(2,'Q2','Two','Deux'),(1000000001,'P1','Test','Test');");db.commit();db.close()
        def connect(path):
            db=sqlite3.connect(path);db.row_factory=sqlite3.Row;return db
        sa=SimpleNamespace(ro=connect,db=SimpleNamespace(connect=connect))
        path=documentary.export(self.root,self.rs,{'wiki':idx,'index':idx},sa,'one',0,1);m,fs=sdk.read_pack(path)
        self.assertIn('encyk_v9/sdk.py',fs);self.assertEqual(codec.loads(fs['human_mesh.json'])['state'],'NO_FOUNDATION_BATCH');self.assertEqual({n['id'] for n in m['source_scope'][0]['nodes']},{'Q1','Q2'})
    def calibration(self):
        d=p.load(self.folder/'documentary-sources.json');base=d['documents'][0]
        for page in (11,12):d['documents'].append({**base,'page_id':page})
        p.write(self.folder/'documentary-sources.json',d);self.r['files']['documentary-sources.json']=p.digest(self.folder/'documentary-sources.json');p.write(self.folder/'receipt.json',self.r);self.rs=p.receipts(self.root)
        idx=self.root/'idx.sqlite';c=sqlite3.connect(idx);c.executescript("CREATE TABLE meta(key,value);INSERT INTO meta VALUES('complete','1');CREATE TABLE entity_edge(subject_id INT,property_id INT,target_id INT);INSERT INTO entity_edge VALUES(1,31,3),(2,31,4);");c.commit();c.close();rule=self.root/'rules.json';p.write(rule,[{'batch_id':'one','anchor':'Q1','p31':['Q3'],'reason':'fixture','witnesses':['wiki-en:10:20','wiki-en:11:20','wiki-en:12:20']}]);return idx,rule
    def test_noise_lifecycle_campaign_pins(self):
        idx,rule=self.calibration();c=nl.calibration(self.root,self.rs,'one',idx,rule);self.assertEqual(c['review_noise'],2);self.assertEqual(nl.status(self.root,'one')['state'],'INACTIVE');nl.activate(self.root,self.rs,'one',c['calibration_sha256'],'approved')
        campaign.create(self.root,self.rs,'first','one');st=campaign.advance(self.root,self.rs,'first');m,fs=sdk.read_pack(st['mission']);self.assertEqual(len(m['candidates']),3);self.assertIn('noise-preview.json',fs)
        nl.deactivate(self.root,'one','review complete');self.assertEqual(nl.status(self.root,'one')['state'],'INACTIVE');campaign.create(self.root,self.rs,'first','one');campaign.create(self.root,self.rs,'second','one');st=campaign.advance(self.root,self.rs,'second');self.assertNotIn('noise-preview.json',sdk.read_pack(st['mission'])[1]);self.assertEqual(len(list((self.root/'noise-profiles/one/events').glob('*.json'))),2)
    def test_noise_stale_calibration(self):
        idx,rule=self.calibration();c=nl.calibration(self.root,self.rs,'one',idx,rule);st=idx.stat();os.utime(idx,ns=(st.st_atime_ns,st.st_mtime_ns+1000000000))
        with self.assertRaisesRegex(ValueError,'stale'):nl.activate(self.root,self.rs,'one',c['calibration_sha256'],'approved')
    def test_no_gain_guard_and_override(self):
        for cid,parent in [('first',None),('second','first'),('third','second')]:
            campaign.create(self.root,self.rs,cid,'one',followup=parent);st=campaign.advance(self.root,self.rs,cid);m,fs=sdk.read_pack(st['mission']);ret=self.root/'ret.zip';ret.write_bytes(sdk.build(m,fs,{'decisions':[]}));sel.ingest(self.root,self.rs,st['mission'],ret)
        with self.assertRaisesRegex(ValueError,'without observed gain'):campaign.create(self.root,self.rs,'fourth','one',followup='third')
        r=campaign.create(self.root,self.rs,'fourth','one',followup='third',override_reason='Explicit new research method');self.assertEqual(r['state'],'PREPARE_SEL')
        self.assertEqual(p.load(campaign.location(self.root,'fourth'))['override_reason'],'Explicit new research method')
    def test_refill_candidates_and_exact_plan(self):
        self.r['dossier_definitions']={'concept1':'a'*64};p.write(self.folder/'receipt.json',self.r);self.rs=p.receipts(self.root)
        ctx={'format':'encyk.v10.sel-discovery-context/1','batch_id':'one','batch_receipt_sha256':p.digest(self.folder/'receipt.json'),'dossier_id':'concept1','definition_sha256':'a'*64,'matched':{},'unacquired_leads':[{'coordinate':{'qid':q},'routes':[],'title':str(q)} for q in ('Q1','Q9',None)],'publication_authorized':False}
        with patch('encyk_v10.discovery_context.build',return_value=ctx):campaign.create(self.root,self.rs,'first','one',discovery_campaign='branch',dossier='concept1')
        d={'review_status':'REVIEWED_FOR_PRIVATE_ACQUISITION'};topic={'slug':'unesco-concept1','seeds':['Q1'],'archetype_id':'ARK-01','routes':[],'source_evidence':{'encyk_dossier_id':'concept1','encyk_definition_sha256':'a'*64}}
        with patch('encyk_v10.mesh.definition',return_value=(d,'a'*64)),patch('encyk_v10.mesh.plan',return_value=({'topics':[topic]},{})):
            x=refill.candidates(self.root,self.rs,'first');self.assertEqual(set(x['candidates']),{'Q9'});self.assertEqual(len(x['unresolved']),1);self.assertEqual(len(x['already_acquired']),1)
            with self.assertRaises(ValueError):refill.plan(self.root,self.rs,'first',['Q8'])
            plan,k=refill.plan(self.root,self.rs,'first',['Q9']);self.assertEqual(k,'concept1');self.assertEqual(plan['topics'][0]['seeds'],['Q9']);self.assertEqual(plan['topics'][0]['archetype_id'],'ARK-01')
        with patch('encyk_v10.mesh.definition',return_value=(d,'c'*64)):
            with self.assertRaises(ValueError):refill.candidates(self.root,self.rs,'first')
    def test_audit_measurements_and_zip(self):
        for j,t in [('a',1),('b',5),('c',None)]:
            folder=self.root/'station/jobs'/j;p.write(folder/'action.json',{'action':'test','created_at':'2026-12-05T00:00:00+00:00'});p.write(folder/'exit.json',{'exit_code':0,**({'elapsed_seconds':t,'started_at':'2026-12-05T00:00:02+00:00'} if t is not None else {})})
        report=maturation.audit(self.root);m=report['operational_metrics'];self.assertEqual(m['job_duration'],{'measured_count':2,'median_seconds':3.0,'p95_seconds':5});self.assertEqual(m['job_wait']['measured_count'],2)
        out=self.root/'audit.zip';audit_operations.export(self.root,out,report);files=codec.unpack(out.read_bytes());manifest=codec.loads(files['manifest.json']);self.assertEqual(manifest['files']['smartaudit.json'],codec.sha(files['smartaudit.json']));self.assertEqual(set(files),{'manifest.json','smartaudit.json','LISEZ_MOI.md'})
    def test_station_commands(self):
        c=station.Controller(self.root);folder=self.root/'job';self.assertEqual(c.command({'action':'noise-status','batch':'one'},folder)[0],'noise-status');self.assertEqual(c.command({'action':'refill-review','campaign':'first'},folder)[0],'refill-review');self.assertIn('--override-reason=reason',c.command({'action':'campaign-create','campaign':'second','batch':'one','followup':'first','override_reason':'reason'},folder));self.assertEqual(c.command({'action':'smartaudit-export'},folder)[0],'smartaudit-export')

if __name__=='__main__':unittest.main()
