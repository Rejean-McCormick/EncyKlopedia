"""Read-only consumer of committed INDUSTRIEL-14 compact candidates.
Derived index only; no canonical merge, no writes to projection or source.
"""
from __future__ import annotations
import argparse, gzip, hashlib, json, re, shutil, sqlite3, sys, time
from contextlib import closing
from pathlib import Path
from . import human_compact as c

FORMAT = 'encyk.v10.human-compact-index/1'
APP_ID = 0x454B4935
MAX_DOC = 512 * 1024**2
SCHEMA = '''
CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE parts(n INTEGER PRIMARY KEY, manifest TEXT NOT NULL, humans INTEGER NOT NULL, assertions INTEGER NOT NULL);
CREATE TABLE members(q INTEGER PRIMARY KEY, part INTEGER NOT NULL REFERENCES parts(n));
CREATE TABLE edges(part INTEGER NOT NULL REFERENCES parts(n), pos INTEGER NOT NULL, subject INTEGER NOT NULL,
 predicate INTEGER NOT NULL, target INTEGER, PRIMARY KEY(part,pos)) WITHOUT ROWID;
CREATE INDEX outgoing ON edges(subject,part,pos);
CREATE INDEX incoming ON edges(target,part,pos) WHERE target IS NOT NULL;
'''

def need(ok, msg):
    if not ok: raise ValueError(msg)

def sha_bytes(data): return hashlib.sha256(data).hexdigest()
def canonical(obj): return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',',':'))
def num(value, prefix):
    need(isinstance(value,str) and re.fullmatch(prefix+r'[1-9][0-9]{0,18}',value), 'Invalid external identifier: '+str(value))
    n=int(value[1:]); need(n<=2**63-1,'Identifier out of range'); return n

def base_path(collection, db):
    root=Path(collection).resolve(strict=True)/'operational/human-global'
    need(root.is_dir(),'Human Mesh not available')
    db=Path(db).resolve()
    # An explicit separate directory keeps the acquisition/campaign entirely untouched.
    need(not db.is_relative_to(root),'Index must be outside human-global')
    return root,db

def snapshot(base):
    sp=base/'acquisition/state.json'; raw=sp.read_bytes(); acq=json.loads(raw)
    s=json.loads((base/'projection-compact-v1/state.json').read_bytes())
    pin=sha_bytes(raw); settings=s['settings']; n=s['shards']
    need(acq['state']=='ACQUISITION_COMPLETE' and acq['publication_authorized'] is False and acq['acquired']==acq['priority_total'],'Acquisition incomplete')
    need(settings['format']=='encyk.v10.human-compact-campaign/1' and settings['mode']=='NATIVE_COMPACT_CANDIDATE' and settings['source_state_sha256']==pin and s['publication_authorized'] is False and s['canonical_admission'] is False,'Projection generation mismatch')
    need(s['state'] in ('RUNNING','COMPLETE') and type(n) is int and 0<=n<=acq['shards'] and set(s['manifests'])=={f'part-{i:08d}' for i in range(1,n+1)},'Invalid projection checkpoint')
    if s['state']=='COMPLETE': need(n==acq['shards'] and s['humans']==acq['acquired'],'Incomplete projection totals')
    need(c.sha(sp)==pin,'Acquisition state changed')
    return s,acq,canonical(settings)

def connect(path, write=False):
    if write:
        path.parent.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(path,timeout=5,isolation_level=None)
    else: db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=5,isolation_level=None)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    try:
        app=db.execute('PRAGMA application_id').fetchone()[0]
        if app==0 and write:
            db.execute('BEGIN IMMEDIATE')
            try:
                app=db.execute('PRAGMA application_id').fetchone()[0]
                if app==0:
                    need(not db.execute('SELECT 1 FROM sqlite_master LIMIT 1').fetchone(),'Refusing an unrelated SQLite database')
                    for sql in SCHEMA.split(';'):
                        if sql.strip(): db.execute(sql)
                    db.execute(f'PRAGMA application_id={APP_ID}')
                    db.execute('PRAGMA user_version=1')
                    db.execute('INSERT INTO meta VALUES (?,?)',('format',FORMAT))
                else: need(app==APP_ID,'Unrelated database')
                db.commit()
            except BaseException: db.rollback(); raise
        else: need(app==APP_ID,'Not a Human Mesh index')
        need(db.execute('PRAGMA user_version').fetchone()[0]==1 and db.execute("SELECT v FROM meta WHERE k='format'").fetchone()[0]==FORMAT,'Unknown index schema')
        if write: db.execute('PRAGMA synchronous=FULL')
        return db
    except BaseException: db.close(); raise

def prefix(db,s,pin):
    row=db.execute("SELECT v FROM meta WHERE k='generation'").fetchone()
    if row: need(row[0]==pin,'Index belongs to a different generation; choose a new database')
    rows=db.execute('SELECT * FROM parts ORDER BY n').fetchall()
    need(len(rows)<=s['shards'] and all(r['n']==i and r['manifest']==s['manifests'][f'part-{i:08d}'] for i,r in enumerate(rows,1)),'Indexed prefix no longer matches committed projection')
    need(not rows or row is not None,'Missing index generation')
    return rows

def read_doc(folder, manifest, receipt, rel):
    size=manifest['sizes'][rel]; need(type(size) is int and 0<=size<=MAX_DOC,'JSON document exceeds index reader budget')
    path=c.safe_file(folder,rel+'.gz')
    with gzip.open(path,'rb') as f: data=f.read(size+1)
    need(len(data)==size and sha_bytes(data)==receipt['files'][rel] and c.sha(path)==manifest['stored'][rel],'Native JSON hash mismatch: '+rel)
    return json.loads(data)

def part_data(base,s,n):
    name=f'part-{n:08d}'; expected=s['manifests'][name]; folder=base/'projection-compact-v1'/name
    r=c.verify_packed(folder,expected); m=c.load(folder/'compact.json')
    need(r['settings']==s['settings'] and r['namespace_id'],'Receipt generation mismatch')
    source=base/'acquisition'/name; sm=source/'manifest.json'; raw=source/'entities.jsonl.gz'
    need(c.sha(sm)==r['source_manifest_sha256'],'Source manifest changed')
    a=c.load(sm)
    need(a['sha256']==r['source_gzip_sha256']==c.sha(raw) and a['compressed_bytes']==raw.stat().st_size==r['source_bytes'],'Source gzip changed')
    qids=a['qids']; need(len(qids)==len(set(qids))==r['humans'] and all(type(q) is int and 0<q<=2**63-1 for q in qids),'Source membership mismatch')
    need(set(x['qid'] for x in a['records'])=={'Q'+str(q) for q in qids} and len(a['records'])==len(qids),'Source record membership mismatch')
    g=read_doc(folder,m,r,'candidate/graph.json'); x=read_doc(folder,m,r,'candidate/crosswalk.json'); proofs=read_doc(folder,m,r,'candidate/statement-proofs.json')
    ns=r['namespace_id']; need(g['namespace_id']==ns and len(g['assertions'])==len(proofs)==r['assertions'],'Native count or namespace mismatch')
    mapping={}
    for item in x['mappings']:
        loc=item['local_ref']; ext=item['external_ref']; eid=ext['id']
        need(loc['namespace_id']==ns and ext['system']=='wikidata' and item['relation']=='exactMatch' and item['status']=='candidate' and loc['id'] not in mapping,'Invalid candidate crosswalk')
        need(isinstance(eid,str) and eid[:1] in ('Q','P'),'Unexpected external type'); num(eid,eid[0]); mapping[loc['id']]=eid
    members=set(qids); need(members<={num(mapping[k],'Q') for k in g['entities']},'Missing member in graph')
    rows=[]; seen=set()
    for pos,(a1,proof) in enumerate(zip(g['assertions'],proofs)):
        subject=num(mapping[a1['subject']],'Q'); predicate=num(mapping[a1['predicate']],'P'); obj=a1['object']
        need(obj['kind'] in ('entity','literal'),'Unsupported native object')
        target=num(mapping[obj['id']],'Q') if obj['kind']=='entity' else None
        need(subject in members and a1['id']==proof['KA'] and a1['sources']==[proof['KS']] and proof['qid']=='Q'+str(subject) and proof['property']=='P'+str(predicate) and a1['id'] not in seen,'Assertion/proof mismatch')
        seen.add(a1['id']); rows.append((n,pos,subject,predicate,target))
    need(c.sha(sm)==r['source_manifest_sha256'] and c.sha(folder/'compact.json')==expected and c.sha(folder/'receipt.json')==m['receipt_sha256'],'Input changed during indexing')
    return r,qids,rows,g,proofs

def report(db,s,acq,rows):
    n=len(rows); humans=sum(r['humans'] for r in rows); assertions=sum(r['assertions'] for r in rows)
    return {'format':FORMAT,'state':'INDEX_COMPLETE' if s['state']=='COMPLETE' and n==s['shards'] else 'INDEX_PARTIAL', 'indexed_shards':n,'projected_shards_at_snapshot':s['shards'],'total_source_shards':acq['shards'],'indexed_humans':humans,'total_priority_humans':acq['acquired'],'indexed_assertions':assertions,'publication_authorized':False,'canonical_admission':False,'independent_qualification':'NOT_ESTABLISHED','scope':'Private candidate main-subject/main-object index; not complete Wikidata, no qualifier reverse index, no canonical identity merge.'}

def sync(collection, path, *, max_shards=None, min_free_gib=100):
    need((max_shards is None or max_shards>=1) and min_free_gib>=0,'Invalid bounds')
    base,path=base_path(collection,path); s,acq,pin=snapshot(base)
    path.parent.mkdir(parents=True,exist_ok=True)
    need(shutil.disk_usage(path.parent).free>=min_free_gib*1024**3,'Free disk floor reached')
    started=time.monotonic()
    with closing(connect(path,True)) as db:
        # One transaction per shard. Concurrent index writers serialize; no projection lock is taken.
        db.execute('BEGIN IMMEDIATE')
        try:
            rows=prefix(db,s,pin)
            db.execute('INSERT OR IGNORE INTO meta VALUES (?,?)',('generation',pin)); db.commit()
        except BaseException: db.rollback(); raise
        initial=len(rows)
        stop=min(s['shards'],len(rows)+max_shards) if max_shards is not None else s['shards']
        for n in range(len(rows)+1,stop+1):
            need(shutil.disk_usage(path.parent).free>=min_free_gib*1024**3,'Free disk floor reached')
            r,qids,edges,g,proofs=part_data(base,s,n)
            db.execute('BEGIN IMMEDIATE')
            try:
                now,_,newpin=snapshot(base); need(newpin==pin and all(now['manifests'].get(k)==v for k,v in s['manifests'].items()),'Projection prefix changed')
                current=prefix(db,s,pin)
                if len(current)>=n: db.commit(); continue
                need(len(current)==n-1,'Index checkpoint mismatch')
                db.execute('INSERT INTO parts VALUES (?,?,?,?)',(n,s['manifests'][f'part-{n:08d}'],len(qids),len(edges)))
                db.executemany('INSERT INTO members VALUES (?,?)',((q,n) for q in qids))
                db.executemany('INSERT INTO edges VALUES (?,?,?,?,?)',edges)
                db.commit()
            except BaseException: db.rollback(); raise
            print(f'HUMAN COMPACT INDEX: {n}/{s["shards"]} committed shards; {len(qids)} humans; {len(edges)} assertions',file=sys.stderr,flush=True)
            del g,proofs,edges
        db.execute('BEGIN'); rows=prefix(db,s,pin); result=report(db,s,acq,rows)
        result['index_bytes']=path.stat().st_size; result['elapsed_seconds_this_sync']=time.monotonic()-started; result['newly_indexed_shards']=len(rows)-initial; return result

def status(collection,path):
    base,path=base_path(collection,path); s,acq,pin=snapshot(base)
    with closing(connect(path)) as db:
        db.execute('BEGIN'); rows=prefix(db,s,pin); result=report(db,s,acq,rows); result['index_bytes']=path.stat().st_size; return result

def query(collection,path,qid,*,limit=10,max_proof_shards=8):
    q=num(qid,'Q'); need(1<=limit<=30 and 1<=max_proof_shards<=20,'Invalid query bounds')
    base,path=base_path(collection,path); s,acq,pin=snapshot(base)
    with closing(connect(path)) as db:
        db.execute('BEGIN'); rows=prefix(db,s,pin); result=report(db,s,acq,rows)
        member=db.execute('SELECT part FROM members WHERE q=?',(q,)).fetchone()
        groups={}
        for direction,col in [('outgoing','subject'),('incoming','target')]:
            groups[direction]=db.execute(f'SELECT * FROM edges WHERE {col}=? ORDER BY part,pos LIMIT ?',(q,limit+1)).fetchall()
        result.update(qid=qid, membership='INDEXED_SOURCE_SUBJECT' if member else 'NOT_FOUND_IN_INDEXED_SOURCE_SUBJECTS', authority='PRIVATE_WIKIDATA_OBSERVATION_NOT_INDEPENDENT_CORROBORATION',relations={})
        selected={}; tasks={}
        for direction,found in groups.items():
            chosen=[]
            for e in found[:limit]:
                n=e['part']
                if n not in tasks and len(tasks)>=max_proof_shards: break
                tasks.setdefault(n,{})[e['pos']]=e; chosen.append((n,e['pos']))
            selected[direction]=chosen
            result['relations'][direction]={'truncated':len(chosen)<len(found),'items':[]}
        hydrated={}
        for n,wanted in tasks.items():
            r,_,edges,g,proofs=part_data(base,s,n)
            for pos,e in wanted.items():
                need(0<=pos<len(edges) and tuple(e)==edges[pos],'Derived index pointer mismatch')
                hydrated[n,pos]={'part':f'part-{n:08d}','manifest_sha256':s['manifests'][f'part-{n:08d}'],'source_manifest_sha256':r['source_manifest_sha256'],'source_gzip_sha256':r['source_gzip_sha256'],'namespace_id':r['namespace_id'],'assertion':g['assertions'][pos],'proof':proofs[pos],'subject_qid':'Q'+str(e['subject']),'property_pid':'P'+str(e['predicate']),'target_qid':'Q'+str(e['target']) if e['target'] is not None else None}
        for direction,chosen in selected.items(): result['relations'][direction]['items']=[hydrated[k] for k in chosen]
        return result

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--collection',required=True);p.add_argument('--db',required=True)
    sub=p.add_subparsers(dest='cmd',required=True); x=sub.add_parser('sync');x.add_argument('--max-shards',type=int);x.add_argument('--min-free-gib',type=int,default=100)
    sub.add_parser('status');x=sub.add_parser('query');x.add_argument('--qid',required=True);x.add_argument('--limit',type=int,default=10);x.add_argument('--max-proof-shards',type=int,default=8)
    a=p.parse_args(argv)
    if a.cmd=='sync': result=sync(a.collection,a.db,max_shards=a.max_shards,min_free_gib=a.min_free_gib)
    elif a.cmd=='status': result=status(a.collection,a.db)
    else: result=query(a.collection,a.db,a.qid,limit=a.limit,max_proof_shards=a.max_proof_shards)
    print(json.dumps(result,ensure_ascii=False,indent=2));return 0
if __name__=='__main__': raise SystemExit(main())
