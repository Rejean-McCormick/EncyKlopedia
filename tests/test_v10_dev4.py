import tempfile, unittest, threading, urllib.request, urllib.error, time, json, re
from pathlib import Path
from encyk_v10 import mesh, production as p, reference_library as lib, maturation, station
from encyk_v9 import codec
from test_v10_cumulative import fixture

class LibraryTests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def test_versioned_explicit_resources(self):
        f=self.root/'REFERENCES_NATIVES/arketype.md';f.parent.mkdir();f.write_text('An example of a distinctive archétype',encoding='utf8');spec=self.root/'inputs.json';p.write(spec,{'format':'encyk.v10.reference-inputs/1','files':{'REFERENCES_NATIVES/arketype.md':p.digest(f)}})
        a=lib.compile(self.root,spec);self.assertEqual(a['native_reference_entries'],1);self.assertEqual(lib.compile(self.root,spec)['sha256'],a['sha256']);self.assertEqual(lib.search(self.root,'archetype distinctive')['matches'][0]['path'],'REFERENCES_NATIVES/arketype.md');out=self.root/'selection.zip';lib.export(self.root,['REFERENCES_NATIVES/arketype.md'],out);self.assertIn('REFERENCE_SELECTION.json',codec.unpack(out.read_bytes()));b=lib.compile(self.root);self.assertNotEqual(a['sha256'],b['sha256']);self.assertEqual(lib.search(self.root,'distinctive',h=a['sha256'])['matches'][0]['path'],'REFERENCES_NATIVES/arketype.md');self.assertEqual(lib.pin(self.root)['native_reference_entries'],0)
        f.write_text('changed');self.assertRaises(ValueError,lib.compile,self.root,spec)
    def test_reject_traversal_and_corruption(self):
        spec=self.root/'inputs.json';p.write(spec,{'format':'encyk.v10.reference-inputs/1','files':{'REFERENCES_NATIVES/../outside.md':'a'*64}});self.assertRaises(ValueError,lib.compile,self.root,spec)
        a=lib.compile(self.root);Path(a['path']).write_bytes(b'bad');self.assertRaises(ValueError,lib.pin,self.root)
    def test_v9_verified_bundle_reuse(self):
        from encyk_v9 import library as old
        f={'REFERENCES_NATIVES/guide.md':b'verified legacy guide'};f[old.MANIFEST]=codec.dumps({'format':'encyk.v9.library/1','authority':'REFERENCE_ONLY_NOT_SOURCE_EVIDENCE','files':{k:codec.sha(v) for k,v in f.items()}});z=self.root/'old.zip';z.write_bytes(codec.pack(f));a=lib.compile(self.root,v9_bundle=z);self.assertEqual(a['native_reference_entries'],1);self.assertEqual(lib.search(self.root,'legacy guide')['matches'][0]['path'],'REFERENCES_NATIVES/guide.md')

class MaturityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name);mesh.init(cls.root)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_axes_current_definition_and_stale_history(self):
        k='concept10';d=mesh.draft(self.root,k);d.update(review_status='REVIEWED_FOR_PRIVATE_ACQUISITION',intent='Example',nature='Test',scope='Test',dimensions=['Example'],archetype_reference='fixture',archetype_justification='fixture',seed_evidence={'Q1':'fixture'});d['topic'].update(archetype_id='ARK-01',seeds=['Q1'],max_entities=1);a=mesh.store_definition(self.root,k,mesh.validate_definition(self.root,k,d));r,folder,_=fixture(self.root);r['dossier_definitions']={k:a['definition_sha256']};r['logical_topic_qids']={'unesco-'+k:['Q1']};p.write(folder/'receipt.json',r)
        m=maturation.maturity(self.root,'dossier',k);self.assertEqual(m['axes']['coverage']['value'],100);self.assertEqual(m['axes']['coherence']['status'],'N/D');self.assertIsNone(m['axes']['reliability']['value']);self.assertEqual(m['axes']['diversity']['value'],0);self.assertFalse(m['publication_authorized'])
        a=maturation.audit(self.root,'dossier',k,True,True);self.assertTrue(Path(a['history_path']).is_file());self.assertEqual(a['integrity'],'RECEIPT_FILES_VERIFIED')
        d['dimensions'].append('New dimension');mesh.store_definition(self.root,k,mesh.validate_definition(self.root,k,d));b=maturation.maturity(self.root,'dossier',k);self.assertEqual(b['axes']['coverage']['value'],0);self.assertEqual(b['counts']['current_batches'],0)
    def test_unknown_scope(self):self.assertRaises(ValueError,maturation.maturity,self.root,'branch','invalid')

class StationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.c=station.Controller(self.root);self.server=station.LocalServer(('127.0.0.1',0),self.c);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();self.url='http://127.0.0.1:'+str(self.server.server_port)
    def tearDown(self):
        if self.c.process and self.c.process.poll() is None:self.c.process.wait(timeout=180)
        self.server.shutdown();self.server.server_close();self.thread.join(timeout=3);self.tmp.cleanup()
    def request(self,path,data=None,token=True,headers=None):
        h={'X-EncyK-Token':self.c.token} if token else {};h.update(headers or {});req=urllib.request.Request(self.url+path,data=data,headers=h)
        with urllib.request.urlopen(req,timeout=30) as r:return r.read()
    def get(self,path):return json.loads(self.request(path))
    def start(self,d):return json.loads(self.request('/api/start',json.dumps(d).encode()))['job_id']
    def wait(self,j):
        started=time.monotonic();deadline=started+180
        while True:
            d=self.get('/api/job?id='+j)
            if d['state']!='RUNNING':self.assertEqual(d['exit_code'],0,d['log']);return d
            if time.monotonic()>=deadline:
                self.fail(f"Timed out waiting for {j} after {time.monotonic()-started:.1f}s: {d!r}")
            time.sleep(.25)
    def test_http_local_workflow_and_security(self):
        self.assertIn(b'EncyKlopedia V10',self.request('/',token=False));self.assertIn(self.c.token.encode(),self.request('/',token=False))
        for kwargs in ({'token':False},{'headers':{'Origin':'https://example.com'}},{'headers':{'Host':'example.com'}}):
            with self.assertRaises(urllib.error.HTTPError) as e:self.request('/api/state',**kwargs)
            self.assertEqual(e.exception.code,403)
        self.assertEqual(self.get('/api/state')['counts']['dossiers'],0)
        self.wait(self.start({'action':'mesh-init'}));self.assertEqual(self.get('/api/state')['counts']['dossiers'],4500)
        j=self.start({'action':'mesh-work','branch':'unesco.mt2.70','limit':2});self.assertTrue(self.wait(j)['has_result']);packet=self.get('/api/result?id='+j);self.assertEqual(len(packet['items']),2);d=packet['items'][0]['definition'];d.update(review_status='REVIEWED_SCOPE_ONLY',intent='Fixture',nature='Fixture',scope='Fixture',dimensions=['Fixture'],acquisition_reserve='No evidenced QID');up=json.loads(self.request('/api/upload?kind=json',json.dumps([d]).encode()))['upload_id'];self.wait(self.start({'action':'mesh-import','upload_id':up}));self.assertEqual(self.get('/api/dossier?id='+d['dossier_id'])['definition']['review_status'],'REVIEWED_SCOPE_ONLY')
        for d in ({'action':'run','phase':'FOUNDATION','batch':'one'},{'action':'mesh-work','branch':'../x'},{'action':'shell','command':'dir'}):
            with self.assertRaises(urllib.error.HTTPError):self.start(d)
        with self.assertRaises(urllib.error.HTTPError):self.get('/api/result?id=../secret')
        self.wait(self.start({'action':'smartaudit','scope':'all'}));self.assertEqual(self.get('/api/result?id='+self.c.active)['profile']['counts']['defined'],1)
    def test_repair_path_and_job_upload_rejection(self):
        mid='repair-'+'a'*32;p=self.root/'repairs'/mid/'repair.zip';p.parent.mkdir(parents=True);p.write_bytes(b'fixture');self.assertEqual(self.c.mission(mid),p)
        with self.assertRaises(urllib.error.HTTPError):self.request('/api/upload?kind=zip',b'not zip')
        with self.assertRaises(urllib.error.HTTPError):self.request('/api/upload?kind=json',b'{"x":1,"x":2}')

if __name__=='__main__':unittest.main()
