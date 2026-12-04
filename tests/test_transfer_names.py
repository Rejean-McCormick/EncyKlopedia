"""File naming, without changing existing mission identity or return contract."""
import unittest
from unittest.mock import patch
from test_v9 import V9 as Fixture
from encyk_v9 import clipboard
from encyk_v9.codec import dumps, loads, pack, unpack, sha
from encyk_v9.sdk import read_pack,build
from encyk_v9.store import tx

class TransferNames(unittest.TestCase):
    setUp=Fixture.setUp; add=Fixture.add; activate=Fixture.activate; prep=Fixture.prep; enr=Fixture.enr; fact=Fixture.fact
    def test_new_sel_and_enr_return_names(self):
        cid=self.add();self.activate();j=self.prep()['mission'];m,fs=read_pack(self.e.path(j));self.assertEqual(self.e.path(j).name,j+'.zip')
        for key in [j+'.zip',j+'_RETURN.zip']:self.assertIn(key,fs['INSTRUCTIONS.md'].decode())
        with patch.object(clipboard,'copy_windows') as cp:
            a=clipboard.transfer(self.e,'mission',j,sha(self.e.pack_bytes(j)));self.assertTrue(a['ok']);self.assertIn(j+'_RETURN.zip',cp.call_args.args[0]);self.assertEqual(cp.call_args.args[1].name,j+'.zip')
        ret=self.p/(j+'_RETURN.zip');ret.write_bytes(build(m,fs,{'decisions':[{'candidate_id':cid,'decision':'SELECT','reason':'Pertinent'}]}));self.assertEqual(self.e.import_return(ret.read_bytes())['accepted'],1)
        j=self.prep()['mission'];m,fs=read_pack(self.e.path(j));self.assertEqual(m['kind'],'ENR');self.assertIn(j+'_RETURN.zip',fs['INSTRUCTIONS.md'].decode());self.assertEqual(clipboard.bundle(self.e,'mission',j)[2],fs['INSTRUCTIONS.md'].decode())
    def test_old_pack_immutable_and_return_accepted(self):
        j=self.enr();m,fs=read_pack(self.e.path(j));fs['INSTRUCTIONS.md']=b'Old mission. Return RETURN.zip.';m['files']['INSTRUCTIONS.md']=sha(fs['INSTRUCTIONS.md']);m.pop('manifest_sha256');m['manifest_sha256']=sha(dumps(m));fs['manifest.json']=dumps(m);raw=pack(fs)
        self.e.path(j).write_bytes(raw)
        with self.e.connection() as c,tx(c):c.execute('UPDATE missions SET manifest=?,pack_hash=? WHERE id=?',(dumps(m),sha(raw),j))
        before=self.e.state()['counts'];path,offered,prompt,h=clipboard.bundle(self.e,'mission',j);self.assertEqual(offered,raw);self.assertEqual(h,sha(raw));self.assertIn(j+'_RETURN.zip',prompt);self.assertIn('transport uniquement',prompt);self.assertEqual(self.e.path(j).read_bytes(),raw);self.assertEqual(self.e.state()['counts'],before)
        f=self.fact(j);r=build(m,fs,{'facts':[f],'coverage':{f['source_id']:{'state':'processed'}}});self.assertEqual(self.e.import_return(r)['new_claims'],1)

del Fixture
