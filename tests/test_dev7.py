"""DEV.7: interrupted batches and timing observations, no real Windows claim."""
import unittest,subprocess,sys,re,urllib.request,urllib.error
from pathlib import Path
from test_v9 import V9 as Fixture
from encyk_v9.codec import pack,dumps,loads,unpack
from encyk_v9.admin import audit,audit_zip
from encyk_v9.store import tx

class Dev7(unittest.TestCase):
    setUp=Fixture.setUp;add=Fixture.add;activate=Fixture.activate;prep=Fixture.prep;envelope=Fixture.envelope;send=Fixture.send;fact=Fixture.fact;enr=Fixture.enr
    def raw(self,j):
        return pack({'return.json':dumps(self.envelope(j,facts=[self.fact(j)],coverage={}))})
    def test_resume_batch_missing_ordinals_after_restart(self):
        j=self.enr();raw=self.raw(j);bid=self.e.new_batch(3)['batch_id'];self.e.batch_item(bid,1,raw)
        self.e.start_session();b=self.e.batch_status(bid)[0];self.assertEqual(b['missing_ordinals'],[0,2]);self.assertFalse(b['sealed']);self.assertEqual(self.e.drain(),[])
        self.assertRaisesRegex(ValueError,'BATCH_INCOMPLETE',self.e.seal_batch,bid)
        self.e.batch_item(bid,0,raw);self.e.batch_item(bid,2,raw);self.e.seal_batch(bid);self.assertEqual(len(self.e.drain()),1);self.assertTrue(self.e.batch_status(bid)[0]['all_processed']);self.assertEqual(self.e.state()['counts']['claims'],1)
        a=audit(self.e);d=a['acquisition_metrics']['deposit_metrics'];self.assertEqual(d['distinct_deposits'],1);self.assertEqual(d['processing_seconds']['samples'],1);self.assertEqual(len(a['returns']),3)
        self.assertEqual(a['returns'][0]['elapsed_seconds'],a['returns'][1]['elapsed_seconds']);self.assertEqual(self.e.drain(),[])
    def test_sealed_duplicate_retry_not_blocked_by_open_batch(self):
        j=self.enr();raw=self.raw(j);old=self.e.new_batch(2)['batch_id'];self.e.batch_item(old,0,raw);new=self.e.new_batch(1)['batch_id'];self.e.batch_item(new,0,raw);self.assertEqual(self.e.drain(),[])
        self.e.seal_batch(new);self.assertEqual(len(self.e.drain()),1);self.assertTrue(self.e.batch_status(new)[0]['all_processed']);self.assertFalse(self.e.batch_status(old)[0]['sealed']);self.assertEqual(self.e.batch_status(old)[0]['missing_ordinals'],[1]);self.assertEqual(self.e.state()['counts']['occurrences'],1)
        self.e.batch_item(old,1,raw);self.e.seal_batch(old);self.assertEqual(self.e.drain(),[]);self.assertTrue(self.e.batch_status(old)[0]['all_processed']);self.assertEqual(self.e.state()['counts']['occurrences'],1)
    def test_independent_return_latency_scope_and_privacy(self):
        j=self.enr();raw=self.raw(j);self.e.deposit(raw);self.e.deposit(b'not a zip PRIVATE-WITNESS');self.e.drain()
        a=audit(self.e,True);self.assertEqual(len(a['returns']),2);self.assertTrue(all(r['batch'] is None for r in a['returns']));self.assertTrue(all(r['elapsed_seconds']>=0 and r['wait_seconds']>=0 for r in a['returns']));self.assertEqual(a['acquisition_metrics']['deposit_metrics']['distinct_deposits'],2)
        b=audit(self.e,True,self.b);self.assertEqual(len(b['returns']),1);self.assertEqual(b['acquisition_metrics']['deposit_metrics']['by_state'],{'IMPORTED':1});self.assertEqual(audit(self.e,False,self.b2)['acquisition_metrics']['deposit_metrics']['processing_seconds']['status'],'N/D')
        fs=unpack(audit_zip(self.e,True));self.assertIn(b'wait_seconds',fs['returns.csv']);self.assertFalse(any(b'PRIVATE-WITNESS' in v for v in fs.values()))
    def test_corrupt_staging_preserves_deposit_and_locks(self):
        j=self.enr();h=self.e.deposit(self.raw(j));(self.e.root/'staging'/(h+'.zip')).write_bytes(b'corrupt');self.assertRaises(OSError,self.e.drain);self.assertTrue(self.e.guard.status()['locked']);self.assertEqual(self.e.state()['deposits'][0]['status'],'RECEIVED');self.assertEqual(self.e.state()['counts']['reservations'],1);self.assertEqual(self.e.state()['counts']['claims'],0)
    def test_http_batch_resume_and_explicit_partial(self):
        j=self.enr();raw=self.raw(j);root=Path(__file__).resolve().parents[1];cfg=self.p/'cfg.json';cfg.write_text(dumps(self.cfg));proc=subprocess.Popen([sys.executable,str(root/'ENCYK_V9.py'),'--db',str(self.db),'--config',str(cfg),'serve','--no-browser'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            url=proc.stdout.readline().strip().split('Station V9 : ')[1];html=urllib.request.urlopen(url,timeout=5).read().decode();tok=re.search(r"const token='([^']+)'",html)[1]
            def req(path,body=None):
                binary=isinstance(body,bytes);return loads(urllib.request.urlopen(urllib.request.Request(url+path,data=body if binary else None if body is None else dumps(body).encode(),headers={'X-Encyk-Token':tok,'Content-Type':'application/zip' if binary else 'application/json'}),timeout=10).read())
            bid=req('api/batch-new',{'expected':2})['batch_id'];req('api/deposit?batch='+bid+'&ordinal=1',raw);self.assertEqual(req('api/return-batches?id='+bid)[0]['missing_ordinals'],[0]);
            with self.assertRaises(urllib.error.HTTPError) as ex:req('api/batch-seal',{'batch_id':bid})
            self.assertEqual(ex.exception.code,400);self.assertFalse(req('api/return-batches?id='+bid)[0]['sealed']);req('api/deposit?batch='+bid+'&ordinal=0',raw);self.assertTrue(req('api/batch-seal',{'batch_id':bid})[0]['sealed']);
            empty=req('api/batch-new',{'expected':1})['batch_id'];self.assertTrue(req('api/batch-seal',{'batch_id':empty,'allow_incomplete':True})[0]['sealed']);self.assertEqual(req('api/return-batches?id='+empty)[0]['missing_ordinals'],[0]);req('api/shutdown',{});self.assertEqual(proc.wait(timeout=10),0)
        finally:
            if proc.poll() is None:proc.kill();proc.wait(timeout=5)
            proc.stdout.close();proc.stderr.close()

    def test_terrain_optional_browser_and_load_statuses(self):
        from tools.qualify_environment import run
        from unittest.mock import patch
        from subprocess import CompletedProcess
        self.cfg['reader_python']=[];before=self.e.state()['counts'];scratch=self.p/'probe';out=self.p/'probe.zip'
        with patch('tools.qualify_environment.subprocess.run',return_value=CompletedProcess([],0,'','Ran 1 test in 1s\nOK (skipped=1)')) as b,patch('tools.benchmark_combined.run',return_value={'scope':'fixture-stub','baseline_assertions':400000}) as load:
            # The benchmark and browser execution are mocked here; only reporting behavior is tested.
            r=run(self.cfg,scratch,out,10,1,browser=True,load=True)
        self.assertEqual(r['checks']['browser_fixture']['status'],'NOT_EXECUTED');self.assertEqual(r['checks']['synthetic_load']['benchmark']['baseline_assertions'],400000);load.assert_called_once_with(400000,1000)
        self.assertEqual(r['counts']['claims'],0);self.assertEqual(r['counts']['missions'],0);self.assertEqual(before,self.e.state()['counts']);self.assertNotIn(str(self.p).encode(),unpack(out.read_bytes())['terrain.json'])

del Fixture
