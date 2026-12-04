"""Loopback-only UI. All mutations serialized; reads use independent connections."""
import secrets,threading,webbrowser,urllib.parse,queue,traceback,sys,time
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
from .codec import loads,dumps,unpack
from .admin import audit_zip,explorer,person,audit
from .store import tx,utc
from .lock import writer_lock
from .engine import Engine,READY_DEPOSITS
from . import noise,services,quality,library,projections,clipboard
class Station:
    def __init__(self,engine):self.engine=engine;self.q=queue.PriorityQueue(maxsize=100);self.sequence=0;self.stop=False;self.lock=threading.Lock();self.ops={};self.busy=False;self.direct=0;self.pending_submit=0;self.current=None;self.last_activity=None
    def begin_direct(self):
        with self.lock:
            if self.stop:raise ValueError('Station en fermeture')
            self.direct+=1
    def end_direct(self):
        with self.lock:self.direct-=1
    def close_if_idle(self):
        with self.lock:
            if self.busy or self.direct or self.q.unfinished_tasks:raise ValueError('Opérations en cours')
            self.stop=True
    def submit(self,kind,payload):
        oid=secrets.token_hex(12);op={'id':oid,'kind':kind,'status':'QUEUED','utc':utc()}
        with self.lock:
            if self.stop:raise ValueError('Station en fermeture')
            if self.q.qsize()+self.pending_submit>=self.q.maxsize:raise ValueError('File pleine')
            self.pending_submit+=1;self.direct+=1
        try:
            # Do not hold the state/closing mutex while SQLite waits for its writer.
            with self.engine.connection() as c,tx(c):c.execute('INSERT INTO operations VALUES (?,?,?,?,NULL)',(oid,kind,'QUEUED',op['utc']))
            with self.lock:
                self.ops[oid]=op;self.sequence+=1;self.q.put_nowait((0 if kind=='returns' else 1 if kind=='pause' else 5,self.sequence,oid,kind,payload))
            return dict(op)
        finally:
            with self.lock:self.pending_submit-=1;self.direct-=1
    def activity(self):
        # No database queries: remains responsive while the writer holds a transaction.
        with self.lock:
            now=time.monotonic();current=dict(self.current) if self.current else None
            if current:current['elapsed_seconds']=round(now-current.pop('clock'),1)
            queued=[{'id':o['id'],'kind':o['kind']} for o in self.ops.values() if o['status']=='QUEUED']
            return {'current':current,'queued':queued,'direct_writes':self.direct,'last':dict(self.last_activity) if self.last_activity else None}
    def snapshot(self):
        with self.lock:busy=self.busy;size=self.q.qsize();direct=self.direct
        with self.engine.connection(True) as c:
            rows=[dict(x) for x in c.execute('SELECT * FROM operations ORDER BY created DESC LIMIT 30')]
        for row in rows:
            row['utc']=row.pop('created');v=loads(row.pop('result')) if row['result'] else {};row.update(v)
        return {'busy':busy or bool(direct),'writer_active':busy,'direct_writes':direct,'queue':size,'operations':list(reversed(rows))}
    def run(self):
        e=self.engine
        while True:
            try:item=self.q.get(timeout=15)
            except queue.Empty:
                if self.stop:return
                try:
                    with e.connection(True) as c:
                        active=c.execute("SELECT value FROM meta WHERE key='active'").fetchone()[0]=='1';received=c.execute("SELECT 1 FROM deposits d WHERE "+READY_DEPOSITS+" LIMIT 1").fetchone();free=c.execute("SELECT count(*) FROM missions WHERE lane IS NOT NULL AND status IN ('READY','SENT','PREPARING')").fetchone()[0]<10
                    if received:self.submit('returns',{})
                    elif active and free and not self.stop and e.idle_refill_needed():self.submit('refill',{})
                except Exception:traceback.print_exc()
                continue
            _,_,oid,kind,p=item
            if kind=='STOP':self.q.task_done();return
            with self.lock:
                self.busy=True;self.ops[oid]['status']='RUNNING';self.current={'id':oid,'kind':kind,'phase':'starting','clock':time.monotonic()}
            def progress(phase,**details):
                with self.lock:
                    if self.current and self.current['id']==oid:
                        self.current={'id':oid,'kind':kind,'clock':self.current['clock'],'phase':phase,**details}
            started=utc();clock=time.perf_counter()
            try:
                with e.connection() as c,tx(c):c.execute("UPDATE operations SET status='RUNNING' WHERE id=?",(oid,))
                def urgent():
                    with self.q.mutex:return any(x[0]<=1 for x in self.q.queue)
                r=services.command(e,kind,p,urgent,progress=progress);result={'status':'DONE','result':r}
            except Exception as ex:result={'status':'ERROR','message':str(ex)};traceback.print_exc()
            result['timing']={'started_utc':started,'finished_utc':utc(),'elapsed_seconds':round(time.perf_counter()-clock,6)}
            try:
                with e.connection() as c,tx(c):c.execute('UPDATE operations SET status=?,result=? WHERE id=?',(result['status'],dumps(result),oid))
            except Exception:
                # Failure recording a result must not kill the queue worker. Staging stays durable.
                traceback.print_exc()
            finally:
                with self.lock:
                    self.last_activity={'id':oid,'kind':kind,'status':result['status'],'message':result.get('message'),'elapsed_seconds':result['timing']['elapsed_seconds']}
                    self.current=None;self.ops.pop(oid,None);self.busy=False
                self.q.task_done()

def serve(engine,port=0,open_browser=True):
    with writer_lock(engine.db):
        engine.start_session();station=Station(engine);token=secrets.token_urlsafe(32);thread=threading.Thread(target=station.run,daemon=True);thread.start()
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def reply(self,status,data,ctype='application/json; charset=utf-8',filename=None):
                if not isinstance(data,bytes):data=dumps(data).encode('utf8')
                self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'")
                if filename:self.send_header('Content-Disposition','attachment; filename="'+filename+'"')
                self.end_headers();self.wfile.write(data)
            def safe(self,mutation=False):
                if self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}':raise PermissionError('Host interdit')
                if mutation or self.path.startswith('/api/'):
                    if not secrets.compare_digest(self.headers.get('X-Encyk-Token',''),token):raise PermissionError('Token requis')
                if mutation and self.headers.get('Origin') not in (None,f'http://127.0.0.1:{self.server.server_port}'):raise PermissionError('Origin interdite')
            def do_GET(self):
                try:
                    self.safe();u=urllib.parse.urlsplit(self.path);q=urllib.parse.parse_qs(u.query);p=u.path
                    if p=='/':self.reply(200,(Path(__file__).parent/'station.html').read_text(encoding='utf8').replace('__TOKEN__',token).encode('utf8'),'text/html; charset=utf-8')
                    elif p=='/api/activity':self.reply(200,station.activity())
                    elif p=='/api/state':self.reply(200,{**engine.state(),**station.snapshot()})
                    elif p=='/api/explore':self.reply(200,explorer(engine,q.get('q',[''])[0],q.get('branch',[None])[0],int(q.get('limit',['100'])[0]),q.get('after',[None])[0],q.get('kind',[None])[0]))
                    elif p=='/api/person':self.reply(200,person(engine,q['id'][0],int(q.get('limit',['100'])[0]),q.get('after',[''])[0]))
                    elif p=='/api/audit':self.reply(200,audit(engine))
                    elif p=='/api/audit.zip':self.reply(200,audit_zip(engine,branch=q.get('branch',[None])[0]),'application/zip','ENCYK_V9_SMARTAUDIT.zip')
                    elif p=='/api/library':self.reply(200,clipboard.bundle(engine,'library',expected_sha256=q.get('sha256',[None])[0])[1],'application/zip','ENCYK_V9_BIBLIOTHEQUE.zip')
                    elif p=='/api/prompt':
                        _,raw,prompt,digest=clipboard.bundle(engine,'mission',q['id'][0]);self.reply(200,{'prompt':prompt,'sha256':digest})
                    elif p=='/api/library-prompt':
                        _,raw,prompt,digest=clipboard.bundle(engine,'library');self.reply(200,{'prompt':prompt,'sha256':digest})
                    elif p=='/api/pack':
                        jid=q['id'][0];raw=engine.pack_bytes(jid)
                        if 'sha256' in q and __import__('hashlib').sha256(raw).hexdigest()!=q['sha256'][0]:raise ValueError('Artefact modifié')
                        self.reply(200,raw,'application/zip',jid+'.zip')
                    elif p=='/api/noise':self.reply(200,noise.inventory(engine,q['branch'][0]))
                    elif p=='/api/history.csv':self.reply(200,quality.history_csv(engine).encode(),'text/csv; charset=utf-8','maturity.csv')
                    elif p=='/api/issues.zip':self.reply(200,quality.issue_export(engine,q.get('mission',[None])[0],q.get('branch',[None])[0]),'application/zip','ISSUES.zip')
                    elif p=='/api/demo.zip':self.reply(200,quality.demo_pack(engine,q['branch'][0]),'application/zip','DEMO.zip')
                    elif p=='/api/counter.zip':self.reply(200,quality.counter_pack(engine,q['id'][0]),'application/zip','counter.zip')
                    elif p=='/api/grouped.zip':self.reply(200,engine.grouped(q['id']),'application/zip','SEL_GROUPED.zip')
                    elif p=='/api/artifact':self.reply(200,services.artifact(engine,q['id'][0]),'application/zip',q['id'][0]+'.zip')
                    elif p=='/api/projection.zip':self.reply(200,projections.export(engine,q['partner'][0],q['branch'][0]),'application/zip','PRIVATE_PROJECTION.zip')
                    elif p=='/api/audit-deep.zip':self.reply(200,audit_zip(engine,True),'application/zip','SMARTAUDIT_DEEP.zip')
                    elif p.removeprefix('/api/') in services.READS:self.reply(200,services.read(engine,p.removeprefix('/api/'),{k:v[0] for k,v in q.items()}))
                    else:self.reply(404,{'error':'Route inconnue'})
                except PermissionError as e:self.reply(403,{'error':str(e)})
                except Exception as e:self.reply(400,{'error':str(e)})
            def do_POST(self):
                try:
                    self.safe(True)
                    if station.stop:raise ValueError('Station en fermeture')
                    if self.headers.get('Transfer-Encoding'):raise ValueError('Transfer-Encoding interdit')
                    n=int(self.headers.get('Content-Length','0'))
                    if not 0<n<=128*1024*1024:raise ValueError('Taille invalide')
                    u=urllib.parse.urlsplit(self.path);p=u.path;q=urllib.parse.parse_qs(u.query)
                    expected='application/zip' if p=='/api/deposit' else 'application/json'
                    if self.headers.get_content_type()!=expected:raise ValueError('Content-Type incompatible')
                    raw=self.rfile.read(n)
                    if len(raw)!=n:raise ValueError('Corps incomplet')
                    if p=='/api/deposit':
                        # HTTP request persists staging before acknowledgement; serialized DB insert.
                        # No archive extraction and no user-supplied filename used.
                        station.begin_direct()
                        try:r=engine.batch_item(q['batch'][0],int(q['ordinal'][0]),raw) if 'batch' in q else {'hash':engine.deposit(raw),'status':'RECEIVED'}
                        finally:station.end_direct()
                        self.reply(202,r);return
                    data=loads(raw)
                    if p=='/api/clipboard':
                        if not isinstance(data,dict) or set(data)-{'scope','mission','sha256'} or not isinstance(data.get('sha256'),str):raise ValueError('Transfert invalide')
                        station.begin_direct()
                        try:r=clipboard.transfer(engine,data['scope'],data.get('mission'),data['sha256'])
                        finally:station.end_direct()
                        self.reply(200,r);return
                    if p in ('/api/batch-new','/api/batch-seal'):
                        station.begin_direct()
                        try:r=engine.new_batch(data['expected']) if p=='/api/batch-new' else engine.seal_batch(data['batch_id'],data.get('allow_incomplete',False))
                        finally:station.end_direct()
                        self.reply(200,r);return
                    if p=='/api/shutdown':
                        station.close_if_idle()
                        self.reply(200,{'status':'CLOSING'});threading.Thread(target=self.server.shutdown,daemon=True).start();return
                    kind=p.removeprefix('/api/')
                    if p!='/api/'+kind or kind not in services.COMMANDS:self.reply(404,{'error':'Commande inconnue'});return
                    if not isinstance(data,dict):raise ValueError('Objet JSON attendu')
                    self.reply(202,station.submit(kind,data))
                except PermissionError as e:self.reply(403,{'error':str(e)})
                except Exception as e:self.reply(400,{'error':str(e)})
        with ThreadingHTTPServer(('127.0.0.1',port),Handler) as server:
            url=f'http://127.0.0.1:{server.server_port}/';print('Station V9 : '+url,flush=True)
            if open_browser:webbrowser.open(url)
            try:server.serve_forever()
            finally:
                station.stop=True;station.q.join()
                if thread.is_alive():station.q.put((99,0,'','STOP',{}));thread.join()
                if not engine.guard.status().get('locked'):engine.pause()
