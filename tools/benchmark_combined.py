"""Qualification synthesis: 400k persisted private assertions + ten actual ZIP imports.
No production data, external network or real ChatGPT return is used. Temporary only.
Usage: python tools/benchmark_combined.py --assertions 400000 --facts-per-return 1000 --out report.json
"""
import argparse,json,os,platform,sqlite3,sys,threading,time,unittest
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'tests'))
from test_v9 import V9
from test_dev3 import Dev3
from encyk_v9.store import tx,node,source,utc,PRESET
from encyk_v9.codec import dumps,key,pack,loads
from encyk_v9.admin import audit
from encyk_v9.server import Station
from encyk_v9.sdk import read_pack

def peak_rss():
    if os.name=='nt':
        import ctypes
        from ctypes import wintypes
        class PMC(ctypes.Structure):
            _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[(x,ctypes.c_size_t) for x in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
        p=PMC();p.cb=ctypes.sizeof(p);kernel=ctypes.WinDLL('kernel32');kernel.GetCurrentProcess.restype=wintypes.HANDLE;fn=ctypes.WinDLL('psapi').GetProcessMemoryInfo;fn.argtypes=[wintypes.HANDLE,ctypes.POINTER(PMC),wintypes.DWORD]
        if fn(kernel.GetCurrentProcess(),ctypes.byref(p),p.cb):return p.PeakWorkingSetSize
        return None
    import resource
    v=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return v if sys.platform=='darwin' else v*1024

def run(n,facts_per_return):
    if not 1<=n<=1000000 or not 1<=facts_per_return<=10000:raise ValueError('Volume hors limite de qualification')
    fixture=V9('test_catalog');fixture.setUp();e=fixture.e;station=None;worker=None
    try:
        t=time.perf_counter()
        with e.connection() as c,tx(c):
            subjects=[node(c,'fixture:baseline:'+str(i),'Synthetic '+str(i)) for i in range(1000)];sid=source(c,'fixture:baseline-source','1','Baseline synthetic source','Synthetic documentary fixture.',subjects[0]);facets=[tuple(r) for r in c.execute('SELECT branch,concept FROM facets ORDER BY branch,concept')];stamp=utc();jid='ENR-'+'0'*32;c.execute('INSERT INTO missions(id,branch,kind,status,created) VALUES (?,?,?,?,?)',(jid,PRESET[0],'ENR','IMPORTED',stamp))
            for start in range(0,n,5000):
                aa=[];ff=[];ee=[];oo=[]
                for i in range(start,min(n,start+5000)):
                    sub=subjects[i%1000];o={'type':'entity','value':subjects[(i+1)%1000]} if i%5==0 else {'type':'number','value':i};p='synthetic';st='Fixture '+str(i);cid=key('claim',[sub,p,o,{},st]);aa.append((cid,sub,p,dumps(o),'{}',st,stamp));ff.append((cid,*facets[i%len(facets)]));
                    if i%4==0:ff.append((cid,*facets[(i+100)%len(facets)]))
                    evid=key('evidence',[cid,sid,0,'Synthetic']);ee.append((evid,cid,sid,0,'Synthetic'));oo.append((jid,i,cid,evid,'{}'))
                c.executemany('INSERT INTO claims VALUES (?,?,?,?,?,?,?)',aa);c.executemany('INSERT INTO claim_facets VALUES (?,?,?)',ff);c.executemany('INSERT INTO evidence VALUES (?,?,?,?,?)',ee);c.executemany('INSERT INTO occurrences VALUES (?,?,?,?,?)',oo)
        build=time.perf_counter()-t;print('baseline built',n,round(build,3),flush=True)
        t=time.perf_counter()
        for i,b in enumerate(PRESET):Dev3.synthetic(fixture,b,'fixture:wave:'+str(i),body='Evidence text for synthetic import '+str(i)+'.')
        e.configure('DEDICATED',assignments=PRESET);jobs=[Dev3.prepare(fixture,i,b) for i,b in enumerate(PRESET,1)];e.pause();bid=e.new_batch(10)['batch_id'];return_bytes=0
        for i,j in enumerate(jobs):
            m,_=read_pack(e.path(j['mission']));sc=m['source_scope'][0];co=sc['routes'][0]['concept'];quote='Evidence text for synthetic import '+str(i)+'.';facts=[{'source_id':sc['source_id'],'subject_id':sc['primary_node'],'predicate':'synthetic_measurement','object':{'type':'number','value':k},'statement':quote+' Measurement '+str(k),'context':{},'facets':[[m['branch'],co]],'quote':quote,'start_offset':0} for k in range(facts_per_return)]
            raw=pack({'return.json':dumps(fixture.envelope(j['mission'],facts=facts,coverage={sc['source_id']:{'state':'processed'}}))});return_bytes+=len(raw);e.batch_item(bid,i,raw)
        e.seal_batch(bid);prep=time.perf_counter()-t;print('wave staged',return_bytes,round(prep,3),flush=True)
        station=Station(e);station.submit('discover',{'branch':fixture.b});station.submit('returns',{});assert station.q.queue[0][3]=='returns';worker=threading.Thread(target=station.run);t=time.perf_counter();worker.start();observations=[]
        # At least one full audit while the queue has work. The snapshot is checked, not compared to mutable live state.
        while station.q.unfinished_tasks or not observations:
            a=audit(e);observations.append({'elapsed_seconds':a['performance']['audit_elapsed_seconds'],'claims':a['counts']['claims'],'integrity':a['integrity'],'anomalies':len(a['anomalies']),'foreign_keys':len(a['foreign_keys'])});assert a['integrity']==['ok'] and not a['anomalies'] and not a['foreign_keys'];print('concurrent audit',observations[-1],flush=True)
            if time.perf_counter()-t>180:raise TimeoutError('Qualification combinée trop longue')
        elapsed=time.perf_counter()-t;ops=station.snapshot()['operations'];assert all(x['status']=='DONE' for x in ops);receipt=next(x['result'] for x in ops if x['kind']=='returns')['returns'];assert len(receipt)==10 and all(x['accepted']==facts_per_return and x['invalid']==0 and x['new_claims']==facts_per_return for x in receipt);state=e.state();assert state['counts']['claims']==n+10*facts_per_return and state['counts']['occurrences']==n+10*facts_per_return and state['counts']['reservations']==0 and e.batch_status(bid)[0]['all_processed']
        queries={'claim_exact':('SELECT id FROM claims WHERE id=?',(cid,)),'proof_exact':('SELECT id FROM evidence WHERE claim=? AND source=? AND offset=? AND quote=?',(cid,sid,0,'Synthetic')),'occurrences_by_claim':('SELECT mission FROM occurrences WHERE claim=?',(cid,)),'reverse_entity':("SELECT id FROM claims WHERE json_extract(object,'$.type')='entity' AND json_extract(object,'$.value')=?",(subjects[1],))}
        with e.connection(True) as c:plans={k:[list(x) for x in c.execute('EXPLAIN QUERY PLAN '+sql,args)] for k,(sql,args) in queries.items()};assert all(any('SEARCH' in x[3] for x in v) for v in plans.values())
        final=audit(e);assert final['integrity']==['ok'] and not final['anomalies'] and not final['foreign_keys']
        return {'scope':'Synthetic Linux/Windows fixture; baseline inserted directly (not historic acquisitions), ten actual native return ZIPs processed by Station queue, concurrent read-only standard SmartAudit; no real corpus or browser.','platform':platform.platform(),'python':sys.version,'sqlite':sqlite3.sqlite_version,'baseline_assertions':n,'baseline_seconds':round(build,3),'facts_per_return':facts_per_return,'returns':len(receipt),'accepted':sum(x['accepted'] for x in receipt),'invalid':sum(x['invalid'] for x in receipt),'return_zip_bytes':return_bytes,'prepare_and_stage_seconds':round(prep,3),'queue_and_audit_elapsed_seconds':round(elapsed,3),'operation_timings':[{k:x[k] for k in ('kind','status','timing')} for x in ops],'concurrent_audits':observations,'final_counts':state['counts'],'final_integrity':final['integrity'],'final_anomalies':final['anomalies'],'indexed_plans':plans,'peak_process_rss_bytes':peak_rss(),'database_bytes':e.db.stat().st_size,'queue_priority':'returns before discovery','publication_authorized':False}
    finally:
        if worker is not None:
            station.stop=True;station.q.put((99,0,'','STOP',{}));worker.join(timeout=30)
        fixture.doCleanups()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--assertions',type=int,default=400000);p.add_argument('--facts-per-return',type=int,default=1000);p.add_argument('--out',required=True);a=p.parse_args();r=run(a.assertions,a.facts_per_return);Path(a.out).write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print('COMBINED BENCHMARK OK',flush=True)
