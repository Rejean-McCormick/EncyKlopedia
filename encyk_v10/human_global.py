"""Global HUMAN discovery inventory; derived operational metrics, not evidence.
Read only the existing compact index; checkpoint in a separate SQLite file.
"""
from __future__ import annotations
import collections, hashlib, json, shutil, sqlite3, time
from contextlib import closing
from pathlib import Path
from . import production as p, foundation
from .transfer import storage_guard
from encyk_v9.references import index_signature
from encyk_v9.lock import writer_lock

FORMAT='encyk.v10.human-global/1'
REL='operational/human-global'
# Explicit reviewable discovery policy. No inference of truth or importance.
OUT=tuple(sorted({int(x[1:]) for x in p.MESH_PROPS}-{19,20,27,119,551,937,1412}))
CONTRIB_IN=(50,61,170,184,185,57,161,175,710)
CONTRIB_OUT=(800,184,185)
THEME=(101,106,135,136)
THRESHOLDS=(1,3,5,10,25,50)
WINDOW=512

def open_ro(path):
    db=sqlite3.connect(Path(path).resolve(strict=True).as_uri()+'?mode=ro',uri=True,timeout=5)
    db.execute('PRAGMA query_only=ON');return db

def policy(incoming=5,outgoing=10):
    if type(incoming) is not int or type(outgoing) is not int or not 1<=incoming<=1000000 or not 1<=outgoing<=1000000:raise ValueError('Invalid human threshold')
    return {'incoming_min':incoming,'outgoing_min':outgoing,'contribution_override':True,'unesco_candidate_override':False}

def _where(pol):return '(incoming>=? OR outgoing>=? OR contribution>0)',(pol['incoming_min'],pol['outgoing_min'])

def _epoch(config):
    index=Path(p.load(config)['index']).resolve(strict=True)
    cat=Path(__file__).resolve().parents[1]/'references/catalogue.json'
    return index,{'format':FORMAT,'index_signature':index_signature(index),'catalogue_sha256':p.digest(cat),'outgoing_pids':list(OUT),'contribution_in_pids':list(CONTRIB_IN),'contribution_out_pids':list(CONTRIB_OUT),'theme_pids':list(THEME)},cat

def _plans(db,sql,args,key):
    plan=[str(r[3]) for r in db.execute('EXPLAIN QUERY PLAN '+sql,args)]
    if not any('SEARCH' in x and key+'=?' in x for x in plan) or any('SCAN entity_edge' in x for x in plan):raise ValueError('Existing index required for '+key+': '+str(plan))
    return plan

def _query(ids,direction):
    key,other=('target_id','subject_id') if direction=='in' else ('subject_id','target_id')
    # Grouped IN lookups reuse the existing indexes. No global edge scan.
    sql=f'SELECT {key},{other},property_id FROM entity_edge WHERE {key} IN ({",".join("?" for _ in ids)}) AND best_rank>0 AND {other}>0 AND {other}<1000000000 AND {other}!={key}'
    if direction=='out':sql+=' AND property_id IN ('+','.join(map(str,sorted(set(OUT)|set(THEME)|set(CONTRIB_OUT))))+')'
    return sql,key

def _metrics(db,ids,anchors):
    # Streaming aggregation by human; a single hub can have many neighbours.
    # Sets are bounded to one window, never all humans or all edges.
    ins=collections.defaultdict(set);outs=collections.defaultdict(set);con=collections.defaultdict(set);themes=collections.defaultdict(set)
    for direction in ('in','out'):
        sql,key=_query(ids,direction);_plans(db,sql,ids,key)
        for h,n,pid in db.execute(sql,ids):
            if direction=='in':
                ins[h].add(n)
                if pid in CONTRIB_IN:con[h].add(n)
            else:
                if pid in OUT:outs[h].add(n)
                if pid in CONTRIB_OUT:con[h].add(n)
                if pid in THEME and n in anchors:themes[h].add(n)
    return [(h,len(ins[h]),len(outs[h]),len(con[h]),len(themes[h])) for h in ids]

def _state(db):
    row=db.execute('SELECT value FROM state WHERE key=\'state\'').fetchone()
    return json.loads(row[0]) if row else None

def _save(db,s):db.execute("INSERT OR REPLACE INTO state VALUES ('state',?)",(json.dumps(s,sort_keys=True),))

def _summary(db,s,pol):
    where,args=_where(pol)
    # Only derived local rows, never source index. Explicit report or completed run.
    cols=['incoming','outgoing'];hist={}
    for col in cols:
        row=db.execute('SELECT '+','.join(f'COALESCE(SUM({col}>=?),0)' for _ in THRESHOLDS)+' FROM humans',THRESHOLDS).fetchone()
        hist[col]={str(k):v for k,v in zip(THRESHOLDS,row)}
    row=db.execute('SELECT COUNT(*),COALESCE(SUM('+where+'),0),COALESCE(SUM(contribution>0),0),COALESCE(SUM(theme_candidates>0),0) FROM humans',args).fetchone()
    return {**s,'policy':pol,'profiled_humans':row[0],'global_total':row[0] if s['state']=='PROFILE_COMPLETE' else None,'priority_humans':row[1],'reserve_humans':row[0]-row[1],'contribution_humans':row[2],'unesco_candidate_humans':row[3],'threshold_distributions':hist,'publication_authorized':False,'scope_note':'Indexed Q-item subjects P31=Q5 best_rank>0. Distinct item neighbours, self excluded; incoming all properties, outgoing explicit list. Contributions are discovery signals, not proof. UNESCO mappings are candidates, not verified thematic matches. No native acquisition or canonical admission.'}

def profile(root,config,*,incoming=5,outgoing=10,max_windows=None,window=WINDOW,sql_seconds=120,min_free_gib=20):
    root=Path(root).resolve(strict=True);config=Path(config).resolve(strict=True);pol=policy(incoming,outgoing)
    if not 1<=window<=900 or not 1<=sql_seconds<=3600 or (max_windows is not None and max_windows<1) or min_free_gib<0:raise ValueError('Invalid profiling bounds')
    check_storage=storage_guard(root,config);cfg_hash=p.digest(config);index,pin,cat=_epoch(config);check_index=storage_guard(index)
    def check():
        check_storage();check_index()
        if p.digest(config)!=cfg_hash:raise ValueError('Configuration changed')
        if index_signature(index)!=pin['index_signature']:raise ValueError('Source index changed; preserve this inventory, do not mix generations')
        if shutil.disk_usage(root).free<min_free_gib*1024**3:raise ValueError('Free disk floor reached; resume after freeing space')
    anchors={int(x['qid'][1:]) for x in p.load(cat)['mappings'] if p.QID.fullmatch(x.get('qid',''))}
    folder=root/REL;check();folder.mkdir(parents=True,exist_ok=True)
    with writer_lock(folder/'profile.sqlite'),closing(open_ro(index)) as source:
        if dict(source.execute('SELECT key,value FROM meta')).get('complete') not in ('1','true','True'):raise ValueError('Incomplete source index')
        plan,ok=foundation.query_plan(source)
        if not ok:raise ValueError('Existing human reverse keyset index required: '+str(plan))
        # Probe both real access routes before creating the inventory.
        for direction in ('in','out'):
            sql,key=_query([1,2],direction);_plans(source,sql,[1,2],key)
        with closing(sqlite3.connect(folder/'profile.sqlite',timeout=5)) as out:
            out.execute('PRAGMA synchronous=FULL');out.execute('PRAGMA journal_mode=DELETE')
            out.executescript('CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY,value TEXT NOT NULL); CREATE TABLE IF NOT EXISTS humans(qid INTEGER PRIMARY KEY,incoming INTEGER NOT NULL,outgoing INTEGER NOT NULL,contribution INTEGER NOT NULL,theme_candidates INTEGER NOT NULL);')
            s=_state(out)
            if s is None:
                s={'format':FORMAT,'pin':pin,'state':'PROFILING','after':0,'profiled_humans':0,'elapsed_seconds':0.0,'publication_authorized':False,'source_metadata':dict(source.execute('SELECT key,value FROM meta')),'human_query_plan':plan}
                with out:_save(out,s)
            elif s['pin']!=pin:raise ValueError('Inventory generation/policy metrics changed; preserve existing inventory')
            windows=0;started=time.monotonic()
            while s['state']!='PROFILE_COMPLETE' and (max_windows is None or windows<max_windows):
                check();deadline=time.monotonic()+sql_seconds
                source.set_progress_handler(lambda: int(time.monotonic()>deadline),10000)
                try:
                    raw=[int(r[0]) for r in source.execute(foundation.SQL,(s['after'],window))]
                    ids=[q for q in raw if 0<q<1000000000]
                    rows=_metrics(source,ids,anchors) if ids else []
                finally:source.set_progress_handler(None,0)
                check();new=dict(s);new['elapsed_seconds']+=round(time.monotonic()-started,3);started=time.monotonic()
                if not raw:new['state']='PROFILE_COMPLETE'
                else:new['after']=raw[-1];new['profiled_humans']+=len(rows)
                with out:
                    out.executemany('INSERT INTO humans VALUES (?,?,?,?,?)',rows);_save(out,new)
                s=new;windows+=1
                if windows==1 or windows%20==0 or s['state']=='PROFILE_COMPLETE':print('HUMAN PROFILE:',s['state'],s['profiled_humans'],'cursor',s['after'],'seconds',s['elapsed_seconds'],'humans/s',round(s['profiled_humans']/max(s['elapsed_seconds'],0.001),1),flush=True)
            result=_summary(out,s,pol);check();p.write(folder/'report.json',result);return result

def status(root,config,*,incoming=5,outgoing=10):
    index,pin,_=_epoch(config);path=Path(root)/REL/'profile.sqlite';pol=policy(incoming,outgoing)
    if not path.exists():return {'format':FORMAT,'state':'NOT_STARTED','pin':pin,'publication_authorized':False}
    with closing(open_ro(path)) as db:
        db.execute('BEGIN')
        s=_state(db)
        if not s or s['pin']!=pin:raise ValueError('Inventory absent or stale')
        result=_summary(db,s,pol)
        state_path=path.parent/'acquisition/state.json'
        if state_path.is_file():result['acquisition']=p.load(state_path)
        return result


def _skope_raw(config,index):
    """Reuse the Skope fast-access reader, holding its indexes open once."""
    import importlib, sys
    from contextlib import contextmanager
    c=p.load(config);sr=Path(c['skope']).resolve(strict=True)
    sys.path.insert(0,str(sr))
    common=importlib.import_module('skope.scope_common');fastio=importlib.import_module('skope.fastio')
    for mod in (common,fastio):
        if Path(mod.__file__).resolve()!=sr/'skope'/ (mod.__name__.split('.')[-1]+'.py'):raise ValueError('Unexpected Skope import')
    dump=Path(c['dump']).resolve(strict=True);working=next((x for x in index.parents if x.name=='30_working'),None)
    if working is None or not dump.is_relative_to(working.parent/'10_sources'):raise ValueError('Source/index volume mismatch')
    volume=working.parent;ok,info=common.fast_access_status(volume,dump)
    if not ok or not info['random_access_ready']:raise ValueError('Skope random access unavailable; no fallback scan')
    descriptor=common.dump_descriptor(volume,dump)
    with closing(open_ro(index)) as db:md=dict(db.execute('SELECT key,value FROM meta'))
    if not descriptor.get('sha1') or (md.get('dump_sha1') and md['dump_sha1']!=descriptor['sha1']):raise ValueError('Missing verified dump descriptor or inconsistent digest')
    if not md.get('dump_sha1') and Path(md.get('dump_file','')).name!=dump.name:raise ValueError('Index/dump filename mismatch')
    strength='MATCHING_DECLARED_SHA1' if md.get('dump_sha1') else 'MATCHING_INDEX_FILENAME_AND_DECLARED_DUMP_SHA1_NOT_REHASHED'
    loc=Path(info['locator_path']).resolve(strict=True);comp=Path(info['compression_index_path']).resolve(strict=True)
    paths=[dump,index,loc,comp];pins={str(x):index_signature(x) for x in paths}
    def check():
        if any(index_signature(x)!=pins[str(x)] for x in paths):raise ValueError('Source or sidecar changed')
    @contextmanager
    def reader():
        with fastio.DenseQidLocatorReader(loc) as locator,fastio.DumpStream(dump,index_path=comp,root=volume,threads=8) as stream:
            if not stream.random_access or not stream._index_loaded:raise ValueError('Compression index not loaded; no scan')
            def read(ids):
                offsets=[]
                for n in ids:
                    r=locator.get(n)
                    if not r:raise LookupError('Missing locator Q'+str(n))
                    if not 0<r[1]<=25000000:raise ValueError('Invalid locator length')
                    offsets.append((r[0],r[1],n))
                for offset,length,n in sorted(offsets):
                    stream.seek(offset);raw=fastio.normalize_dump_line(stream.read(length))
                    if raw is None:raise ValueError('Invalid source record')
                    yield n,raw
            yield read
    return {'dump_sha1':descriptor['sha1'],'index_dump_binding':strength,'source_stamps':pins,'partner_sha256':{m.__name__:p.digest(m.__file__) for m in (common,fastio)}},check,reader


def acquire(root,config,*,incoming=5,outgoing=10,shard_size=1000,max_shards=None,min_free_gib=100):
    """Explicit second stage. Source evidence cache only; no native construction.
    One durable checkpoint per compressed shard; verified recovery of one rename.
    """
    import gzip,os,tempfile
    root=Path(root).resolve(strict=True);config=Path(config).resolve(strict=True);pol=policy(incoming,outgoing)
    if not 1<=shard_size<=2000 or (max_shards is not None and max_shards<1) or min_free_gib<0:raise ValueError('Invalid acquisition bounds')
    index,pin,_=_epoch(config);check_storage=storage_guard(root,config);folder=root/REL;path=folder/'profile.sqlite'
    if not path.is_file():raise ValueError('Complete global profiling first')
    with writer_lock(folder/'profile.sqlite'),closing(open_ro(path)) as db:
        s=_state(db)
        if s['pin']!=pin or s['state']!='PROFILE_COMPLETE':raise ValueError('Complete matching profile first')
        source_pin,check_source,reader=_skope_raw(config,index)
        settings={'format':'encyk.v10.human-global-acquisition/1','profile_pin':pin,'policy':pol,'shard_size':shard_size,'source':source_pin}
        work=folder/'acquisition';work.mkdir(exist_ok=True);sp=work/'state.json';where,args=_where(pol)
        def check():
            check_storage();check_source()
            if shutil.disk_usage(root).free<min_free_gib*1024**3:raise ValueError('Free disk floor reached; resume after freeing space')
        check()
        if sp.exists():
            st=p.load(sp)
            if st['settings']!=settings:raise ValueError('Acquisition policy/source changed; retain existing campaign')
        else:
            if any(work.iterdir()):raise ValueError('Acquisition files without state')
            st={'settings':settings,'state':'ACQUIRING','after':0,'shards':0,'acquired':0,'bytes':0,'priority_total':db.execute('SELECT COUNT(*) FROM humans WHERE '+where,args).fetchone()[0],'publication_authorized':False};p.write(sp,st)
        n=0
        if st['state']=='ACQUISITION_COMPLETE':return st
        with reader() as read:
            while max_shards is None or n<max_shards:
                check();ids=[x[0] for x in db.execute('SELECT qid FROM humans WHERE qid>? AND '+where+' ORDER BY qid LIMIT ?',(st['after'],*args,shard_size))]
                if not ids:
                    if st['acquired']!=st['priority_total']:raise ValueError('Acquisition count mismatch')
                    st['state']='ACQUISITION_COMPLETE';p.write(sp,st);break
                dest=work/f"part-{st['shards']+1:08d}"
                if dest.exists():
                    rec=p.load(dest/'manifest.json')
                    if rec['format']!='encyk.v10.human-source-shard/1' or rec['publication_authorized'] is not False or rec['settings_sha256']!=hashlib.sha256(json.dumps(settings,sort_keys=True).encode()).hexdigest() or rec['qids']!=ids or sorted(int(x['qid'][1:]) for x in rec['records'])!=ids or rec['compressed_bytes']!=(dest/'entities.jsonl.gz').stat().st_size or rec['sha256']!=p.digest(dest/'entities.jsonl.gz'):raise ValueError('Committed shard mismatch')
                else:
                    # A failed temp folder is retained for inspection, never mistaken for a committed shard.
                    stage=Path(tempfile.mkdtemp(prefix='pending-',dir=work));records=[];seen=set()
                    with (stage/'entities.jsonl.gz').open('wb') as f:
                        with gzip.GzipFile(fileobj=f,filename='',mode='wb',compresslevel=3,mtime=0) as gz:
                            for q,raw in read(ids):
                                if q not in ids or q in seen:raise ValueError('Unexpected source QID')
                                obj=json.loads(raw)
                                if obj.get('id')!='Q'+str(q) or obj.get('type')!='item' or not isinstance(obj.get('claims'),dict):raise ValueError('Invalid full Wikidata record')
                                if not any(isinstance(x,dict) and x.get('rank') in ('normal','preferred') and x.get('mainsnak',{}).get('datavalue',{}).get('value',{}).get('id')=='Q5' for x in obj['claims'].get('P31',[])):raise ValueError('Human classification differs from compact index: Q'+str(q))
                                if b'\n' in raw or b'\r' in raw:raise ValueError('Unexpected line break in original record')
                                gz.write(raw+b'\n');seen.add(q);records.append({'qid':'Q'+str(q),'sha256':hashlib.sha256(raw).hexdigest(),'raw_bytes':len(raw)})
                                if len(seen)%50==0:check()
                        f.flush();os.fsync(f.fileno())
                    if seen!=set(ids):raise ValueError('Incomplete Skope extraction')
                    rec={'format':'encyk.v10.human-source-shard/1','settings_sha256':hashlib.sha256(json.dumps(settings,sort_keys=True).encode()).hexdigest(),'qids':ids,'records':records,'sha256':p.digest(stage/'entities.jsonl.gz'),'compressed_bytes':(stage/'entities.jsonl.gz').stat().st_size,'publication_authorized':False}
                    p.write(stage/'manifest.json',rec);check();stage.rename(dest)
                check();st={**st,'after':ids[-1],'shards':st['shards']+1,'acquired':st['acquired']+len(ids),'bytes':st['bytes']+rec['compressed_bytes']};p.write(sp,st);n+=1
                print('HUMAN ACQUISITION:',st['acquired'],'/',st['priority_total'],'shards',st['shards'],'compressed bytes',st['bytes'],flush=True)
        return st
