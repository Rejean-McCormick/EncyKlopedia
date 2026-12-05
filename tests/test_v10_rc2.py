"""RC2 safety and portability regressions; no external resources required."""
import io, tempfile, unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch, Mock
from encyk_v10 import terrain, production as p, station, reference_library as lib
from encyk_v9 import codec

class RC2(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.base=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def test_preflight_refuses_source_root_and_known_registry(self):
        self.assertTrue(terrain.collection_conflicts(terrain.BASE))
        self.assertTrue(terrain.collection_conflicts(terrain.BASE/'references'/'future'))
        self.assertFalse(terrain.collection_conflicts(terrain.BASE/'private-data-example'))
        legacy=self.base/'old';legacy.mkdir();(legacy/'mesh.sqlite').write_bytes(b'old')
        self.assertEqual(terrain.report(legacy/'future')['state'],'BLOCKED')
        self.assertFalse((legacy/'future').exists())
        self.assertEqual((legacy/'mesh.sqlite').read_bytes(),b'old')
    def test_native_workspace_preflight_report_written(self):
        p.write(self.base/'kristal.workspace.json',{})
        root=self.base/'new';out=self.base/'report.json'
        with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
            self.assertEqual(p.main(['--collection',str(root),'terrain-check','--output',str(out)]),2)
        self.assertEqual(p.load(out)['state'],'BLOCKED');self.assertFalse(root.exists())
    def test_station_rejects_partner_overlap_before_creation(self):
        partner=self.base/'partner';partner.mkdir();config=self.base/'config.json';p.write(config,{'skope':str(partner)})
        root=partner/'new'
        with self.assertRaisesRegex(ValueError,'configured resource: skope'):station.Controller(root,config)
        self.assertFalse(root.exists())
        with patch('encyk_v10.station.serve') as serve,redirect_stderr(io.StringIO()):
            self.assertEqual(p.main(['--collection',str(root),'station','--config',str(config)]),2);serve.assert_not_called()
        self.assertFalse(root.exists())
    def test_config_overlap_precedes_partner_import(self):
        source=self.base/'sources';source.mkdir();index=source/'index.sqlite';index.write_bytes(b'fixture');config=self.base/'config.json';p.write(config,{'index':str(index)})
        with patch('encyk_v10.production.config') as external,redirect_stderr(io.StringIO()):
            self.assertEqual(p.main(['--collection',str(source),'run','--config',str(config),'--phase','FOUNDATION','--batch-id','one']),2);external.assert_not_called()
        self.assertFalse((source/'writer.lock').exists());self.assertEqual(index.read_bytes(),b'fixture')
    def test_windows_reference_names_rejected_before_compile(self):
        for name in ('NUL.md','aux.txt','COM1.json','LPT².md','bad?.md','a/CON.md','folder./x.md','folder /x.md','a<.md'):
            path='REFERENCES_NATIVES/'+name
            self.assertFalse(lib.permitted(path),path)
            raw=b'test';spec={'format':'encyk.v10.reference-inputs/1','files':{path:codec.sha(raw)}}
            bundle=self.base/'bad.zip';bundle.write_bytes(codec.pack({'REFERENCE_INPUTS.json':codec.dumps(spec),path:raw}))
            with self.assertRaises(ValueError):lib.compile_bundle(self.base,bundle)
        self.assertFalse((self.base/'reference-library').exists())
        self.assertTrue(lib.permitted('REFERENCES_NATIVES/arketype/Modèles.md'))
    def test_history_probe_does_not_contend_with_own_worker(self):
        ctl=station.Controller(self.base);ctl.active='a'*32;ctl.process=Mock();ctl.process.poll.return_value=None
        with patch('encyk_v10.station.writer_lock',side_effect=AssertionError('Do not probe own running worker')):
            self.assertEqual(ctl.runner_active(),ctl.active)
    def test_invalid_action_rejected(self):
        ctl=station.Controller(self.base)
        for value in (None,[],{}, {'action':None}):
            with self.assertRaises(ValueError):ctl.start(value)
        self.assertFalse((ctl.base/'latest.json').exists())

if __name__=='__main__':unittest.main()
