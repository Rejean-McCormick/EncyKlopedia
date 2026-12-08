import sqlite3, unittest, subprocess,sys
from contextlib import closing
from encyk_v10 import preparation as prep, documentary,production as p
from encyk_v9 import sdk,codec,enr_contract
import test_v10_posts as fixtures

BODY='{{Infobox person\n|name=Émile\n|birth_date={{birth date|df=yes|1900|2|28}}\n|death_date={{death date and age|1980|3|1|1900|2|28}}\n|module={{Infobox artist|birth_date={{birth date|1980|1|1}}}}\n}}\n== Life ==\n[[Target 350]]\n{| class="wikitable"\n| A\n|}\n'
class Preparation(unittest.TestCase):
    def test_strict_infobox(self):
        box=prep.infobox(BODY);self.assertEqual(box['type'],'infobox person');self.assertEqual(len([x for x in box['fields'] if x['key']=='birth_date']),1)
        for x in box['fields']:self.assertEqual(BODY[x['start']:x['end']],x['value'])
        self.assertIsNone(prep.infobox('<!-- '+BODY));self.assertIsNone(prep.infobox('<nowiki>'+BODY+'</nowiki>'));self.assertIsNone(prep.infobox(BODY.replace('|name=Émile','|embed=yes')))
        for raw in ['{{birth date|1900|2|29}}','{{birth date|circa|1900|2|28}}','{{birth date|1500|1|1}}','{{birth date|1900|2|28|unknown=1}}','{{death date|1900|2|28}}']:
            self.assertIsNone(prep.explicit_date(raw,'birth_date'))
        self.assertEqual(prep.explicit_date('{{birth date|df=yes|1900|2|28}}','birth_date'),'1900-02-28')
    def test_duplicate_field_no_guess(self):
        s={'source_id':'s','sha256':codec.sha(BODY),'nodes':[{'id':'Q1'}]};b=BODY.replace('|name=Émile','|name=Émile\n|birth_date={{birth date|2000|1|1}}');s['sha256']=codec.sha(b)
        _,fs=prep.prepare_source(s,b,'Q1',{'P569','P570'},[['FOUNDATION','one']]);self.assertEqual([f['predicate'] for f in fs],['P570'])
        self.assertEqual(prep.prepare_source(s,b,None,{'P569','P570'},[['FOUNDATION','one']])[1],[])
    def test_indexed_resolution_and_scope(self):
        with closing(sqlite3.connect(':memory:',cached_statements=0)) as db:
            db.row_factory=sqlite3.Row;db.executescript('CREATE TABLE wiki_pages(page_id INTEGER PRIMARY KEY,title TEXT,latest_revision TEXT,ns INT,redirect INT);CREATE INDEX idx_title ON wiki_pages(ns,title);CREATE TABLE wiki_qid(page_id INTEGER PRIMARY KEY,qid TEXT);CREATE TABLE entity(id INTEGER PRIMARY KEY,wid,label_en,label_fr);')
            db.executemany('INSERT INTO wiki_pages VALUES(?,?,?,0,0)',[(i,f'Target_{i}','20') for i in range(1,352)]);db.executemany('INSERT INTO wiki_qid VALUES(?,?)',[(i,f'Q{i}') for i in range(1,352)]);db.executemany('INSERT INTO entity VALUES(?,?,?,?)',[(i,f'Q{i}',f'Target {i}',None) for i in range(1,352)])
            r=prep.Resolver(db,db);body=' '.join(f'[[Target {i}]]' for i in range(1,352));nodes,primary,stats=r.source(body,1,'20',{'Q1'});self.assertEqual(primary,'Q1');self.assertEqual(len(nodes),351);self.assertEqual(stats['resolved_links']['Target_350'],'Q350');self.assertEqual(stats['unattempted'],0);self.assertEqual(r.source(body,1,'99',{'Q1'})[1],None);self.assertEqual(r.used,351)
            db.execute('DROP INDEX idx_title');self.assertFalse(prep.Resolver(db,db).available)
    def test_real_pack_and_merge(self):
        f=fixtures.PostsTests();f.setUp()
        try:
            d=p.load(f.folder/'documentary-sources.json');r=p.load(f.folder/'receipt.json');row=d['documents'][0];raw=f.folder/row['file'];raw.write_bytes(BODY.encode());row['body_sha256']=p.digest(raw);r['files'][row['file']]=p.digest(raw);p.write(f.folder/'documentary-sources.json',d);r['files']['documentary-sources.json']=p.digest(f.folder/'documentary-sources.json');p.write(f.folder/'receipt.json',r);f.rs=p.receipts(f.root)
            with closing(sqlite3.connect(f.cfg['wiki'])) as db,db:
                db.executescript("CREATE TABLE wiki_pages(page_id INTEGER PRIMARY KEY,title TEXT,latest_revision TEXT,ns INT,redirect INT);CREATE INDEX idx_title ON wiki_pages(ns,title);CREATE TABLE wiki_qid(page_id INTEGER PRIMARY KEY,qid TEXT);INSERT INTO wiki_pages VALUES(10,'Test_title','20',0,0),(350,'Target_350','20',0,0);INSERT INTO wiki_qid VALUES(10,'Q1'),(350,'Q350');INSERT INTO entity VALUES(350,'Q350','Target 350',NULL),(1000000569,'P569','birth',NULL),(1000000570,'P570','death',NULL);")
            a=documentary.export(f.root,f.rs,f.cfg,f.sa,'one',0,1);m,fs=sdk.read_pack(a);old=a.read_bytes();self.assertEqual(m['preparation']['local_facts'],2);self.assertEqual(fs[m['source_scope'][0]['file']],BODY.encode());s=m['source_scope'][0]['source_id'];data={'facts':[],'proposals':[],'coverage':{s:{'state':'incomplete','note':'partial'}}}
            result=codec.loads(codec.unpack(sdk.build(m,fs,data))['return.json']);self.assertEqual(len(result['facts']),2);self.assertEqual(result['coverage'],data['coverage']);self.assertEqual(codec.loads(codec.unpack(sdk.build(m,fs,result))['return.json']),result)
            bad={**result,'facts':[{**result['facts'][0],'statement':'changed'}]};self.assertRaises(ValueError,sdk.build,m,fs,bad);self.assertEqual(a.read_bytes(),old)
            # Explicit span on original Unicode source, not cleaned or remapped text.
            q=result['facts'][0];res=subprocess.run([sys.executable,'-X','utf8','-m','encyk_v9.sdk','read-span',str(a),'--source',s,'--start',str(q['start_offset']),'--end',str(q['start_offset']+len(q['quote']))],capture_output=True,encoding='utf8');self.assertEqual(res.stdout,q['quote'])
        finally:f.tearDown()
    def test_old_contract_unchanged(self):
        data={'facts':[]};self.assertIs(enr_contract.merge_local_facts({}, {},data),data)
    def test_exact_link_not_prose_or_qualified(self):
        b=BODY.replace('|name=Émile','|name=Émile\n|birth_place=[[Target 350|Place]]\n|death_place=[[Target 350]], Country\n|spouse={{marriage|[[Target 350]]|1950}}')
        s={'source_id':'s','sha256':codec.sha(b),'nodes':[{'id':'Q1'},{'id':'Q350'}]}
        _,fs=prep.prepare_source(s,b,'Q1',{'P19','P20','P26'},[['FOUNDATION','one']],{'resolved_links':{'Target_350':'Q350'}})
        self.assertEqual(len(fs),1);self.assertEqual(fs[0]['predicate'],'P19');self.assertEqual(fs[0]['object'],{'type':'entity','value':'Q350'});self.assertEqual(fs[0]['quote'],'|birth_place=[[Target 350|Place]]')
        self.assertFalse(prep.prepare_source(s,b,'Q1',{'P19'},[['FOUNDATION','one']],{'resolved_links':{'Target_350':'Q999'}})[1])
