"""DEV.5: verified labels, observed statistics, bounded Mesh traversal and startup."""
import unittest,sqlite3,sys,subprocess,threading,time,csv,io,os
from pathlib import Path
from contextlib import closing
from test_v9 import V9 as Fixture
from encyk_v9.store import tx,meta,counts
from encyk_v9.codec import dumps,loads,unpack
from encyk_v9.references import References,seed_humans,count_external_people
from encyk_v9.admin import explorer,audit,audit_zip
from encyk_v9.server import Station

class Dev5(unittest.TestCase):
    setUp=Fixture.setUp;add=Fixture.add;activate=Fixture.activate;prep=Fixture.prep;envelope=Fixture.envelope;send=Fixture.send;fact=Fixture.fact;enr=Fixture.enr
    def test_seed_multilingual_search_and_measured_count(self):
        with closing(sqlite3.connect(self.cfg['wikidata'])) as w,w:
            w.execute("UPDATE entity SET label_fr='Émilie Recherche',label_en='Emilia Research' WHERE id=42")
            w.execute("UPDATE entity SET label_fr='Émilie Recherche',label_en='Emilia Research' WHERE id=43")
        with self.e.connection() as c:seed_humans(c,self.cfg['wikidata'],['Q42','Q43'])
        r=explorer(self.e,'emilie recherche',limit=1,kind='PERSON');self.assertEqual(r['mesh_people'],2);self.assertIsNone(r['external_index_total']);self.assertIsNotNone(r['next_cursor'])
        r2=explorer(self.e,'emilie recherche',limit=1,after=r['next_cursor'],kind='PERSON');self.assertNotEqual(r['nodes'][0]['id'],r2['nodes'][0]['id']);self.assertEqual(len(explorer(self.e,'Emilia Research')['nodes']),2);self.assertEqual(len(explorer(self.e,'%')['nodes']),0)
        r=count_external_people(self.e);self.assertEqual(r['total'],2);self.assertIn('SEARCH entity_edge',r['plan'][0] if 'SEARCH entity_edge' in r['plan'][0] else ' '.join(r['plan']));self.assertEqual(explorer(self.e)['external_index_total'],2);self.assertEqual(audit(self.e)['human_mesh']['external_total'],2)
        with closing(sqlite3.connect(self.cfg['wikidata'])) as w,w:w.execute('INSERT INTO entity_edge VALUES (44,31,5)')
        self.assertEqual(explorer(self.e)['external_index_total_status'],'STALE_OR_UNAVAILABLE');self.assertEqual(explorer(self.e)['mesh_people'],2);self.assertEqual(count_external_people(self.e)['total'],3)
    def test_external_count_refuses_unindexed_or_incomplete(self):
        with closing(sqlite3.connect(self.cfg['wikidata'])) as w,w:w.execute('DROP INDEX inverse')
        with self.assertRaisesRegex(ValueError,'Index inverse'):count_external_people(self.e)
        self.assertIsNone(explorer(self.e)['external_index_total'])
        with closing(sqlite3.connect(self.cfg['wikidata'])) as w,w:w.execute("UPDATE meta SET value='0' WHERE key='complete'")
        with self.assertRaisesRegex(ValueError,'incomplet'):count_external_people(self.e)
    def test_mesh_prolific_person_keyset_and_budget(self):
        with self.e.connection(True) as c:anchor=c.execute("SELECT qid FROM mappings WHERE branch=? AND status='SINGLE_P3916_CANDIDATE' LIMIT 1",(self.b,)).fetchone()[0]
        with closing(sqlite3.connect(self.cfg['wikidata'])) as w,w:
            w.execute('INSERT INTO entity_edge VALUES (42,101,?)',(int(anchor[1:]),))
            w.executemany('INSERT INTO entity_edge VALUES (?,170,42)',[(i,) for i in range(1000,1123)])
        with closing(sqlite3.connect(self.cfg['wiki'])) as w,w:
            w.executemany('INSERT INTO wiki_pages VALUES (?,?,?,0,0)',[(i,'Work '+str(i),i) for i in range(1000,1123)])
            w.executemany('INSERT INTO wiki_qid VALUES (?,?)',[(i,'Q'+str(i)) for i in range(1000,1123)])
        with self.e.connection() as c:seed_humans(c,self.cfg['wikidata'],['Q42'])
        # Reopen connection and adapter each window, as after a restart.
        windows=0
        for _ in range(100):
            with self.e.connection() as c,References(self.cfg) as ref:r=ref.expand_mesh(c,self.b,7)
            self.assertLessEqual(r['units'],7);windows+=1
            if r['complete']:break
        else:self.fail('No completion of bounded expansion')
        self.assertGreater(windows,10)
        with self.e.connection(True) as c:
            self.assertEqual(c.execute("SELECT count(DISTINCT a.page) FROM candidates a JOIN routes r ON a.id=r.candidate WHERE r.origin='MESH' AND r.path='170'").fetchone()[0],123);self.assertEqual(counts(c)['claims'],0)
        with self.e.connection() as c,References(self.cfg) as ref:self.assertEqual(ref.expand_mesh(c,self.b,7)['units'],0)
    def test_mesh_yield_preserves_exact_cursor(self):
        with self.e.connection(True) as c:anchor=c.execute("SELECT qid FROM mappings WHERE branch=? AND status='SINGLE_P3916_CANDIDATE' LIMIT 1",(self.b,)).fetchone()[0]
        with closing(sqlite3.connect(self.cfg['wikidata'])) as w,w:w.execute('INSERT INTO entity_edge VALUES (42,101,?)',(int(anchor[1:]),))
        with self.e.connection() as c:seed_humans(c,self.cfg['wikidata'],['Q42'])
        with self.e.connection() as c,References(self.cfg) as ref:
            r=ref.expand_mesh(c,self.b,1);self.assertEqual(r['units'],1);cursor=c.execute("SELECT cursor FROM cursors WHERE branch=? AND route='MESH_SEEDED_PERSON'",(self.b,)).fetchone()[0]
            r=ref.expand_mesh(c,self.b,20,lambda:True);self.assertTrue(r['yielded']);self.assertEqual(r['units'],0);self.assertEqual(c.execute("SELECT cursor FROM cursors WHERE branch=? AND route='MESH_SEEDED_PERSON'",(self.b,)).fetchone()[0],cursor)
            self.assertTrue(ref.expand_mesh(c,self.b,20)['complete']);self.assertGreater(c.execute("SELECT count(*) FROM routes WHERE origin='MESH'").fetchone()[0],0)
    def test_cli_default_library_install_contract(self):
        root=Path(__file__).resolve().parents[1]
        r=subprocess.run([sys.executable,str(root/'ENCYK_V9.py'),'--db',str(self.db),'compile-library'],capture_output=True,text=True,timeout=30)
        self.assertEqual(r.returncode,0,r.stderr);h=loads(r.stdout)['sha256'];self.assertTrue((self.e.root/'library'/(h+'.zip')).is_file());self.assertEqual(self.e.state()['counts']['claims'],0)
    def test_operation_timing_and_discovery_audit(self):
        station=Station(self.e);station.submit('discover',{'branch':self.b});worker=threading.Thread(target=station.run);worker.start()
        try:
            deadline=time.monotonic()+20
            while station.q.unfinished_tasks and time.monotonic()<deadline:time.sleep(.01)
            self.assertFalse(station.q.unfinished_tasks);r=station.snapshot()['operations'][0];self.assertEqual(r['status'],'DONE');self.assertGreaterEqual(r['timing']['elapsed_seconds'],0);self.assertGreater(r['result']['elapsed_seconds'],0);self.assertGreater(r['result']['routes_examined'],0)
            with self.e.connection(True) as c:self.assertEqual(c.execute("SELECT count(*) FROM events WHERE kind='DISCOVERY_WINDOW'").fetchone()[0],1)
            a=audit(self.e,True,self.b);self.assertEqual(a['performance']['timings']['observed_operations'],1);self.assertEqual(a['operations'][0]['elapsed_seconds'],r['timing']['elapsed_seconds']);fs=unpack(audit_zip(self.e,True,self.b));self.assertIn('elapsed_seconds',fs['operations.csv'].decode().splitlines()[0]);self.assertEqual(a['integrity'],['ok'])
        finally:station.stop=True;station.q.put((99,0,'','STOP',{}));worker.join(10)

    def test_clipboard_payload_and_pinned_transfer(self):
        from encyk_v9 import clipboard,library
        from encyk_v9.codec import sha
        from unittest.mock import patch
        import struct
        j=self.enr();before=self.e.state()['counts'];path,raw,prompt,h=clipboard.bundle(self.e,'mission',j);self.assertEqual(sha(raw),h);self.assertEqual(prompt,unpack(raw)['INSTRUCTIONS.md'].decode())
        text,files=clipboard.payloads('Éducation',path);self.assertEqual(text.decode('utf-16le'),'Éducation\x00');self.assertEqual(struct.unpack('<IiiII',files[:20]),(20,0,0,0,1));self.assertEqual(files[20:].decode('utf-16le'),str(path.resolve())+'\x00\x00')
        with patch.object(clipboard,'copy_windows') as cp:
            a=clipboard.transfer(self.e,'mission',j,h);self.assertTrue(a['ok']);cp.assert_called_once_with(prompt,path)
        with patch.object(clipboard,'copy_windows',side_effect=OSError('fixture clipboard busy')):
            a=clipboard.transfer(self.e,'mission',j,h);self.assertFalse(a['ok']);self.assertEqual(a['prompt'],prompt);self.assertEqual(a['sha256'],h)
        self.assertRaises(ValueError,clipboard.transfer,self.e,'mission',j,'0'*64);self.assertRaises(ValueError,clipboard.transfer,self.e,'unknown',str(path));self.assertEqual(before,self.e.state()['counts'])
        lib=clipboard.bundle(self.e,'library');self.assertTrue(library.verify(lib[1]));library.compile_library(self.e);current=clipboard.bundle(self.e,'library');self.assertNotEqual(lib[3],current[3]);self.assertRaises(ValueError,clipboard.bundle,self.e,'library',None,lib[3]);self.assertEqual(before,self.e.state()['counts'])
    def test_http_clipboard_scope_and_hash(self):
        import urllib.request,urllib.error,re
        from encyk_v9.codec import sha
        j=self.enr();root=Path(__file__).resolve().parents[1];cfg=self.p/'cfg.json';cfg.write_text(dumps(self.cfg));proc=subprocess.Popen([sys.executable,str(root/'ENCYK_V9.py'),'--db',str(self.db),'--config',str(cfg),'serve','--no-browser'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            url=proc.stdout.readline().strip().split('Station V9 : ')[1];html=urllib.request.urlopen(url,timeout=5).read().decode();tok=re.search(r"const token='([^']+)'",html)[1]
            def req(path,body=None,token=tok):return urllib.request.urlopen(urllib.request.Request(url+path,data=None if body is None else dumps(body).encode(),headers={'X-Encyk-Token':token,'Content-Type':'application/json'}),timeout=10).read()
            a=loads(req('api/prompt?id='+j));self.assertEqual(sha(req('api/pack?id='+j+'&sha256='+a['sha256'])),a['sha256']);b=loads(req('api/clipboard',{'scope':'mission','mission':j,'sha256':a['sha256']}));self.assertEqual(b['sha256'],a['sha256']);self.assertEqual(b['prompt'],a['prompt']);self.assertEqual(self.e.state()['counts']['missions'],1)
            # On Linux the native clipboard is not invoked; native Windows semantics are terrain qualification.
            if os.name!='nt':self.assertEqual(b['mode'],'FALLBACK')
            for body in ({'scope':'mission','mission':'unknown','sha256':a['sha256']},{'scope':'mission','mission':j,'sha256':'0'*64},{'scope':'mission','mission':j,'sha256':a['sha256'],'path':'C:/secret'}):
                with self.assertRaises(urllib.error.HTTPError) as ex:req('api/clipboard',body)
                self.assertEqual(ex.exception.code,400)
            with self.assertRaises(urllib.error.HTTPError) as ex:req('api/clipboard',{'scope':'mission','mission':j,'sha256':a['sha256']},'bad')
            self.assertEqual(ex.exception.code,403);l=loads(req('api/library-prompt'));self.assertEqual(sha(req('api/library?sha256='+l['sha256'])),l['sha256']);req('api/shutdown',{});self.assertEqual(proc.wait(timeout=10),0)
        finally:
            if proc.poll() is None:proc.kill();proc.wait(timeout=5)
            proc.stdout.close();proc.stderr.close()
    def test_deep_audit_sections_and_scope(self):
        j=self.enr();f=self.fact(j);self.send(self.envelope(j,facts=[f],coverage={f['source_id']:{'state':'processed'}}));before=self.e.state()['counts'];standard=audit(self.e,False,self.b);self.assertEqual(standard['section_sample']['status'],'N/D');deep=audit(self.e,True,self.b);r=deep['section_sample']['missions'][0];self.assertEqual(r['mission'],j);self.assertEqual(r['sections_cited'],1);self.assertEqual(r['claims'],1);self.assertEqual(audit(self.e,True,self.b2)['section_sample']['missions'],[]);self.assertNotIn(f['quote'].encode(),unpack(audit_zip(self.e,True,self.b))['section_sample.json']);self.assertEqual(self.e.state()['counts'],before)
    def test_full_reference_exact_locator_plain_and_missing(self):
        from encyk_v9 import mesh
        import hashlib,struct
        root=self.p/'EncyKlopedia';dump=root/'10_sources'/'wikidata'/'fixture.json';dump.parent.mkdir(parents=True);line=b'{"id":"Q42","labels":{"en":{"value":"Fixture"}}}\n';dump.write_bytes(line)
        token=hashlib.sha256(f'{dump.name}|{dump.stat().st_size}'.encode()).hexdigest()[:24];idx=root/'30_working'/'wikidata-fast'/('file-'+token)/'qid-locator.bin';idx.parent.mkdir(parents=True);idx.write_bytes(b'\x00'*(42*16)+struct.pack('<QII',0,len(line),1))
        self.e.config.update(wikidata_dump=str(dump),wikidata_locator=str(idx),reader_python=[sys.executable]);before=(dump.read_bytes(),idx.read_bytes());r=mesh.full_reference(self.e,'Q42');self.assertTrue(r['complete'],r);self.assertEqual(r['record']['id'],'Q42');self.assertFalse(r['provenance']['scan_entire_dump']);self.assertEqual(mesh.full_reference(self.e,'Q43')['state'],'UNAVAILABLE');self.assertEqual((dump.read_bytes(),idx.read_bytes()),before)
        other=idx.with_name('other.bin');other.write_bytes(idx.read_bytes());self.e.config['wikidata_locator']=str(other);self.assertFalse(mesh.full_reference(self.e,'Q42')['complete']);self.e.config['wikidata_locator']=str(idx);idx.unlink();self.assertFalse(mesh.full_reference(self.e,'Q42')['complete'])

del Fixture
