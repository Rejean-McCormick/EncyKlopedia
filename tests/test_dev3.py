"""DEV.3 acceptance: real regression cases, local only, no fabricated Windows validation."""
import unittest, sqlite3, io, zipfile, warnings, subprocess, sys, os, errno, csv, threading, time
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from test_v9 import V9 as Fixture
from encyk_v9.store import *
from encyk_v9.codec import *
from encyk_v9 import quality,services,noise,library
from encyk_v9.engine import Engine
from encyk_v9.health import WriteLocked
from encyk_v9.admin import audit,audit_zip,backup,verify_backup,explorer,person,proof
from encyk_v9.references import References,seed_humans
from encyk_v9.sdk import read_pack
class Dev3(unittest.TestCase):
    setUp=Fixture.setUp;add=Fixture.add;activate=Fixture.activate;prep=Fixture.prep;envelope=Fixture.envelope;send=Fixture.send;fact=Fixture.fact;enr=Fixture.enr
    def synthetic(self,branch,page,words=5,revision='1',state='SELECTED',body=None,nid=None):
        with self.e.connection() as c,tx(c):
            co=c.execute('SELECT concept FROM facets WHERE branch=? ORDER BY concept',(branch,)).fetchone()[0];n=nid or node(c,'fixture:'+page,page);sid=source(c,page,revision,page,body if body is not None else 'word '*words,n);cid=candidate(c,branch,co,page,revision,page,None,'DIRECT','','');c.execute('UPDATE candidates SET state=?,source=? WHERE id=?',(state,sid,cid));return cid,sid,n,co
    def prepare(self,lane=1,branch=None):
        with self.e.connection() as c,References(self.cfg) as ref:return self.e.prepare(c,ref,lane,branch or self.b)
    def test_foreign_and_corrupt_registry(self):
        p=self.p/'foreign.sqlite';sqlite3.connect(p).close();e=Engine(p,self.cfg)
        with self.assertRaises(sqlite3.Error):e.start_session()
        self.assertEqual(p.stat().st_size,0)
        bad=self.p/'corrupt.sqlite';bad.write_bytes(b'not a database'*100);before=bad.read_bytes();e=Engine(bad,self.cfg)
        with self.assertRaises(sqlite3.Error):e.start_session()
        self.assertEqual(bad.read_bytes(),before);self.assertTrue(e.guard.status()['locked']);self.assertTrue(Engine(bad,self.cfg).guard.status()['locked'])
        with self.assertRaises(WriteLocked):e.pause()
    def test_write_guard_disk_full_and_unlock(self):
        gen=self.e.state()['generation_id'];before=self.e.state()['counts']
        with patch('encyk_v9.engine.atomic',side_effect=OSError(errno.ENOSPC,'synthetic disk full')):
            with self.assertRaises(OSError):self.e.deposit(b'abc')
        self.assertTrue(self.e.guard.status()['locked']);other=Engine(self.db,self.cfg)
        with self.assertRaises(WriteLocked):other.pause()
        self.assertEqual(other.state()['counts'],before)
        with self.assertRaises(ValueError):other.guard.release(other,'wrong')
        self.assertFalse(other.guard.release(other,gen)['locked']);other.pause()
        self.assertFalse(Engine(self.db,self.cfg).guard.status()['locked'])
    def test_guard_refuses_anomalous_unlock(self):
        j=self.enr();gen=self.e.state()['generation_id']
        with self.e.connection() as c,tx(c):c.execute('DELETE FROM reservations WHERE mission=?',(j,))
        self.e.guard.trip('fixture')
        with self.assertRaises(WriteLocked):self.e.guard.release(self.e,gen)
        self.assertTrue(self.e.guard.status()['locked'])
    def test_verify_backup_corruption(self):
        j=self.enr();self.send(self.envelope(j,facts=[self.fact(j)],coverage={}));dest=backup(self.e,self.p/'backup');self.assertEqual(verify_backup(dest)['status'],'VERIFIED');Path(dest,'packs',j+'.zip').write_bytes(b'bad')
        with self.assertRaises(ValueError):verify_backup(dest)
    def test_two_revisions_one_claim_two_proofs(self):
        a,s,n,co=self.synthetic(self.b,'fixture:page',body='Alpha evidence.');self.activate();j=self.prepare()['mission'];f={'source_id':s,'subject_id':n,'predicate':'describes','object':{'type':'text','value':'Alpha'},'statement':'Alpha evidence.','context':{},'facets':[[self.b,co]],'quote':'Alpha evidence.','start_offset':0};self.send(self.envelope(j,facts=[f],coverage={s:{'state':'processed'}}))
        a,s2,_,_=self.synthetic(self.b,'fixture:page',revision='2',body='Alpha evidence. Additional.',nid=n);j2=self.prepare()['mission'];self.send(self.envelope(j2,facts=[{**f,'source_id':s2}],coverage={s2:{'state':'processed'}}));s=self.e.state()['counts'];self.assertEqual((s['claims'],s['evidence'],s['occurrences']),(1,2,2))
    def test_incompatible_assertions_remain_private(self):
        j=self.enr();f=self.fact(j);f1={**f,'predicate':'is_equal','object':{'type':'boolean','value':True}};f2={**f1,'object':{'type':'boolean','value':False}};r=self.send(self.envelope(j,facts=[f1,f2],coverage={}));self.assertEqual(r['new_claims'],2);self.assertEqual(self.e.state()['counts']['evidence'],2)
    def test_same_page_different_revision_reserved(self):
        self.synthetic(self.b,'fixture:page');self.synthetic(self.b2,'fixture:page',revision='2');self.e.configure('DEDICATED',assignments=[self.b,self.b2]+[None]*8);self.assertIsNotNone(self.prepare());self.assertIsNone(self.prepare(2,self.b2));self.assertEqual(self.e.state()['counts']['reservations'],1)
    def test_bad_hash_and_wrong_job_no_mutation(self):
        j=self.enr();d=self.envelope(j,facts=[self.fact(j)],coverage={});before=self.e.state()['counts']
        for change in ({'manifest_sha256':'0'*64},{'mission_id':'ENR-'+'0'*32},{'kind':'SEL'}):
            with self.assertRaises(ValueError):self.send({**d,**change})
            self.assertEqual(self.e.state()['counts'],before)
    def test_ambiguous_locator_and_boolean_type(self):
        cid,s,n,co=self.synthetic(self.b,'fixture:amb',body='Repeated quote. Repeated quote.');self.activate();j=self.prepare()['mission'];f={'source_id':s,'subject_id':n,'predicate':'describes','object':{'type':'text','value':'Repeat'},'statement':'Repeated quote.','context':{},'facets':[[self.b,co]],'quote':'Repeated quote.','start_offset':999};bad={**f,'start_offset':0,'object':{'type':'boolean','value':1}};r=self.send(self.envelope(j,facts=[f,bad],coverage={}));self.assertEqual(r['invalid'],2);self.assertEqual(r['accepted'],0);self.assertEqual({i['code'] for i in quality.issues(self.e,j)},{'QUOTE_AMBIGUOUS','BOOLEAN'})
    def test_zip_duplicate_and_expansion_limit(self):
        b=io.BytesIO()
        with warnings.catch_warnings():
            warnings.simplefilter('ignore');
            with zipfile.ZipFile(b,'w') as z:z.writestr('return.json','{}');z.writestr('return.json','{}')
        with self.assertRaises(ValueError):unpack(b.getvalue())
        raw=pack({'a':'x'*20000})
        with self.assertRaisesRegex(ValueError,'Décompression'):unpack(raw,limit=1000)
    def test_oversized_article_alone(self):
        self.synthetic(self.b,'fixture:big',words=81000);self.activate();j=self.prepare();self.assertEqual((j['count'],j['words']),(1,81000))
    def test_sixty_article_limit(self):
        for i in range(61):self.synthetic(self.b,'fixture:'+str(i),words=10)
        self.activate();j=self.prepare();self.assertEqual(j['count'],60);self.assertEqual(j['words'],600)
    def test_sel_300_and_short_reason(self):
        for i in range(301):self.synthetic(self.b,'fixture:'+str(i),state='PENDING')
        self.activate();j=self.prepare();self.assertEqual(j['count'],300);self.assertIsNone(j['short_lot_reason']);m,_=read_pack(self.e.path(j['mission']));self.send(self.envelope(j['mission'],decisions=[{'candidate_id':x['candidate_id'],'decision':'REJECT','reason':'fixture'} for x in m['candidates']]));j2=self.prepare();self.assertEqual(j2['count'],1);self.assertEqual(j2['short_lot_reason'],'STOCK_OR_SOURCE_LIMIT')
    def test_concentrated_ten_real_packs(self):
        # 60 small articles per ENR: 10*60 pages; all prepared on same branch.
        for i in range(600):self.synthetic(self.b,'fixture:'+str(i),words=1)
        self.e.configure('CONCENTRATED',concentrated=self.b);jobs=[self.prepare(i) for i in range(1,11)];self.assertTrue(all(j and j['count']==60 for j in jobs));self.assertEqual(len({j['mission'] for j in jobs}),10);self.assertTrue(all(l['job']['branch']==self.b for l in self.e.state()['lanes']));self.assertEqual(self.e.state()['counts']['reservations'],600)
    def test_dedicated_ten_out_of_order(self):
        for i,b in enumerate(PRESET):self.synthetic(b,'fixture:'+str(i),state='PENDING')
        self.e.configure('DEDICATED',assignments=PRESET);jobs=[self.prepare(i,b) for i,b in enumerate(PRESET,1)]
        for i in [3,9,0,7,2,6,5,1,4,8]:
            j=jobs[i]['mission'];m,_=read_pack(self.e.path(j));self.send(self.envelope(j,decisions=[{'candidate_id':m['candidates'][0]['candidate_id'],'decision':'SELECT','reason':'fixture'}]));new=self.prepare(i+1,PRESET[i]);self.assertEqual(new['kind'],'ENR')
        self.assertEqual([l['job']['branch'] for l in self.e.state()['lanes']],PRESET)
    def test_explicit_sent_cancel_and_late_return(self):
        j=self.enr();raw=self.e.pack_bytes(j);d=self.envelope(j,facts=[self.fact(j)],coverage={});self.e.sent(j)
        with self.assertRaises(ValueError):self.e.cancel(j,'test')
        self.e.cancel(j,'test explicit',True);self.assertEqual(self.e.pack_bytes(j),raw);self.assertEqual(self.e.state()['counts']['reservations'],0)
        with self.assertRaises(ValueError):self.send(d)
        self.assertEqual(self.e.state()['counts']['claims'],0)
    def test_admissibility_explains_reservation_and_missing_index(self):
        self.add();self.add(self.b2);self.activate();self.prep();r=services.read(self.e,'stock',{'branch':self.b2});self.assertEqual(r['reserved']['PENDING'],1);self.assertEqual(r['admissible'].get('PENDING',0),0);self.assertTrue(r['all_concepts']);self.e.configure('DEDICATED',assignments=[None,self.b2]+[None]*8);self.e.config['wiki']=str(self.p/'missing');self.e.cancel(self.e.state()['lanes'][0]['job']['id'],'test')
        self.e.refill();self.assertIn('Indisponibilité',self.e.state()['lanes'][1]['reason'])
    def test_idle_refill_no_loop_unassigned_exhausted(self):
        self.e.configure('DEDICATED',assignments=[None]*10);self.assertFalse(self.e.idle_refill_needed());self.activate();self.assertTrue(self.e.idle_refill_needed())
        with self.e.connection() as c,tx(c):c.execute("UPDATE lanes SET reason='DISCOVERY_EXHAUSTED'")
        self.assertFalse(self.e.idle_refill_needed());self.add();self.assertTrue(self.e.idle_refill_needed())
    def test_pagination_inverse_proof(self):
        j=self.enr();f=self.fact(j);m,_=read_pack(self.e.path(j));n=[x['id'] for x in m['source_scope'][0]['nodes'] if x['id']!=f['subject_id']][0];self.send(self.envelope(j,facts=[{**f,'object':{'type':'entity','value':n}}, {**f,'predicate':'also_describes','object':{'type':'entity','value':n}}],coverage={}));r=person(self.e,n,1);self.assertEqual(r['claims'][0]['direction'],'INCOMING');r2=person(self.e,n,1,r['next_cursor']);self.assertNotEqual(r['claims'][0]['id'],r2['claims'][0]['id']);self.assertTrue(proof(self.e,r['claims'][0]['evidence'][0]['id'])['verified']);self.assertEqual(self.e.state()['counts']['claims'],2)
        with self.e.connection() as c:seed_humans(c,self.cfg['wikidata'],['Q42','Q43'])
        r=explorer(self.e,'Research',limit=1,kind='PERSON');r2=explorer(self.e,'Research',limit=1,after=r['next_cursor'],kind='PERSON');self.assertNotEqual(r['nodes'][0]['id'],r2['nodes'][0]['id']);self.assertEqual(r['mesh_people'],2);self.assertEqual(explorer(self.e,'Q42')['nodes'][0]['external'],'wikidata:Q42')
    def test_counter_report_pinned_material(self):
        j=self.enr();f=self.fact(j);self.send(self.envelope(j,facts=[f],coverage={}));m=loads(unpack(quality.counter_pack(self.e,j))['material.json']);d={k:m[k] for k in ('generation_id','mission_id','branch','pack_sha256','material_hash')};d.update(format='encyk.v9.counter-report/1',author='fixture',method='test',limits='synthetic',observations=[{'note':'test'}],canonical_admissions=0,publication_authorized=False);before=self.e.state()['counts'];r=quality.review(self.e,d);self.assertEqual(r['status'],'CURRENT');self.assertEqual(quality.review(self.e,d),r);self.assertEqual(services.read(self.e,'reviews',{})[0]['status'],'CURRENT')
        with self.assertRaises(ValueError):quality.review(self.e,{**d,'pack_sha256':'bad'})
        self.assertEqual(self.e.state()['counts'],before)
    def test_objective_and_demo_export_no_stop(self):
        self.activate();quality.objective(self.e,self.b,1,1,'fixture');self.assertEqual(quality.objective_status(self.e,self.b)['status'],'IN_PROGRESS');self.add(state='SELECTED');j=self.prep()['mission'];self.send(self.envelope(j,facts=[self.fact(j)],coverage={}));self.assertEqual(quality.objective_status(self.e,self.b)['status'],'TARGET_REACHED');self.assertTrue(self.e.state()['active']);quality.demo(self.e,self.b,{k:True for k in ('parcours','preuves','transparence','technique')},'fixture','test');d=loads(unpack(quality.demo_pack(self.e,self.b))['demo.json']);self.assertEqual(d['status'],'REVIEWED');self.assertFalse(d['publication_authorized'])
    def test_issue_export_and_csv_neutralized(self):
        j=self.enr();f=self.fact(j);self.send(self.envelope(j,facts=[{**f,'quote':'not found'}, {**f,'subject_id':'node:invented'}],coverage={}));quality.triage(self.e,j,0,'REVIEWED','=2+2');a=quality.issues(self.e,j,offset=0,limit=1);b=quality.issues(self.e,j,offset=1,limit=1);self.assertNotEqual(a[0]['ordinal'],b[0]['ordinal']);files=unpack(quality.issue_export(self.e,j));rows=list(csv.DictReader(io.StringIO(files['issues.csv'].decode())));self.assertEqual(len(rows),2);self.assertEqual(rows[0]['note'],"'=2+2");self.assertEqual(loads(files['manifest.json'])['files']['issues.csv'],sha(files['issues.csv']))
    def test_noise_mixed_type_and_reserved(self):
        with closing(sqlite3.connect(self.cfg['wikidata'])) as w,w:w.execute('INSERT INTO entity_edge VALUES (43,31,99)')
        with self.e.connection() as c,tx(c):
            cid=candidate(c,self.b,self.con,'enwiki:1','11','Education','Q42','TITLE','test','')
        self.activate();self.prep()
        with self.e.connection() as c,tx(c):
            ids=[candidate(c,self.b,self.con,'enwiki:'+str(i),'1','Synthetic','Q42','TITLE','test','') for i in range(100,104)];mixed=candidate(c,self.b,self.con,'enwiki:200','1','Mixed','Q43','TITLE','test','')
        spec={'branch':self.b,'concept':self.con,'origin':'TITLE','anchor':'test','path':'','p31':['Q5'],'reason':'fixture','witnesses':ids[:3]};sim=noise.simulate(self.e,spec);self.assertEqual(sim['new_filtered'],4);noise.activate(self.e,sim['simulation_id'])
        with self.e.connection(True) as c:self.assertEqual(c.execute('SELECT state FROM candidates WHERE id=?',(mixed,)).fetchone()[0],'PENDING');self.assertEqual(c.execute('SELECT state FROM candidates WHERE id=?',(cid,)).fetchone()[0],'PENDING')
    def test_missing_staging_remains_retryable(self):
        j=self.enr();raw=pack({'return.json':dumps(self.envelope(j,facts=[self.fact(j)],coverage={}))});h=self.e.deposit(raw);p=self.e.root/'staging'/(h+'.zip');p.unlink()
        with self.assertRaises(FileNotFoundError):self.e.drain()
        self.assertEqual(self.e.state()['deposits'][0]['status'],'RECEIVED');atomic(p,raw);self.assertEqual(self.e.drain()[0]['status'],'IMPORTED')
    def test_crash_before_and_after_receipt(self):
        j=self.enr();raw=pack({'return.json':dumps(self.envelope(j,facts=[self.fact(j)],coverage={}))});h=self.e.deposit(raw);path=self.e.root/'staging'/(h+'.zip');cfg=self.p/'cfg.json';cfg.write_text(dumps(self.cfg));root=Path(__file__).resolve().parents[1]
        script='''import os,sys,json
from encyk_v9.engine import Engine
from pathlib import Path
e=Engine(sys.argv[1],json.loads(Path(sys.argv[2]).read_text()))
if sys.argv[4]=='before':
    orig=e.add_claim
    def crash(*a,**k):
        orig(*a,**k);os._exit(73)
    e.add_claim=crash
e.import_return(Path(sys.argv[3]).read_bytes());os._exit(74)
'''
        def run(stage):return subprocess.run([sys.executable,'-c',script,str(self.db),str(cfg),str(path),stage],cwd=root,timeout=15).returncode
        self.assertEqual(run('before'),73);s=self.e.state();self.assertEqual((s['counts']['claims'],s['counts']['receipts'],s['counts']['reservations']),(0,0,1));self.e.start_session();self.assertEqual(run('after'),74);s=self.e.state();self.assertEqual((s['counts']['claims'],s['counts']['receipts'],s['counts']['reservations']),(1,1,0));self.assertEqual(s['deposits'][0]['status'],'RECEIVED');self.e.start_session();self.assertEqual(self.e.drain()[0]['status'],'IMPORTED');self.assertEqual(self.e.state()['counts']['occurrences'],1);self.assertEqual(self.e.refill(),[])
    def test_http_mime_and_scope(self):
        import urllib.request,urllib.error,re
        cfg=self.p/'cfg.json';cfg.write_text(dumps(self.cfg));root=Path(__file__).resolve().parents[1];proc=subprocess.Popen([sys.executable,str(root/'ENCYK_V9.py'),'--db',str(self.db),'--config',str(cfg),'serve','--no-browser'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            url=proc.stdout.readline().strip().split('Station V9 : ')[1];html=urllib.request.urlopen(url,timeout=5).read().decode();tok=re.search(r"const token='([^']+)'",html)[1]
            def req(path,body=None,mime='application/json',method=None):return urllib.request.urlopen(urllib.request.Request(url+path,data=body,method=method,headers={'X-Encyk-Token':tok,'Content-Type':mime}),timeout=8).read()
            for path,body,mime,method,code in [('api/pause',b'{}','text/plain','POST',400),('api/pause',None,'application/json','GET',404),('api/pause',b'{}','application/json','PUT',501),('api/explore?branch=unknown',None,'application/json','GET',400)]:
                with self.assertRaises(urllib.error.HTTPError) as ex:req(path,body,mime,method)
                self.assertEqual(ex.exception.code,code)
            self.assertEqual(loads(req('api/shutdown',b'{}'))['status'],'CLOSING');self.assertEqual(proc.wait(timeout=10),0)
        finally:
            if proc.poll() is None:proc.kill();proc.wait(timeout=5)
            proc.stdout.close();proc.stderr.close()
    def test_reference_compile_explicit_inputs(self):
        import shutil
        path=self.p/'native';path.mkdir();shutil.copy2(Path(__file__).resolve().parents[1]/'references'/'catalogue.json',path/'catalogue.json');f=path/'REFERENCES_NATIVES'/'guide.md';f.parent.mkdir();f.write_text('Native guide',encoding='utf8');spec={'format':'encyk.v9.reference-inputs/1','files':{'REFERENCES_NATIVES/guide.md':sha(f.read_bytes())}};(path/'REFERENCE_INPUTS.json').write_text(dumps(spec));a=library.compile_library(self.e,path);self.assertEqual(library.compile_library(self.e,path),a);self.assertIn('REFERENCES_NATIVES/guide.md',[r['path'] for r in library.search(self.e,'guide')['matches']]);self.assertIn('catalogue.json',unpack(library.current(self.e)));f.write_text('Updated native guide');self.assertRaises(ValueError,library.compile_library,self.e,path);self.assertEqual(sha(library.current(self.e)),a['sha256']);spec['files']['REFERENCES_NATIVES/guide.md']=sha(f.read_bytes());(path/'REFERENCE_INPUTS.json').write_text(dumps(spec));b=library.compile_library(self.e,path);self.assertNotEqual(a['sha256'],b['sha256']);self.assertTrue((self.e.root/'library'/(a['sha256']+'.zip')).is_file())
    def test_ten_return_queue_and_concurrent_audit(self):
        from encyk_v9.server import Station
        for i,b in enumerate(PRESET):self.synthetic(b,'fixture:'+str(i),body='Evidence text for fixture.')
        self.e.configure('DEDICATED',assignments=PRESET);jobs=[self.prepare(i,b) for i,b in enumerate(PRESET,1)];self.e.pause();bid=self.e.new_batch(10)['batch_id']
        for i,j in enumerate(jobs):
            m,_=read_pack(self.e.path(j['mission']));sc=m['source_scope'][0];co=sc['routes'][0]['concept'];f={'source_id':sc['source_id'],'subject_id':sc['primary_node'],'predicate':'describes','object':{'type':'text','value':'fixture'},'statement':'Evidence text for fixture.','context':{},'facets':[[m['branch'],co]],'quote':'Evidence text for fixture.','start_offset':0};raw=pack({'return.json':dumps(self.envelope(j['mission'],facts=[f],coverage={sc['source_id']:{'state':'processed'}}))});self.e.batch_item(bid,i,raw)
        self.e.seal_batch(bid);station=Station(self.e);station.submit('discover',{'branch':self.b});station.submit('returns',{});self.assertEqual(station.q.queue[0][3],'returns');worker=threading.Thread(target=station.run);worker.start();reports=[]
        try:
            while station.q.unfinished_tasks:reports.append(audit(self.e));time.sleep(.005)
            self.assertTrue(reports);self.assertTrue(all(not a['anomalies'] and a['integrity']==['ok'] for a in reports));self.assertEqual(self.e.state()['counts']['claims'],10);self.assertTrue(self.e.batch_status(bid)[0]['all_processed']);self.assertEqual(self.e.state()['counts']['reservations'],0);self.assertTrue(all(r['status']=='DONE' for r in station.snapshot()['operations']))
        finally:station.stop=True;station.q.put((99,0,'','STOP',{}));worker.join(timeout=20)
    def test_noise_ten_scope_partial_failure(self):
        branches=PRESET[:9]+['unknown'];r=noise.calibration_batch(self.e,branches);self.assertEqual([x['status'] for x in r['results']],['DONE']*9+['ERROR']);self.assertEqual(self.e.state()['counts']['reservations'],0);self.assertEqual(services.read(self.e,'batches',{})[0]['id'],r['batch_id'])
    def test_report_scope_and_csv_formula(self):
        with self.e.connection() as c,tx(c):c.execute('UPDATE branches SET title=? WHERE id=?',('=FORMULA()',self.b))
        whole=loads(unpack(audit_zip(self.e))['audit.json']);part=unpack(audit_zip(self.e,branch=self.b));one=loads(part['audit.json']);self.assertEqual(one['branches'],[r for r in whole['branches'] if r['id']==self.b]);self.assertEqual(one['scope_notes']['registry_and_operational_counts'],'GLOBAL');row=next(csv.DictReader(io.StringIO(part['branches.csv'].decode())));self.assertEqual(row['title'],"'=FORMULA()")
    def test_retry_hold_and_blocked_reason(self):
        cid=self.add(state='HOLD');self.e.retry(cid,'PENDING',reason='Nouvelle revue');self.activate();j=self.prep()['mission'];self.e.cancel(j,'test');self.e.pause()
        with self.e.connection() as c,tx(c):c.execute("UPDATE candidates SET state='BLOCKED',reason='fixture unavailable' WHERE id=?",(cid,))
        self.e.retry(cid,'SELECTED',reason='Source disponible');self.assertEqual(services.read(self.e,'stock',{'branch':self.b})['admissible']['SELECTED'],1)
        with self.e.connection(True) as c:
            e=loads(c.execute("SELECT detail FROM events WHERE kind='RETRY' ORDER BY id DESC LIMIT 1").fetchone()[0]);self.assertEqual(e['previous']['reason'],'fixture unavailable');self.assertEqual(e['reason'],'Source disponible')
    def test_noisy_ready_renewal_with_active_rules(self):
        # Keep the page reserved while rules are activated, then explicitly renew.
        self.add();self.activate();j=self.prep()['mission'];self.e.pause()
        with self.e.connection() as c,tx(c):ids=[candidate(c,self.b,self.con,'enwiki:'+str(i),'1','Synthetic','Q42','TITLE','test','') for i in range(100,104)]
        spec={'branch':self.b,'concept':self.con,'origin':'TITLE','anchor':'test','path':'','p31':['Q5'],'reason':'fixture','witnesses':ids[:3]};sim=noise.simulate(self.e,spec);r=noise.activate(self.e,sim['simulation_id']);preview=noise.renew_ready(self.e,self.b);self.assertEqual(len(preview['ready']),1);result=noise.renew_ready(self.e,self.b,True,preview['preview_hash']);self.assertEqual(result['cancelled'],[j]);self.assertEqual(self.e.state()['counts']['reservations'],0);self.assertEqual(noise.deactivate(self.e,r['rule'])['restored'],4)
del Fixture
