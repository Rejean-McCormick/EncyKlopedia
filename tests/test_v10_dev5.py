"""DEV.5 synthetic workflow tests. External native qualification is not simulated as a real test."""
import json, tempfile, unittest, shutil, sqlite3
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch
from encyk_v9 import codec,sdk
from encyk_v10 import campaign, counter_review as review, document_quality, production as p, station, dossier_evidence
from test_v10_cumulative import fixture


def complete(root,mid,coverage='processed'):
    """Create an explicit synthetic result fixture for testing receipt consumers."""
    m,files=sdk.read_pack(root/'missions'/mid/'mission.zip');s=m['source_scope'][0];text=files[s['file']].decode();fact={'source_id':s['source_id'],'subject_id':'Q1','predicate':'P1','object':{'type':'text','value':'test'},'statement':'test','context':{},'facets':m['facets'],'quote':'A useful exact citation.','start_offset':text.index('A useful')}
    folder=root/'documentary-candidates'/mid;d={'manifest_sha256':m['manifest_sha256'],'facts':[fact]};p.write(folder/'return.json',d);p.write(folder/'coverage.json',{s['source_id']:{'state':coverage}});p.write(folder/'enr-issues.json',[]);r={'mission_id':mid,'batch_id':m['batch_id'],'assertions':1,'deferred':0,'return_logical_sha256':codec.sha(codec.dumps(d)),'publication_authorized':False,'files':{x.name:p.digest(x) for x in folder.iterdir()}};p.write(folder/'receipt.json',r);return r


def synthetic_export(root,rs,c,sa,batch,offset,limit,selection,*,mission_id,campaign_sha256):
    """Only exercise the campaign state machine; not the partner ENR exporter."""
    folder=root/'batches'/batch;row=p.load(folder/'documentary-sources.json')['documents'][0];raw=(folder/row['file']).read_bytes();files={'corpus/source.txt':raw,'properties.json':codec.dumps({'P1':{'en':'test'}})};scope=[{'source_id':'wiki-en:10:20','file':'corpus/source.txt','nodes':[{'id':'Q1'}],'sha256':codec.sha(raw),'batch_document':row['file'],'url':row['url'],'language':'en'}];m={'format':'encyk.v9.pack/1','kind':'ENR','generation_id':'fixture','mission_id':mission_id,'batch_id':batch,'batch_receipt_sha256':p.digest(folder/'receipt.json'),'campaign_sha256':campaign_sha256,'selection_mission_id':selection,'document_offset':offset,'next_offset':offset+1,'facets':[['MASSIVE',batch]],'source_scope':scope,'publication_authorized':False,'files':{k:codec.sha(v) for k,v in files.items()}};m['manifest_sha256']=codec.sha(codec.dumps(m));files['manifest.json']=codec.dumps(m);codec.atomic(root/'missions'/mission_id/'mission.zip',codec.pack(files))


class Dev5(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);fixture(self.root);self.rs=p.receipts(self.root)
    def tearDown(self):self.tmp.cleanup()
    def select(self,choice='SELECT'):
        from encyk_v10 import document_selection as sel
        st=campaign.advance(self.root,self.rs,'test');self.assertEqual(st['state'],'WAIT_SEL_RETURN');m,files=sdk.read_pack(st['mission']);ret=self.root/'sel.zip';ret.write_bytes(sdk.build(m,files,{'decisions':[{'candidate_id':m['candidates'][0]['candidate_id'],'decision':choice,'reason':'fixture'}]}));sel.ingest(self.root,self.rs,st['mission'],ret);return st
    def finish(self,coverage='processed'):
        campaign.create(self.root,self.rs,'test','one',1,1);self.select();r=campaign.advance(self.root,self.rs,'test');self.assertTrue(r['requires_partner_config'])
        with patch('encyk_v10.campaign.documentary.export',side_effect=synthetic_export):r=campaign.advance(self.root,self.rs,'test',{},object())
        self.assertEqual(r['state'],'WAIT_ENR_RETURN');mid=r['mission_id'];complete(self.root,mid,coverage);return mid
    def test_replay_hold_and_pinned_parameters(self):
        a=campaign.create(self.root,self.rs,'test','one',1,1);self.assertEqual(a['state'],'PREPARE_SEL');b=campaign.advance(self.root,self.rs,'test');self.assertEqual(campaign.advance(self.root,self.rs,'test'),b);self.select('HOLD');r=campaign.advance(self.root,self.rs,'test');self.assertEqual(r['state'],'FIRST_PASS_COMPLETE_WITH_RESERVES');self.assertEqual(r['counts']['hold'],1);self.assertEqual(len(list((self.root/'selections').glob('*/mission.zip'))),1)
        with self.assertRaises(ValueError):campaign.create(self.root,self.rs,'test','one',2,1)
    def test_first_pass_complete_and_incomplete(self):
        mid=self.finish('incomplete');r=campaign.status(self.root,self.rs,'test');self.assertEqual(r['state'],'FIRST_PASS_COMPLETE_WITH_RESERVES');self.assertEqual(r['counts']['enr_sources_requiring_followup'],1);self.assertFalse(r['publication_authorized']);self.assertEqual(campaign.advance(self.root,self.rs,'test'),r)
    def test_review_immutable_and_scope(self):
        mid=self.finish();self.assertEqual(campaign.status(self.root,self.rs,'test')['state'],'FIRST_PASS_COMPLETE');folder=self.root/'documentary-candidates'/mid;before=p.digest(folder/'receipt.json');x=review.export(self.root,mid);self.assertEqual(review.export(self.root,mid),x);ret=self.root/'rev.json';d={'format':'encyk.v10.counter-report/1','review_id':x['review_id'],'material_sha256':x['material_sha256'],'author':'fixture reviewer','method':'comparison','limits':'synthetic','observations':[{'ordinal':0,'category':'QUESTIONABLE','reason':'test','source_id':'wiki-en:10:20'}],'canonical_admissions':0,'publication_authorized':False};p.write(ret,d);out=review.ingest(self.root,x['mission'],ret);self.assertEqual(review.ingest(self.root,x['mission'],ret),out);self.assertEqual(review.status(self.root,mid)['reports'][0]['status'],'CURRENT_MATERIAL');self.assertEqual(p.digest(folder/'receipt.json'),before);d['observations'][0]['ordinal']=1;p.write(ret,d)
        with self.assertRaises(ValueError):review.ingest(self.root,x['mission'],ret)
    def test_campaign_tampered_batch_pin(self):
        campaign.create(self.root,self.rs,'test','one');f=self.root/'batches/one/receipt.json';r=p.load(f);r['assertions']=99;p.write(f,r)
        with self.assertRaises(ValueError):campaign.status(self.root,p.receipts(self.root),'test')
    def test_cross_batch_context_exact_source_shared_dossier(self):
        # Pin both logical memberships before building the historical mission.
        folder=self.root/'batches/one';r=p.load(folder/'receipt.json');r['dossier_definitions']={'concept1':'a'*64};p.write(folder/'receipt.json',r);self.rs=p.receipts(self.root);mid=self.finish();other=self.root/'batches/two';shutil.copytree(folder,other);r['batch_id']='two';r['dossier_definitions']={'concept1':'b'*64};p.write(other/'receipt.json',r);m,_=sdk.read_pack(self.root/'missions'/mid/'mission.zip');scope=m['source_scope'];res=document_quality.prior_context(self.root,'two',scope);self.assertEqual(res['sources'][scope[0]['source_id']][0]['origin_batch'],'one');self.assertFalse(document_quality.prior_context(self.root,'two',[{**scope[0],'sha256':'0'*64}])['sources']);r['dossier_definitions']={'concept2':'b'*64};p.write(other/'receipt.json',r);self.assertFalse(document_quality.prior_context(self.root,'two',scope)['sources'])
    def test_station_command_mapping(self):
        c=station.Controller(self.root,None);folder=self.root/'jobs/test';self.assertEqual(c.command({'action':'campaign-next','campaign':'test'},folder),['campaign-next','--campaign-id','test']);self.assertEqual(c.command({'action':'review-status','mission':'ENR-'+'a'*32},folder)[0],'review-status')
        with self.assertRaises(ValueError):c.command({'action':'campaign-next','campaign':'../x'},folder)

    def test_actual_enr_export_and_multiple_windows(self):
        folder=self.root/'batches/one';r=p.load(folder/'receipt.json');d=p.load(folder/'documentary-sources.json');d['documents'].append({**d['documents'][0],'page_id':11});p.write(folder/'documentary-sources.json',d);r['topic_slugs']=['test'];p.write(folder/'candidate/topics/test/graph.json',{'properties':{'KP1':{}}});r['files']['documentary-sources.json']=p.digest(folder/'documentary-sources.json');r['files']['candidate/topics/test/graph.json']=p.digest(folder/'candidate/topics/test/graph.json');p.write(folder/'receipt.json',r);self.rs=p.receipts(self.root)
        idx=self.root/'index.sqlite';db=sqlite3.connect(idx);db.executescript("CREATE TABLE entity(id,wid,label_en,label_fr);INSERT INTO entity VALUES(1,'Q1','One','Un'),(2,'Q2','Two','Deux'),(1000000001,'P1','Test','Test');");db.commit();db.close()
        def connect(path):
            db=sqlite3.connect(path);db.row_factory=sqlite3.Row;return db
        sa=SimpleNamespace(ro=connect,db=SimpleNamespace(connect=connect));c={'wiki':idx,'index':idx};campaign.create(self.root,self.rs,'test','one',2,1)
        from encyk_v10 import document_selection as sel
        st=campaign.advance(self.root,self.rs,'test');m,files=sdk.read_pack(st['mission']);ret=self.root/'sel.zip';ret.write_bytes(sdk.build(m,files,{'decisions':[{'candidate_id':x['candidate_id'],'decision':'SELECT','reason':'fixture'} for x in m['candidates']]}));sel.ingest(self.root,self.rs,st['mission'],ret)
        a=campaign.advance(self.root,self.rs,'test',c,sa);self.assertEqual(a['state'],'WAIT_ENR_RETURN');complete(self.root,a['mission_id']);b=campaign.advance(self.root,self.rs,'test',c,sa);self.assertNotEqual(a['mission_id'],b['mission_id']);self.assertEqual(b['state'],'WAIT_ENR_RETURN');complete(self.root,b['mission_id']);end=campaign.status(self.root,self.rs,'test');self.assertEqual(end['state'],'FIRST_PASS_COMPLETE');self.assertEqual(end['counts']['enr_sources_returned'],2)

    def test_dossier_evidence_preserves_sources_and_shared_batch(self):
        folder=self.root/'batches/one';r=p.load(folder/'receipt.json');r['dossier_definitions']={'concept1':'a'*64};p.write(folder/'receipt.json',r);self.rs=p.receipts(self.root);mid=self.finish();head=self.root/'mesh/dossiers/concept1/head.json';p.write(head,{'sha256':'a'*64});other=self.root/'batches/two';shutil.copytree(folder,other);r['batch_id']='two';r['dossier_definitions']={'concept1':'a'*64,'concept2':'b'*64};p.write(other/'receipt.json',r)
        with patch('encyk_v10.dossier_evidence.mesh.reference',return_value={'documentary_reference':{'label_en':'test'}}),patch('encyk_v10.dossier_evidence.mesh.definition',return_value=({},'a'*64)):
            result=dossier_evidence.build(self.root,'concept1');self.assertEqual(result['shared_batches_not_attributed'],['two']);self.assertEqual(result['counts']['exact_proposal_groups'],1);self.assertEqual(result['groups'][0]['occurrences'][0]['mission_id'],mid);self.assertFalse(result['publication_authorized'])
