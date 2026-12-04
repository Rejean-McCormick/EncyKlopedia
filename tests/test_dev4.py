import unittest,subprocess,sys,time,sqlite3,os,threading,io,csv,shutil
from pathlib import Path
from contextlib import closing
from test_v9 import V9 as Fixture
from test_dev3 import Dev3 as Synthetic
from encyk_v9.store import tx,node,source,candidate,counts,meta,PRESET,event
from encyk_v9.codec import dumps,loads,pack,unpack,sha
from encyk_v9.engine import Engine
from encyk_v9.references import References,seed_humans
from encyk_v9 import quality,reuse,library,services
from encyk_v9.admin import audit,audit_zip,explorer
from encyk_v9.sdk import read_pack

class Dev4(unittest.TestCase):
    setUp=Fixture.setUp;add=Fixture.add;activate=Fixture.activate;prep=Fixture.prep;envelope=Fixture.envelope;send=Fixture.send;fact=Fixture.fact;enr=Fixture.enr
    synthetic=Synthetic.synthetic;prepare=Synthetic.prepare
    def test_reuse_explicit_provenance_and_revision(self):
        j=self.enr();f=self.fact(j);self.send(self.envelope(j,facts=[f],coverage={f['source_id']:{'state':'processed'}}));r=reuse.inspect(self.e,f['source_id']);a=r['claims'][0];ev=a['proofs'][0]['id'];before=self.e.state()['counts']
        self.assertRaises(ValueError,reuse.classify,self.e,a['id'],ev,self.b2,self.con2,'')
        self.assertRaises(ValueError,reuse.classify,self.e,a['id'],'not-a-proof',self.b2,self.con2,'relevance')
        self.assertTrue(reuse.classify(self.e,a['id'],ev,self.b2,self.con2,'Relevance of exact passage')['added']);self.assertFalse(reuse.classify(self.e,a['id'],ev,self.b2,self.con2,'same')['added']);self.assertEqual(before,self.e.state()['counts'])
        with self.e.connection(True) as c:
            e=loads(c.execute("SELECT detail FROM events WHERE kind='REUSE_FACET'").fetchone()[0]);self.assertEqual(e['evidence'],ev);self.assertEqual(c.execute('SELECT count(*) FROM claim_facets').fetchone()[0],2)
        cid=self.add(self.b2,state='SELECTED');self.activate(self.b2)
        with self.e.connection() as c,References(self.cfg) as ref:
            row=c.execute('SELECT * FROM candidates WHERE id=?',(cid,)).fetchone();ref.read=lambda *a: self.fail('Known revision must not be reread');self.assertEqual(ref.materialize(c,row),f['source_id'])
        j2=self.prepare(1,self.b2)['mission'];self.assertEqual(read_pack(self.e.path(j2))[0]['source_scope'][0]['source_id'],f['source_id'])
        self.assertEqual(self.e.state()['counts']['sources'],1)
    def test_section_coverage_first_heading_and_prior(self):
        body='== A ==\nAlpha evidence.\n=== B ===\n'+'word '*260+'\n== C ==\nGamma evidence.';cid,s,n,co=self.synthetic(self.b,'fixture:sections',body=body);self.activate();j=self.prepare()['mission'];f={'source_id':s,'subject_id':n,'predicate':'describes','object':{'type':'text','value':'Alpha'},'statement':'Alpha evidence.','context':{},'facets':[[self.b,co]],'quote':'Alpha evidence.','start_offset':body.index('Alpha')};self.send(self.envelope(j,facts=[f],coverage={s:{'state':'incomplete'}}));r=quality.rendimento(self.e,j)['sources'][0];self.assertEqual((r['sections'],r['sections_cited'],r['uncited_large_sections'],r['coverage']),(3,1,1,'incomplete'));self.e.retry(cid,'SELECTED');j2=self.prepare()['mission'];g={**f,'object':{'type':'text','value':'Gamma'},'statement':'Gamma evidence.','quote':'Gamma evidence.','start_offset':body.index('Gamma')};self.send(self.envelope(j2,facts=[g],coverage={s:{'state':'incomplete'}}));r=quality.rendimento(self.e,j2)['sources'][0];self.assertEqual((r['sections_previously_cited'],r['sections_cited'],r['sections_cited_either'],r['uncited_large_sections']),(1,1,2,1));self.assertEqual(quality.rendimento(self.e,j)['sources'][0]['sections_previously_cited'],0)
    def test_fulltext_library_search_and_literal_query(self):
        p=self.p/'native';p.mkdir();shutil.copy2(Path(__file__).resolve().parents[1]/'references/catalogue.json',p/'catalogue.json');f=p/'REFERENCES_NATIVES'/'test.md';f.parent.mkdir();f.write_text('Unique mot Zéphyrdoc pour recherche intégrale',encoding='utf8');(p/'REFERENCE_INPUTS.json').write_text(dumps({'format':'encyk.v9.reference-inputs/1','files':{'REFERENCES_NATIVES/test.md':sha(f.read_bytes())}}));r=library.compile_library(self.e,p);self.assertEqual(library.compile_library(self.e,p),r);a=library.search(self.e,'zephyrdoc');self.assertEqual(a['total'],1);self.assertIn('Zéphyrdoc',a['matches'][0]['excerpt']);self.assertEqual(a['method'],'FTS5_LITERAL_TERMS');self.assertIn(library.FTS,library.verify(library.current(self.e)));self.assertEqual(library.search(self.e,'zephyrdoc OR impossibleword')['total'],0)
    def test_maturity_signals_distinct_facets_and_review(self):
        j=self.enr();f=self.fact(j);d={**f,'predicate':'is_valid','object':{'type':'boolean','value':True},'facets':[[self.b,self.con],[self.b2,self.con2]]};self.send(self.envelope(j,facts=[d,{**d,'object':{'type':'boolean','value':False}}],coverage={}));r=quality.maturity(self.e,self.b)[0];self.assertEqual(r['signals']['opposite_boolean_groups'],1);self.assertEqual(r['claims'],2);self.assertEqual(r['signals']['distinct_sources'],1);self.assertEqual(r['axes']['coherence']['status'],'N/D');self.assertEqual(quality.maturity(self.e,self.b2)[0]['claims'],2);self.assertEqual(quality.maturity(self.e,'unesco.mt2.45')[0]['axes']['traceability']['status'],'N/D');review={'format':'encyk.v9.review/1','generation_id':self.e.state()['generation_id'],'branch':self.b,'author':'fixture','method':'manual','limits':'synthetic','material_hash':r['material_hash']};quality.review(self.e,review);self.assertEqual(quality.maturity(self.e,self.b)[0]['reviews'][0]['status'],'CURRENT')
    def test_audit_details_redaction_and_hashes(self):
        j=self.enr();f=self.fact(j);self.send(self.envelope(j,facts=[{**f,'quote':'PRIVATE_CORPUS_SENTINEL'}],coverage={}));quality.triage(self.e,j,0,'REVIEWED','PRIVATE_NOTE_SENTINEL');quality.objective(self.e,self.b,5,3,'PRIVATE_TARGET_SENTINEL');quality.record_maturity(self.e,self.b);
        with self.e.connection() as c,tx(c):c.execute('UPDATE lanes SET reason=? WHERE lane=1',('PRIVATE_PATH_SENTINEL',))
        self.e.guard.trip('PRIVATE_PATH_SENTINEL');fs=unpack(audit_zip(self.e,True,self.b));required=['operations.csv','returns.csv','exceptions.csv','quality_history.csv','discovery.json','demo.json','targets.json','reuse.json','health.json','references.json'];self.assertTrue(set(required)<=set(fs));m=loads(fs['manifest.json']);self.assertEqual(set(m['files']),set(fs)-{'manifest.json'});self.assertTrue(all(sha(fs[k])==h for k,h in m['files'].items()));self.assertFalse(any(b'PRIVATE_' + s in v for s in (b'CORPUS_SENTINEL',b'NOTE_SENTINEL',b'TARGET_SENTINEL',b'PATH_SENTINEL') for v in fs.values()));self.assertEqual(len(loads(fs['targets.json'])),1);self.assertGreater(loads(fs['performance.json'])['audit_elapsed_seconds'],0)
    def test_batch_crash_preserves_seal_and_ordinal(self):
        j=self.enr();raw=pack({'return.json':dumps(self.envelope(j,facts=[self.fact(j)],coverage={}))});bid=self.e.new_batch(1)['batch_id'];p=self.p/'return.zip';p.write_bytes(raw);cfg=self.p/'cfg.json';cfg.write_text(dumps(self.cfg));script='''import os,sys,json
from pathlib import Path
from encyk_v9.engine import Engine
e=Engine(sys.argv[1],json.loads(Path(sys.argv[2]).read_text()));orig=e.persist
def crash(path,data):
 orig(path,data)
 if str(path).endswith('.zip'):os._exit(83)
e.persist=crash;e.batch_item(sys.argv[3],0,Path(sys.argv[4]).read_bytes())
''';r=subprocess.run([sys.executable,'-c',script,str(self.db),str(cfg),bid,str(p)],timeout=15);self.assertEqual(r.returncode,83);self.assertEqual(self.e.batch_status(bid)[0]['received'],0);self.e.start_session();self.assertEqual(self.e.batch_status(bid)[0]['received'],1);self.assertEqual(self.e.drain(),[]);self.e.seal_batch(bid);self.assertEqual(self.e.drain()[0]['accepted'],1);self.e.batch_item(bid,0,raw);self.assertEqual(self.e.drain(),[]);self.assertEqual(self.e.state()['counts']['occurrences'],1)
    def test_batch_crash_before_publication_is_retryable(self):
        j=self.enr();raw=pack({'return.json':dumps(self.envelope(j,facts=[self.fact(j)],coverage={}))});bid=self.e.new_batch(1)['batch_id'];p=self.p/'return.zip';p.write_bytes(raw);cfg=self.p/'cfg.json';cfg.write_text(dumps(self.cfg));script="""import os,sys,json
from pathlib import Path
from encyk_v9.engine import Engine
e=Engine(sys.argv[1],json.loads(Path(sys.argv[2]).read_text()));orig=e.persist
def crash(path,data):
 if str(path).endswith('.zip'):os._exit(85)
 orig(path,data)
e.persist=crash;e.batch_item(sys.argv[3],0,Path(sys.argv[4]).read_bytes())
"""
        r=subprocess.run([sys.executable,'-c',script,str(self.db),str(cfg),bid,str(p)],timeout=15);self.assertEqual(r.returncode,85);self.e.start_session();self.assertEqual(self.e.batch_status(bid)[0]['received'],0);self.assertEqual(self.e.drain(),[]);self.e.batch_item(bid,0,raw);self.e.seal_batch(bid);self.assertEqual(self.e.drain()[0]['accepted'],1);self.assertEqual(self.e.state()['counts']['occurrences'],1)
    def test_shutdown_rejects_direct_write_and_queued_work(self):
        from encyk_v9.server import Station
        s=Station(self.e);s.begin_direct();self.assertTrue(s.snapshot()['busy']);self.assertEqual(s.snapshot()['direct_writes'],1);self.assertRaises(ValueError,s.close_if_idle);s.end_direct();s.submit('pause',{});self.assertRaises(ValueError,s.close_if_idle);worker=threading.Thread(target=s.run);worker.start()
        try:
            deadline=time.monotonic()+10
            while s.q.unfinished_tasks and time.monotonic()<deadline:time.sleep(.01)
            self.assertFalse(s.q.unfinished_tasks);s.close_if_idle();self.assertRaises(ValueError,s.begin_direct)
        finally:s.stop=True;s.q.put((99,0,'','STOP',{}));worker.join(10)
    def test_crash_during_refill_after_pack_publication(self):
        j=self.enr();f=self.fact(j);self.send(self.envelope(j,facts=[f],coverage={f['source_id']:{'state':'processed'}}));cid=self.add(pid=2,state='SELECTED');cfg=self.p/'cfg.json';cfg.write_text(dumps(self.cfg));script="""import os,sys,json
from pathlib import Path
from encyk_v9.engine import Engine
e=Engine(sys.argv[1],json.loads(Path(sys.argv[2]).read_text()));orig=e.persist
def crash(path,data):
 orig(path,data)
 if 'packs' in str(path):os._exit(84)
e.persist=crash;e.refill()
"""
        r=subprocess.run([sys.executable,'-c',script,str(self.db),str(cfg)],timeout=15);self.assertEqual(r.returncode,84);self.assertEqual(self.e.state()['counts']['reservations'],1);self.e.start_session();self.assertEqual(self.e.state()['counts']['reservations'],0);self.assertEqual(self.e.state()['counts']['claims'],1);self.e.drain();self.activate();new=self.e.refill();self.assertTrue(new);self.assertNotEqual(new[0]['mission'],j);self.assertEqual(self.e.state()['counts']['claims'],1);self.assertEqual(audit(self.e,True)['anomalies'],[])
    def test_discovery_cooperative_yield_and_cursor_replay(self):
        with self.e.connection() as c,References(self.cfg) as ref:
            r=ref.discover(c,self.b,should_yield=lambda:True);self.assertTrue(r['yielded']);self.assertFalse(r['complete']);self.assertEqual(c.execute('SELECT count(*) FROM cursors').fetchone()[0],0)
            n=[0]
            def urgent():n[0]+=1;return n[0]>3
            r=ref.discover(c,self.b,should_yield=urgent);self.assertTrue(r['yielded']);self.assertEqual(r['routes_examined'],2);prior=c.execute('SELECT count(*) FROM cursors WHERE branch=?',(self.b,)).fetchone()[0];self.assertGreater(prior,0);ref.discover(c,self.b,budget=20);self.assertGreaterEqual(c.execute('SELECT count(*) FROM cursors WHERE branch=?',(self.b,)).fetchone()[0],prior)
    def test_konstellation_pinned_traceability_schema(self):
        from encyk_v9 import projections
        try:import jsonschema
        except ImportError:self.skipTest('jsonschema facultatif pour la qualification partenaire')
        j=self.enr();f=self.fact(j);self.send(self.envelope(j,facts=[f],coverage={}));fs=unpack(projections.export(self.e,'Konstellation',self.b,limit=1));p=loads(fs['konstellation/navigation-projection.json']);schema=loads(fs['konstellation/navigation-projection.schema.json']);jsonschema.Draft202012Validator(schema).validate(p);auth=loads(fs['konstellation/authority.json']);self.assertFalse(auth['publication_authorized']);self.assertFalse(p['truncated']);self.assertEqual(p['totalCandidates'],1);self.assertEqual(len(p['edges']),1);data=loads(fs['projection.json']);self.assertEqual(p['edges'][0]['evidenceRef'],data['claims'][0]['evidence'][0]['id']);self.assertEqual(auth['schema_sha256'],sha(fs['konstellation/navigation-projection.schema.json']));self.assertEqual(self.e.state()['counts']['claims'],1)
    def test_browser_daily_flow_and_xss(self):
        try:from playwright.sync_api import sync_playwright,expect
        except ImportError:self.skipTest('Playwright facultatif')
        executable=shutil.which('chromium') or shutil.which('chromium-browser')
        if not executable and os.name=='nt':
            for base in (os.environ.get('PROGRAMFILES'),os.environ.get('PROGRAMFILES(X86)'),os.environ.get('LOCALAPPDATA')):
                if not base:continue
                for rel in ('Google/Chrome/Application/chrome.exe','Microsoft/Edge/Application/msedge.exe'):
                    candidate=Path(base)/rel
                    if candidate.is_file():executable=str(candidate);break
                if executable:break
        if not executable:self.skipTest('Chromium/Chrome/Edge facultatif')
        j=self.enr();f=self.fact(j);m,fs=read_pack(self.e.path(j));raw=pack({'return.json':dumps(self.envelope(j,facts=[f],coverage={f['source_id']:{'state':'processed'}}))});ret=self.p/'return.zip';ret.write_bytes(raw)
        with self.e.connection() as c,tx(c):
            seed=next(x['id'] for x in m['source_scope'][0]['nodes'] if x['kind']=='PERSON');c.execute('UPDATE nodes SET label=? WHERE id=?',('<img src=x onerror="window.xss=true"> Research',seed))
        cfg=self.p/'cfg.json';cfg.write_text(dumps(self.cfg));root=Path(__file__).resolve().parents[1];test_server="from encyk_v9 import clipboard; from ENCYK_V9 import main; from unittest.mock import patch;\nwith patch.object(clipboard,'copy_windows',side_effect=OSError('fixture: clipboard unavailable')): main()"
        proc=subprocess.Popen([sys.executable,'-c',test_server,'--db',str(self.db),'--config',str(cfg),'serve','--no-browser'],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            url=proc.stdout.readline().strip().split('Station V9 : ')[1]
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=executable,args=['--disable-dev-shm-usage'] if os.name!='nt' else []);ctx=browser.new_context(accept_downloads=True);page=ctx.new_page();errors=[];page.on('pageerror',lambda exc:errors.append(str(exc)));
                try:page.goto(url)
                except Exception as ex:
                    if 'ERR_BLOCKED_BY_ADMINISTRATOR' in str(ex):self.skipTest('Chromium local loopback blocked by environment administrator policy')
                    raise
                expect(page.locator('#lanes .lane')).to_have_count(10,timeout=30000)
                page.evaluate("Object.defineProperty(navigator.clipboard,'writeText',{value:()=>Promise.reject(Error('fixture clipboard failure'))})")
                with page.expect_download() as dl:page.get_by_role('button',name='Copier + ZIP',exact=True).click()
                self.assertEqual(sha(Path(dl.value.path()).read_bytes()),sha(self.e.pack_bytes(j)));self.assertEqual(page.locator('#promptText').input_value(),fs['INSTRUCTIONS.md'].decode());expect(page.locator('#notice')).to_contain_text('ZIP téléchargé');self.assertEqual(dl.value.suggested_filename,j+'.zip');expect(page.locator('.mission-ref')).to_have_text(j.split('-')[1][:8]);self.assertEqual(self.e.state()['counts']['missions'],1)
                page.locator('#returns').set_input_files(str(ret));page.locator('#import').click();expect(page.locator('#deposits')).to_contain_text('IMPORTED',timeout=30000);self.assertEqual(self.e.state()['counts']['claims'],1)
                before=self.e.state();page.locator('nav button[data-tab=explore]').click();page.locator('#exploreBranch').select_option(self.b2);page.locator('#showBranch').click();page.wait_for_selector('#concepts table');page.locator('#search').fill('Research');page.locator('#searchButton').click();page.wait_for_selector('#nodes button');self.assertIn('<img',page.locator('#nodes button').first.inner_text());self.assertEqual(page.locator('#nodes img').count(),0);self.assertFalse(page.evaluate('Boolean(window.xss)'));page.locator('#nodes button').first.click();expect(page.locator('#person')).to_contain_text('PRIVATE_DRAFT_ONLY',timeout=30000);after=self.e.state();self.assertEqual((before['mode'],before['concentrated'],[x['branch'] for x in before['lanes']]),(after['mode'],after['concentrated'],[x['branch'] for x in after['lanes']]));self.assertEqual(errors,[]);page.locator('nav button[data-tab=admin]').click();page.locator('#shutdown').click();self.assertEqual(proc.wait(timeout=15),0);ctx.close();browser.close()
        finally:
            if proc.poll() is None:proc.kill();proc.wait(timeout=5)
            proc.stdout.close();proc.stderr.close()

del Fixture,Synthetic
