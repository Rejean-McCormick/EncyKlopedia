"""Live counters must be observations, not extra transactions or semantic changes."""
import threading,time,unittest
from unittest.mock import patch
from test_v9 import V9 as Fixture
from encyk_v9.codec import pack,dumps
from encyk_v9.server import Station
from encyk_v9 import services

class Activity(unittest.TestCase):
    setUp=Fixture.setUp;add=Fixture.add;activate=Fixture.activate;prep=Fixture.prep;envelope=Fixture.envelope;send=Fixture.send;fact=Fixture.fact;enr=Fixture.enr
    def test_real_import_counters_after_commit(self):
        j=self.enr();raw=pack({'return.json':dumps(self.envelope(j,facts=[self.fact(j)],coverage={}))})
        self.e.deposit(raw);self.e.deposit(b'not a zip');events=[]
        def report(phase,**d):
            events.append((phase,d.copy(),self.e.state()['counts']['claims']))
        out=self.e.drain(progress=report);self.assertEqual(len(out),2)
        self.assertEqual(events[0][1]['done'],0);self.assertEqual(events[-1][1]['done'],2)
        self.assertEqual(events[-1][1]['total'],2);self.assertEqual(events[-1][1]['imported'],1);self.assertEqual(events[-1][1]['refused'],1)
        self.assertEqual(events[-1][2],1);self.assertEqual(self.e.drain(),[])
    def test_refill_reports_actual_post_and_material(self):
        self.add();self.activate();events=[]
        result=self.e.refill(progress=lambda phase,**d:events.append((phase,d)))
        self.assertTrue(result);self.assertTrue(any(p=='materialize' and d['lane']==1 and d['total']>0 for p,d in events));self.assertTrue(any(p=='package' and d['documents']>0 for p,d in events))
        self.assertEqual(self.e.state()['lanes'][0]['job']['status'],'READY')
    def test_discovery_progress(self):
        events=[];r=self.e.discovery(self.b,progress=lambda phase,**d:events.append((phase,d)))
        self.assertTrue(events);self.assertEqual(events[-1][0],'discovery');self.assertEqual(events[-1][1]['units'],800-r['remaining_budget']);self.assertEqual(events[-1][1]['routes'],r['candidate_routes'])
    def test_live_activity_without_database_read(self):
        station=Station(self.e);op=station.submit('returns',{});self.assertEqual(station.activity()['queued'][0]['id'],op['id']);entered=threading.Event();release=threading.Event()
        def command(e,kind,p,urgent,progress=None):
            progress('import',done=3,total=9,unit='returns');entered.set();release.wait(5);return {}
        with patch.object(services,'command',side_effect=command):
            worker=threading.Thread(target=station.run,daemon=True);worker.start()
            try:
                self.assertTrue(entered.wait(5))
                with patch.object(self.e,'connection',side_effect=AssertionError('no database read allowed')):
                    a=station.activity();self.assertEqual(a['current']['done'],3);self.assertEqual(a['current']['total'],9);self.assertEqual(a['queued'],[])
                release.set();station.q.join();a=station.activity();self.assertIsNone(a['current']);self.assertEqual(a['last']['status'],'DONE')
            finally:
                release.set();station.q.put((99,0,'','STOP',{}));worker.join(5)

del Fixture
