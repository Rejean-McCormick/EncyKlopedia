import sqlite3,tempfile,unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from encyk_v10 import corpus_statistics as cs, corpus_accounting as ca

class SourceStatistics(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.w=self.root/'wiki.sqlite';self.cache=self.root/'cache'
        with closing(sqlite3.connect(self.w)) as db,db:
            db.executescript('''CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT);
              INSERT INTO meta VALUES('complete','1'),('processed_entities','121780373'),('processed_pages','500');
              CREATE TABLE wiki_pages(page_id INTEGER PRIMARY KEY,latest_revision INT,ns INT,redirect INT);
              CREATE TABLE wiki_qid(page_id INTEGER PRIMARY KEY,qid TEXT);
              INSERT INTO wiki_pages VALUES(1,2,0,0),(2,3,0,0),(3,4,0,1),(4,5,1,0);
              INSERT INTO wiki_qid VALUES(1,'Q1'),(3,'Q3');
              CREATE TABLE entity_edge(subject_id INT,property_id INT,target_id INT,best_rank INT);
              CREATE INDEX incoming ON entity_edge(target_id,property_id,subject_id);
              INSERT INTO entity_edge VALUES(1,31,5,1),(1,31,5,1),(2,31,5,0);''')
    def test_default_no_global_queries_and_unknown_not_zero(self):
        with patch.object(cs,'measure',side_effect=AssertionError('unexpected full count')):
            s=cs.statistics(self.w,'wiki',cache_root=self.cache)
            self.assertIsNone(s['metrics']['indexed_main_nonredirect_pages']['value'])
            self.assertEqual(s['metadata']['meta']['processed_pages'],'500')
            h=ca.foundation_count(self.w)
            self.assertIsNone(h['indexed_human_subjects']);self.assertEqual(h['source_statistics']['processed_entities_declared'],121780373)
            collection=self.root/'collection';collection.mkdir()
            report=ca.inventory(collection,[],self.w)
            self.assertEqual(report['current_revisions_acquired'],0);self.assertIsNone(report['current_revisions_not_acquired'])
        self.assertFalse(self.cache.exists())
    def test_exact_declared_metrics_reused(self):
        with closing(sqlite3.connect(self.w)) as db,db:
            db.executemany('INSERT INTO meta VALUES(?,?)',[('indexed_main_nonredirect_pages','2'),('indexed_pages_with_qid','1'),('indexed_human_subjects','1')])
        with patch.object(cs,'measure',side_effect=AssertionError('should reuse')):
            s=cs.statistics(self.w,'wiki',measure_missing=True)
            self.assertEqual(s['metrics']['indexed_pages_with_qid'],{'value':1,'state':'INDEX_DECLARED'})
            self.assertEqual(ca.foundation_count(self.w,measure_missing=True)['indexed_human_subjects'],1)
    def test_cache_epoch_and_partial_success(self):
        raw=cs.measure
        def partial(db,key,sql,seconds):
            if key=='indexed_pages_with_qid':return {'value':None,'state':'TIME_BUDGET_EXCEEDED'}
            return raw(db,key,sql,seconds)
        before=self.w.read_bytes()
        with patch.object(cs,'measure',side_effect=partial):
            s=cs.statistics(self.w,'wiki',cache_root=self.cache,measure_missing=True)
        self.assertEqual(s['metrics']['indexed_main_nonredirect_pages']['value'],2)
        self.assertIsNone(s['metrics']['indexed_pages_with_qid']['value'])
        s=cs.statistics(self.w,'wiki',cache_root=self.cache,measure_missing=True)
        self.assertEqual(s['metrics']['indexed_main_nonredirect_pages']['state'],'CACHED_MEASURED')
        self.assertEqual(s['metrics']['indexed_pages_with_qid']['value'],1)
        self.assertEqual(before,self.w.read_bytes())
        with closing(sqlite3.connect(self.w)) as db,db:db.execute('INSERT INTO wiki_pages VALUES(5,6,0,0)')
        s=cs.statistics(self.w,'wiki',cache_root=self.cache)
        self.assertIsNone(s['metrics']['indexed_main_nonredirect_pages']['value'])
    def test_real_sql_interrupt(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.execute('CREATE TABLE numbers(x)');db.executemany('INSERT INTO numbers VALUES(?)',[(i,) for i in range(100)])
            with patch.object(cs.time,'monotonic',side_effect=[0,11]):
                s=cs.measure(db,'fixture','SELECT count(*) FROM numbers a,numbers b,numbers c',10)
            self.assertEqual(s['state'],'TIME_BUDGET_EXCEEDED');self.assertIsNone(s['value'])
            self.assertEqual(db.execute('SELECT count(*) FROM numbers').fetchone()[0],100)
    def test_no_incomplete_metadata_admission(self):
        with closing(sqlite3.connect(self.w)) as db,db:
            db.execute("UPDATE meta SET value='0' WHERE key='complete'");db.execute("INSERT INTO meta VALUES('indexed_main_nonredirect_pages','2')")
        self.assertIsNone(cs.statistics(self.w,'wiki')['metrics']['indexed_main_nonredirect_pages']['value'])
        with self.assertRaises(ValueError):cs.statistics(self.w,'wikidata')

    def test_cli_metadata_only_has_no_collection_lock(self):
        from encyk_v10 import production as p
        from contextlib import redirect_stdout
        import io,json
        collection=self.root/'collection';collection.mkdir()
        config=self.root/'config.json';p.write(config,{'wiki':str(self.w),'direct':str(self.w),'index':str(self.w)})
        out=self.root/'out.json'
        with patch.object(p,'lock',side_effect=AssertionError('no production writer')),patch.object(cs,'measure',side_effect=AssertionError('no count')),redirect_stdout(io.StringIO()):
            self.assertEqual(p.main(['--collection',str(collection),'corpus-accounting','--config',str(config),'--include-human-count','--metadata-only','--output',str(out)]),0)
        r=json.loads(out.read_text());self.assertEqual(r['format'],'encyk.v10.source-inventory/1');self.assertEqual(r['foundation']['source_statistics']['processed_entities_declared'],121780373);self.assertFalse(list(collection.iterdir()))
