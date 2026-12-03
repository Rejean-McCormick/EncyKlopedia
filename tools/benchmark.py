"""Synthetic volume baseline, not a qualification of real Windows workloads."""
import sys,os,time,tempfile,platform,sqlite3,json,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from encyk_v9.store import initialize,connect,tx,node,source,utc
from encyk_v9.engine import Engine
from encyk_v9.admin import audit
from encyk_v9.codec import dumps,key
from contextlib import closing

def run(n):
    with tempfile.TemporaryDirectory() as temp:
        db=Path(temp)/'mesh.sqlite';initialize(db,Path(__file__).resolve().parents[1]/'references'/'catalogue.json');e=Engine(db,{})
        t=time.perf_counter()
        with closing(connect(db)) as c,tx(c):
            subjects=[node(c,'fixture:'+str(i),'Synthetic '+str(i)) for i in range(1000)];sid=source(c,'fixture:source','1','Synthetic','Synthetic documentary fixture.',subjects[0]);facets=[tuple(r) for r in c.execute('SELECT branch,concept FROM facets ORDER BY branch,concept')];stamp=utc()
            for start in range(0,n,5000):
                a=[];f=[];ev=[]
                for i in range(start,min(n,start+5000)):
                    subject=subjects[i%1000];o={'type':'entity','value':subjects[(i+1)%1000]} if i%5==0 else {'type':'number','value':i};p='synthetic';st='Fixture '+str(i);cid=key('claim',[subject,p,o,{},st]);a.append((cid,subject,p,dumps(o),'{}',st,stamp));f.append((cid,*facets[i%len(facets)]));
                    if i%4==0:f.append((cid,*facets[(i+100)%len(facets)]))
                    ev.append((key('evidence',[cid,sid,0,'Synthetic']),cid,sid,0,'Synthetic'))
                c.executemany('INSERT INTO claims VALUES (?,?,?,?,?,?,?)',a);c.executemany('INSERT INTO claim_facets VALUES (?,?,?)',f);c.executemany('INSERT INTO evidence VALUES (?,?,?,?,?)',ev)
        build=time.perf_counter()-t;t=time.perf_counter();report=audit(e);audit_time=time.perf_counter()-t
        with closing(connect(db,True)) as c:
            query="SELECT id FROM claims WHERE json_extract(object,'$.type')='entity' AND json_extract(object,'$.value')=?";plan=[list(x) for x in c.execute('EXPLAIN QUERY PLAN '+query,(subjects[1],))];t=time.perf_counter();rows=c.execute(query,(subjects[1],)).fetchall();lookup=time.perf_counter()-t
        return {'assertions':n,'insert_seconds':round(build,3),'audit_seconds':round(audit_time,3),'entity_lookup_seconds':round(lookup,6),'entity_lookup_rows':len(rows),'entity_plan':plan,'db_bytes':db.stat().st_size,'wal_bytes':Path(str(db)+'-wal').stat().st_size if Path(str(db)+'-wal').exists() else 0,'integrity':report['integrity'],'faceted_claims':report['semantic']['multibranch_claims']}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--sizes',nargs='+',type=int,default=[100000,400000]);p.add_argument('--out');a=p.parse_args();out={'scope':'synthetic inserts, evidence, facets, standard audit and one indexed entity lookup; no Windows, no actual return wave','platform':platform.platform(),'python':sys.version,'sqlite':sqlite3.sqlite_version,'runs':[run(n) for n in a.sizes]};s=json.dumps(out,ensure_ascii=False,indent=2);print(s)
    if a.out:Path(a.out).write_text(s,encoding='utf8')
