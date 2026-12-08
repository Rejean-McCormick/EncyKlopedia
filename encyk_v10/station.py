"""Single-operator local V10 Station. No remote binding, shell, Git or publication.
Uses the existing CLI for all writes, its locking and validation unchanged.
"""
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
import json, re, secrets, subprocess, sys, threading, uuid, os, shutil
from datetime import datetime, timezone
from encyk_v9.lock import writer_lock
from .production import lock, receipts, BATCH, safe, load, write
from . import operations, mesh, maturation, reference_library
from encyk_v9 import codec

ID=re.compile('[0-9a-f]{32}\\Z')
BRANCH=re.compile(r'unesco\.mt[0-9]+\.[0-9]+\Z')
MISSION=re.compile(r'(?:ENR|SEL|repair|REV)-[0-9a-f]{32}\Z')

def string(v,pattern):
    if not isinstance(v,str) or not pattern.fullmatch(v):raise ValueError('Invalid identifier')
    return v

def number(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError('Invalid numeric parameter')
    return str(v)

class Controller:
    def __init__(self,root,config=None):
        from .terrain import guard
        guard(root,config)
        self.root=Path(root).resolve();self.config=str(Path(config).resolve(strict=True)) if config else None;self.token=secrets.token_urlsafe(32);self.gate=threading.Lock();self.process=None;self.active=None
        self.base=self.root/'station';self.base.mkdir(parents=True,exist_ok=True)
        latest=self.base/'latest.json'
        if latest.is_file():self.active=string(load(latest)['job_id'],ID)
    def jobdir(self,j):return safe(self.base/'jobs',string(j,ID))
    def uploaded(self,j):
        p=safe(self.base/'uploads',string(j,ID));files=[p/x for x in ('input.json','input.zip') if (p/x).is_file()]
        if len(files)!=1:raise ValueError('Unknown upload')
        return str(files[0])
    def upload(self,data,kind):
        if kind not in ('json','zip') or not data or len(data)>128*1024*1024:raise ValueError('Invalid upload')
        if kind=='json':codec.loads(data.decode('utf-8-sig'))
        else:codec.unpack(data)
        j=uuid.uuid4().hex;p=safe(self.base/'uploads',j);p.mkdir(parents=True,exist_ok=False);codec.atomic(p/('input.'+kind),data);return {'upload_id':j}
    def mission(self,mid):
        string(mid,MISSION);paths=[self.root/f/mid/'mission.zip' for f in ('missions','selections')]+[self.root/'repairs'/mid/'repair.zip',self.root/'reviews'/mid/'review.zip'];paths=[p for p in paths if p.is_file()]
        if len(paths)!=1:raise ValueError('Unknown mission')
        return safe(self.root,paths[0].relative_to(self.root))
    def command(self,d,folder):
        if not isinstance(d,dict) or not isinstance(d.get('action'),str):raise ValueError('Action must be an object with a string action')
        a=d.get('action');b=lambda:string(d.get('branch'),BRANCH);batch=lambda:string(d.get('batch'),BATCH);limit=lambda default,maxi:number(d.get('limit',default),1,maxi)
        cfg=['--config',self.config] if self.config else None
        def needs():
            if not cfg:raise ValueError('Restart Station with --config for partner-dependent production')
            return cfg
        if a.startswith('posts-'):
            from .posts import scopes, MODES
            from .campaign import CID
            def scope(v,empty=False):
                if not isinstance(v,str) or (v not in scopes(self.root) and not (empty and not v)):raise ValueError('Invalid perspective')
                return v
            if a=='posts-configure':
                mode=d.get('mode')
                if mode not in MODES:raise ValueError('Invalid mode')
                if mode=='CONCENTRATED':return [a,'--mode',mode,'--concentrated',scope(d.get('concentrated'))]
                values=d.get('distributed')
                if not isinstance(values,list) or len(values)!=10:raise ValueError('Ten perspectives required')
                return [a,'--mode',mode,'--distributed',*[scope(x,True) for x in values]]
            if a=='posts-enroll':return [a,'--campaign-id',string(d.get('campaign'),CID),'--scope',scope(d.get('scope'))]
            if a=='posts-enroll-batches':return [a,'--scope',scope(d.get('scope')),'--sel-limit',number(d.get('sel_limit',300),1,300),'--enr-limit',number(d.get('enr_limit',60),1,60),*(['--apply-active-noise'] if d.get('apply_active_noise') is True else [])]
            if a in ('posts-suspend','posts-resume-scope'):return [a,'--scope',scope(d.get('scope'))]
            if a=='posts-sent':return [a,'--number',number(d.get('number'),1,10),'--mission-id',string(d.get('mission'),MISSION)]
            if a in ('posts-start','posts-refill'):return [a,*(cfg or [])]
            if a in ('posts-pause','posts-status'):return [a]
            raise ValueError('Unknown posts action')
        if a=='import-returns':
            ids=d.get('upload_ids')
            if not isinstance(ids,list) or not 1<=len(ids)<=100:raise ValueError('Select 1 to 100 returns')
            return [a,*(cfg or []),'--output',str(folder/'result.json'),*(['--refill-posts'] if d.get('refill_posts') is True else []),*[v for j in ids for v in ('--file',self.uploaded(j))]]
        if a in ('semantic-stock','industrial-progress'):return [a,'--output',str(folder/'result.json')]
        if a in ('human-global-profile','human-global-status','human-global-acquire'):
            args=[a,*needs(),'--incoming',number(d.get('incoming',5),1,1000000),'--outgoing',number(d.get('outgoing',10),1,1000000),'--output',str(folder/'result.json')]
            if a=='human-global-profile' and d.get('pilot') is True:args+=['--max-windows','10']
            if a=='human-global-acquire':
                if d.get('approved') is not True:raise ValueError('Explicit selection approval required')
                if d.get('pilot') is True:args+=['--max-shards','1']
            return args
        if a=='foundation-acquire':return [a,*needs(),'--entity-limit',number(d.get('entity_limit',1000),1,100000),'--batch-count',number(d.get('batch_count',1),1,10),'--output',str(folder/'result.json')]
        if a=='production-tick':return [a,*needs(),'--output',str(folder/'result.json'),*(['--apply-active-noise'] if d.get('apply_active_noise') is True else []),*(['--auto-foundation','--entity-limit',number(d.get('entity_limit',1000),1,100000),'--sel-limit',number(d.get('sel_limit',300),1,300),'--enr-limit',number(d.get('enr_limit',60),1,60)] if d.get('auto_foundation') is True else [])]
        if a=='terrain-check':return [a,* (cfg or []),'--output',str(folder/'result.json')]
        if a=='mesh-init':return [a]
        if a=='mesh-work':
            stage=d.get('stage','new')
            if stage not in ('new','resolve'):raise ValueError('Invalid stage')
            return [a,'--branch',b(),'--limit',limit(30,100),'--stage',stage,'--output',str(folder/'result.json')]+(['--discovery-campaign',string(d['discovery_campaign'],BATCH)] if d.get('discovery_campaign') else [])
        if a=='mesh-import':return [a,'--file',self.uploaded(d.get('upload_id')),*(['--work-packet',self.uploaded(d['work_packet_id'])] if d.get('work_packet_id') else [])]
        if a=='branch-queue':return [a,'--branch',b(),'--limit',limit(100,4500),'--output',str(folder/'result.json')]
        if a=='run-queue':return [a,*needs(),'--queue',self.uploaded(d.get('upload_id')),'--campaign-id',string(d.get('campaign'),re.compile('[a-z0-9][a-z0-9-]{0,15}\\Z')),'--limit',limit(600,100000),'--take',number(d.get('take',1),1,4500)]
        if a=='run':
            phase=d.get('phase');args=[a,*needs(),'--batch-id',batch(),'--limit',limit(600,100000),'--phase',phase] if phase in ('FOUNDATION','MESH','MASSIVE') else None
            if args is None:raise ValueError('Invalid phase')
            if phase=='MASSIVE':args+=['--dossier',mesh.cid(d.get('dossier'))]
            return args
        if a in ('global-create','global-status','global-next','global-import'):
            from .branch_pilot import ID as PILOT_ID, SHA
            args=[a,'--global-id',string(d.get('global_id'),PILOT_ID)]
            if a=='global-create' and d.get('branch'):args+=['--branch',b()]
            if a=='global-next':args+=cfg or []
            if a=='global-import':return args+['--pilot-id',string(d.get('pilot'),PILOT_ID),'--packet-sha256',string(d.get('packet_sha256'),SHA),'--file',self.uploaded(d.get('upload_id'))]
            return args+['--output',str(folder/'result.json')]
        if a in ('intellectual-work','intellectual-status','intellectual-import','intellectual-followup','intellectual-campaign'):
            args=[a,'--dossier',mesh.cid(d.get('dossier'))]
            if a=='intellectual-import':return args+['--file',self.uploaded(d.get('upload_id'))]
            if a=='intellectual-campaign':
                from .campaign import CID
                src=d.get('sources','');dims=d.get('dimensions','')
                if not isinstance(src,str) or not isinstance(dims,str):raise ValueError('Explicit source IDs and dimension indices required')
                ids=[string(x.strip(),re.compile(r'wiki-en:[0-9]+:[0-9]+\Z')) for x in src.split(',')]
                indices=[string(x.strip(),re.compile(r'[0-9]+\Z')) for x in dims.split(',')]
                return args+['--campaign-id',string(d.get('campaign'),CID),'--batch-id',batch()]+[v for x in ids for v in ('--source',x)]+[v for x in indices for v in ('--dimension',x)]

            return args+['--output',str(folder/'result.json')]
        if a in ('pilot-create','pilot-status','pilot-next','pilot-import','pilot-defer','pilot-resume','pilot-cancel-packet'):
            from .branch_pilot import ID as PILOT_ID
            args=[a,'--pilot-id',string(d.get('pilot'),PILOT_ID)]
            if a=='pilot-create':return args+['--branch',b(),'--definition-limit',number(d.get('definition_limit',20),1,100),'--entity-limit',number(d.get('entity_limit',600),1,100000),'--sel-limit',number(d.get('sel_limit',300),1,300),'--enr-limit',number(d.get('enr_limit',60),1,60)]
            if a in ('pilot-status','pilot-next'):return args+['--output',str(folder/'result.json')]+((cfg or []) if a=='pilot-next' else [])+(['--discovery-campaign',string(d['discovery_campaign'],BATCH)] if a=='pilot-next' and d.get('discovery_campaign') else [])
            if a=='pilot-import':return args+['--file',self.uploaded(d.get('upload_id'))]
            reason=d.get('reason')
            if not isinstance(reason,str) or not reason.strip() or len(reason)>2000:raise ValueError('Give a reason')
            if a!='pilot-cancel-packet':args+=['--dossier',mesh.cid(d.get('dossier'))]
            return args+['--reason='+reason]
        if a in ('noise-calibrate','noise-activate','noise-deactivate','noise-status'):
            from .noise_lifecycle import HASH
            args=[a,'--batch-id',batch(),'--output',str(folder/'result.json')]
            if a=='noise-calibrate':
                needs();index=load(self.config).get('index')
                if not isinstance(index,str) or not index:raise ValueError('Missing configured Wikidata index')
                args+=['--index',index,'--rules',self.uploaded(d.get('upload_id'))]
            if a=='noise-activate':args+=['--calibration',string(d.get('calibration'),HASH)]
            if a in ('noise-activate','noise-deactivate'):
                reason=d.get('reason')
                if not isinstance(reason,str) or not reason.strip() or len(reason)>2000:raise ValueError('Give a reason')
                args+=['--reason='+reason]
            return args
        if a in ('refill-review','refill-run'):
            from .campaign import CID
            cid=string(d.get('campaign'),CID)
            if a=='refill-review':return [a,'--campaign-id',cid,'--output',str(folder/'result.json')]
            from .production import QID
            raw=d.get('qids','')
            if not isinstance(raw,str):raise ValueError('Explicit QID list required')
            qs=[string(x.strip(),QID) for x in raw.split(',')]
            if not 1<=len(qs)<=600 or len(qs)!=len(set(qs)):raise ValueError('Select 1–600 distinct QIDs')
            return ['run',*needs(),'--phase','MASSIVE','--batch-id',batch(),'--limit',str(len(qs)),'--refill-campaign',cid,*[v for q in qs for v in ('--refill-qid',q)]]
        if a.startswith('campaign-'):
            from .campaign import CID
            args=[a,'--campaign-id',string(d.get('campaign'),CID)]
            if a=='campaign-create':
                args+=['--batch-id',batch(),'--sel-limit',number(d.get('sel_limit',300),1,300),'--enr-limit',number(d.get('enr_limit',60),1,60)]
                if d.get('followup'):args+=['--followup',string(d['followup'],CID)]
                if d.get('override_reason'):
                    reason=d['override_reason']
                    if not isinstance(reason,str) or not reason.strip() or len(reason)>2000:raise ValueError('Invalid override reason')
                    args+=['--override-reason='+reason]
                if d.get('discovery_campaign') or d.get('dossier') or d.get('include_link'):
                    args+=['--discovery-campaign',string(d.get('discovery_campaign'),CID),'--dossier',mesh.cid(d.get('dossier'))]
                    if d.get('include_link') is True:
                        if not self.config:raise ValueError('Local configuration required for LINK')
                        args+=['--link-config',str(self.config)]
                return args
            if a=='campaign-status':return args
            if a=='campaign-context':return args+['--output',str(folder/'result.json')]
            if a=='campaign-next':return args+(cfg or [])
            raise ValueError('Unknown campaign action')
        if a in ('review-enr','review-status'):return [a,'--mission-id',string(d.get('mission'),re.compile(r'ENR-[0-9a-f]{32}\Z'))]
        if a in ('discovery-create','discovery-next','discovery-status'):
            args=[a,'--campaign-id',string(d.get('campaign'),BATCH)]
            if a=='discovery-create':return args+needs()+['--branch',b(),'--limit',limit(100,1000)]
            if a=='discovery-next':return args+['--take',number(d.get('take',1),1,100)]
            return args+(['--deep'] if d.get('deep') is True else [])
        if a=='discovery-report':return [a,'--campaign-id',string(d.get('campaign'),BATCH),'--dossier',mesh.cid(d.get('dossier')),'--limit',limit(100,1000),'--output',str(folder/'result.json')]
        if a=='link-discover':return [a,*needs(),'--batch-id',batch(),'--page',string(d.get('page'),re.compile('[0-9]+\\Z')),'--revision',string(d.get('revision'),re.compile('[0-9]+\\Z')),'--limit',limit(100,1000),'--output',str(folder/'result.json'),*(['--cursor',self.uploaded(d['upload_id'])] if d.get('upload_id') else [])]
        if a=='definition-readiness':
            scope=d.get('scope','all');args=[a,'--output',str(folder/'result.json')]
            if scope=='branch':args+=['--branch',b()]
            elif scope=='dossier':args+=['--dossier',mesh.cid(d.get('dossier'))]
            elif scope!='all':raise ValueError('Invalid scope')
            return args
        if a=='consolidation-handoff':return [a,'--dossier',mesh.cid(d.get('dossier')),'--output',str(folder/'result.json'),*(['--include-history'] if d.get('include_history') is True else [])]
        if a=='dossier-progress':return [a,'--dossier',mesh.cid(d.get('dossier')),'--output',str(folder/'result.json')]
        if a=='dossier-discover':return [a,*needs(),'--dossier',mesh.cid(d.get('dossier')),'--limit',limit(100,1000),'--output',str(folder/'result.json'),*(['--cursor',self.uploaded(d['upload_id'])] if d.get('upload_id') else [])]
        if a=='dossier-evidence':return [a,'--dossier',mesh.cid(d.get('dossier')),'--output',str(folder/'result.json'),*(['--include-history'] if d.get('include_history') is True else [])]
        if a=='select-documents':return [a,'--batch-id',batch(),'--offset',number(d.get('offset',0),0,1000000),'--limit',limit(300,300)]
        if a=='mission':
            args=[a,*needs(),'--batch-id',batch(),'--offset',number(d.get('offset',0),0,1000000),'--limit',limit(10,60)]
            if d.get('selection'):args+=['--selection',string(d['selection'],re.compile(r'SEL-[0-9a-f]{32}\Z'))]
            return args
        if a in ('import-sel','import-enr','import-repair','import-review'):
            mid=d.get('mission');string(mid,MISSION)
            return [a,*(needs() if a in ('import-enr','import-repair') else []),'--mission',str(self.mission(mid)),'--return-file',self.uploaded(d.get('upload_id'))]
        if a=='repair-enr':
            vals=d.get('ordinals')
            if not isinstance(vals,list) or not 1<=len(vals)<=100:raise ValueError('Invalid repair positions')
            return [a,'--mission-id',string(d.get('mission'),re.compile(r'ENR-[0-9a-f]{32}\Z')),*[x for v in vals for x in ('--ordinal',number(v,0,1000000))]]
        if a=='smartaudit-export':return [a,'--output',str(folder/'result.zip'),*(['--deep'] if d.get('deep') is True else [])]
        if a=='smartaudit':
            scope=d.get('scope','all');args=[a,'--scope',scope,'--record','--output',str(folder/'result.json')]
            if scope=='branch':args+=['--key',b()]
            elif scope=='dossier':args+=['--key',mesh.cid(d.get('dossier'))]
            elif scope!='all':raise ValueError('Invalid scope')
            if d.get('deep') is True:args+=['--deep']
            return args
        if a=='library-context':return ['library-compile','--preserve',*(needs() if d.get('partners') is True else [])]
        if a=='library-compile':
            if d.get('upload_id'):return [a,'--bundle',self.uploaded(d['upload_id'])]
            return [a] # explicit UNESCO-only compilation
        if a=='consolidation-package':return [a,'--dossier',mesh.cid(d.get('dossier')),'--output',str(folder/'result.zip'),*(['--include-history'] if d.get('include_history') is True else [])]
        raise ValueError('Unknown action')
    def runner_active(self):
        # A child started by this controller is authoritative even before it
        # acquires its lease. Avoid probing the lease during worker startup.
        if self.process is not None and self.process.poll() is None:return self.active or 'STARTING'
        try:
            with writer_lock(self.base/'runner/lease'):return None
        except RuntimeError:
            path=self.base/'runner/current.json'
            return load(path).get('job_id') if path.is_file() else 'STARTING'
    def history(self,limit=50):
        rows=[]
        for p in (self.base/'jobs').glob('*/action.json'):
            if not ID.fullmatch(p.parent.name):continue
            rows.append((p.stat().st_mtime_ns,p.parent.name))
        return [self.job(j,include_log=False) for _,j in sorted(rows,reverse=True)[:limit]]
    def start(self,d):
        with self.gate:
            if (self.process and self.process.poll() is None) or self.runner_active():raise RuntimeError('A production job is already running')
            if self.active and self.process and self.process.poll() is not None:
                old=self.jobdir(self.active)/'exit.json'
                if not old.exists():write(old,{'exit_code':self.process.returncode})
            if isinstance(d,dict) and d.get('action')=='import-returns-retry':
                previous=self.jobdir(d.get('previous_job'))/'action.json'
                prior=load(previous)
                if prior.get('action')!='import-returns' or not prior.get('upload_ids'):raise ValueError('No durable return group for this job')
                d={'action':'import-returns','upload_ids':prior['upload_ids'],'refill_posts':d.get('refill_posts') is True,'retry_of':d['previous_job']}
            j=uuid.uuid4().hex;folder=self.jobdir(j);args=self.command(d,folder);folder.mkdir(parents=True,exist_ok=False)
            meta={'action':d['action'],'created_at':datetime.now(timezone.utc).isoformat()}
            if d['action']=='import-returns':
                meta.update(upload_ids=d['upload_ids'],refill_posts=d.get('refill_posts') is True)
                if d.get('retry_of'):meta['retry_of']=string(d['retry_of'],ID)
            write(folder/'action.json',meta)
            write(self.base/'latest.json',{'job_id':j});self.active=j;self.process=None
            try:
                with (folder/'console.log').open('wb') as f:
                    self.process=subprocess.Popen([sys.executable,'-u','-m','encyk_v10.station_worker',str(self.root),j,*args],cwd=mesh.BASE,stdout=f,stderr=subprocess.STDOUT,shell=False,env={**os.environ,'PYTHONUTF8':'1'})
            except OSError as exc:
                write(folder/'exit.json',{'exit_code':2});raise RuntimeError('Unable to start job: '+str(exc)) from exc
            return {'job_id':j}
    def job(self,j,include_log=True):
        folder=self.jobdir(j)
        if not (folder/'action.json').is_file():raise ValueError('Unknown job')
        with self.gate:
            if j==self.active and self.process is not None:
                code=self.process.poll()
                if code is not None and not (folder/'exit.json').exists():write(folder/'exit.json',{'exit_code':code})
            state=load(folder/'exit.json') if (folder/'exit.json').is_file() else {'exit_code':None}
            tail='';log=folder/'console.log'
            if include_log and log.is_file():
                with log.open('rb') as f:f.seek(max(0,f.seek(0,2)-30000));tail=f.read().decode('utf-8',errors='replace')
            running=(j==self.active and self.process is not None and self.process.poll() is None) or self.runner_active()==j
            status='RUNNING' if running else 'UNKNOWN_AFTER_RESTART' if state['exit_code'] is None else 'DONE' if state['exit_code']==0 else 'FAILED'
            return {'job_id':j,**load(folder/'action.json'),**state,'state':status,'log':tail,'has_result':(folder/'result.json').is_file(),'has_archive':status=='DONE' and (folder/'result.zip').is_file()}
    def state(self):
        with lock(self.root):
            inv=operations.inventory(self.root);return {**inv,'library':reference_library.pin(self.root),'configured':bool(self.config)}

class LocalServer(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,address,controller):
        self.controller=controller;super().__init__(address,Handler)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,code,raw,kind='application/json; charset=utf-8',attachment=None):
        self.send_response(code);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        if attachment:self.send_header('Content-Disposition','attachment; filename="'+attachment+'"')
        self.end_headers();self.wfile.write(raw)
    def send_file(self,p,attachment):
        # Stream potentially large private consolidation packages instead of loading into memory.
        with p.open('rb') as f:
            self.send_response(200);self.send_header('Content-Type','application/zip');self.send_header('Content-Length',str(os.fstat(f.fileno()).st_size));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Disposition','attachment; filename="'+attachment+'"');self.end_headers();shutil.copyfileobj(f,self.wfile,1024*1024)
    def result(self,d,code=200):self.send(code,json.dumps(d,ensure_ascii=False).encode('utf-8'))
    def handle_route(self,post=False):
        c=self.server.controller;host='127.0.0.1:'+str(self.server.server_port)
        if self.headers.get('Host')!=host or self.headers.get('Origin') not in (None,'http://'+host):return self.result({'error':'Forbidden host/origin'},403)
        u=urlsplit(self.path);q=parse_qs(u.query);one=lambda name:q.get(name,[''])[0]
        if not post and u.path=='/':return self.send(200,(Path(__file__).with_name('station.html').read_text(encoding='utf-8').replace('__SESSION_TOKEN__',c.token)).encode(),'text/html; charset=utf-8')
        if not secrets.compare_digest(self.headers.get('X-EncyK-Token',''),c.token):return self.result({'error':'Forbidden session'},403)
        if post:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=128*1024*1024:raise ValueError('Invalid request size')
            if u.path=='/api/upload':
                data=self.rfile.read(n)
                if len(data)!=n:raise ValueError('Incomplete upload')
                return self.result(c.upload(data,one('kind')))
            if u.path=='/api/start' and n<=65536:return self.result(c.start(codec.loads(self.rfile.read(n))))
            if u.path=='/api/clipboard' and n<=65536:
                from .transfer import copy
                data=codec.loads(self.rfile.read(n))
                if not isinstance(data,dict) or set(data) not in ({'mission_id'},{'library'}) or ('library' in data and data['library'] is not True) or ('mission_id' in data and not isinstance(data['mission_id'],str)):raise ValueError('Explicit transfer target required')
                with lock(c.root):return self.result(copy(c.root,data.get('mission_id')))
        else:
            if u.path=='/api/state':return self.result(c.state())
            if u.path=='/api/posts':
                from . import posts
                with lock(c.root):return self.result(posts.report(c.root,receipts(c.root)))
            if u.path=='/api/dossier':
                with lock(c.root):
                    k=mesh.cid(one('id'));r=mesh.reference(c.root,k)
                    if (c.root/'mesh/dossiers'/k/'head.json').is_file():r['definition'],r['definition_sha256']=mesh.definition(c.root,k)
                return self.result(r)
            if u.path=='/api/job':return self.result(c.job(one('id')))
            if u.path=='/api/latest-job':return self.result({'job_id':c.active})
            if u.path=='/api/jobs':return self.result({'jobs':c.history()})
            if u.path=='/api/archive':
                j=one('id')
                if not c.job(j,include_log=False)['has_archive']:raise ValueError('No completed archive')
                return self.send_file(c.jobdir(j)/'result.zip','consolidation-'+j+'.zip')
            if u.path=='/api/result':
                p=c.jobdir(one('id'))/'result.json';return self.send(200,p.read_bytes(),attachment='result.json')
            if u.path=='/api/mission':
                from .transfer import mission
                p,_,_=mission(c.root,one('id'));return self.send_file(p,p.parent.name+'.zip')
            if u.path=='/api/context':
                with lock(c.root):return self.result(reference_library.context_info(c.root))
            if u.path=='/api/library-archive':
                with lock(c.root):
                    h,_,_=reference_library.current(c.root,one('sha256') or None);p=safe(c.root/'reference-library',h+'.zip')
                return self.send_file(p,'references-'+h+'.zip')
            if u.path=='/api/library':
                with lock(c.root):return self.result(reference_library.search(c.root,one('q')))
        return self.result({'error':'Not found'},404)
    def dispatch(self,post=False):
        try:self.handle_route(post)
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception as e:self.result({'error':type(e).__name__+': '+str(e)},409 if isinstance(e,RuntimeError) else 400)
    def do_GET(self):self.dispatch()
    def do_POST(self):self.dispatch(True)

def serve(root,port,config=None):
    if type(port) is not int or not 1024<=port<=65535:raise ValueError('Invalid port')
    controller=Controller(root,config)
    with writer_lock(root/'station/session/lease'), LocalServer(('127.0.0.1',port),controller) as server:
        from . import posts
        if (root/posts.FILE).is_file() and not controller.runner_active():
            with lock(root):
                ps=posts.state(root);ps['active']=False;posts.save(root,ps)
        print(f'Station privée: http://127.0.0.1:{port}/ — Ctrl+C pour fermer.',flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:
            if controller.process and controller.process.poll() is None:
                print('Production locale en cours : attente de sa fin avant fermeture.',flush=True);controller.process.wait()
            if controller.active:controller.job(controller.active)
    return 0
