import tempfile,unittest,sqlite3,zipfile,io,subprocess,sys,threading,json
from pathlib import Path
from contextlib import closing
from encyk_v9.store import *
from encyk_v9.engine import Engine
from encyk_v9.references import References,seed_humans
from encyk_v9.codec import *
from encyk_v9.admin import audit,audit_zip,backup,person
from encyk_v9.sdk import read_pack
CAT=Path(__file__).resolve().parents[1]/'references/catalogue.json'
class V9(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.p=Path(self.tmp.name);self.db=self.p/'registry/mesh.sqlite';initialize(self.db,CAT)
        self.cfg={k:str(self.p/(k+'.sqlite')) for k in ('wiki','wikidata','direct')};self.cfg['xml']=str(self.p/'wiki.xml')
        body='Education comparative connects schools and learners. A scientist published a study. [[Research]]';body2='Research studies education. [[Education]]';self.bodies=[body,body2]
        with closing(sqlite3.connect(self.cfg['wiki'])) as c, c:
            c.executescript('CREATE TABLE wiki_pages(page_id INTEGER PRIMARY KEY,title TEXT,latest_revision INTEGER,ns INTEGER,redirect INTEGER);CREATE INDEX titles ON wiki_pages(title);CREATE TABLE wiki_qid(page_id INTEGER,qid TEXT);CREATE INDEX qid ON wiki_qid(qid);')
            c.executemany('INSERT INTO wiki_pages VALUES (?,?,?,0,0)',[(1,'Education',11),(2,'Research',12)]);c.executemany('INSERT INTO wiki_qid VALUES (?,?)',[(1,'Q59157'),(2,'Q42')])
        with closing(sqlite3.connect(self.cfg['wikidata'])) as c, c:
            c.executescript('CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT);CREATE TABLE entity(id INTEGER PRIMARY KEY,wid TEXT,label_fr TEXT,label_en TEXT,label_mul TEXT);CREATE TABLE entity_edge(subject_id INTEGER,property_id INTEGER,target_id INTEGER,PRIMARY KEY(subject_id,property_id,target_id));CREATE INDEX inverse ON entity_edge(target_id,property_id,subject_id);')
            c.executemany('INSERT INTO meta VALUES (?,?)',[('complete','1'),('dump_file','fixture'),('completed_at','2026-01-01')]);c.executemany('INSERT INTO entity VALUES (?,?,?,?,?)',[(59157,'Q59157','Education','Education',None),(42,'Q42','Research','Research',None),(43,'Q43','Research','Research',None)]);c.executemany('INSERT INTO entity_edge VALUES (?,?,?)',[(42,31,5),(43,31,5)])
        raw=b'';rows=[]
        for i,(t,b) in enumerate(zip(['Education','Research'],self.bodies),1):
            a=f'<page><title>{t}</title><ns>0</ns><id>{i}</id><revision><id>{i+10}</id><text>{b}</text></revision></page>'.encode();rows.append((i,len(raw),len(a),0,t,i+10,0));raw+=a
        Path(self.cfg['xml']).write_bytes(raw)
        with closing(sqlite3.connect(self.cfg['direct'])) as c, c:c.execute('CREATE TABLE pages(page_id INTEGER PRIMARY KEY,byte_offset INTEGER,byte_length INTEGER,namespace INTEGER,title TEXT,revision_id INTEGER,is_redirect INTEGER)');c.executemany('INSERT INTO pages VALUES (?,?,?,?,?,?,?)',rows)
        self.e=Engine(self.db,self.cfg);self.b='unesco.mt1.05';self.b2='unesco.mt2.75'
        with self.e.connection(True) as c:self.con=c.execute('SELECT concept FROM facets WHERE branch=? ORDER BY concept',(self.b,)).fetchone()[0];self.con2=c.execute('SELECT concept FROM facets WHERE branch=? ORDER BY concept',(self.b2,)).fetchone()[0]
    def add(self,b=None,pid=1,state='PENDING'):
        b=b or self.b;co=self.con if b==self.b else self.con2
        with self.e.connection() as c,tx(c):
            cid=candidate(c,b,co,'enwiki:'+str(pid),str(pid+10),['Education','Research'][pid-1],['Q59157','Q42'][pid-1],'DIRECT','Q59157','');c.execute('UPDATE candidates SET state=? WHERE id=?',(state,cid));return cid
    def activate(self,b=None):self.e.configure('DEDICATED',assignments=[b or self.b]+[None]*9)
    def prep(self):
        with self.e.connection() as c,References(self.cfg) as ref:return self.e.prepare(c,ref,1,self.b)
    def envelope(self,j,**kw):
        m,_=read_pack(self.e.path(j));return dict(format='encyk.v9.return/1',generation_id=m['generation_id'],mission_id=j,manifest_sha256=m['manifest_sha256'],kind=m['kind'],canonical_admissions=0,publication_authorized=False,**kw)
    def send(self,d):return self.e.import_return(pack({'return.json':dumps(d)}))
    def fact(self,j):
        m,_=read_pack(self.e.path(j));s=m['source_scope'][0];return {'subject_id':s['primary_node'],'predicate':'describes','object':{'type':'text','value':'comparative education'},'statement':'Education comparative connects schools and learners.','context':{},'facets':[[self.b,self.con]],'source_id':s['source_id'],'quote':'Education comparative connects schools and learners.','start_offset':0}
    def enr(self):self.add(state='SELECTED');self.activate();return self.prep()['mission']
    def test_catalog(self):
        s=self.e.state();self.assertEqual(s['counts']['branches'],88);self.assertEqual(s['counts']['concepts'],4500);self.assertEqual(s['counts']['claims'],0);self.assertFalse(s['active'])
    def test_existing_refused(self):
        with self.assertRaises(FileExistsError):initialize(self.db,CAT)
    def test_seed(self):
        with self.e.connection() as c:r=seed_humans(c,self.cfg['wikidata'],['Q42','Q43','Q42','Q59157','Q999']);self.assertEqual(r,{'verified':2,'unconfirmed':2});self.assertEqual(counts(c)['nodes'],2);self.assertEqual(counts(c)['claims'],0)
    def test_discover(self):
        r=self.e.discovery(self.b);self.assertGreater(r['candidate_routes'],0);self.assertGreater(self.e.state()['counts']['candidates'],0)
    def test_cycle(self):
        cid=self.add();self.activate();s=self.prep();self.assertEqual(s['kind'],'SEL');r=self.send(self.envelope(s['mission'],decisions=[{'candidate_id':cid,'decision':'SELECT','reason':'Pertinent'}]));self.assertEqual(r['accepted'],1);j=self.prep()['mission'];f=self.fact(j);d=self.envelope(j,facts=[f],coverage={f['source_id']:{'state':'processed'}});r=self.send(d);self.assertEqual(r['new_claims'],1);self.assertEqual(self.send(d),r);self.assertEqual(self.e.state()['counts']['reservations'],0);self.assertEqual(self.e.state()['counts']['claims'],1)
    def test_scope_and_reserves(self):
        j=self.enr();f=self.fact(j);bad={**f,'subject_id':'node:invented'};r=self.send(self.envelope(j,facts=[f,bad],coverage={f['source_id']:{'state':'processed'}}));self.assertEqual((r['accepted'],r['invalid']), (1,1));self.assertEqual(r['status'],'IMPORTED_WITH_RESERVES');self.assertEqual(self.e.state()['counts']['issues'],1)
        with self.e.connection(True) as c:self.assertEqual(c.execute('SELECT state FROM coverage').fetchone()[0],'incomplete')
    def test_collision_facets(self):
        j=self.enr();f=self.fact(j);d=self.envelope(j,facts=[f,{**f,'facets':[[self.b2,self.con2]]}],coverage={f['source_id']:{'state':'processed'}});r=self.send(d);self.assertEqual(r['new_claims'],1)
        with self.e.connection(True) as c:self.assertEqual(counts(c)['evidence'],1);self.assertEqual(counts(c)['occurrences'],2);self.assertEqual(c.execute('SELECT count(*) FROM claim_facets').fetchone()[0],2)
    def test_cross_mission_collision(self):
        j=self.enr();f=self.fact(j);self.send(self.envelope(j,facts=[f],coverage={}));self.add(state='SELECTED');j2=self.prep()['mission'];r=self.send(self.envelope(j2,facts=[f],coverage={}));self.assertEqual(r['new_claims'],0);self.assertEqual(self.e.state()['counts']['occurrences'],2)
    def test_wrong_generation(self):
        j=self.enr();f=self.fact(j);d=self.envelope(j,facts=[f],coverage={});d['generation_id']='bad'
        with self.assertRaisesRegex(ValueError,'GENERATION'):self.send(d)
        self.assertEqual(self.e.state()['counts']['claims'],0);self.assertEqual(self.e.state()['counts']['reservations'],1)
    def test_authority(self):
        j=self.enr();d=self.envelope(j,facts=[],coverage={});d['canonical_admissions']=1
        with self.assertRaises(ValueError):self.send(d)
    def test_quote_repair(self):
        j=self.enr();f=self.fact(j);f['start_offset']=99;r=self.send(self.envelope(j,facts=[f],coverage={}));self.assertEqual(r['repaired'],1)
    def test_invalid_date(self):
        j=self.enr();f=self.fact(j);f['object']={'type':'date','value':'2026-02-30'};r=self.send(self.envelope(j,facts=[f],coverage={}));self.assertEqual(r['invalid'],1)
    def test_return_conflict(self):
        j=self.enr();d=self.envelope(j,facts=[],coverage={});self.send(d);d['facts']=[self.fact(j)]
        with self.assertRaisesRegex(ValueError,'RETURN_CONFLICT'):self.send(d)
    def test_global_reservation(self):
        self.add();self.add(self.b2);self.activate();j=self.prep();self.assertIsNotNone(j)
        with self.e.connection() as c:self.assertEqual(len(self.e.stock(c,self.b2,'PENDING',300)),0)
    def test_transition(self):
        self.add();self.activate();j=self.prep()['mission'];h=sha(self.e.pack_bytes(j));self.e.sent(j);self.e.configure('DEDICATED',assignments=[None,self.b]+[None]*8);s=self.e.state();self.assertEqual(s['lanes'][1]['job']['id'],j);self.assertEqual(sha(self.e.pack_bytes(j)),h)
    def test_pause_import(self):
        j=self.enr();self.e.start_session();self.assertFalse(self.e.state()['active']);self.assertEqual(self.e.refill(),[]);self.send(self.envelope(j,facts=[self.fact(j)],coverage={}));self.assertEqual(self.e.state()['counts']['claims'],1)
    def test_cancel(self):
        self.add();self.activate();j=self.prep()['mission'];self.e.cancel(j,'test');self.assertEqual(self.e.state()['counts']['reservations'],0)
    def test_sent_protected(self):
        self.add();self.activate();j=self.prep()['mission'];self.e.sent(j)
        with self.assertRaises(ValueError):self.e.cancel(j,'test')
    def test_deposit(self):
        j=self.enr();raw=pack({'return.json':dumps(self.envelope(j,facts=[self.fact(j)],coverage={}))});h=self.e.deposit(raw);self.e.deposit(raw);self.assertEqual(len(self.e.drain()),1);self.assertEqual(self.e.drain(),[]);self.assertEqual(self.e.state()['deposits'][0]['status'],'IMPORTED')
    def test_audit(self):
        before=self.e.state()['counts'];a=audit(self.e);self.assertEqual(a['integrity'],['ok']);self.assertEqual(a['foreign_keys'],[]);self.assertEqual(len(a['branches']),88);self.assertEqual(self.e.state()['counts'],before);self.assertIn('audit.json',unpack(audit_zip(self.e)))
    def test_backup(self):
        p=backup(self.e,self.p/'backup');self.assertTrue((Path(p)/'mesh.sqlite').exists());self.assertEqual(loads((Path(p)/'manifest.json').read_bytes())['scope'],'REGISTRY_AND_ZIP_ARTIFACTS')
    def test_bad_zip(self):
        with self.assertRaises(ValueError):unpack(pack({'../bad':'x'}))
        with self.assertRaises(ValueError):loads('{"x":1,"x":2}')
        with self.assertRaises(ValueError):loads('{"x":1e400}')
    def test_materialize_human(self):
        self.add();self.activate();j=self.prep();self.assertGreaterEqual(self.e.state()['people'],1)
    def test_config_unique(self):
        with self.assertRaises(ValueError):self.e.configure('DEDICATED',assignments=[self.b]*10)
    def test_concentrated(self):
        self.e.configure('CONCENTRATED',concentrated=self.b);self.assertTrue(all(x['branch']==self.b for x in self.e.state()['lanes']))
    def test_noise_protects_alternative_and_reversible(self):
        from encyk_v9 import noise
        with self.e.connection() as c,tx(c):
            ids=[candidate(c,self.b,self.con,'enwiki:'+str(i),'1','Synthetic','Q42','TITLE','test','') for i in range(100,105)]
            candidate(c,self.b,self.con,'enwiki:103','1','Synthetic','Q42','DIRECT','Q42','')
            c.execute("UPDATE candidates SET state='SELECTED' WHERE id=?",(ids[4],))
        rule={'branch':self.b,'concept':self.con,'origin':'TITLE','anchor':'test','path':'','p31':['Q5'],'reason':'Fixture only','witnesses':ids[:3]}
        sim=noise.simulate(self.e,rule);self.assertEqual(sim['new_filtered'],3);r=noise.activate(self.e,sim['simulation_id']);self.assertEqual(r['filtered'],3)
        with self.e.connection(True) as c:self.assertEqual(c.execute('SELECT state FROM candidates WHERE id=?',(ids[3],)).fetchone()[0],'PENDING');self.assertEqual(c.execute('SELECT state FROM candidates WHERE id=?',(ids[4],)).fetchone()[0],'SELECTED')
        self.assertEqual(noise.deactivate(self.e,r['rule'])['restored'],3)
    def test_noise_stale(self):
        from encyk_v9 import noise
        with self.e.connection() as c,tx(c):ids=[candidate(c,self.b,self.con,'enwiki:'+str(i),'1','Synthetic','Q42','TITLE','test','') for i in range(100,104)]
        r=noise.simulate(self.e,{'branch':self.b,'concept':self.con,'origin':'TITLE','anchor':'test','path':'','p31':['Q5'],'reason':'fixture','witnesses':ids[:3]})
        with self.e.connection() as c,tx(c):c.execute("UPDATE candidates SET state='HOLD' WHERE id=?",(ids[0],))
        with self.assertRaisesRegex(ValueError,'SIMULATION_STALE'):noise.activate(self.e,r['simulation_id'])
    def test_orphan_staging_recovery(self):
        j=self.enr();raw=pack({'return.json':dumps(self.envelope(j,facts=[self.fact(j)],coverage={}))});atomic(self.e.root/'staging'/(sha(raw)+'.zip'),raw);self.e.start_session();self.assertEqual(self.e.state()['deposits'][0]['status'],'RECEIVED');self.assertEqual(self.e.drain()[0]['accepted'],1)
    def test_coverage_contradiction(self):
        j=self.enr();f=self.fact(j);r=self.send(self.envelope(j,facts=[f],coverage={f['source_id']:{'state':'no_relevant_claim'}}));self.assertEqual(r['invalid'],1)
        with self.e.connection(True) as c:self.assertEqual(c.execute('SELECT state FROM coverage').fetchone()[0],'incomplete')
    def test_http_station(self):
        import urllib.request,urllib.error,re,time
        cfg=self.p/'config.json';cfg.write_text(dumps(self.cfg));root=CAT.parent.parent
        proc=subprocess.Popen([sys.executable,str(root/'ENCYK_V9.py'),'--db',str(self.db),'--config',str(cfg),'serve','--no-browser'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            url=proc.stdout.readline().strip().split('Station V9 : ')[1];html=urllib.request.urlopen(url,timeout=5).read().decode();tok=re.search(r"const token='([^']+)'",html)[1]
            with self.assertRaises(urllib.error.HTTPError) as x:urllib.request.urlopen(url+'api/state',timeout=5)
            self.assertEqual(x.exception.code,403)
            def req(path,body=None):
                return urllib.request.urlopen(urllib.request.Request(url+path,data=None if body is None else dumps(body).encode(),headers={'X-Encyk-Token':tok,'Content-Type':'application/json'}),timeout=10).read()
            self.assertFalse(loads(req('api/state'))['active']);self.assertEqual(len(loads(req('api/audit'))['branches']),88)
            self.assertIn('audit.json',unpack(req('api/audit.zip')));self.assertEqual(loads(req('api/shutdown',{}))['status'],'CLOSING');self.assertEqual(proc.wait(timeout=10),0)
        finally:
            if proc.poll() is None:proc.kill();proc.wait(timeout=5)
            proc.stdout.close();proc.stderr.close()
    def test_two_lanes_out_of_order(self):
        cid1=self.add();cid2=self.add(self.b2,pid=2);self.e.configure('DEDICATED',assignments=[self.b,self.b2]+[None]*8)
        with self.e.connection() as c,References(self.cfg) as ref:
            a=self.e.prepare(c,ref,1,self.b);b=self.e.prepare(c,ref,2,self.b2)
        for j,cid in [(b,cid2),(a,cid1)]:self.send(self.envelope(j['mission'],decisions=[{'candidate_id':cid,'decision':'SELECT','reason':'test'}]))
        with self.e.connection() as c,References(self.cfg) as ref:
            a2=self.e.prepare(c,ref,1,self.b);b2=self.e.prepare(c,ref,2,self.b2)
        self.assertEqual((a2['kind'],b2['kind']),('ENR','ENR'));self.assertEqual([x['job']['branch'] for x in self.e.state()['lanes'][:2]],[self.b,self.b2])
    def test_real_sdk_build(self):
        j=self.enr();f=self.fact(j);data=self.p/'data.json';data.write_text(dumps({'facts':[f],'coverage':{f['source_id']:{'state':'processed'}}}));out=self.p/'return.zip';root=CAT.parent.parent
        subprocess.run([sys.executable,'-m','encyk_v9.sdk','build',str(self.e.path(j)),'--data',str(data),'--out',str(out)],cwd=root,check=True,capture_output=True)
        self.assertEqual(self.e.import_return(out.read_bytes())['accepted'],1)
    def test_link_route(self):
        self.add(state='SELECTED');self.activate();self.prep();self.e.discovery(self.b)
        with self.e.connection(True) as c:self.assertGreater(c.execute("SELECT count(*) FROM routes WHERE origin='LINK'").fetchone()[0],0)
    def test_capacity_overflow(self):
        # Native source bodies with exact word counts; bypass the fixture index only for this size test.
        self.activate()
        with self.e.connection() as c,tx(c):
            for i,words in enumerate((69000,11000),101):
                page='fixture:'+str(i);nid=node(c,page,page);sid=source(c,page,'1',page,'word '*words,nid);cid=candidate(c,self.b,self.con,page,'1',page,None,'DIRECT','','');c.execute("UPDATE candidates SET state='SELECTED',source=? WHERE id=?",(sid,cid))
        with self.e.connection() as c,References(self.cfg) as ref:j=self.e.prepare(c,ref,1,self.b)
        self.assertEqual(j['words'],80000);self.assertEqual(j['count'],2)
    def test_preparing_recovery(self):
        cid=self.add();self.activate()
        with self.e.connection() as c,tx(c):
            c.execute("INSERT INTO missions(id,branch,lane,kind,status,created) VALUES ('SEL-orphan',?,1,'SEL','PREPARING',?)",(self.b,utc()));c.execute("INSERT INTO reservations VALUES ('enwiki:1','SEL-orphan')")
        self.e.start_session();self.assertEqual(self.e.state()['counts']['reservations'],0)
if __name__=='__main__':unittest.main()
