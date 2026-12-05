"""DEV.8 tests: real offline transport and indexed fixtures, no partner qualification."""
from pathlib import Path
from types import SimpleNamespace
from contextlib import closing
import sqlite3, tempfile, unittest
from unittest.mock import patch
from encyk_v9 import sdk, codec
from encyk_v10 import campaign, discovery_context, document_selection as sel, production as p, station, maturation, branch_discovery as bd, operations
from test_v10_cumulative import fixture
from test_v10_dev5 import complete

class Dev8(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.r,self.folder,_=fixture(self.root)
        self.r['dossier_definitions']={'concept1':'a'*64}
        self.r['topic_slugs']=['test'];g=self.folder/'candidate/topics/test/graph.json';p.write(g,{'properties':{'KP1':{}}});self.r['files'][g.relative_to(self.folder).as_posix()]=p.digest(g)
        p.write(self.folder/'receipt.json',self.r)
        self.rs=p.receipts(self.root)
    def tearDown(self):self.tmp.cleanup()
    def report(self):
        return {'stale':False,'complete':True,'definition_sha256':'a'*64,'campaign_spec_sha256':'b'*64,'preview_truncated':False,'candidates':[
            {'coordinate':{'qid':'Q1','page_id':'10','revision_id':'20'},'title':'Test','routes':[{'route':{'family':'DIRECT'}}]},
            {'coordinate':{'qid':'Q2','page_id':None,'revision_id':None},'title':None,'routes':[{'route':{'family':'HUMAN'}}]},
            {'coordinate':{'qid':'Q1','page_id':'10','revision_id':'99'},'title':'New revision','routes':[{'route':{'family':'TITLE'}}]},
            {'coordinate':{'qid':'Q999','page_id':None,'revision_id':None},'title':None,'routes':[{'route':{'family':'GRAPH'}}]}]}
    def add_source(self):
        f=self.folder/'documentary-sources.json';v=p.load(f);v['documents'].append({**v['documents'][0],'page_id':11});p.write(f,v);self.r['files'][f.name]=p.digest(f);p.write(self.folder/'receipt.json',self.r);self.rs=p.receipts(self.root)
    def return_sel(self,st,choices):
        m,files=sdk.read_pack(st['mission']);ret=self.root/'ret.zip';ret.write_bytes(sdk.build(m,files,{'decisions':[{'candidate_id':x['candidate_id'],'decision':c,'reason':'test'} for x,c in zip(m['candidates'],choices)]}));return sel.ingest(self.root,self.rs,st['mission'],ret)
    def test_context_match_qid_and_wrong_revision_reserve(self):
        with patch('encyk_v10.discovery_context.bd.dossier_report',return_value=self.report()):
            x=discovery_context.build(self.root,self.rs,'one','branch','concept1')
        self.assertEqual(len(x['matched']['wiki-en:10:20']),2);self.assertEqual(x['matched']['wiki-en:10:20'][1]['match_basis'],'ATTESTED_BATCH_QID_ONLY');self.assertEqual(len(x['unacquired_leads']),2);self.assertFalse(x['publication_authorized'])
    def test_refuse_stale_incomplete_and_wrong_batch(self):
        for change in ({'stale':True},{'complete':False},{'definition_sha256':'c'*64}):
            with patch('encyk_v10.discovery_context.bd.dossier_report',return_value=self.report()|change):
                with self.assertRaises(ValueError):discovery_context.build(self.root,self.rs,'one','branch','concept1')
    def test_context_pin_and_sel_scope(self):
        with patch('encyk_v10.discovery_context.bd.dossier_report',return_value=self.report()):
            campaign.create(self.root,self.rs,'first','one',discovery_campaign='branch',dossier='concept1')
        a=campaign.advance(self.root,self.rs,'first');m,files=sdk.read_pack(a['mission']);self.assertEqual(len(m['candidates']),1);ctx=codec.loads(files['discovery-context.json']);self.assertEqual(ctx['unacquired_leads_count'],2);self.assertNotIn('unacquired_leads',ctx);self.assertEqual(len(m['candidates'][0]['route_ids']),2)
        path=self.root/'document-campaigns/first/discovery-context.json';v=p.load(path);v['matched']={};p.write(path,v)
        with self.assertRaises(ValueError):campaign.status(self.root,self.rs,'first')
    def test_followup_only_unresolved_and_replay(self):
        self.add_source();campaign.create(self.root,self.rs,'first','one',2);a=campaign.advance(self.root,self.rs,'first');self.return_sel(a,['REJECT','HOLD']);end=campaign.status(self.root,self.rs,'first');self.assertEqual(end['followup_sources'],{'wiki-en:11:20':['SEL_HOLD']})
        x=campaign.create(self.root,self.rs,'second','one',followup='first');self.assertEqual(x['counts']['sources'],1);self.assertEqual(campaign.create(self.root,self.rs,'second','one',followup='first'),x)
        a=campaign.advance(self.root,self.rs,'second');m,files=sdk.read_pack(a['mission']);self.assertEqual([x['candidate_id'] for x in m['candidates']],['wiki-en:11:20']);self.assertEqual(codec.loads(files['followup.json']),end['followup_sources']);self.return_sel(a,['REJECT']);self.assertEqual(campaign.status(self.root,self.rs,'second')['state'],'FIRST_PASS_COMPLETE')
        with self.assertRaises(ValueError):campaign.create(self.root,self.rs,'third','one',followup='second')
    def test_recover_sel_after_result_write_interruption(self):
        campaign.create(self.root,self.rs,'first','one');a=campaign.advance(self.root,self.rs,'first');self.return_sel(a,['HOLD']);path=Path(a['mission']).parent/'result.json';expected=path.read_bytes();path.unlink();self.assertEqual(campaign.status(self.root,self.rs,'first')['state'],'WAIT_SEL_RETURN');r=campaign.advance(self.root,self.rs,'first');self.assertEqual(r['state'],'FIRST_PASS_COMPLETE_WITH_RESERVES');self.assertEqual(path.read_bytes(),expected)
    def test_context_propagates_to_actual_enr_and_followup(self):
        idx=self.root/'index.sqlite'
        with closing(sqlite3.connect(idx)) as db:
            db.executescript("CREATE TABLE entity(id,wid,label_en,label_fr);INSERT INTO entity VALUES(1,'Q1','One','Un'),(2,'Q2','Two','Deux'),(1000000001,'P1','Test','Test');");db.commit()
        def connect(path):
            db=sqlite3.connect(path);db.row_factory=sqlite3.Row;return db
        sa=SimpleNamespace(ro=connect,db=SimpleNamespace(connect=connect))
        with patch('encyk_v10.discovery_context.bd.dossier_report',return_value=self.report()):campaign.create(self.root,self.rs,'first','one',discovery_campaign='branch',dossier='concept1')
        a=campaign.advance(self.root,self.rs,'first');self.return_sel(a,['SELECT']);b=campaign.advance(self.root,self.rs,'first',{'wiki':idx,'index':idx},sa);m,files=sdk.read_pack(b['mission']);self.assertIn('discovery-context.json',files);self.assertEqual({n['id'] for n in m['source_scope'][0]['nodes']},{'Q1','Q2'});complete(self.root,b['mission_id'],'incomplete')
        end=campaign.status(self.root,self.rs,'first');self.assertEqual(end['followup_sources'],{'wiki-en:10:20':['ENR_INCOMPLETE']});campaign.create(self.root,self.rs,'second','one',followup='first');a=campaign.advance(self.root,self.rs,'second');m,files=sdk.read_pack(a['mission']);self.assertIn('followup.json',files);self.assertIn('discovery-context.json',files)
    def test_real_branch_and_link_context(self):
        # Actual indexed discovery + LINK with byte-verified source. A lead to
        # a new page is kept in reserve, never added to the SEL candidate list.
        wiki=self.root/'wiki.sqlite';wd=self.root/'wd.sqlite'
        with closing(sqlite3.connect(wiki)) as db:
            db.executescript("CREATE TABLE wiki_pages(page_id INTEGER PRIMARY KEY,title TEXT,latest_revision INT,ns INT,redirect INT);CREATE INDEX titles ON wiki_pages(title);CREATE TABLE wiki_qid(page_id INT,qid TEXT);CREATE INDEX page_qid ON wiki_qid(page_id,qid);CREATE INDEX qid_page ON wiki_qid(qid,page_id);INSERT INTO wiki_pages VALUES(10,'Example',20,0,0),(11,'Other',21,0,0);INSERT INTO wiki_qid VALUES(10,'Q1'),(11,'Q3');");db.commit()
        with closing(sqlite3.connect(wd)) as db:
            db.executescript("CREATE TABLE meta(key,value);INSERT INTO meta VALUES('complete','1');CREATE TABLE entity_edge(subject_id INT,property_id INT,target_id INT,best_rank INT);CREATE INDEX incoming ON entity_edge(target_id,property_id,subject_id);CREATE INDEX outgoing ON entity_edge(subject_id,property_id,target_id);INSERT INTO entity_edge VALUES(2,279,1,1),(2,31,5,1),(2,106,1,1);");db.commit()
        ref=self.root/'mesh/dossiers/concept1/reference.json';p.write(ref,{'branches':['unesco.mt2.70'],'documentary_reference':{'label_en':'Example'},'aliases':[],'mapping_candidates':[{'qid':'Q1'}]})
        definition={'dossier_id':'concept1','reference_sha256':p.digest(ref),'review_status':'REVIEWED_FOR_PRIVATE_ACQUISITION','topic':{'seeds':['Q1']}}
        tmp=ref.parent/'definition.tmp';p.write(tmp,definition);h=p.digest(tmp);dest=ref.parent/'definitions'/(h+'.json');dest.parent.mkdir();tmp.rename(dest);p.write(ref.parent/'head.json',{'sha256':h});p.write(self.root/'mesh/manifest.json',{'branches':{'unesco.mt2.70':{}},'dossiers':{'concept1':p.digest(ref)}})
        self.r['dossier_definitions']={'concept1':h}
        doc=self.folder/'documents/10-20.txt';doc.write_text('[[Example]] [[Other]] [[Missing]]',encoding='utf-8');v=p.load(self.folder/'documentary-sources.json');newhash=p.digest(doc)
        for x in v['documents']:x['body_sha256']=newhash
        p.write(self.folder/'documentary-sources.json',v);self.r['files']['documents/10-20.txt']=newhash;self.r['files']['documentary-sources.json']=p.digest(self.folder/'documentary-sources.json');p.write(self.folder/'receipt.json',self.r);self.rs=p.receipts(self.root)
        bd.create(self.root,'branch','unesco.mt2.70',wiki,wd,100);self.assertTrue(bd.advance(self.root,'branch',20)['complete'])
        campaign.create(self.root,self.rs,'first','one',discovery_campaign='branch',dossier='concept1',link_wiki=wiki);ctx=p.load(self.root/'document-campaigns/first/discovery-context.json');self.assertFalse(ctx['link_preview_incomplete']);self.assertEqual(ctx['link_windows'][0]['gaps'][0]['reason'],'NO_EXACT_PAGE');self.assertIn('11',{x['coordinate']['page_id'] for x in ctx['unacquired_leads']})
        matches=ctx['matched']['wiki-en:10:20'];families={route.get('route',route)['family'] for x in matches for route in x['routes']};self.assertEqual(families,{'DIRECT','TITLE','GRAPH','HUMAN','LINK'})
        a=campaign.advance(self.root,self.rs,'first');m,files=sdk.read_pack(a['mission']);self.assertEqual([c['candidate_id'] for c in m['candidates']],['wiki-en:10:20'])
    def test_campaign_uses_only_its_receipts(self):
        campaign.create(self.root,self.rs,'first','one');a=campaign.advance(self.root,self.rs,'first');self.return_sel(a,['HOLD'])
        with patch('encyk_v10.operations.documentary_receipts',side_effect=AssertionError('Collection scan not expected')):
            self.assertEqual(campaign.status(self.root,self.rs,'first')['state'],'FIRST_PASS_COMPLETE_WITH_RESERVES')
        self.assertIsNone(operations.documentary_receipt(self.root,'ENR-'+'a'*32))
        with self.assertRaises(ValueError):operations.documentary_receipt(self.root,'../invalid')
    def test_context_export_and_sel_without_partner_config(self):
        from contextlib import redirect_stdout
        import io
        with patch('encyk_v10.discovery_context.bd.dossier_report',return_value=self.report()):campaign.create(self.root,self.rs,'first','one',discovery_campaign='branch',dossier='concept1')
        cfg=self.root/'incomplete-config.json';p.write(cfg,{})
        with patch('encyk_v10.production.config',side_effect=AssertionError('External config not needed')), redirect_stdout(io.StringIO()):
            self.assertEqual(p.main(['--collection',str(self.root),'campaign-next','--campaign-id','first','--config',str(cfg)]),0)
            output=self.root/'context.json';self.assertEqual(p.main(['--collection',str(self.root),'campaign-context','--campaign-id','first','--output',str(output)]),0)
        self.assertEqual(len(p.load(output)['discovery_context']['unacquired_leads']),2)
        self.assertFalse(p.load(output)['publication_authorized'])
    def test_audit_and_station(self):
        campaign.create(self.root,self.rs,'first','one');a=maturation.audit(self.root);self.assertEqual(a['document_campaigns'][0]['state'],'NOT_CHECKED');a=maturation.audit(self.root,deep=True);self.assertEqual(a['document_campaigns'][0]['state'],'PREPARE_SEL')
        cfg=self.root/'config.json';p.write(cfg,{})
        c=station.Controller(self.root,cfg);args=c.command({'action':'campaign-create','campaign':'second','batch':'one','followup':'first','discovery_campaign':'branch','dossier':'concept1','include_link':True},self.root);self.assertIn('--followup',args);self.assertIn('--link-config',args)
        # Campaign metadata error is visible; no write or deletion of history.
        f=self.root/'document-campaigns/first/campaign.json';v=p.load(f);v['batch_receipt_sha256']='bad';p.write(f,v);a=maturation.audit(self.root,deep=True);self.assertIn('DOCUMENT_CAMPAIGN_REVIEW_REQUIRED',[x['kind'] for x in a['issues']])

if __name__=='__main__':unittest.main()
