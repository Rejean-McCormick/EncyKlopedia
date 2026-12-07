"""Portable V10 input contract, using the same adapter as the importer."""
import os, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
from encyk_v9 import codec, sdk, enr_contract as c
from encyk_v10 import documentary, production as p
import test_v10_posts as fixtures

class ENRContractTests(unittest.TestCase):
    def setUp(self):
        self.m={'format':'encyk.v9.pack/1','kind':'ENR','mission_id':'ENR-'+'a'*32,'generation_id':'test','manifest_sha256':'test','enr_input_contract':c.VERSION,'facets':[['FOUNDATION','one']], 'source_scope':[{'source_id':'s','file':'s.txt','nodes':[{'id':'Q1'}]}]}
        self.fs={'s.txt':b'First sentence. Other sentence.','properties.json':b'{"P31":{}}'}
        self.f={'source_id':'s','subject_id':'Q1','predicate':'P31','object':{'type':'text','value':'test'},'statement':'test','quote':'First sentence','context':{}}
    def build(self,coverage=None,**updates):
        data={'facts':[{**self.f,**updates}],'coverage':{'s':{'state':'incomplete','note':'partial'}} if coverage is None else coverage,'proposals':[{'statement':'reserve'}]}
        return codec.loads(codec.unpack(sdk.build(self.m,self.fs,data))['return.json'])
    def test_mechanical_fields_and_preserve_reserves(self):
        d=self.build([{'source_id':'s','status':'PARTIAL','notes':'partial','reserves':['reserve']}]);self.assertEqual(d['facts'][0]['facets'],self.m['facets']);self.assertEqual(d['facts'][0]['start_offset'],0);self.assertEqual(d['coverage']['s']['state'],'incomplete');self.assertIn('reserve',d['coverage']['s']['note']);self.assertEqual(d['proposals'],[{'statement':'reserve'}]);self.assertEqual(c.normalize(self.m,d),d)
    def test_invalid_scope_and_ambiguous_coverage(self):
        for bad in ({}, {'s':{'state':None}}, [{'source_id':'s','status':'PARTIAL'}]*2, {'x':{'state':'incomplete'}}, {'s':{'state':'unknown'}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError): self.build(bad)
        for changes in ({'predicate':'P99'},{'subject_id':'Q9'},{'quote':'Not present'}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):self.build(**changes)
    def test_legacy_sdk_unchanged(self):
        self.m.pop('enr_input_contract');d=self.build([{'source_id':'s','status':'PARTIAL'}],facets=self.m['facets'],start_offset=0);self.assertIsInstance(d['coverage'],list)
    def test_export_portable_build_and_validate_zip(self):
        fixture=fixtures.PostsTests();fixture.setUp()
        try:
            root=fixture.root;path=documentary.export(root,fixture.rs,fixture.cfg,fixture.sa,'one',0,1);m,fs=sdk.read_pack(path);self.assertEqual(m['enr_input_contract'],c.VERSION)
            self.assertIn('FORMAT_RETOUR.md',fs);self.assertLess(len(fs['LIRE_MOI.md']),1200);data=codec.loads(fs['data.template.json']);sid=m['source_scope'][0]['source_id'];self.assertIsNone(data['coverage'][sid]['state']);data['coverage'][sid]={'state':'incomplete','note':'fixture'}
            off=root/'offline';off.mkdir();
            with zipfile.ZipFile(path) as archive:archive.extractall(off)
            (off/'data.json').write_text(codec.dumps(data),encoding='utf8');env={k:v for k,v in os.environ.items() if k!='PYTHONPATH'}
            def run(*args):return subprocess.run([sys.executable,'-B','-m','encyk_v9.sdk',*args],cwd=off,env=env,capture_output=True,text=True)
            self.assertEqual(run('build',str(path),'--data','data.json').returncode,0);out=off/(m['mission_id']+'_RETURN.zip');self.assertTrue(out.exists());self.assertEqual(run('validate',str(path),'--data',str(out)).returncode,0)
            d=codec.loads(codec.unpack(out.read_bytes())['return.json']);d['mission_id']='wrong';out.write_bytes(codec.pack({'return.json':codec.dumps(d)}));self.assertNotEqual(run('validate',str(path),'--data',str(out)).returncode,0)
        finally:fixture.tearDown()
