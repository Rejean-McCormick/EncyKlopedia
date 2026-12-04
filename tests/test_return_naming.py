"""Return name stays tied to the verified manifest across successive missions."""
import os,subprocess,sys,unittest,zipfile
from pathlib import Path
from test_v9 import V9 as Fixture
from encyk_v9 import clipboard
from encyk_v9.codec import dumps,loads,unpack
from encyk_v9.sdk import default_return_name,read_pack

class ReturnNaming(unittest.TestCase):
    setUp=Fixture.setUp;add=Fixture.add;activate=Fixture.activate;prep=Fixture.prep;fact=Fixture.fact
    def test_context_rule(self):
        prompt=clipboard.bundle(self.e,'library')[2]
        for token in ('mission_id','_RETURN.zip','manifest.json','--out','précédente','preuves'):
            self.assertIn(token,prompt)
    def exercise_embedded(self,j,data):
        m,fs=read_pack(self.e.path(j));name=j+'_RETURN.zip'
        text=fs['INSTRUCTIONS.md'].decode('utf8')
        self.assertIn('Nom exact du fichier de retour : '+name,text.split('\n\n')[0])
        self.assertIn('--out '+name,text);self.assertIn('lien de téléchargement de ce fichier exact',text)
        self.assertEqual(clipboard.bundle(self.e,'mission',j)[2],text)
        cwd=self.p/j;cwd.mkdir();incoming=cwd/'telechargement (2).zip';incoming.write_bytes(self.e.pack_bytes(j))
        with zipfile.ZipFile(incoming) as z:z.extractall(cwd)
        (cwd/'data.json').write_text(dumps(data),encoding='utf8')
        env=dict(os.environ);env.pop('PYTHONPATH',None)
        result=subprocess.run([sys.executable,'-m','encyk_v9.sdk','build',incoming.name,'--data','data.json'],cwd=cwd,env=env,check=True,capture_output=True,text=True)
        self.assertEqual(result.stdout.strip(),name);out=cwd/name;self.assertTrue(out.is_file());self.assertFalse((cwd/'RETURN.zip').exists())
        raw=out.read_bytes();self.assertEqual(loads(unpack(raw)['return.json'])['mission_id'],j)
        return self.e.import_return(raw)
    def test_embedded_sdk_sel_then_enr(self):
        cid=self.add();self.activate();sel=self.prep()['mission']
        r=self.exercise_embedded(sel,{'decisions':[{'candidate_id':cid,'decision':'SELECT','reason':'Pertinent'}]});self.assertEqual(r['accepted'],1)
        enr=self.prep()['mission'];self.assertNotEqual(sel,enr);f=self.fact(enr)
        r=self.exercise_embedded(enr,{'facts':[f],'coverage':{f['source_id']:{'state':'processed'}}});self.assertEqual(r['new_claims'],1)
    def test_invalid_manifest_id_cannot_be_output_path(self):
        for mid in ('../RETURN','SEL-'+'a'*32,'ENR-'+'A'*32):
            with self.assertRaises(ValueError):default_return_name({'format':'encyk.v9.pack/1','kind':'ENR','mission_id':mid})

del Fixture
