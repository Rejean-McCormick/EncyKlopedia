import unittest,os,sqlite3, tempfile
from pathlib import Path
from test_v9 import V9 as Fixture
from encyk_v9.admin import audit,audit_zip
from encyk_v9.codec import unpack,loads,sha
from encyk_v9.store import tx,counts
from encyk_v9 import library

class Dev6(unittest.TestCase):
    setUp=Fixture.setUp;add=Fixture.add;activate=Fixture.activate;prep=Fixture.prep;envelope=Fixture.envelope;send=Fixture.send;fact=Fixture.fact;enr=Fixture.enr
    def test_audit_admissibility_exact_and_scope(self):
        self.add();self.add(self.b2);self.add(pid=2,state='NOISE_FILTERED');self.activate();self.prep()
        before=self.e.state()['counts'];a=audit(self.e,True);s=a['stock_admissibility']['branches'];self.assertEqual(len(s),88)
        self.assertEqual(s[self.b]['excluded_reserved'],1);self.assertEqual(s[self.b]['excluded_state'],1);self.assertEqual(s[self.b]['noise_filtered'],1);self.assertEqual(s[self.b2]['admissible'],0)
        with self.e.connection(True) as c:
            for b,d in s.items():
                self.assertEqual(d['total'],d['admissible']+d['excluded_reserved']+d['excluded_state']);self.assertEqual(d['admissible_pending'],len(self.e.stock(c,b,'PENDING',10000)));self.assertEqual(d['admissible_selected'],len(self.e.stock(c,b,'SELECTED',10000)))
        b=audit(self.e,False,self.b);self.assertEqual(list(b['stock_admissibility']['branches']),[self.b]);self.assertEqual(b['section_sample']['status'],'N/D');self.assertEqual(before,self.e.state()['counts'])
    def test_audit_manifest_observations_and_receipts(self):
        j=self.enr();f=self.fact(j);self.send(self.envelope(j,facts=[f,{**f,'subject_id':'invented'}],coverage={}))
        a=audit(self.e,True,self.b);r=a['acquisition_metrics']['receipt_metrics'];self.assertEqual((r['new_claims'],r['accepted'],r['invalid'],r['denominator']), (1,1,1,2));self.assertEqual(r['invalid_rate'],.5)
        fs=unpack(audit_zip(self.e,True,self.b));m=loads(fs['manifest.json']);self.assertEqual(set(m['files']),set(fs)-{'manifest.json'});self.assertTrue(all(sha(fs[k])==v for k,v in m['files'].items()));self.assertIn('schema',m);self.assertIn('sql_snapshot_utc',m);self.assertIn('external_observation_utc',m);self.assertIn('registry.json',fs);self.assertIn('stock_admissibility.json',fs)
        self.assertFalse(any(str(self.p).encode() in v for v in fs.values()));self.assertEqual(a['acquisition_metrics']['human_actions']['status'],'N/D')
    def test_audit_missing_reference_and_library(self):
        library.compile_library(self.e);a=audit(self.e,True);self.assertEqual(a['reference_observation']['library']['status'],'VERIFIED');self.assertEqual(a['anomalies'],[])
        path=self.e.root/'library'/(a['reference_observation']['library']['sha256']+'.zip');path.write_bytes(b'tampered');Path(self.cfg['xml']).unlink();b=audit(self.e,True);self.assertEqual(b['profile_status']['status'],'PARTIAL');self.assertEqual(b['reference_observation']['library']['status'],'HASH_MISMATCH');self.assertIn({'code':'LIBRARY_MISSING_OR_ALTERED'},b['anomalies'])

    def test_terrain_probe_isolated_and_redacted(self):
        from tools.qualify_environment import run
        from encyk_v9.codec import sha
        self.cfg['reader_python']=[]
        with sqlite3.connect(self.cfg['wiki']) as c:
            c.execute('DROP INDEX titles');c.execute('CREATE INDEX idx_wiki_pages_title ON wiki_pages(ns,title)')
        original={k:sha(Path(self.cfg[k]).read_bytes()) for k in ('wiki','wikidata','direct','xml')};before=self.e.state()['counts'];out=self.p/'terrain.zip';scratch=self.p/'terrain-scratch'
        a=run(self.cfg,scratch,out,10,2);self.assertEqual(a['counts']['claims'],0);self.assertEqual(a['counts']['missions'],0);self.assertFalse(a['production_active']);self.assertEqual(a['checks']['raw_wikidata']['status'],'UNAVAILABLE');self.assertEqual(a['checks']['native_clipboard']['status'],'NOT_EXECUTED');self.assertEqual(a['checks']['references']['status'],'OK');self.assertTrue(a['checks']['references']['plans']['title']['indexed']);self.assertEqual(a['checks']['discovery']['status'],'OK');self.assertEqual(a['checks']['sample_xml']['status'],'OK');self.assertEqual(original,{k:sha(Path(self.cfg[k]).read_bytes()) for k in original});self.assertEqual(before,self.e.state()['counts']);fs=unpack(out.read_bytes());m=loads(fs['manifest.json']);self.assertTrue(all(sha(fs[k])==v for k,v in m['files'].items()));self.assertFalse(str(self.p).encode() in fs['terrain.json']);self.assertRaises(FileExistsError,run,self.cfg,scratch,out,10,2)

del Fixture
