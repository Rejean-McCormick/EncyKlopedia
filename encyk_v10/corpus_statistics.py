"""Metadata-first, optional time-bounded source statistics. Never writes source indexes.
Only exact-definition metadata can supply a scoped total; sqlite_stat1 estimates and
unqualified page/entity counts are not substituted for exact counts.
"""
from contextlib import closing
from pathlib import Path
import sqlite3,sys,time
from encyk_v9.references import index_signature
from .production import load,write

WIKI={
    'indexed_main_nonredirect_pages':'SELECT count(*) FROM wiki_pages WHERE ns=0 AND redirect=0',
    'indexed_pages_with_qid':'SELECT count(*) FROM wiki_pages p WHERE p.ns=0 AND p.redirect=0 AND EXISTS (SELECT 1 FROM wiki_qid q WHERE q.page_id=p.page_id)',
}
HUMAN={'indexed_human_subjects':'SELECT count(DISTINCT subject_id) FROM entity_edge WHERE target_id=5 AND property_id=31 AND best_rank>0'}


def open_source(path):
    db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=2)
    db.execute('PRAGMA query_only=ON')
    return db


def metadata(db):
    # Only inspect existing small metadata tables, never scan content tables.
    result={}
    for name in ('meta','metadata'):
        cols={r[1] for r in db.execute(f'PRAGMA table_info({name})')}
        if not {'key','value'}<=cols:continue
        rows=db.execute(f'SELECT key,substr(CAST(value AS TEXT),1,4096) FROM {name} LIMIT 257').fetchall()
        if len(rows)>256:continue
        # Reject duplicate keys rather than choose one silently.
        keys=[k for k,v in rows]
        if len(set(keys))!=len(keys):continue
        result[name]={str(k):v for k,v in rows if isinstance(k,str)}
    return result


def integer(v):
    if isinstance(v,str) and v.isascii() and v.isdecimal() and len(v)<=19:return int(v)
    if type(v) is int and v>=0:return v
    return None


def declared(meta,key):
    # Exact scoped metric names only, never infer from generic processed_pages.
    # A completion marker is required on the SAME metadata table.
    values={integer(m.get(key)) for m in meta.values() if str(m.get('complete')).lower() in ('1','true') and key in m}
    if len(values)==1 and None not in values:return values.pop()
    return None


def measure(db,key,sql,seconds):
    plan=[str(r[3]) for r in db.execute('EXPLAIN QUERY PLAN '+sql)]
    if key=='indexed_pages_with_qid' and not any('SEARCH' in s and ('page_id=' in s or 'INTEGER PRIMARY KEY (rowid=?)' in s) for s in plan):
        return {'value':None,'state':'INDEX_LOOKUP_UNAVAILABLE','query_plan':plan}
    if key=='indexed_human_subjects' and not any('SEARCH' in s and 'target_id=' in s for s in plan):
        return {'value':None,'state':'INDEX_LOOKUP_UNAVAILABLE','query_plan':plan}
    start=time.monotonic()
    print('Statistics: '+key+' (bounded SQL, '+str(seconds)+' s)',file=sys.stderr,flush=True)
    db.set_progress_handler(lambda:int(time.monotonic()-start>=seconds),1000)
    try:
        n=db.execute(sql).fetchone()[0]
        return {'value':n,'state':'MEASURED','query_plan':plan}
    except sqlite3.OperationalError as exc:
        if getattr(exc,'sqlite_errorcode',None)!=sqlite3.SQLITE_INTERRUPT:raise
        return {'value':None,'state':'TIME_BUDGET_EXCEEDED','query_plan':plan}
    finally:
        db.set_progress_handler(None,0)


def statistics(path,kind,*,cache_root=None,measure_missing=False,seconds=10):
    if type(seconds) is not int or not 1<=seconds<=60:raise ValueError('Statistics SQL budget must be 1..60 seconds')
    path=Path(path).resolve(strict=True);epoch=index_signature(path)
    queries={'wiki':WIKI,'wikidata':HUMAN,'direct':{}}[kind]
    cache=Path(cache_root)/f'{kind}-{epoch}.json' if cache_root else None
    saved={}
    if cache and cache.is_file():
        d=load(cache)
        if d.get('format')!='encyk.v10.source-statistics-cache/1' or d.get('index_signature')!=epoch or d.get('kind')!=kind:raise ValueError('Invalid statistics cache identity')
        saved=d['metrics']
        if any(k not in queries or not isinstance(v,dict) or v.get('state')!='MEASURED' or type(v.get('value')) is not int or v['value']<0 for k,v in saved.items()):raise ValueError('Invalid statistics cache metrics')
    with closing(open_source(path)) as db:
        info=metadata(db)
        if kind=='wikidata' and not any(str(m.get('complete')).lower() in ('1','true') for m in info.values()):raise ValueError('Wikidata index incomplete')
        result={}
        for key,sql in queries.items():
            n=declared(info,key)
            if n is not None:
                if key in saved and saved[key]['value']!=n:raise ValueError('Source metadata disagrees with measured count: '+key)
                row={'value':n,'state':'INDEX_DECLARED'}
            elif key in saved:row={**saved[key],'state':'CACHED_MEASURED'}
            elif measure_missing:
                row=measure(db,key,sql,seconds)
                if row['state']=='MEASURED':
                    if index_signature(path)!=epoch:raise ValueError('Source index changed during count')
                    saved[key]=row
                    if cache:write(cache,{'format':'encyk.v10.source-statistics-cache/1','kind':kind,'index_signature':epoch,'metrics':saved})
            else:row={'value':None,'state':'NOT_AVAILABLE_WITHOUT_MEASUREMENT'}
            result[key]=row
    if index_signature(path)!=epoch:raise ValueError('Source index changed during statistics')
    if kind=='wiki':
        total,linked=[result[k]['value'] for k in WIKI]
        if total is not None and linked is not None and linked>total:raise ValueError('Inconsistent source statistics')
    return {'index_signature':epoch,'metrics':result,'metadata':info,'processed_entities_declared':declared(info,'processed_entities') if kind=='wikidata' else None,'kind':kind,'publication_authorized':False,'note':'Metadata is source-declared; scoped totals are not inferred from generic counters. SQL budget is cooperative, not a hardware I/O timeout.'}
