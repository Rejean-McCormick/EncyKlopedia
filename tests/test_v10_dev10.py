"""DEV.10 local fixtures: exact reference citations and portable private handoffs."""
import tempfile, unittest, zipfile
from pathlib import Path
from encyk_v10 import mesh, production as p, reference_library as lib, definition_readiness as dr, consolidation_package as cp, station
from encyk_v9 import codec
from test_v10_cumulative import fixture
from test_v10_dev5 import synthetic_export, complete

class Dev10(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.key='concept1';self.branch='unesco.mt2.70'
        f=self.root/'mesh/dossiers'/self.key/'reference.json';p.write(f,{'branches':[self.branch],'documentary_reference':{'label_fr':'Exemple','label_en':'Example'},'mapping_candidates':[],'historical_plan_references':[],'documentary_relations':{}})
        p.write(self.root/'mesh/manifest.json',{'branches':{self.branch:{}},'dossiers':{self.key:p.digest(f)},'catalogue_sha256':p.digest(mesh.BASE/'references/catalogue.json')})
    def tearDown(self):self.tmp.cleanup()
    def definition(self):
        d=mesh.draft(self.root,self.key);d.update(intent='fixture',nature='fixture',scope='fixture',dimensions=['fixture'],review_status='REVIEWED_FOR_PRIVATE_ACQUISITION',archetype_reference='fixture',archetype_justification='fixture',seed_evidence={'Q1':'fixture'});d['topic'].update(archetype_id='ARK-01',seeds=['Q1'],max_entities=1);return d
    def reference_pin(self):
        path='REFERENCES_NATIVES/arketype/fixture.md';f=self.root/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_text('ARK-01: example structure\nARK-010: another example',encoding='utf8');s=self.root/'inputs.json';p.write(s,{'format':'encyk.v10.reference-inputs/1','files':{path:p.digest(f)}});a=lib.compile(self.root,s);return {'library_sha256':a['sha256'],'path':path,'sha256':p.digest(f),'quote':'ARK-01: example structure'}
    def save(self,d):return mesh.store_definition(self.root,self.key,mesh.validate_definition(self.root,self.key,d))['definition_sha256']
    def batch(self,h):
        r,f,_=fixture(self.root);r['dossier_definitions']={self.key:h};r['topic_slugs']=['fixture']
        for name in ('registry','graph','crosswalk','catalog'):
            x=f/'candidate/topics/fixture'/(name+'.json');p.write(x,{});r['files'][x.relative_to(f).as_posix()]=p.digest(x)
        p.write(f/'receipt.json',r);return r,f
    def test_legacy_and_pinned_exact_citation(self):
        self.assertEqual(dr.report(self.root)['counts'],{'UNDEFINED':1});d=self.definition();self.save(d);self.assertEqual(dr.report(self.root)['counts'],{'DECLARED_REFERENCE_ONLY':1});d['archetype_evidence']=self.reference_pin();self.save(d);self.assertEqual(dr.report(self.root,self.branch)['counts'],{'EXACT_REFERENCE_CITATION_VERIFIED':1});lib.compile(self.root);self.assertEqual(dr.report(self.root,dossier=self.key)['counts'],{'EXACT_REFERENCE_CITATION_VERIFIED':1})
    def test_wrong_ark_and_quote_rejected(self):
        d=self.definition();pin=self.reference_pin();d['archetype_evidence']={**pin,'quote':'ARK-010: another example'};self.assertRaises(ValueError,self.save,d);d['archetype_evidence']={**pin,'quote':'ARK-01 invented quote'};self.assertRaises(ValueError,self.save,d);self.assertFalse((self.root/'mesh/dossiers'/self.key/'head.json').exists())
    def test_missing_library_diagnostic(self):
        d=self.definition();d['archetype_evidence']=self.reference_pin();self.save(d);(self.root/'reference-library'/(d['archetype_evidence']['library_sha256']+'.zip')).unlink();self.assertEqual(dr.report(self.root)['counts'],{'LIBRARY_NOT_VERIFIED':1})
    def test_portable_native_documentary_and_reference(self):
        d=self.definition();d['archetype_evidence']=self.reference_pin();h=self.save(d);r,f=self.batch(h);mid='ENR-'+'a'*32;synthetic_export(self.root,p.receipts(self.root),{},None,'one',0,1,None,mission_id=mid,campaign_sha256='fixture');complete(self.root,mid);before=p.digest(f/'receipt.json');out=self.root/'package.zip';a=cp.export(self.root,self.key,out);b=cp.verify(out);self.assertEqual(a['files'],b['files']);self.assertFalse(b['canonical_admission']);self.assertFalse(b['publication_authorized']);self.assertEqual(p.digest(f/'receipt.json'),before)
        with zipfile.ZipFile(out) as z:
            self.assertIn('missions/'+mid+'/mission.zip',z.namelist());self.assertIn('reference-library/'+d['archetype_evidence']['library_sha256']+'.zip',z.namelist());self.assertIn('batches/one/candidate/topics/fixture/graph.json',z.namelist());self.assertIn('mesh/dossiers/'+self.key+'/definitions/'+h+'.json',z.namelist())
    def test_history_not_implicitly_included(self):
        d=self.definition();h=self.save(d);self.batch(h);d['dimensions'].append('new');new=self.save(d);out=self.root/'now.zip';cp.export(self.root,self.key,out)
        with zipfile.ZipFile(out) as z:self.assertNotIn('batches/one/receipt.json',z.namelist());self.assertIn('mesh/dossiers/'+self.key+'/definitions/'+new+'.json',z.namelist())
        out=self.root/'history.zip';cp.export(self.root,self.key,out,True)
        with zipfile.ZipFile(out) as z:self.assertIn('batches/one/receipt.json',z.namelist())
    def test_corruption_and_path_rejection(self):
        self.batch(self.save(self.definition()));out=self.root/'package.zip';cp.export(self.root,self.key,out);bad=self.root/'bad.zip'
        with zipfile.ZipFile(out) as z,zipfile.ZipFile(bad,'w') as q:
            for n in z.namelist():q.writestr(n,b'bad' if n=='HANDOFF.json' else z.read(n))
        self.assertRaises(ValueError,cp.verify,bad)
        with zipfile.ZipFile(bad,'a') as z:z.writestr('../unsafe',b'bad')
        self.assertRaises(ValueError,cp.verify,bad)
    def test_budget_and_no_overwrite(self):
        self.batch(self.save(self.definition()));out=self.root/'package.zip';self.assertRaises(ValueError,cp.export,self.root,self.key,out,False,100);self.assertFalse(out.exists());out.write_bytes(b'keep');self.assertRaises(ValueError,cp.export,self.root,self.key,out);self.assertEqual(out.read_bytes(),b'keep')
    def test_cli_and_station(self):
        self.save(self.definition());out=self.root/'readiness.json';self.assertEqual(p.main(['--collection',str(self.root),'definition-readiness','--dossier',self.key,'--output',str(out)]),0);self.assertEqual(p.load(out)['counts'],{'DECLARED_REFERENCE_ONLY':1});self.assertEqual(station.Controller(self.root).command({'action':'definition-readiness','scope':'dossier','dossier':self.key},self.root/'job')[0],'definition-readiness');z=self.root/'package.zip';self.assertEqual(p.main(['--collection',str(self.root),'consolidation-package','--dossier',self.key,'--output',str(z)]),0);self.assertEqual(p.main(['--collection',str(self.root),'verify-package','--file',str(z)]),0)

if __name__=='__main__':unittest.main()
