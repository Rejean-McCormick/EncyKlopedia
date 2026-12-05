"""RC1 tests: portable reference import, durable Station jobs, private package transport."""
import json, tempfile, threading, time, unittest, urllib.request, urllib.error
from pathlib import Path
from encyk_v9 import codec
from encyk_v9.lock import writer_lock
from encyk_v10 import mesh, production as p, reference_library as lib, station, consolidation_package as cp


def reference_bundle(raw=b'ARK-01: example'):
    name='REFERENCES_NATIVES/arketype/example.md'
    spec={'format':'encyk.v10.reference-inputs/1','files':{name:codec.sha(raw)}}
    return {'REFERENCE_INPUTS.json':codec.dumps(spec),name:raw}

class RC1(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def test_verified_reference_bundle(self):
        bundle=self.root/'references.zip';bundle.write_bytes(codec.pack(reference_bundle()));r=lib.compile_bundle(self.root,bundle)
        self.assertEqual(r['native_reference_entries'],1)
        self.assertEqual(lib.search(self.root,'example')['matches'][0]['path'],'REFERENCES_NATIVES/arketype/example.md')
        self.assertEqual(lib.compile_bundle(self.root,bundle)['sha256'],r['sha256'])
    def test_invalid_reference_bundle_preserves_head(self):
        good=lib.compile(self.root);bundle=self.root/'bad.zip';fs=reference_bundle();fs['REFERENCES_NATIVES/arketype/example.md']=b'changed';bundle.write_bytes(codec.pack(fs))
        with self.assertRaises(ValueError):lib.compile_bundle(self.root,bundle)
        fs=reference_bundle();fs['extra.txt']=b'not declared';bundle.write_bytes(codec.pack(fs))
        with self.assertRaises(ValueError):lib.compile_bundle(self.root,bundle)
        self.assertEqual(lib.pin(self.root)['sha256'],good['sha256'])
    def test_durable_job_and_latest_after_restart(self):
        c=station.Controller(self.root);j=c.start({'action':'terrain-check'})['job_id'];c.process.wait(timeout=20)
        # A separate controller can recover the exit record without polling the first one.
        other=station.Controller(self.root);self.assertEqual(other.active,j)
        self.assertEqual(other.job(j)['state'],'DONE');self.assertEqual(other.history()[0]['action'],'terrain-check')
        self.assertTrue(other.job(j)['has_result']);self.assertIn('LOCAL_ONLY',other.job(j)['log'])
    def test_interrupted_history_no_false_success(self):
        c=station.Controller(self.root);j='a'*32;folder=c.jobdir(j);p.write(folder/'action.json',{'action':'mesh-init'});p.write(c.base/'latest.json',{'job_id':j})
        other=station.Controller(self.root);self.assertEqual(other.job(j)['state'],'UNKNOWN_AFTER_RESTART')
        self.assertFalse(other.job(j)['has_archive']);self.assertEqual(other.active,j)
    def test_recovered_runner_excludes_second_job(self):
        c=station.Controller(self.root);j='b'*32;p.write(c.jobdir(j)/'action.json',{'action':'mesh-init'})
        p.write(c.base/'runner/current.json',{'job_id':j})
        with writer_lock(c.base/'runner/lease'):
            self.assertEqual(c.job(j)['state'],'RUNNING')
            with self.assertRaises(RuntimeError):c.start({'action':'terrain-check'})
        self.assertEqual(c.job(j)['state'],'UNKNOWN_AFTER_RESTART')
    def test_station_http_bundle_and_private_archive(self):
        # Minimal synthetic dossier, no external partners and no native admission.
        k='concept1';b='unesco.mt2.70';f=self.root/'mesh/dossiers'/k/'reference.json'
        p.write(f,{'branches':[b],'documentary_reference':{'label_fr':'Exemple','label_en':'Example'},'mapping_candidates':[],'historical_plan_references':[],'documentary_relations':{}})
        p.write(self.root/'mesh/manifest.json',{'branches':{b:{}},'dossiers':{k:p.digest(f)},'catalogue_sha256':p.digest(mesh.BASE/'references/catalogue.json')})
        d=mesh.draft(self.root,k);d.update(intent='fixture',nature='fixture',scope='fixture',dimensions=['fixture'],review_status='REVIEWED_SCOPE_ONLY',acquisition_reserve='No evidenced identity');mesh.store_definition(self.root,k,mesh.validate_definition(self.root,k,d))
        c=station.Controller(self.root);server=station.LocalServer(('127.0.0.1',0),c);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url='http://127.0.0.1:'+str(server.server_port)
        def req(path,data=None,token=True):
            with urllib.request.urlopen(urllib.request.Request(url+path,data=data,headers={'X-EncyK-Token':c.token} if token else {}),timeout=30) as r:return r.read()
        def start(action):
            j=json.loads(req('/api/start',json.dumps(action).encode()))['job_id'];c.process.wait(timeout=30);r=json.loads(req('/api/job?id='+j));self.assertEqual(r['state'],'DONE',r['log']);return j,r
        try:
            up=json.loads(req('/api/upload?kind=zip',codec.pack(reference_bundle())))['upload_id'];start({'action':'library-compile','upload_id':up});self.assertEqual(lib.pin(self.root)['native_reference_entries'],1)
            j,r=start({'action':'consolidation-package','dossier':k});self.assertTrue(r['has_archive']);z=self.root/'test.zip';z.write_bytes(req('/api/archive?id='+j));self.assertFalse(cp.verify(z)['publication_authorized'])
            self.assertEqual(len(json.loads(req('/api/jobs'))['jobs']),2)
            with self.assertRaises(urllib.error.HTTPError):req('/api/archive?id='+j,token=False)
        finally:
            if c.process and c.process.poll() is None:c.process.wait(timeout=30)
            server.shutdown();server.server_close();thread.join(timeout=3)

if __name__=='__main__':unittest.main()
