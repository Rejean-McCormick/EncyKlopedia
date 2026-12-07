"""Synthetic Windows-compatible tests, no claim of external IA or partner qualification."""
import json,sqlite3,tempfile,unittest,shutil,threading,urllib.request,time
from pathlib import Path
from contextlib import closing
from types import SimpleNamespace
from encyk_v10 import posts,campaign,document_selection as sel,production as p,station
from encyk_v9 import sdk,codec
from test_v10_cumulative import fixture
from test_v10_dev5 import complete

class PostsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);r,self.folder,text=fixture(self.root)
        rows=p.load(self.folder/'documentary-sources.json')['documents'];rows=rows[:1]
        for page in range(11,22):
            doc=self.folder/f'documents/{page}-20.txt';doc.write_bytes(text.encode());rows.append({**rows[0],'page_id':page,'file':f'documents/{page}-20.txt','body_sha256':p.digest(doc)})
        p.write(self.folder/'documentary-sources.json',{'documents':rows,'gaps':[]});r.update(phase='FOUNDATION',documents=len(rows),topic_slugs=['test']);p.write(self.folder/'candidate/topics/test/graph.json',{'properties':{'KP1':{}}});r['files']={x.relative_to(self.folder).as_posix():p.digest(x) for x in self.folder.rglob('*') if x.is_file() and x.name!='receipt.json'};p.write(self.folder/'receipt.json',r);self.rs=p.receipts(self.root)
        idx=self.root/'index.sqlite'
        with closing(sqlite3.connect(idx)) as db, db:db.executescript("CREATE TABLE entity(id,wid,label_en,label_fr);INSERT INTO entity VALUES(1,'Q1','One','Un'),(1000000001,'P1','Test','Test');")
        def connect(path):
            db=sqlite3.connect(path);db.row_factory=sqlite3.Row;return db
        self.cfg={'wiki':idx,'index':idx};self.sa=SimpleNamespace(ro=connect,db=SimpleNamespace(connect=connect))
    def tearDown(self):self.tmp.cleanup()
    def start(self,cid='first',sel_limit=1,enr_limit=1):
        campaign.create(self.root,self.rs,cid,'one',sel_limit,enr_limit);posts.configure(self.root,'CONCENTRATED','FOUNDATION');posts.enroll(self.root,self.rs,cid,'FOUNDATION');s=posts.state(self.root);s['active']=True;posts.save(self.root,s)
    def ret(self,mid,decision='SELECT'):
        pack=self.root/'selections'/mid/'mission.zip';m,fs=sdk.read_pack(pack);out=self.root/(mid+'_RETURN.zip');out.write_bytes(sdk.build(m,fs,{'decisions':[{'candidate_id':x['candidate_id'],'decision':decision,'reason':'test'} for x in m['candidates']]}));return pack,out
    def test_ten_sel_real_packs_reverse_import_and_renew(self):
        self.start();r=posts.fill(self.root,self.rs);self.assertEqual(r['prepared'],10);s=posts.report(self.root,self.rs);ids=[x['mission']['mission_id'] for x in s['lanes']];self.assertEqual(len(set(ids)),10);self.assertEqual(len(set.union(*(posts.source_keys(sdk.read_pack(self.root/'selections'/mid/'mission.zip')[0]) for mid in ids))),10)
        self.assertEqual(posts.fill(self.root,self.rs)['prepared'],0);posts.mark_sent(self.root,self.rs,10,ids[9]);self.assertEqual(posts.report(self.root,self.rs)['lanes'][9]['mission']['state'],'SENT')
        # Real grouped SDK SEL imports out of order, then renewal via official CLI.
        ret=[str(self.ret(mid,'REJECT')[1]) for mid in reversed(ids)];out=self.root/'group.json';self.assertEqual(p.main(['--collection',str(self.root),'import-returns','--refill-posts','--output',str(out),*[v for f in ret for v in ('--file',f)]]),0);self.assertEqual(p.load(out)['renewal']['prepared'],2);self.assertEqual(posts.report(self.root,self.rs)['open_count'],2);self.assertEqual(campaign.status(self.root,self.rs,'first')['counts']['sel_missions_completed'],10)
    def test_ten_enr_real_exports_and_word_windows(self):
        self.start(sel_limit=12);posts.fill(self.root,self.rs);mid=posts.report(self.root,self.rs)['lanes'][0]['mission']['mission_id'];pack,ret=self.ret(mid);sel.ingest(self.root,self.rs,pack,ret);r=posts.fill(self.root,self.rs,lambda:(self.cfg,self.sa));self.assertEqual(r['prepared'],10);s=posts.report(self.root,self.rs);ids=[x['mission']['mission_id'] for x in s['lanes']];self.assertTrue(all(x['mission']['kind']=='ENR' for x in s['lanes']));self.assertEqual(len(set.union(*(posts.source_keys(sdk.read_pack(self.root/'missions'/mid/'mission.zip')[0]) for mid in ids))),10)
        # Receipts are explicit fixtures, not fake native qualification.
        for mid in reversed(ids):complete(self.root,mid)
        self.assertEqual(posts.fill(self.root,self.rs,lambda:(self.cfg,self.sa))['prepared'],2);s=posts.report(self.root,self.rs)
        for lane in s['lanes']:
            if lane['mission']:complete(self.root,lane['mission']['mission_id'])
        self.assertEqual(campaign.status(self.root,self.rs,'first')['state'],'FIRST_PASS_COMPLETE');self.assertEqual(posts.report(self.root,self.rs)['open_count'],0)
    def test_switch_pause_and_adopt_original_pack(self):
        campaign.create(self.root,self.rs,'first','one',12,1);r=campaign.advance(self.root,self.rs,'first');mid=r['mission_id'];original=p.digest(r['mission']);posts.configure(self.root,'CONCENTRATED','FOUNDATION');posts.enroll(self.root,self.rs,'first','FOUNDATION');s=posts.state(self.root);s['active']=True;posts.save(self.root,s);posts.fill(self.root,self.rs);self.assertEqual(posts.report(self.root,self.rs)['lanes'][0]['mission']['mission_id'],mid);posts.mark_sent(self.root,self.rs,1,mid)
        posts.configure(self.root,'DISTRIBUTED',None,['MASSIVE']+['']*9);s=posts.report(self.root,self.rs);self.assertFalse(s['active']);self.assertTrue(s['lanes'][0]['transition']);self.assertEqual(s['concentrated'],'FOUNDATION');self.assertEqual(p.digest(r['mission']),original);self.assertEqual(posts.fill(self.root,self.rs)['reason'],'PAUSED');pack,ret=self.ret(mid,'REJECT');sel.ingest(self.root,self.rs,pack,ret);self.assertEqual(posts.report(self.root,self.rs)['open_count'],0)
        with self.assertRaises(ValueError):posts.configure(self.root,'DISTRIBUTED',None,['FOUNDATION']*10)
        self.assertEqual(posts.state(self.root)['distributed'][0],'MASSIVE')
    def test_reservation_across_batches_and_manual_exports(self):
        self.start(sel_limit=12);posts.fill(self.root,self.rs);old=posts.report(self.root,self.rs)['lanes'][0]['mission']['mission_id'];other=self.root/'batches/two';shutil.copytree(self.folder,other);r=p.load(other/'receipt.json');r['batch_id']='two';p.write(other/'receipt.json',r);self.rs=p.receipts(self.root)
        with self.assertRaises(posts.BusySource):sel.export(self.root,self.rs,'two')
        campaign.create(self.root,self.rs,'second','two',12,1);posts.enroll(self.root,self.rs,'second','FOUNDATION');self.assertEqual(posts.fill(self.root,self.rs)['prepared'],0);self.assertTrue(any('reserved' in x for x in posts.state(self.root)['reasons'].values()));pack,ret=self.ret(old,'REJECT');sel.ingest(self.root,self.rs,pack,ret);self.assertEqual(posts.fill(self.root,self.rs)['prepared'],1)
    def test_bulk_and_suspend(self):
        x=posts.enroll_batches(self.root,self.rs,'FOUNDATION',1,1);self.assertEqual(len(x),1);self.assertEqual(posts.enroll_batches(self.root,self.rs,'FOUNDATION'),{});s=posts.state(self.root);s['active']=True;posts.save(self.root,s);posts.suspend(self.root,'FOUNDATION',True);self.assertEqual(posts.fill(self.root,self.rs)['prepared'],0);posts.suspend(self.root,'FOUNDATION',False);self.assertEqual(posts.fill(self.root,self.rs)['prepared'],10)
    def test_distributed_two_attested_branches(self):
        # Small exact MESH reference fixture; distinct source sets in the two lots.
        branches=['unesco.mt2.75','unesco.mt3.35'];m={'branches':{b:{'title':b} for b in branches},'dossiers':{}}
        for i,b in enumerate(branches,1):
            key='concept'+str(i);ref=self.root/'mesh/dossiers'/key/'reference.json';p.write(ref,{'branches':[b]});m['dossiers'][key]=p.digest(ref)
        p.write(self.root/'mesh/manifest.json',m)
        other=self.root/'batches/two';shutil.copytree(self.folder,other)
        for i,folder in enumerate((self.folder,other),1):
            r=p.load(folder/'receipt.json');rows=p.load(folder/'documentary-sources.json');rows['documents']=rows['documents'][:2] if i==1 else rows['documents'][2:4];p.write(folder/'documentary-sources.json',rows);r.update(batch_id=folder.name,phase='MASSIVE',documents=2,dossier_definitions={'concept'+str(i):'a'*64});r['files']['documentary-sources.json']=p.digest(folder/'documentary-sources.json');p.write(folder/'receipt.json',r)
        self.rs=p.receipts(self.root);campaign.create(self.root,self.rs,'first','one',1,1);campaign.create(self.root,self.rs,'second','two',1,1);posts.configure(self.root,'DISTRIBUTED',None,branches+['']*8)
        with self.assertRaises(ValueError):posts.enroll(self.root,self.rs,'first',branches[1])
        posts.enroll(self.root,self.rs,'first',branches[0]);posts.enroll(self.root,self.rs,'second',branches[1]);s=posts.state(self.root);s['active']=True;posts.save(self.root,s);self.assertEqual(posts.fill(self.root,self.rs)['prepared'],2);s=posts.report(self.root,self.rs);self.assertEqual([x['mission']['campaign_id'] for x in s['lanes'][:2]],['first','second']);self.assertTrue(all(x['mission'] is None for x in s['lanes'][2:]))
    def test_real_word_boundary_parallel(self):
        r=p.load(self.folder/'receipt.json');d=p.load(self.folder/'documentary-sources.json');d['documents']=d['documents'][:3]
        for row in d['documents']:
            f=self.folder/row['file'];f.write_text('word '*41000,encoding='utf-8');row['body_sha256']=p.digest(f);r['files'][row['file']]=p.digest(f)
        p.write(self.folder/'documentary-sources.json',d);r['documents']=3;r['files']['documentary-sources.json']=p.digest(self.folder/'documentary-sources.json');p.write(self.folder/'receipt.json',r);self.rs=p.receipts(self.root);self.start(sel_limit=3,enr_limit=10);posts.fill(self.root,self.rs);mid=posts.report(self.root,self.rs)['lanes'][0]['mission']['mission_id'];pack,ret=self.ret(mid);sel.ingest(self.root,self.rs,pack,ret);self.assertEqual(posts.fill(self.root,self.rs,lambda:(self.cfg,self.sa))['prepared'],3);lanes=posts.report(self.root,self.rs)['lanes'][:3];self.assertEqual([x['mission']['sources'] for x in lanes],[1,1,1]);self.assertEqual([x['mission']['words'] for x in lanes],[41000]*3)
    def test_http_station_commands_and_actual_job(self):
        campaign.create(self.root,self.rs,'first','one',1,1);c=station.Controller(self.root,None);server=station.LocalServer(('127.0.0.1',0),c);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base='http://127.0.0.1:'+str(server.server_port)
        def req(path,body=None):
            data=None if body is None else json.dumps(body).encode();r=urllib.request.Request(base+path,data=data,headers={'X-EncyK-Token':c.token,'Content-Type':'application/json'});return urllib.request.urlopen(r,timeout=30).read()
        def job(data):
            j=json.loads(req('/api/start',data))['job_id'];deadline=time.monotonic()+180
            while time.monotonic()<deadline:
                d=json.loads(req('/api/job?id='+j))
                if d['state']!='RUNNING':self.assertEqual(d['state'],'DONE',d['log']);return
                time.sleep(.1)
            self.fail('Job timeout')
        try:
            self.assertIn(b'postsCards',req('/'));job({'action':'posts-enroll','campaign':'first','scope':'FOUNDATION'});job({'action':'posts-start'});d=json.loads(req('/api/posts'));self.assertEqual(d['open_count'],10);mid=d['lanes'][0]['mission']['mission_id'];job({'action':'posts-sent','number':1,'mission':mid});self.assertEqual(json.loads(req('/api/posts'))['lanes'][0]['mission']['state'],'SENT');self.assertTrue(req('/api/mission?id='+mid).startswith(b'PK'));pack,ret=self.ret(mid,'REJECT');upload=c.upload(ret.read_bytes(),'zip')['upload_id'];job({'action':'posts-pause'});job({'action':'import-returns','upload_ids':[upload],'refill_posts':True});previous=c.active;self.assertEqual(p.load(c.jobdir(previous)/'action.json')['upload_ids'],[upload]);job({'action':'import-returns-retry','previous_job':previous,'refill_posts':True});self.assertEqual(p.load(c.jobdir(c.active)/'result.json')['failed'],0);self.assertEqual(json.loads(req('/api/posts'))['open_count'],9)
        finally:server.shutdown();server.server_close();thread.join(timeout=5)
