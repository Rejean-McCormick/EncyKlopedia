"""Bounded, isolated environment qualification. Never writes to production or source indexes.
Only explicit scratch path. Output includes aggregates and result codes, not raw source data.
"""
from pathlib import Path
from contextlib import closing
import argparse,sys,time,platform,sqlite3,os,subprocess
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from encyk_v9 import VERSION,SCHEMA,mesh,library
from encyk_v9.codec import atomic,dumps,loads,sha,pack
from encyk_v9.store import initialize,counts,utc
from encyk_v9.references import DEFAULTS,References,seed_humans
from encyk_v9.engine import Engine
from encyk_v9.lock import writer_lock
from encyk_v9.admin import audit_zip

BRANCH='unesco.mt1.05'

def run(config,scratch,out,budget=60,windows=2,raw_qid='Q42',clipboard=False,browser=False,load=False):
    scratch=Path(scratch).resolve();out=Path(out).resolve()
    if scratch.exists() or out.exists():raise FileExistsError('Qualification : chemins neufs obligatoires')
    if not 1<=budget<=100 or not 1<=windows<=3:raise ValueError('Fenêtres de qualification hors limite')
    # Create an independent generation. Never accept a DB path from the operator.
    scratch.mkdir(parents=True,exist_ok=False);db=scratch/'mesh.sqlite';initialize(db,ROOT/'references/catalogue.json');e=Engine(db,config)
    report={'format':'encyk.v9.terrain/1','version':VERSION,'schema':SCHEMA,'utc':utc(),'system':platform.system(),'python':platform.python_version(),'sqlite':sqlite3.sqlite_version,'scope':'ISOLATED_PROBE_NO_CHATGPT_FACTS','branch':BRANCH,'budget_per_window':budget,'max_windows':windows,'checks':{},'publication_authorized':False}
    def check(name,fn):
        t=time.perf_counter()
        try:r=fn();report['checks'][name]={'status':r.pop('status','OK'),**r}
        except Exception as ex:report['checks'][name]={'status':'ERROR','error_class':type(ex).__name__}
        report['checks'][name]['seconds']=round(time.perf_counter()-t,6)
        # emit bounded aggregate progress, never corpus or absolute paths
        print(name,report['checks'][name]['status'],flush=True)
        return report['checks'][name]['status']=='OK'
    def refs():
        with References(config) as r:
            plans={}
            for name,db,q,params in [('human',r.wd,'SELECT 1 FROM entity_edge WHERE subject_id=? AND property_id=31 AND target_id=5 LIMIT 1',(42,)),('inverse',r.wd,'SELECT subject_id FROM entity_edge WHERE target_id=? AND property_id=? AND subject_id>? ORDER BY subject_id LIMIT 10',(5,31,0)),('title',r.wiki,'SELECT page_id FROM wiki_pages WHERE ns=0 AND redirect=0 AND title>=? AND title<? ORDER BY title LIMIT 10',('Education','Education\uffff')),('direct',r.direct,'SELECT page_id FROM pages WHERE page_id=?',(1,))]:
                plan=[x[3] for x in db.execute('EXPLAIN QUERY PLAN '+q,params)];plans[name]={'indexed':any('SEARCH' in p.upper() for p in plan),'details':plan}
            return {'source_epoch':r.signature,'plans':plans,'status':'OK' if all(p['indexed'] for p in plans.values()) else 'PARTIAL'}
    def seed():
        with e.connection() as c:r=seed_humans(c,config['wikidata'],[raw_qid])
        return {**r,'status':'OK' if r['verified'] else 'PARTIAL'}
    def discover():
        stats=[]
        for i in range(windows):
            with e.connection() as c,References(config) as r:stats.append(r.discover(c,BRANCH,budget=budget))
        with e.connection(True) as c:return {'windows':stats,'candidates':counts(c)['candidates'],'status':'OK' if counts(c)['candidates'] else 'PARTIAL'}
    def read_sample():
        with e.connection(True) as c:rows=c.execute('SELECT page,revision FROM candidates WHERE branch=? ORDER BY id LIMIT 3',(BRANCH,)).fetchall()
        good=0;words=0;bad=0
        with References(config) as r:
            for row in rows:
                try:_,body=r.read(row['page'],row['revision']);good+=1;words+=len(body.split())
                except (ValueError,OSError):bad+=1
        return {'sample':len(rows),'verified':good,'unavailable':bad,'words':words,'status':'OK' if good and not bad else 'PARTIAL'}
    def raw():
        r=mesh.full_reference(e,raw_qid);return {'status':'OK' if r['complete'] else 'UNAVAILABLE','complete':r['complete'],'scan_entire_dump':r.get('provenance',{}).get('scan_entire_dump'),'record_identity_verified':r.get('record',{}).get('id')==raw_qid}
    def lib():
        r=library.compile_library(e);return {'sha256':r['sha256']}
    def clip():
        from encyk_v9.clipboard import copy_windows
        if os.name!='nt':return {'status':'NOT_EXECUTED','reason':'WINDOWS_REQUIRED'}
        # Synthetic harmless file; retained in isolated scratch for Windows clipboard ownership.
        p=scratch/'CLIPBOARD_TEST.zip';p.write_bytes(pack({'test.txt':'Qualification native V9'}));text='EncyKlopedia V9 — qualification du presse-papiers'
        copy_windows(text,p)
        import ctypes
        from ctypes import wintypes as w
        u=ctypes.WinDLL('user32',use_last_error=True);k=ctypes.WinDLL('kernel32',use_last_error=True)
        u.OpenClipboard.argtypes=[w.HWND];u.OpenClipboard.restype=w.BOOL;u.GetClipboardData.argtypes=[w.UINT];u.GetClipboardData.restype=w.HANDLE;u.CloseClipboard.argtypes=[];u.CloseClipboard.restype=w.BOOL
        k.GlobalLock.argtypes=[w.HGLOBAL];k.GlobalLock.restype=ctypes.c_void_p;k.GlobalUnlock.argtypes=[w.HGLOBAL];k.GlobalUnlock.restype=w.BOOL;k.GlobalSize.argtypes=[w.HGLOBAL];k.GlobalSize.restype=ctypes.c_size_t
        from encyk_v9.clipboard import payloads
        if not u.OpenClipboard(None):raise OSError('Clipboard busy')
        matches=[]
        try:
            for fmt,wanted in zip((13,15),payloads(text,p)):
                h=u.GetClipboardData(fmt)
                if not h or k.GlobalSize(h)<len(wanted):matches.append(False);continue
                ptr=k.GlobalLock(h)
                if not ptr:matches.append(False);continue
                try:matches.append(ctypes.string_at(ptr,len(wanted))==wanted)
                finally:k.GlobalUnlock(h)
        finally:u.CloseClipboard()
        return {'status':'OK' if all(matches) else 'ERROR','unicode_text':matches[0],'file_drop':matches[1],'scope':'SYNTHETIC_WIN32_READBACK_NOT_CHATGPT_PASTE'}
    def browser_fixture():
        # Separate synthetic registry inside unittest; never touch the scratch corpus.
        # No automatic browser install, privilege escalation or policy change.
        env=os.environ.copy();env['PYTHONPATH']=os.pathsep.join((str(ROOT),str(ROOT/'tests')))
        r=subprocess.run([sys.executable,'-m','unittest','test_dev4.Dev4.test_browser_daily_flow_and_xss','-v'],cwd=ROOT,env=env,capture_output=True,text=True,timeout=180)
        log=r.stdout+'\n'+r.stderr
        if r.returncode:return {'status':'ERROR','reason':'BROWSER_FIXTURE_FAILED','exit_code':r.returncode,'scope':'SYNTHETIC_UI_FIXTURE'}
        if 'skipped=' in log or 'skipped ' in log:return {'status':'NOT_EXECUTED','reason':'BROWSER_DEPENDENCY_OR_POLICY','scope':'SYNTHETIC_UI_FIXTURE'}
        if 'Ran 1 test' not in log:return {'status':'ERROR','reason':'NO_TEST_RESULT','scope':'SYNTHETIC_UI_FIXTURE'}
        return {'status':'OK','tests_passed':1,'scope':'SYNTHETIC_UI_FIXTURE_NOT_REAL_CHATGPT'}
    def load_fixture():
        # Optional synthetic benchmark, independent of external indexes and active registry.
        from tools.benchmark_combined import run as benchmark
        return {'status':'OK','scope':'SYNTHETIC_LOAD_NOT_REAL_CORPUS','benchmark':benchmark(400000,1000)}
    with writer_lock(db):
        check('references',refs)
        check('seed',seed);check('discovery',discover);check('sample_xml',read_sample);check('library',lib);check('raw_wikidata',raw)
        if clipboard:check('native_clipboard',clip)
        else:report['checks']['native_clipboard']={'status':'NOT_EXECUTED','reason':'OPT_IN_REQUIRED'}
        if browser:check('browser_fixture',browser_fixture)
        else:report['checks']['browser_fixture']={'status':'NOT_EXECUTED','reason':'OPT_IN_REQUIRED'}
        if load:check('synthetic_load',load_fixture)
        else:report['checks']['synthetic_load']={'status':'NOT_EXECUTED','reason':'OPT_IN_REQUIRED'}
        report['counts']=e.state()['counts'];report['production_active']=e.state()['active'];report['generation_id']=e.state()['generation_id']
        assert report['counts']['claims']==report['counts']['missions']==report['counts']['reservations']==0 and not report['production_active']
        files={'terrain.json':dumps(report),'SmartAudit.zip':audit_zip(e,True,BRANCH)}
    files['manifest.json']=dumps({'format':'encyk.v9.terrain-package/1','files':{k:sha(v) for k,v in files.items()}});atomic(out,pack(files));return report

def main():
    p=argparse.ArgumentParser();p.add_argument('--scratch',required=True);p.add_argument('--out',required=True);p.add_argument('--config');p.add_argument('--budget',type=int,default=60);p.add_argument('--windows',type=int,default=2);p.add_argument('--qid',default='Q42');p.add_argument('--clipboard',action='store_true');p.add_argument('--browser',action='store_true');p.add_argument('--load',action='store_true');a=p.parse_args();cfg=DEFAULTS.copy()
    if a.config:
        d=loads(Path(a.config).read_bytes());allowed=set(DEFAULTS)|{'wikidata_dump','wikidata_locator','reader_python'}
        if set(d)-allowed:raise ValueError('Configuration inconnue')
        cfg.update(d)
    r=run(cfg,a.scratch,a.out,a.budget,a.windows,a.qid,a.clipboard,a.browser,a.load);print(dumps({'out_created':True,'checks':{k:v['status'] for k,v in r['checks'].items()},'generation_id':r['generation_id']}))
if __name__=='__main__':main()
