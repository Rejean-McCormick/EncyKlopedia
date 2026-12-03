"""Additional regression and native capability acceptance tests."""
import unittest, sqlite3, json, subprocess, sys
from pathlib import Path
from contextlib import closing
from test_v9 import V9 as Fixture
from encyk_v9.store import *
from encyk_v9.codec import *
from encyk_v9 import quality,mesh,noise,library,projections,services
from encyk_v9.admin import audit,backup
from encyk_v9.sdk import read_pack,build
from encyk_v9.references import References,seed_humans
# Reuse fixture without inheriting its test methods.
class Extended(unittest.TestCase):
    setUp=Fixture.setUp;add=Fixture.add;activate=Fixture.activate;prep=Fixture.prep;envelope=Fixture.envelope;send=Fixture.send;fact=Fixture.fact;enr=Fixture.enr
    def test_context_identity_refused(self):
        j=self.enr();f=self.fact(j);f['context']={'nested':[{'type':'entity','value':'node:invented'}]};r=self.send(self.envelope(j,facts=[f],coverage={}));self.assertEqual(r['invalid'],1);self.assertEqual(r['accepted'],0)
    def test_foreign_source_prevents_completion(self):
        j=self.enr();f=self.fact(j);bad={**f,'source_id':'source:unknown'};r=self.send(self.envelope(j,facts=[f,bad],coverage={f['source_id']:{'state':'processed'}}));self.assertEqual(r['invalid'],1)
        with self.e.connection(True) as c:self.assertEqual(c.execute('SELECT state FROM coverage').fetchone()[0],'incomplete')
    def test_invented_route_refused(self):
        cid=self.add();self.activate();j=self.prep()['mission'];r=self.send(self.envelope(j,decisions=[{'candidate_id':cid,'route_id':'route:invented','decision':'SELECT','reason':'x'}]));self.assertEqual(r['invalid'],1)
        with self.e.connection(True) as c:self.assertEqual(c.execute('SELECT state FROM candidates').fetchone()[0],'PENDING')
    def test_missing_reservation_audit(self):
        self.add();self.activate();j=self.prep()['mission']
        with self.e.connection() as c,tx(c):c.execute('DELETE FROM reservations WHERE mission=?',(j,))
        self.assertTrue(any(x.get('code')=='RESERVATION_MISSING' for x in audit(self.e,True)['anomalies']))
    def test_statement_identity(self):
        j=self.enr();f=self.fact(j);r=self.send(self.envelope(j,facts=[f,{**f,'statement':'Different wording'}],coverage={}));self.assertEqual(r['new_claims'],2)
    def test_temporal_spatial(self):
        j=self.enr();f=self.fact(j);m,_=read_pack(self.e.path(j));nid=m['source_scope'][0]['nodes'][0]['id'];f['context']={'time':{'start':'1900','end':None,'precision':'decade','calendar':'gregorian','uncertainty':'approximate','original':'vers 1900'},'places':[{'node_id':nid,'role':'historical place'}]};self.assertEqual(self.send(self.envelope(j,facts=[f],coverage={}))['accepted'],1);t=mesh.timeline(self.e,f['subject_id'])[0];self.assertEqual(t['uncertainty'],'approximate');self.assertIsNone(t['end']);self.assertEqual(mesh.geography(self.e,f['subject_id'])[0]['node'],nid)
    def test_seeded_mesh_expansion(self):
        with self.e.connection(True) as c:anchor=c.execute("SELECT concept,qid FROM mappings WHERE branch=? AND status='SINGLE_P3916_CANDIDATE' LIMIT 1",(self.b,)).fetchone()
        with closing(sqlite3.connect(self.cfg['wikidata'])) as w,w:w.execute('INSERT INTO entity_edge VALUES (42,101,?)',(int(anchor['qid'][1:]),))
        with self.e.connection() as c:seed_humans(c,self.cfg['wikidata'],['Q42'])
        with self.e.connection() as c,References(self.cfg) as ref:r=ref.expand_mesh(c,self.b,10);self.assertGreater(r['routes'],0);self.assertEqual(ref.expand_mesh(c,self.b,10)['examined'],0)
        with self.e.connection(True) as c:self.assertGreater(c.execute("SELECT count(*) FROM routes WHERE origin='MESH'").fetchone()[0],0);self.assertEqual(counts(c)['claims'],0)
    def test_route_alternative_decisions(self):
        cid=self.add();self.activate()
        with self.e.connection() as c,tx(c):candidate(c,self.b,self.con,'enwiki:1','11','Education','Q59157','TITLE','education','')
        j=self.prep()['mission'];m,_=read_pack(self.e.path(j));rs=m['candidates'][0]['route_ids'];self.assertEqual(len(rs),2);r=self.send(self.envelope(j,decisions=[{'candidate_id':cid,'route_id':rs[0],'decision':'REJECT','reason':'x'},{'candidate_id':cid,'route_id':rs[1],'decision':'SELECT','reason':'y'}]));self.assertEqual(r['accepted'],2)
        with self.e.connection(True) as c:self.assertEqual(c.execute('SELECT state FROM candidates').fetchone()[0],'SELECTED');self.assertEqual(c.execute('SELECT count(*) FROM route_decisions').fetchone()[0],2)
    def test_park_resume_import(self):
        j=self.enr();h=sha(self.e.pack_bytes(j));self.e.sent(j);self.e.suspend(self.b,'test');s=self.e.state();self.assertIsNone(s['lanes'][0]['job']);self.assertEqual(s['counts']['reservations'],1);self.assertEqual(self.e.refill(),[]);self.e.resume(self.b);self.assertEqual(self.e.state()['lanes'][0]['job']['id'],j);self.assertEqual(sha(self.e.pack_bytes(j)),h);self.e.suspend(self.b,'test2');self.send(self.envelope(j,facts=[self.fact(j)],coverage={}));self.assertEqual(self.e.state()['parked'],[]);self.assertEqual(self.e.state()['counts']['reservations'],0)
    def test_grouped_transport(self):
        self.add();self.activate();j=self.prep()['mission'];raw=self.e.pack_bytes(j);f=unpack(self.e.grouped([j]));self.assertEqual(f[j+'.zip'],raw);self.assertEqual(self.e.state()['lanes'][0]['job']['status'],'READY')
    def test_repair_sdk_roundtrip(self):
        j=self.enr();f=self.fact(j);bad={**f,'quote':'unfound quote'};r=self.send(self.envelope(j,facts=[bad],coverage={}));self.assertEqual(r['invalid'],1);req=quality.repair_pack(self.e,j,[0]);p=self.e.root/'repairs'/(req['request_id']+'.zip');m,fs=read_pack(p)
        raw=build(m,fs,{'corrections':[{'ordinal':0,'fact':f}]});r=quality.repair_import(self.e,raw);self.assertEqual(r['accepted'],1);self.assertEqual(quality.repair_import(self.e,raw),r);self.assertEqual(quality.issues(self.e,j)[0]['status'],'RESOLVED');self.assertEqual(self.e.state()['counts']['issues'],1);self.assertEqual(self.e.state()['counts']['claims'],1)
        d=loads(unpack(raw)['repair-return.json']);d['corrections'][0]['fact']['statement']='Changed';self.assertRaisesRegex(ValueError,'REPAIR_CONFLICT',quality.repair_import,self.e,pack({'repair-return.json':dumps(d)}))
    def test_repair_reject_scope(self):
        j=self.enr();f=self.fact(j);self.send(self.envelope(j,facts=[{**f,'quote':'unfound quote'}],coverage={}));req=quality.repair_pack(self.e,j,[0]);m,fs=read_pack(self.e.root/'repairs'/(req['request_id']+'.zip'));self.assertRaises(ValueError,build,m,fs,{'corrections':[{'ordinal':99,'fact':f}]});self.assertEqual(self.e.state()['counts']['claims'],0)
    def test_quality_review_history_demo(self):
        rows=quality.maturity(self.e,self.b);self.assertEqual(rows[0]['axes']['reliability']['status'],'N/D');self.assertEqual(len(rows[0]['axes']),6);quality.record_maturity(self.e,self.b);quality.record_maturity(self.e,self.b);self.assertEqual(len(quality.history_csv(self.e).splitlines()),7)
        d={'format':'encyk.v9.review/1','generation_id':self.e.state()['generation_id'],'branch':self.b,'material_hash':rows[0]['material_hash'],'author':'fixture','method':'test','limits':'synthetic'};self.assertEqual(quality.review(self.e,d)['status'],'CURRENT');self.assertEqual(quality.review(self.e,d)['status'],'CURRENT');quality.demo(self.e,self.b,{k:True for k in ('parcours','preuves','transparence','technique')},'fixture','test');j=self.enr();self.send(self.envelope(j,facts=[self.fact(j)],coverage={}));self.assertEqual(services.read(self.e,'reviews',{})[0]['status'],'OBSOLETE');self.assertEqual(services.read(self.e,'demos',{})[0]['status'],'OBSOLETE')
    def test_counter_analysis_export(self):
        j=self.enr();self.send(self.envelope(j,facts=[self.fact(j)],coverage={}));f=unpack(quality.counter_pack(self.e,j));m=loads(f['material.json']);self.assertEqual(sha(f['mission.zip']),m['pack_sha256']);self.assertEqual(loads(f['rendement.json'])['distinct_claims'],1);self.assertEqual(self.e.state()['counts']['claims'],1)
    def test_noise_subclass_batch(self):
        with closing(sqlite3.connect(self.cfg['wikidata'])) as w,w:w.execute('INSERT INTO entity_edge VALUES (5,279,99)')
        with self.e.connection() as c,tx(c):ids=[candidate(c,self.b,self.con,'enwiki:'+str(i),'1','Synthetic','Q42','TITLE','test','') for i in range(100,104)]
        spec={'branch':self.b,'concept':self.con,'origin':'TITLE','anchor':'test','path':'','p31':['Q99'],'include_subclasses':True,'reason':'fixture','witnesses':ids[:3]};sim=noise.simulate(self.e,spec);self.assertEqual(sim['new_filtered'],4);self.assertEqual(noise.activate(self.e,sim['simulation_id'])['filtered'],4);b=noise.calibration_batch(self.e,[self.b,'unknown']);self.assertEqual([x['status'] for x in b['results']],['DONE','ERROR']);self.assertIn(self.b+'.json',unpack(services.artifact(self.e,b['batch_id'])))
    def test_noise_renew_ready_only(self):
        self.add();self.activate();j=self.prep()['mission'];self.e.sent(j);preview=noise.renew_ready(self.e,self.b);self.assertEqual(preview['sent_preserved'],1);r=noise.renew_ready(self.e,self.b,True,preview['preview_hash']);self.assertEqual(r['cancelled'],[]);self.assertEqual(self.e.state()['lanes'][0]['job']['status'],'SENT')
    def test_library_compile_stable(self):
        a=library.compile_library(self.e);b=library.compile_library(self.e);self.assertEqual(a,b);self.assertEqual(sha(library.current(self.e)),a['sha256']);self.assertRaises(FileNotFoundError,library.compile_library,self.e,self.p/'missing');self.assertEqual(sha(library.current(self.e)),a['sha256'])
    def test_private_projection_federation(self):
        j=self.enr();f=self.fact(j);self.send(self.envelope(j,facts=[f,{**f,'facets':[[self.b2,self.con2]]}],coverage={}));d=loads(unpack(projections.export(self.e,'Konstellation',self.b))['projection.json']);self.assertEqual(len(d['claims']),1);self.assertEqual(len(d['claims'][0]['facets']),2);self.assertFalse(d['publication_authorized']);self.assertEqual(d['claims'][0]['status'],'DRAFT');r=projections.federation([self.db,self.db,self.p/'missing']);self.assertEqual([x['status'] for x in r['islands']],['READ_ONLY','CONFLICT','UNAVAILABLE']);self.assertIsNone(r['selected_authority'])
    def test_full_backup_artifact(self):
        j=self.enr();p=Path(backup(self.e,self.p/'backup'));m=loads((p/'manifest.json').read_bytes());self.assertEqual(m['files']['packs/'+j+'.zip'],sha(self.e.pack_bytes(j)));self.assertEqual(sha((p/'packs'/(j+'.zip')).read_bytes()),m['files']['packs/'+j+'.zip'])
    def test_reference_unavailable(self):
        self.e.config['wikidata_dump']=str(self.p/'absent');self.assertFalse(mesh.full_reference(self.e,'Q42')['complete'])
    def test_discovery_pause_and_wrong_scope(self):
        services.command(self.e,'discovery-pause',{'branch':self.b,'paused':True});self.assertEqual(self.e.discovery(self.b)['status'],'PAUSED');self.add();self.e.configure('DEDICATED',assignments=[self.b2]+[None]*9)
        with self.assertRaisesRegex(ValueError,'Poste hors affectation'):self.prep()
    def test_no_hidden_focus_684(self):
        with self.e.connection() as c,tx(c):
            cs=[x[0] for x in c.execute('SELECT concept FROM facets WHERE branch=?',(self.b,))];self.assertGreater(len(cs),6)
            for i in range(684):candidate(c,self.b,cs[i%len(cs)],'enwiki:'+str(i+100),'1','Synthetic',None,'TITLE','fixture','')
            rows=self.e.stock(c,self.b,'PENDING',1000);self.assertEqual(len(rows),684);self.assertEqual(len(self.e.stock(c,self.b,'PENDING',300)),300)
    def test_different_proof_same_claim(self):
        j=self.enr();f=self.fact(j);self.send(self.envelope(j,facts=[f],coverage={}));self.add(state='SELECTED');j2=self.prep()['mission'];self.send(self.envelope(j2,facts=[{**f,'quote':'Education comparative connects schools','start_offset':0}],coverage={}));s=self.e.state()['counts'];self.assertEqual(s['claims'],1);self.assertEqual(s['evidence'],2)
    def test_source_revision_conflict(self):
        with self.e.connection() as c,tx(c):
            n=node(c,'fixture:1','X');source(c,'fixture:1','1','X','first',n)
            with self.assertRaises(ValueError):source(c,'fixture:1','1','X','other',n)
    def test_no_implicit_canonical(self):
        j=self.enr();f=self.fact(j);d=self.envelope(j,facts=[f],coverage={});d['publication_authorized']=True
        with self.assertRaises(ValueError):self.send(d)
        self.assertEqual(self.e.state()['counts']['claims'],0)
    def test_batch_incomplete_and_duplicate(self):
        j=self.enr();raw=pack({'return.json':dumps(self.envelope(j,facts=[self.fact(j)],coverage={}))});bid=self.e.new_batch(3)['batch_id'];self.e.batch_item(bid,0,raw);self.e.batch_item(bid,1,raw);self.assertEqual(self.e.drain(),[]);self.assertRaisesRegex(ValueError,'BATCH_ITEM_CONFLICT',self.e.batch_item,bid,0,b'wrong');self.assertRaisesRegex(ValueError,'BATCH_INCOMPLETE',self.e.seal_batch,bid);self.e.seal_batch(bid,allow_incomplete=True);self.assertEqual(len(self.e.drain()),1);s=self.e.batch_status(bid)[0];self.assertEqual(s['distinct_files'],1);self.assertEqual(s['terminal'],2);self.assertFalse(s['all_processed']);self.e.start_session();self.assertEqual(self.e.batch_status(bid)[0],s)
    def test_complement_guard(self):
        j=self.enr();f=self.fact(j);self.send(self.envelope(j,facts=[f],coverage={}));cid=self.add(state='SELECTED')
        for i in range(2):
            j=self.prep()['mission'];self.send(self.envelope(j,facts=[f],coverage={}));
            if i==0:self.e.retry(cid,'SELECTED')
        with self.assertRaisesRegex(ValueError,'COMPLEMENT_ZERO_GAIN'):self.e.retry(cid,'SELECTED')
        self.e.retry(cid,'SELECTED',True);self.assertEqual(self.e.state()['counts']['claims'],1)
    def test_scoped_audit_manifest(self):
        from encyk_v9.admin import audit_zip
        files=unpack(audit_zip(self.e,True,self.b));m=loads(files['manifest.json']);self.assertEqual(m['scope'],self.b);self.assertEqual(len(loads(files['audit.json'])['branches']),1);self.assertTrue(all(sha(files[k])==v for k,v in m['files'].items()));self.assertIn('human_mesh.json',files);self.assertIn('concepts.csv',files);self.assertNotIn('sources',files)
    def test_deep_evidence_corruption(self):
        j=self.enr();self.send(self.envelope(j,facts=[self.fact(j)],coverage={}));
        with self.e.connection() as c,tx(c):c.execute('UPDATE evidence SET offset=999')
        self.assertTrue(any(x.get('code')=='EVIDENCE_LOCATOR' for x in audit(self.e,True)['anomalies']))
del Fixture
if __name__=='__main__':unittest.main()
