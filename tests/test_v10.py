"""Local integration fixtures. Real Kit and Framework, synthetic source/index data."""
import json, os, sqlite3, struct, subprocess, sys, tempfile, unittest
from pathlib import Path
from xml.sax.saxutils import escape
BASE=Path(__file__).resolve().parents[1]
from encyk_v10.production import digest

def item(q,p,o):
    return {'id':q+'$'+p+'-synthetic','type':'statement','rank':'normal','mainsnak':{'property':p,'snaktype':'value','datatype':'wikibase-item','datavalue':{'type':'wikibase-entityid','value':{'entity-type':'item','id':o,'numeric-id':int(o[1:])}}}}
@unittest.skipUnless(all(os.environ.get(k) for k in ('SKOPE_TEST_REPO','KRISTALIZER_TEST_REPO','ARKETYPE_TEST_REPO','KIT_TEST_REPO','FRAMEWORK_TEST_REPO')),'Explicit external producer dependencies required')
class V10(unittest.TestCase):
    def test_all_phases_and_enr(self):
        with tempfile.TemporaryDirectory() as td:
            r=Path(td);source=r/'source';w=source/'30_working'/'wikidata';w.mkdir(parents=True);dump=source/'10_sources'/'entities.json';dump.parent.mkdir();idx=w/'index.sqlite';wiki=r/'wiki.sqlite';direct=r/'direct.sqlite';xml=r/'wiki.xml';legacy=r/'legacy.sqlite';out=r/'collection'
            # Scope discovery: human Q10, neighbour Q20, separate subject Q40.
            ents={'Q10':('Person','Personne',{'P31':[item('Q10','P31','Q5')],'P106':[item('Q10','P106','Q20')]}),'Q20':('Science','Science',{'P31':[item('Q20','P31','Q30')]}),'Q30':('Discipline','Discipline',{}),'Q40':('Object','Objet',{'P31':[item('Q40','P31','Q30')]}),'Q5':('Human','Humain',{})}
            con=sqlite3.connect(idx);con.executescript("CREATE TABLE meta(key TEXT,value TEXT);INSERT INTO meta VALUES('complete','1');CREATE TABLE name(entity_id INT);CREATE TABLE entity(id INTEGER PRIMARY KEY,wid TEXT,label_fr TEXT,label_en TEXT,label_mul TEXT);CREATE TABLE entity_edge(subject_id INT,property_id INT,target_id INT,best_rank INT,statement_count INT);CREATE INDEX idx_edge_target_property ON entity_edge(target_id,property_id,subject_id);CREATE INDEX idx_edge_subject_property ON entity_edge(subject_id,property_id,target_id);")
            for q,(en,fr,claims) in ents.items():
                con.execute('INSERT INTO entity VALUES(?,?,?,?,NULL)',(int(q[1:]),q,fr,en))
                for p,ss in claims.items():
                    for s in ss:con.execute('INSERT INTO entity_edge VALUES(?,?,?,?,?)',(int(q[1:]),int(p[1:]),s['mainsnak']['datavalue']['value']['numeric-id'],1,1))
            for p,label in [('P31','instance of'),('P106','occupation')]:con.execute('INSERT INTO entity VALUES(?,?,?,?,NULL)',(1000000000+int(p[1:]),p,label,label))
            con.commit();con.close()
            loc=bytearray(41*16)
            with dump.open('wb') as f:
                for q,(_,_,claims) in ents.items():
                    raw=json.dumps({'id':q,'type':'item','claims':claims},ensure_ascii=False).encode()+b'\n';struct.pack_into('<QII',loc,int(q[1:])*16,f.tell(),len(raw),1);f.write(raw)
            (w/'qid-locator.bin').write_bytes(loc)
            con=sqlite3.connect(wiki);con.executescript('CREATE TABLE wiki_qid(qid TEXT,page_id INT);CREATE INDEX qids ON wiki_qid(qid);CREATE TABLE wiki_pages(page_id INT,latest_revision INT,title TEXT,ns INT,redirect INT);CREATE INDEX titles ON wiki_pages(title);');d=sqlite3.connect(direct);d.execute('CREATE TABLE pages(page_id INTEGER PRIMARY KEY,byte_offset INT,byte_length INT,namespace INT,title TEXT,revision_id TEXT,is_redirect INT)')
            with xml.open('wb') as f:
                for q,(en,_,_) in ents.items():
                    pid=int(q[1:]);rev=100+pid;body='The person is a [[Human]].' if q=='Q10' else en+' synthetic document.';raw=f'<page><title>{en}</title><ns>0</ns><id>{pid}</id><revision><id>{rev}</id><text>{escape(body)}</text></revision></page>'.encode();d.execute('INSERT INTO pages VALUES(?,?,?,?,?,?,0)',(pid,f.tell(),len(raw),0,en,str(rev)));f.write(raw);con.execute('INSERT INTO wiki_pages VALUES(?,?,?,0,0)',(pid,rev,en));con.execute('INSERT INTO wiki_qid VALUES(?,?)',(q,pid))
            con.commit();con.close();d.commit();d.close();con=sqlite3.connect(legacy);con.executescript("CREATE TABLE candidates(subject_key TEXT,state TEXT);INSERT INTO candidates VALUES('wd:Q10','HUMAN_ROUTED');");con.close()
            c={'skope':os.environ['SKOPE_TEST_REPO'],'kristalizer':os.environ['KRISTALIZER_TEST_REPO'],'arketype':os.environ['ARKETYPE_TEST_REPO'],'kit':os.environ['KIT_TEST_REPO'],'framework':os.environ['FRAMEWORK_TEST_REPO'],'index':str(idx),'dump':str(dump),'wiki':str(wiki),'direct':str(direct),'xml':str(xml),'legacy_db':str(legacy)};cfg=r/'config.json';cfg.write_text(json.dumps(c));plan=r/'plan.json';plan.write_text(json.dumps({'format':'kristalizer.wikidata-topics/1.0','locales':['fr','en'],'topics':[{'slug':'test-topic','title':'Synthetic domain','source_strategy':'wikidata','archetype_id':'ARK-01','seeds':['Q40'],'max_entities':1}]}))
            def run(*args,ok=True):
                x=subprocess.run([sys.executable,'-B',str(BASE/'ENCYK_V10.py'),'--collection',str(out),*map(str,args)],capture_output=True,text=True);self.assertEqual(x.returncode,0 if ok else 2,x.stdout+'\n'+x.stderr);return x
            for phase,bid,extra in [('FOUNDATION','foundation-test',[]),('MESH','mesh-test',[]),('MASSIVE','massive-test',['--plan',plan])]:
                args=['run','--config',cfg,'--phase',phase,'--batch-id',bid,'--limit','1',*extra];run(*args);run(*args)
            report=json.loads((out/'collection.json').read_text());self.assertEqual(report['phases_completed'],['FOUNDATION','MESH','MASSIVE']);self.assertEqual(report['unique_source_entities'],3);self.assertTrue(all(b['documents']==1 for b in report['batches']));self.assertFalse(report['publication_authorized'])
            run('mission','--config',cfg,'--batch-id','foundation-test','--limit','1')
            from encyk_v9 import sdk,codec
            mission=next(out.glob('missions/*/mission.zip'));m,files=sdk.read_pack(mission);s=m['source_scope'][0];self.assertIn('Q5',{n['id'] for n in s['nodes']});self.assertIn('P31',codec.loads(files['properties.json']))
            facts=[{'source_id':s['source_id'],'subject_id':'Q10','predicate':'P31','object':{'type':'entity','value':'Q5'},'statement':'The person is human.','context':{},'facets':m['facets'],'quote':'a [[Human]]','start_offset':14}]
            response=r/'return.zip';response.write_bytes(sdk.build(m,files,{'facts':facts,'coverage':{s['source_id']:{'state':'incomplete'}}}));run('import-enr','--config',cfg,'--mission',mission,'--return-file',response);run('import-enr','--config',cfg,'--mission',mission,'--return-file',response)
            receipt=json.loads(next(out.glob('documentary-candidates/*/receipt.json')).read_text());self.assertEqual(receipt['assertions'],1);self.assertEqual(receipt['native_checks'],'PASS')
            # Completed evidence corruption must refuse further operations.
            (out/'batches/foundation-test/documents/10-110.txt').write_text('changed');run('status',ok=False)
if __name__=='__main__':unittest.main()
