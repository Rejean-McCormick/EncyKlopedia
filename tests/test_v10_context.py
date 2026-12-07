"""Permanent context: immutable references, explicit configured input, real HTTP transfer."""
import json, tempfile, threading, unittest, urllib.request, urllib.error
from pathlib import Path
from unittest.mock import patch
from encyk_v9 import codec, library as old
from encyk_v10 import reference_library as lib, transfer, station, production as p

class ContextTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'collection';self.root.mkdir()
    def tearDown(self):self.tmp.cleanup()
    def test_initial_preview_and_exact_transfer(self):
        self.assertFalse(lib.context_info(self.root)['ready']);self.assertFalse((self.root/'reference-library').exists())
        with self.assertRaises(ValueError):transfer.copy(self.root)
        r=lib.compile(self.root,preserve=True);h,fs,m=lib.current(self.root)
        self.assertEqual(r['sha256'],h);self.assertEqual(r['native_reference_entries'],0)
        self.assertEqual(fs[lib.CONTEXT],lib.BUILTINS[lib.CONTEXT].read_bytes());self.assertIn(lib.CONSTITUTION,fs)
        self.assertEqual(r['context_sha256'],codec.sha(fs[lib.CONTEXT]));self.assertEqual(lib.pin(self.root)['context_version'],lib.CONTEXT_VERSION)
        with patch('encyk_v9.clipboard.copy_windows') as cp:
            out=transfer.copy(self.root);self.assertTrue(out['ok']);self.assertEqual(cp.call_args.args[1],Path(r['path']));self.assertEqual(cp.call_args.args[0],out['prompt']);self.assertIn(h,out['prompt']);self.assertIn('<mission_id>_RETURN.zip',out['prompt'])
        with patch('encyk_v9.clipboard.copy_windows',side_effect=OSError('fixture')):
            out=transfer.copy(self.root);self.assertEqual(out['mode'],'MANUAL');self.assertEqual(out['sha256'],h)
        self.assertEqual(lib.compile(self.root,preserve=True)['sha256'],h)
    def test_upgrade_legacy_head_without_losing_references_or_missions(self):
        # Create a pre-update V10 archive with an explicit native reference.
        name='REFERENCES_NATIVES/arketype/custom.md';files={'catalogue.json':(lib.BASE/'references/catalogue.json').read_bytes(),name:b'custom model'}
        files[lib.INDEX]=old.build_search_index(files)
        files[lib.MANIFEST]=codec.dumps({'format':'encyk.v10.reference-library/1','authority':'REFERENCE_ONLY_NOT_SOURCE_EVIDENCE','catalogue_sha256':codec.sha(files['catalogue.json']),'files':{k:codec.sha(v) for k,v in files.items()},'origins':{'catalogue.json':'LOCAL_UNESCO_CATALOGUE',name:'EXPLICIT_HASHED_INPUT'}})
        raw=codec.pack(files);h=codec.sha(raw);archive=self.root/'reference-library'/(h+'.zip');codec.atomic(archive,raw);p.write(self.root/'reference-library/head.json',{'sha256':h})
        mission=self.root/'missions/old/mission.zip';codec.atomic(mission,b'previous immutable mission');before=p.digest(mission)
        self.assertFalse(lib.context_info(self.root)['ready']);self.assertEqual(lib.pin(self.root)['native_reference_entries'],1)
        result=lib.compile(self.root,preserve=True);self.assertNotEqual(result['sha256'],h);self.assertEqual(lib.current(self.root)[1][name],b'custom model');self.assertEqual(archive.read_bytes(),raw);self.assertEqual(p.digest(mission),before)
        self.assertEqual(lib.search(self.root,'custom model')['matches'][0]['path'],name)
    def partner_config(self):
        c={}
        for key,paths in lib.PARTNER_REFERENCES.items():
            base=self.root.parent/key;base.mkdir();c[key]=str(base)
            for rel in paths:
                f=base/rel;f.parent.mkdir(parents=True,exist_ok=True);f.write_text('fixture '+key+' '+rel,encoding='utf-8')
            (base/'private.txt').write_text('must not be copied')
        cfg=self.root.parent/'config.json';p.write(cfg,c);return cfg,c
    def test_explicit_allowlist_and_failed_update_preserves_head(self):
        cfg,c=self.partner_config();r=lib.compile(self.root,preserve=True,partner_config=cfg);h,fs,m=lib.current(self.root)
        self.assertEqual(r['native_reference_entries'],sum(map(len,lib.PARTNER_REFERENCES.values())))
        self.assertNotIn('private.txt',' '.join(fs));self.assertFalse(any(str(self.root.parent) in k for k in fs))
        self.assertEqual(m['origins']['REFERENCES_NATIVES/arketype/catalogue.json'],'EXPLICIT_CONFIGURED_PARTNER_REFERENCE')
        (Path(c['arketype'])/'catalogue.json').unlink()
        with self.assertRaises(ValueError):lib.compile(self.root,preserve=True,partner_config=cfg)
        self.assertEqual(lib.pin(self.root)['sha256'],h)
    def test_http_preparation_and_pinned_download(self):
        cfg,_=self.partner_config();c=station.Controller(self.root,cfg);server=station.LocalServer(('127.0.0.1',0),c);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url='http://127.0.0.1:'+str(server.server_port)
        def req(path,data=None,token=True):
            with urllib.request.urlopen(urllib.request.Request(url+path,data=data,headers={'X-EncyK-Token':c.token} if token else {}),timeout=30) as r:return r.read()
        try:
            self.assertIn(b'copyContext',req('/'));self.assertFalse(json.loads(req('/api/context'))['ready'])
            with self.assertRaises(urllib.error.HTTPError):req('/api/context',token=False)
            j=json.loads(req('/api/start',b'{"action":"library-context","partners":true}'))['job_id'];c.process.wait(timeout=30);self.assertEqual(c.job(j)['state'],'DONE',c.job(j)['log'])
            info=json.loads(req('/api/context'));self.assertTrue(info['ready']);h=info['sha256'];raw=req('/api/library-archive?sha256='+h);self.assertEqual(codec.sha(raw),h)
            with patch('encyk_v9.clipboard.copy_windows',side_effect=OSError('fixture')):
                out=json.loads(req('/api/clipboard',b'{"library":true}'));self.assertEqual(out['prompt'],info['prompt']);self.assertEqual(out['sha256'],h)
            # An explicit rebuild of the minimal library doesn't invalidate the older download.
            lib.compile(self.root);self.assertEqual(req('/api/library-archive?sha256='+h),raw)
            with self.assertRaises(urllib.error.HTTPError):req('/api/library-archive?sha256=../secret')
        finally:
            if c.process and c.process.poll() is None:c.process.wait(timeout=30)
            server.shutdown();server.server_close();thread.join(timeout=3)

if __name__=='__main__':unittest.main()
