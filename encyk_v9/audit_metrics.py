"""Aggregates for SmartAudit. All SQL reads use the caller's snapshot.
No notes, source text, names of people or filesystem paths are exported.
"""
from collections import defaultdict
from pathlib import Path
import shutil,sys,platform,sqlite3
from .codec import loads,sha
from .store import meta

def stock_metrics(c,branch=None):
    # Exact pre-screen eligibility used by Engine.stock. NOISE refresh and
    # source materialisation are separate operations; no claim of availability.
    rows=c.execute('''SELECT a.branch,a.state,count(*) n,
      sum(CASE WHEN EXISTS(SELECT 1 FROM reservations r WHERE r.page=a.page) THEN 1 ELSE 0 END) reserved,
      count(DISTINCT a.source) sources FROM candidates a
      WHERE (? IS NULL OR a.branch=?) GROUP BY a.branch,a.state''',(branch,branch))
    out=defaultdict(lambda:{'total':0,'pending':0,'selected':0,'admissible_pending':0,'admissible_selected':0,'excluded_reserved':0,'excluded_state':0,'noise_filtered':0})
    for r in rows:
        d=out[r['branch']];n=r['n'];state=r['state'];d['total']+=n
        if state in ('PENDING','SELECTED'):
            k=state.lower();d[k]+=n;d['admissible_'+k]+=n-r['reserved'];d['excluded_reserved']+=r['reserved']
        else:d['excluded_state']+=n
        if state=='NOISE_FILTERED':d['noise_filtered']+=n
    for b, in c.execute('SELECT id FROM branches WHERE (? IS NULL OR id=?)',(branch,branch)):
        d=out[b];d['admissible']=d['admissible_pending']+d['admissible_selected'];d['suspended']=bool(c.execute('SELECT 1 FROM suspended WHERE branch=?',(b,)).fetchone());d['discovery_paused']=meta(c,'discovery_paused:'+b)=='1'
        d['sources']=c.execute('SELECT count(DISTINCT source) FROM candidates WHERE branch=?',(b,)).fetchone()[0]
    return dict(out)

def receipt_metrics(c,branch=None):
    totals={'receipts':0,'new_claims':0,'accepted':0,'invalid':0,'repaired':0,'enr_receipts':0}
    for r in c.execute('SELECT r.result,m.kind FROM receipts r JOIN missions m ON m.id=r.mission WHERE (? IS NULL OR m.branch=?)',(branch,branch)):
        d=loads(r['result']);totals['receipts']+=1
        if r['kind']=='ENR':
            totals['enr_receipts']+=1
            for k in ('new_claims','accepted','invalid','repaired'):totals[k]+=int(d.get(k,0))
    denom=totals['accepted']+totals['invalid'];totals['invalid_rate']=totals['invalid']/denom if denom else None;totals['denominator']=denom
    return totals

def deposit_metrics(c,branch=None):
    # Distinct durable deposit hashes; duplicates in a batch never inflate samples.
    # Timing is for the observed processing attempt, not the AI conversation.
    import math,statistics
    n=0;states=defaultdict(int);elapsed=[];wait=[]
    for r in c.execute('SELECT d.status,d.result FROM deposits d LEFT JOIN missions m ON m.id=d.mission WHERE (? IS NULL OR m.branch=?)',(branch,branch)):
        n+=1;states[r['status']]+=1
        v=loads(r['result'] or '{}').get('processing',{})
        for k,a in (('elapsed_seconds',elapsed),('wait_seconds',wait)):
            t=v.get(k)
            if type(t) in (int,float) and math.isfinite(t) and t>=0:a.append(t)
    def summary(a):
        if not a:return {'status':'N/D','samples':0,'mean':None,'median':None,'p95':None,'max':None}
        a.sort();return {'status':'OBSERVED','samples':len(a),'mean':round(statistics.mean(a),6),'median':round(statistics.median(a),6),'p95':a[math.ceil(len(a)*.95)-1],'max':a[-1]}
    return {'scope':branch or 'ALL_88','distinct_deposits':n,'by_state':dict(states),'processing_seconds':summary(elapsed),'wait_seconds':summary(wait),'definition':'Durable file hashes, latest completed processing attempt; waiting includes time before batch seal. Direct imports without deposit and unmeasured attempts are not timed. No AI duration or human effort inferred. Unknown mission excluded from branch scope.'}

def diagnostics(engine,c,deep,branch):
    stocks=stock_metrics(c,branch);scope=branch or 'ALL_88';p={'status':'OBSERVED','scope':scope,'definition':'PENDING/SELECTED without global page reservation, before NOISE refresh or source materialization. Suspension and discovery pause are separate flags. Exclusion categories reserved/state are disjoint. NOISE_FILTERED is a subset of excluded_state.','branches':stocks}
    receipt=receipt_metrics(c,branch)
    # Distinct IDs across all facets (never sum branch totals).
    semantic={'assertions':c.execute('SELECT count(*) FROM claims').fetchone()[0],'proofs':c.execute('SELECT count(*) FROM evidence').fetchone()[0],'occurrences':c.execute('SELECT count(*) FROM occurrences').fetchone()[0],'scope':'GLOBAL','receipt_metrics':receipt,'receipt_scope':scope,'deposit_metrics':deposit_metrics(c,branch),'human_actions':{'status':'N/D','reason':'NOT_MEASURED'},'scientific_validation':{'status':'N/D','reason':'NOT_INFERRED_FROM_TECHNICAL_METRICS'}}
    resources={'python':platform.python_version(),'platform':platform.system(),'sqlite':sqlite3.sqlite_version,'disk_free_bytes':None,'memory_bytes':None,'memory_status':'N/D'}
    try:resources['disk_free_bytes']=shutil.disk_usage(engine.db.parent).free
    except OSError:pass
    try:
        import resource
        v=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;resources['memory_bytes']=v if sys.platform=='darwin' else v*1024;resources['memory_status']='PEAK_RSS_PROCESS'
    except (ImportError,OSError,ValueError):pass
    refs={}
    for k in ('wiki','wikidata','direct','xml','wikidata_dump','wikidata_locator'):
        v=engine.config.get(k);r={'status':'N/D','bytes':None}
        if v:
            try:
                s=Path(v).stat();r={'status':'PRESENT' if Path(v).is_file() else 'UNAVAILABLE','bytes':s.st_size}
            except OSError:r['status']='UNAVAILABLE'
        refs[k]=r
    libhash=meta(c,'library_hash');library={'status':'N/D','sha256':libhash}
    if libhash:
        try:
            f=engine.root/'library'/(libhash+'.zip');library['status']='PRESENT' if f.is_file() else 'UNAVAILABLE'
            if deep and f.is_file():library['status']='VERIFIED' if sha(f.read_bytes())==libhash else 'HASH_MISMATCH'
        except OSError:library['status']='UNAVAILABLE'
    return {'stock_admissibility':p,'acquisition_metrics':semantic,'resource_observation':resources,'reference_observation':{'references':refs,'library':library,'scope':'EXTERNAL_OBSERVATION','source_epoch':meta(c,'source_epoch')}}
