import unittest, subprocess, sys
from encyk_v9 import reading_view as rv, sdk,codec
from encyk_v10 import documentary,production as p
import test_v10_posts as fixtures

REF='<ref name="x">{{cite book|title=Évidence|page=44}}</ref>'
BODY='Début avant '+REF+' et après. <!-- commentaire assez long pour être séparé --> Fin de phrase.\n<nowiki><ref>literal retained in full</ref></nowiki>\n{|\n| a\n|}\n'

class Reading(unittest.TestCase):
    def test_roundtrip_and_original_quotes(self):
        v=rv.reading(BODY);self.assertEqual(rv.reconstruct(v),BODY);self.assertEqual(len(v['annex']),2)
        self.assertIn('<nowiki><ref>literal retained in full</ref></nowiki>',v['body']);self.assertIn('{|\n| a\n|}',v['body'])
        for r in v['annex']:self.assertEqual(BODY[r['start']:r['end']],r['text'])
        for quote in ('Début avant','et après.','Fin de phrase.'):
            q=rv.locate(v,quote);self.assertEqual(q['start_offset'],BODY.index(quote));self.assertEqual(BODY[q['start_offset']:q['end_offset']],quote)
        self.assertGreater(rv.metrics(v)['reading_bytes_saved'],0)
        with self.assertRaises(ValueError):rv.locate(v,'avant '+v['annex'][0]['marker'])
    def test_fail_closed(self):
        for b in ('a <ref>unclosed','a <!-- unclosed','a <nowiki>unclosed','a <ref>nested <ref>x</ref></ref>', 'a ⟦ENR-1⟧ '+REF):
            v=rv.reading(b);self.assertEqual(v['body'],b);self.assertEqual(v['annex'],[]);self.assertEqual(rv.reconstruct(v),b)
    def test_ambiguous_quote_and_self_closing(self):
        b='Émile '+REF+' Émile <ref name="some long reference name" /> Émile';v=rv.reading(b)
        self.assertEqual(rv.reconstruct(v),b);self.assertEqual(len(v['annex']),2)
        with self.assertRaises(ValueError):rv.locate(v,'Émile')
        q=rv.locate(v,'Émile',v['body'].rindex('Émile'));self.assertEqual(q['start_offset'],b.rindex('Émile'))
    def test_export_portable_view(self):
        f=fixtures.PostsTests();f.setUp()
        try:
            d=p.load(f.folder/'documentary-sources.json');r=p.load(f.folder/'receipt.json');row=d['documents'][0];raw=f.folder/row['file'];raw.write_bytes(BODY.encode());row['body_sha256']=p.digest(raw);r['files'][row['file']]=p.digest(raw);p.write(f.folder/'documentary-sources.json',d);r['files']['documentary-sources.json']=p.digest(f.folder/'documentary-sources.json');p.write(f.folder/'receipt.json',r);f.rs=p.receipts(f.root)
            a=documentary.export(f.root,f.rs,f.cfg,f.sa,'one',0,1);m,fs=sdk.read_pack(a);s=m['source_scope'][0];old=a.read_bytes()
            self.assertEqual(fs[s['file']],BODY.encode());self.assertIn('encyk_v9/reading_view.py',fs);self.assertEqual(m['reading_view']['metrics'][0]['annex_blocks'],2)
            # execute the actual embedded SDK, not the installed checkout
            import tempfile
            from pathlib import Path
            with tempfile.TemporaryDirectory() as td:
                for name,data in fs.items():
                    if name.startswith('encyk_v9/'):
                        path=Path(td)/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
                def call(action,*extra):return subprocess.check_output([sys.executable,'-X','utf8','-m','encyk_v9.sdk',action,str(a),'--source',s['source_id'],*extra],cwd=td,encoding='utf8')
                self.assertEqual(call('read-prepared'),rv.reading(BODY)['body'])
                self.assertEqual(codec.loads(call('read-annex','--annex-id','1'))['annex'][0]['text'],REF)
                self.assertEqual(codec.loads(call('locate-prepared','--quote','Fin de phrase.'))['start_offset'],BODY.index('Fin de phrase.'))
            self.assertEqual(a.read_bytes(),old)
        finally:f.tearDown()
