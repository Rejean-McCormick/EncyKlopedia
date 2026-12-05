"""Local tests: no external producer or actual semantic qualification is faked."""
import json, sqlite3, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from contextlib import contextmanager
from unittest.mock import patch
from encyk_v9 import codec, sdk
from encyk_v10 import production as p, mesh, operations, document_selection as sel, source_reuse as reuse, neighbours, repair, document_quality, screening


def fixture(root):
    folder=root/'batches'/'one';folder.mkdir(parents=True)
    text='== Intro ==\nA useful exact citation.\n== More ==\nA second fact.';f=folder/'documents/10-20.txt';f.parent.mkdir();f.write_bytes(text.encode());h=p.digest(f)
    rows=[{'qid':q,'page_id':10,'revision_id':'20','title':'Test title','url':'https://example.test','file':'documents/10-20.txt','body_sha256':h} for q in ('Q1','Q2')]
    p.write(folder/'documentary-sources.json',{'documents':rows,'gaps':[]});p.write(folder/'selection.json',{'pin':{'source_inputs':['same']},'source_provenance':None});raw=folder/'candidate/raw-entities.jsonl';raw.parent.mkdir();raw.write_text('\n'.join(json.dumps({'id':q,'type':'item','claims':{}}) for q in ('Q1','Q2'))+'\n')
    rec={'format':'encyk.v10.private-batch/1','batch_id':'one','phase':'MASSIVE','qids':['Q1','Q2'],'topic_slugs':[],'logical_topic_qids':{},'dossier_definitions':{},'assertions':2,'deferred':0,'documents':1,'document_gaps':0,'publication_authorized':False,'files':{x.relative_to(folder).as_posix():p.digest(x) for x in folder.rglob('*') if x.is_file()}}
    p.write(folder/'receipt.json',rec);return rec,folder,text

class CumulativeTests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def test_sel_round_trip_and_alternative_routes(self):
        r,f,t=fixture(self.root);rs=p.receipts(self.root);packet=Path(sel.export(self.root,rs,'one')['mission']);m,files=sdk.read_pack(packet);candidate=m['candidates'][0];a,b=candidate['route_ids'];ret=self.root/'r.zip';ret.write_bytes(sdk.build(m,files,{'decisions':[{'candidate_id':candidate['candidate_id'],'route_id':a,'decision':'REJECT','reason':'route not useful'},{'candidate_id':candidate['candidate_id'],'route_id':b,'decision':'SELECT','reason':'other route useful'}]}));x=sel.ingest(self.root,rs,packet,ret);self.assertEqual(x['counts'],{'SELECT':1});self.assertEqual(sel.selected(self.root,rs,m['mission_id'],'one'),{candidate['candidate_id']});self.assertEqual(sel.ingest(self.root,rs,packet,ret),x)
        ret.write_bytes(sdk.build(m,files,{'decisions':[]}))
        with self.assertRaises(ValueError):sel.ingest(self.root,rs,packet,ret)
    def test_sel_omitted_is_hold(self):
        r,f,t=fixture(self.root);rs=p.receipts(self.root);packet=Path(sel.export(self.root,rs,'one')['mission']);m,files=sdk.read_pack(packet);ret=self.root/'r.zip';ret.write_bytes(sdk.build(m,files,{'decisions':[]}));self.assertEqual(sel.ingest(self.root,rs,packet,ret)['counts'],{'HOLD':1})
    def test_verified_source_reuse(self):
        r,f,t=fixture(self.root);pending=self.root/'new';pending.mkdir();rs=p.receipts(self.root)
        hit=reuse.prepare_raw(self.root,rs,{'source_inputs':['same']},['Q2'],pending);self.assertEqual(json.loads(hit.read_text())['id'],'Q2');self.assertEqual(p.load(pending/'source-reuse.json')['count'],1)
        self.assertIsNone(reuse.prepare_raw(self.root,rs,{'source_inputs':['other']},['Q2'],pending));self.assertIsNone(reuse.prepare_raw(self.root,rs,{'source_inputs':['same']},['Q2','Q3'],pending));self.assertEqual(len(reuse.documents(self.root,rs,{'source_inputs':['same']})),1)
        (f/'candidate/raw-entities.jsonl').write_text('corrupt')
        with self.assertRaises(ValueError):reuse.prepare_raw(self.root,rs,{'source_inputs':['same']},['Q2'],pending)
    def test_document_reuse_avoids_read(self):
        r,f,t=fixture(self.root);rs=p.receipts(self.root)
        class Reader:
            before=['same'];
            def __init__(self,*a):pass
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def routes(self,q):return [{'page_id':10,'latest_revision':'20'}]
            def read(self,route):raise AssertionError('Unexpected duplicate source read')
        pending=self.root/'new';pending.mkdir();sa=SimpleNamespace(WikipediaReader=Reader,ET=SimpleNamespace(ParseError=ValueError));c={'wiki':'x','direct':'y','xml':'z'}
        self.assertEqual(p.acquire_docs(sa,c,['Q1','Q2'],pending,reuse.documents(self.root,rs,{'source_inputs':['same']})),(1,0));self.assertEqual(p.load(pending/'documentary-sources.json')['documents'][0]['reused_from_batch'],'one')
    def test_inventory_without_mesh_and_html(self):
        fixture(self.root);x=operations.inventory(self.root);self.assertEqual(x['counts']['unique_document_revisions'],1);self.assertEqual(x['counts']['unique_source_entities'],2);out=self.root/'report.html';operations.report(self.root,out,'html');self.assertIn('EncyKlopedia V10',out.read_text());
    def test_neighbour_cursor(self):
        path=self.root/'idx.sqlite';c=sqlite3.connect(path);c.executescript("CREATE TABLE meta(key,value);INSERT INTO meta VALUES('complete','1');CREATE TABLE entity_edge(subject_id INTEGER,property_id INTEGER,target_id INTEGER,best_rank INTEGER);CREATE INDEX incoming ON entity_edge(target_id,property_id,subject_id);CREATE INDEX outgoing ON entity_edge(subject_id,property_id,target_id);INSERT INTO entity_edge VALUES(20,50,10,1),(21,50,10,1),(22,170,10,1),(23,50,10,0),(10,69,100,1);");c.commit();c.close();a=neighbours.window(path,'Q10','in',2);self.assertEqual([r['qid'] for r in a['routes']],['Q20','Q21']);self.assertFalse(a['complete']);b=neighbours.window(path,'Q10','in',2,a['cursor']);self.assertEqual([r['qid'] for r in b['routes']],['Q22']);self.assertTrue(b['complete']);self.assertEqual(neighbours.window(path,'Q10','out')['routes'][0]['qid'],'Q100')
        with self.assertRaises(ValueError):neighbours.window(path,'Q11','in',2,a['cursor'])
    def test_noise_preview_preserves_alternative_routes(self):
        r,folder,t=fixture(self.root);d=p.load(folder/'documentary-sources.json');base=d['documents'][0]
        for page in (11,12):
            new={**base,'page_id':page};d['documents'].append(new)
        p.write(folder/'documentary-sources.json',d);r['files']['documentary-sources.json']=p.digest(folder/'documentary-sources.json');p.write(folder/'receipt.json',r)
        idx=self.root/'idx.sqlite';c=sqlite3.connect(idx);c.executescript("CREATE TABLE meta(key,value);INSERT INTO meta VALUES('complete','1');CREATE TABLE entity_edge(subject_id INT,property_id INT,target_id INT);INSERT INTO entity_edge VALUES(1,31,3),(2,31,4);");c.commit();c.close();rule=self.root/'rules.json';p.write(rule,[{'batch_id':'one','anchor':'Q1','p31':['Q3'],'reason':'fixture','witnesses':['wiki-en:10:20','wiki-en:11:20','wiki-en:12:20']}]);result=screening.preview(self.root,p.receipts(self.root),'one',idx,rule);self.assertEqual(result['suggestions']['wiki-en:10:20']['suggestion'],'KEEP_ALTERNATIVE_ROUTE');self.assertEqual(result['suggestions']['wiki-en:11:20']['suggestion'],'REVIEW_NOISE');self.assertTrue(result['preview_only'])
    def test_lock_reentry_and_legacy(self):
        with p.lock(self.root):
            with self.assertRaises(RuntimeError):
                with p.lock(self.root):pass
        with p.lock(self.root):pass
        (self.root/'writer.lock').write_text('1234')
        with self.assertRaises(RuntimeError):
            with p.lock(self.root):pass
    def test_repair_creates_immutable_child(self):
        r,folder,text=fixture(self.root);mid='ENR-'+'a'*32;mp=self.root/'missions'/mid/'mission.zip';source='wiki-en:10:20';raw=text.encode();scope=[{'source_id':source,'file':'corpus/10-20.txt','nodes':[{'id':'Q1'}],'sha256':codec.sha(raw),'batch_document':'documents/10-20.txt','url':'https://example.test','language':'en'}];files={'corpus/10-20.txt':raw,'properties.json':codec.dumps({'P1':{'en':'test'}})};m={'format':'encyk.v9.pack/1','kind':'ENR','generation_id':'test','mission_id':mid,'batch_id':'one','batch_receipt_sha256':p.digest(folder/'receipt.json'),'facets':[['MASSIVE','one']],'source_scope':scope,'files':{k:codec.sha(v) for k,v in files.items()}};m['manifest_sha256']=codec.sha(codec.dumps(m));files['manifest.json']=codec.dumps(m);codec.atomic(mp,codec.pack(files));fact={'source_id':source,'subject_id':'Q1','predicate':'P1','object':{'type':'text','value':'test'},'statement':'test','context':{},'facets':[['MASSIVE','one']],'quote':'invalid quote','start_offset':0};parent=self.root/'documentary-candidates'/mid;d={'manifest_sha256':m['manifest_sha256'],'facts':[fact]};p.write(parent/'return.json',d);p.write(parent/'enr-issues.json',[{'ordinal':0,'reason':'QUOTE_ABSENT','proposal':fact}]);p.write(parent/'coverage.json',{});rec={'mission_id':mid,'batch_id':'one','assertions':0,'deferred':1,'return_logical_sha256':codec.sha(codec.dumps(d)),'publication_authorized':False,'files':{x.name:p.digest(x) for x in parent.iterdir()}};p.write(parent/'receipt.json',rec);before=p.digest(parent/'receipt.json');rp=Path(repair.export(self.root,mid,[0])['mission']);spec,payload=sdk.read_pack(rp);fixed={**fact,'quote':'A useful exact citation.','start_offset':text.index('A useful')};ret=self.root/'repair.zip';ret.write_bytes(sdk.build(spec,payload,{'corrections':[{'ordinal':0,'fact':fixed}]}));child,returned=repair.prepare_return(self.root,rp,ret);cm,_=sdk.read_pack(child);self.assertEqual(cm['repair_parent'],mid);self.assertEqual(p.load(returned)['facts'],[fixed]);self.assertEqual(repair.prepare_return(self.root,rp,ret),(child,returned));self.assertEqual(p.digest(parent/'receipt.json'),before);audit=document_quality.audit(self.root,mid);self.assertEqual(audit['rejected_by_citation_and_scope_validator'],1);self.assertEqual(audit['sources'][0]['sections_with_validated_citation'],0);self.assertFalse(document_quality.prior_context(self.root,'one',scope)['sources'])

class ScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name);mesh.init(cls.root)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def test_scope_without_qid_and_resolution(self):
        m=p.load(self.root/'mesh/manifest.json');k=next(k for k in m['dossiers'] if not mesh.reference(self.root,k,m)['mapping_candidates']);branch=mesh.reference(self.root,k,m)['branches'][0];d=mesh.draft(self.root,k);d.update(review_status='REVIEWED_SCOPE_ONLY',intent='Test scope',nature='Test',scope='Test',dimensions=['Test'],acquisition_reserve='No attested identity');f=self.root/'scope.json';p.write(f,d);r=mesh.save_definition(self.root,k,f);self.assertEqual(r['status'],'SCOPE_DEFINED_ACQUISITION_BLOCKED')
        with self.assertRaises(ValueError):mesh.plan(self.root,[k])
        self.assertIn(k,[x['definition']['dossier_id'] for x in mesh.work(self.root,branch,100,'resolve')['items']]);self.assertNotIn(k,[x['dossier_id'] for x in operations.branch_queue(self.root,branch)['items']])
    def test_queue_preflight_and_batch_execution(self):
        k='concept10';branch=mesh.reference(self.root,k)['branches'][0];d=mesh.draft(self.root,k);d.update(review_status='REVIEWED_FOR_PRIVATE_ACQUISITION',intent='Test',nature='Test',scope='Test',dimensions=['Test'],archetype_reference='fixture',archetype_justification='fixture',seed_evidence={'Q1':'fixture'});d['topic'].update(archetype_id='ARK-01',seeds=['Q1'],max_entities=1);f=self.root/'queue-def.json';p.write(f,d);mesh.save_definition(self.root,k,f);q=operations.branch_queue(self.root,branch);q['items']=[x for x in q['items'] if x['dossier_id']==k];self.assertEqual(len(q['items']),1);path=self.root/'queue.json';p.write(path,q)
        with patch('encyk_v10.production.batch',return_value={'batch_id':'fixture'}) as mock,patch('encyk_v10.production.summarize'):
            result=operations.execute_queue(self.root,[],{},None,None,path,'test',1,1);self.assertEqual(len(result['completed_now']),1);self.assertEqual(mock.call_args.args[0].dossier,[k])
        q['items'][0]['definition_sha256']='stale';p.write(path,q)
        with patch('encyk_v10.production.batch') as mock:
            with self.assertRaises(ValueError):operations.execute_queue(self.root,[],{},None,None,path,'test',1,1)
            mock.assert_not_called()
    def test_definition_revision_reuses_old_qids(self):
        k='concept10';topic=p.topic('unesco-'+k,'test',['Q10']);topic['source_evidence']={'encyk_dossier_id':k,'encyk_definition_sha256':'new'};f=self.root/'plan-test.json';p.write(f,{'topics':[topic]})
        @contextmanager
        def graph(index):yield None
        sa=SimpleNamespace(WikidataGraph=graph);kt=SimpleNamespace(read_plan=lambda *a:({'topics':[topic]},None,None),discover=lambda t,g:(t['seeds'],[],{}));a=SimpleNamespace(phase='MASSIVE',batch_id='new',limit=1,plan=str(f),reuse_campaign=None);rs=[{'qids':['Q10'],'logical_topic_qids':{'unesco-'+k:['Q10']},'dossier_definitions':{k:'old'}}];self.assertEqual(p.selection(a,{'index':'x','dump':'y','arketype':'z'},sa,kt,self.root,rs)[0][0]['seeds'],['Q10'])
        rs[0]['dossier_definitions'][k]='new';self.assertEqual(p.selection(a,{'index':'x','dump':'y','arketype':'z'},sa,kt,self.root,rs)[0],[])
if __name__=='__main__':unittest.main()
