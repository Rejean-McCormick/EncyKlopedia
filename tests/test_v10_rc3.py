"""RC3: reuse real SEL import, explicit reference staging, native clipboard delegation."""
import io, tempfile, unittest, threading, json, urllib.request, urllib.error
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch
from encyk_v9 import sdk, codec
from encyk_v10 import transfer, reference_library as lib, station, production as p, document_selection as sel
from test_v10_cumulative import fixture


class RC3(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def selection(self):
        fixture(self.root)
        st = sel.export(self.root, p.receipts(self.root), 'one')
        mission = Path(st['mission']); m, files = sdk.read_pack(mission)
        ret = self.root/'renamed.zip'
        ret.write_bytes(sdk.build(m, files, {'decisions':[{'candidate_id':x['candidate_id'],'decision':'SELECT','reason':'fixture'} for x in m['candidates']]}))
        return m, mission, ret
    def test_group_real_sel_import_replay_and_invalid_file(self):
        m, mission, ret = self.selection()
        invalid = self.root/'invalid.zip'; invalid.write_bytes(b'not a zip')
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            report = transfer.import_many(self.root, [invalid, ret, ret])
        self.assertEqual(report['failed'], 1)
        self.assertEqual([r['state'] for r in report['results']], ['FAILED','IMPORTED_OR_ALREADY_PRESENT','IMPORTED_OR_ALREADY_PRESENT'])
        self.assertEqual(p.load(mission.parent/'result.json')['mission_id'],m['mission_id'])
        self.assertFalse(report['publication_authorized'])
    def test_wrong_envelope_does_not_import(self):
        m, mission, ret = self.selection()
        d = codec.loads(codec.unpack(ret.read_bytes())['return.json']); d['manifest_sha256']='0'*64
        ret.write_bytes(codec.pack({'return.json':codec.dumps(d)}))
        self.assertEqual(transfer.import_many(self.root,[ret])['failed'],1)
        self.assertFalse((mission.parent/'result.json').exists())
    def test_clipboard_reuses_windows_primitive_and_fallback(self):
        m, mission, ret = self.selection()
        with patch('encyk_v9.clipboard.copy_windows') as c:
            result=transfer.copy(self.root,m['mission_id']); self.assertTrue(result['ok']); self.assertEqual(c.call_args.args[1].name,m['mission_id']+'.zip'); self.assertEqual(c.call_args.args[1].read_bytes(),mission.read_bytes())
            self.assertIn(m['mission_id']+'_RETURN.zip',result['prompt'])
        with patch('encyk_v9.clipboard.copy_windows',side_effect=OSError('not Windows')):
            self.assertEqual(transfer.copy(self.root,m['mission_id'])['mode'],'MANUAL')
        mission.write_bytes(b'bad')
        with patch('encyk_v9.clipboard.copy_windows') as c:
            with self.assertRaises(Exception): transfer.copy(self.root,m['mission_id'])
            c.assert_not_called()
    def test_enr_clipboard_uses_actual_v10_instruction_filename(self):
        mid='ENR-'+'a'*32; files={'LIRE_MOI.md':b'Exact V10 extraction instructions'}
        m={'format':'encyk.v9.pack/1','kind':'ENR','mission_id':mid,'generation_id':'fixture','files':{k:codec.sha(v) for k,v in files.items()}}
        m['manifest_sha256']=codec.sha(codec.dumps(m));files['manifest.json']=codec.dumps(m)
        path=self.root/'missions'/mid/'mission.zip';codec.atomic(path,codec.pack(files))
        with patch('encyk_v9.clipboard.copy_windows') as c:
            result=transfer.copy(self.root,mid);self.assertIn('Exact V10 extraction instructions',result['prompt']);self.assertEqual(c.call_args.args[1].name,mid+'.zip');self.assertEqual(c.call_args.args[1].read_bytes(),path.read_bytes())
    def test_stage_explicit_refs_and_import(self):
        staged=self.root/'staged';p1=staged/'REFERENCES_NATIVES/arketype/models.md';p1.parent.mkdir(parents=True);p1.write_text('ARK-01 example',encoding='utf8')
        (staged/'private.txt').write_text('not staged',encoding='utf8')
        out=self.root/'inputs.zip';r=lib.prepare_inputs(staged,out);self.assertEqual(r['entries'],1)
        self.assertNotIn('private.txt',codec.unpack(out.read_bytes()))
        result=lib.compile_bundle(self.root,out);self.assertEqual(result['native_reference_entries'],1)
        with self.assertRaises(ValueError):lib.prepare_inputs(staged,out)
    def test_unsafe_staging_refused(self):
        staged=self.root/'staged/REFERENCES_NATIVES';staged.mkdir(parents=True);(staged/'NUL.md').write_text('bad')
        with self.assertRaises(ValueError):lib.prepare_inputs(staged.parent,self.root/'inputs.zip')
        self.assertFalse((self.root/'inputs.zip').exists())
    def test_station_http_group_and_transfer(self):
        m, mission, ret = self.selection()
        c=station.Controller(self.root);server=station.LocalServer(('127.0.0.1',0),c);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url='http://127.0.0.1:'+str(server.server_port)
        def req(path,data=None,token=True):
            with urllib.request.urlopen(urllib.request.Request(url+path,data=data,headers={'X-EncyK-Token':c.token} if token else {}),timeout=30) as r:return r.read()
        try:
            with patch('encyk_v9.clipboard.copy_windows',side_effect=OSError('fixture')):
                r=json.loads(req('/api/clipboard',json.dumps({'mission_id':m['mission_id']}).encode()));self.assertEqual(r['mode'],'MANUAL')
                with self.assertRaises(urllib.error.HTTPError):req('/api/clipboard',b'{"library":true}',token=False)
            self.assertEqual(req('/api/mission?id='+m['mission_id']),mission.read_bytes())
            up=json.loads(req('/api/upload?kind=zip',ret.read_bytes()))['upload_id'];j=json.loads(req('/api/start',json.dumps({'action':'import-returns','upload_ids':[up]}).encode()))['job_id'];c.process.wait(timeout=30)
            status=json.loads(req('/api/job?id='+j));self.assertEqual(status['state'],'DONE',status['log']);self.assertEqual(json.loads(req('/api/result?id='+j))['failed'],0)
        finally:
            if c.process and c.process.poll() is None:c.process.wait(timeout=30)
            server.shutdown();server.server_close();thread.join(timeout=3)

if __name__=='__main__': unittest.main()
