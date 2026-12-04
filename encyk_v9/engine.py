"""Native acquisition and transactional production. One service writer per station."""
import uuid,sqlite3,zipfile,os,errno,time,xml.etree.ElementTree as ET
from pathlib import Path
from contextlib import closing,contextmanager
from .store import *
from .codec import atomic,pack,unpack
from .validation import fact,sel_decision,time_context
from .references import References
from .noise import screen
from . import VERSION
from .health import WriteGuard,fatal_sqlite
PROMPTS={
'SEL':'''Examine les sources proposées dans la perspective UNESCO de la mission et leur potentiel de contribution au patrimoine commun. Sélectionne la matière documentaire substantielle, rejette le bruit attesté, conserve HOLD pour l'ambiguïté réelle. Les humains, œuvres, institutions et événements ont leur place. Aucun quota de sélection. Rends un ZIP de décisions.''',
'ENR':'''Imprègne-toi du corpus offert. Comprends les référents, relations, mécanismes et leur contexte ; transforme cette compréhension en une empreinte sémantique Kristal aussi riche, fine et fidèle que possible. Le corpus entier est ta matière intellectuelle, pas un formulaire à remplir. Le Human Mesh relie les contributions humaines étayées ; ne force aucune attribution. Utilise les identités proposées quand elles sont exactes et les prédicats précis quand ils expriment le sens ; un texte précis est légitime si l'identité reste incertaine. Préserve les qualifications et les preuves. Les référentiels aident à comprendre ; seules les sources de la mission étayent les faits. Le temps humain est notre ressource rare. Exploite généreusement tes capacités disponibles dans cette unique mission ; aucun quota de faits, de temps ou de sections. Déclare honnêtement le bilan par source. Aucune identité ni assertion inventée. Rends uniquement le ZIP prévu, sans admission canonique ni publication.'''}
OPEN=('PREPARING','READY','SENT')
# One explicit sealed membership authorizes one import of a content hash.
# An older incomplete duplicate lot must not block an explicitly sealed retry.
READY_DEPOSITS="""d.status='RECEIVED' AND (
    NOT EXISTS(SELECT 1 FROM return_batch_items i JOIN return_batches b ON b.id=i.batch WHERE i.hash=d.hash AND b.sealed=0)
    OR EXISTS(SELECT 1 FROM return_batch_items i JOIN return_batches b ON b.id=i.batch WHERE i.hash=d.hash AND b.sealed=1))"""
class Engine:
    def __init__(self,db,config):self.db=Path(db);self.root=self.db.parent;self.config=config;self.guard=WriteGuard(self.db)
    @contextmanager
    def connection(self,readonly=False):
        if not readonly:self.guard.check()
        try:
            with closing(connect(self.db,readonly)) as c:yield c
        except sqlite3.Error as ex:
            if not readonly and fatal_sqlite(ex):self.guard.trip(ex)
            raise
    def persist(self,path,data):
        self.guard.check()
        try:atomic(path,data)
        except OSError as ex:
            if ex.errno in (errno.ENOSPC,errno.EDQUOT,errno.EIO,errno.EROFS):self.guard.trip(ex)
            raise
    def path(self,mission):
        if not isinstance(mission,str) or not re.fullmatch(r'(SEL|ENR)-[0-9a-f]{32}',mission):raise ValueError('Mission invalide')
        return self.root/'packs'/(mission+'.zip')
    def start_session(self):
        with self.connection() as c,tx(c):
            if c.execute('PRAGMA quick_check').fetchone()[0]!='ok' or c.execute('PRAGMA foreign_key_check').fetchone():
                self.guard.trip('REGISTRE_INCOHERENT');raise ValueError('WRITE_LOCKED: registre incohérent')
            setmeta(c,'active','0')
            c.execute("UPDATE operations SET status='INTERRUPTED',result=? WHERE status IN ('QUEUED','RUNNING')",(dumps({'message':'Redémarrage : relancer explicitement ; retours conservés dans staging'}),))
            for r in c.execute("SELECT id FROM missions WHERE status='PREPARING'").fetchall():
                self._cancel(c,r[0],'Préparation interrompue avant READY')
            # A staged batch descriptor is written before the ZIP. A crash between
            # publication and the DB commit must not turn a batch item into an
            # independent deposit that bypasses its seal.
            for descriptor in sorted((self.root/'staging').glob('batch-*.json')):
                d=loads(descriptor.read_bytes());bid=d.get('batch_id');i=d.get('ordinal');h=d.get('hash')
                if not isinstance(bid,str) or not re.fullmatch(r'batch-[0-9a-f]{32}',bid) or type(i) is not int or not isinstance(h,str) or not re.fullmatch(r'[0-9a-f]{64}',h) or descriptor.name!=f'{bid}-{i}.json':raise ValueError('Descripteur de dépôt incohérent')
                b=c.execute('SELECT expected,sealed FROM return_batches WHERE id=?',(bid,)).fetchone();old=c.execute('SELECT hash FROM return_batch_items WHERE batch=? AND ordinal=?',(bid,i)).fetchone();raw=self.root/'staging'/(h+'.zip')
                if not b or not 0<=i<b['expected'] or (old and old[0]!=h):raise ValueError('Descripteur hors lot')
                if old:continue
                if not raw.is_file():continue  # no acknowledged bytes; retry permitted
                if raw.stat().st_size>128*1024*1024 or sha(raw.read_bytes())!=h:raise ValueError('Staging de lot altéré')
                c.execute("INSERT OR IGNORE INTO deposits VALUES (?,'RECEIVED',?,NULL,NULL)",(h,utc()));c.execute('INSERT INTO return_batch_items VALUES (?,?,?,NULL)',(bid,i,h));event(c,'BATCH_RECOVERED',{'batch_id':bid,'ordinal':i,'hash':h})
            for p in (self.root/'staging').glob('*.zip'):
                h=p.stem
                if re.fullmatch(r'[0-9a-f]{64}',h) and not c.execute('SELECT 1 FROM deposits WHERE hash=?',(h,)).fetchone():
                    if p.stat().st_size<=128*1024*1024 and sha(p.read_bytes())==h:c.execute("INSERT INTO deposits VALUES (?,'RECEIVED',?,NULL,NULL)",(h,utc()))
            event(c,'SESSION_PAUSED',{})
    def state(self):
        with self.connection(True) as c:
            c.execute('BEGIN');mode=meta(c,'mode');con=meta(c,'concentrated');lanes=[]
            for r in c.execute('SELECT * FROM lanes ORDER BY lane'):
                target=con if mode=='CONCENTRATED' else r['branch'];job=c.execute("SELECT id,branch,kind,status,(SELECT count(*) FROM items WHERE mission=m.id) n FROM missions m WHERE lane=? AND status IN ('PREPARING','READY','SENT')",(r['lane'],)).fetchone()
                lanes.append({'lane':r['lane'],'dedicated':r['branch'],'branch':target,'reason':r['reason'],'job':dict(job) if job else None,'transition':bool(job and job['branch']!=target)})
            return {'version':VERSION,'write_guard':self.guard.status(),'generation_id':meta(c,'generation'),'active':meta(c,'active')=='1','mode':mode,'concentrated':con,'lanes':lanes,'counts':counts(c),'people':c.execute("SELECT count(*) FROM nodes WHERE kind='PERSON'").fetchone()[0],'suspended':[dict(x) for x in c.execute('SELECT * FROM suspended')],'parked':[dict(x) for x in c.execute('SELECT p.*,m.branch,m.status FROM parked p JOIN missions m ON m.id=p.mission')],'branches':[dict(x) for x in c.execute('SELECT * FROM branches ORDER BY title')],'deposits':[dict(x) for x in c.execute('SELECT hash,status,received,mission,result FROM deposits ORDER BY received DESC LIMIT 30')]}
    def configure(self,mode,concentrated=None,assignments=None,activate=True):
        if mode not in ('CONCENTRATED','DEDICATED') or type(activate) is not bool:raise ValueError('Mode invalide')
        with self.connection() as c,tx(c):
            valid={r[0] for r in c.execute('SELECT id FROM branches')}
            if concentrated is not None:
                if concentrated not in valid:raise ValueError('Branche invalide')
                setmeta(c,'concentrated',concentrated)
            if assignments is not None:
                if not isinstance(assignments,list) or len(assignments)!=10 or any(x is not None and x not in valid for x in assignments) or len([x for x in assignments if x])!=len(set(x for x in assignments if x)):raise ValueError('Affectations invalides')
                c.executemany('UPDATE lanes SET branch=? WHERE lane=?',[(b,i) for i,b in enumerate(assignments,1)])
            setmeta(c,'mode',mode);setmeta(c,'active','1' if activate else '0');c.execute('UPDATE lanes SET reason=NULL')
            moved=[]
            if mode=='DEDICATED':
                # Permute only one open job per target. Conflicts remain visible, never cancelled.
                targets={r['branch']:r['lane'] for r in c.execute('SELECT * FROM lanes') if r['branch']};jobs=[dict(x) for x in c.execute("SELECT id,branch,lane FROM missions WHERE status IN ('READY','SENT') AND lane IS NOT NULL ORDER BY lane")]
                occ={j['lane']:j for j in jobs};chosen={}
                for j in jobs:
                    t=targets.get(j['branch'])
                    if t is not None and (t not in chosen or j['lane']==t):chosen[t]=j
                plan={j['id']:t for t,j in chosen.items() if t!=j['lane']}
                while True:
                    blocked=[jid for jid,t in plan.items() if t in occ and occ[t]['id'] not in plan]
                    if not blocked:break
                    for jid in blocked:del plan[jid]
                for jid in plan:c.execute('UPDATE missions SET lane=NULL WHERE id=?',(jid,))
                for jid,t in plan.items():c.execute('UPDATE missions SET lane=? WHERE id=?',(t,jid));moved.append({'mission':jid,'lane':t})
            event(c,'MODE',{'mode':mode,'active':activate,'moved':moved})
        return {'mode':mode,'moved':moved}
    def pause(self):
        with self.connection() as c,tx(c):setmeta(c,'active','0');event(c,'PAUSE',{})
    def _cancel(self,c,jid,reason):
        c.execute("UPDATE missions SET status='CANCELLED',reason=? WHERE id=?",(reason,jid));c.execute('DELETE FROM reservations WHERE mission=?',(jid,));c.execute('DELETE FROM parked WHERE mission=?',(jid,))
    def cancel(self,jid,reason,confirm_sent=False):
        if not isinstance(reason,str) or not reason.strip() or type(confirm_sent) is not bool:raise ValueError('Motif/confirmation obligatoire')
        with self.connection() as c,tx(c):
            r=c.execute('SELECT status FROM missions WHERE id=?',(jid,)).fetchone()
            if not r or (r[0]!='READY' and not (r[0]=='SENT' and confirm_sent)):raise ValueError('Annulation SENT : confirmation explicite obligatoire')
            self._cancel(c,jid,reason);event(c,'CANCEL',{'mission':jid,'reason':reason})
    def sent(self,jid):
        with self.connection() as c,tx(c):
            if c.execute("UPDATE missions SET status='SENT' WHERE id=? AND status='READY'",(jid,)).rowcount!=1:raise ValueError('Mission non READY')
    def discovery(self,branch,should_yield=None,progress=None):
        with self.connection() as c,References(self.config) as ref:
            if not c.execute('SELECT 1 FROM branches WHERE id=?',(branch,)).fetchone():raise ValueError('Branche inconnue')
            if meta(c,'discovery_paused:'+branch)=='1':return {'branch':branch,'status':'PAUSED'}
            return ref.discover(c,branch,should_yield=should_yield,progress=progress)
    def refill(self,should_yield=None,progress=None):
        results=[]
        with self.connection() as c:
            if meta(c,'active')!='1' or c.execute("SELECT 1 FROM deposits WHERE status='RECEIVED' LIMIT 1").fetchone():return results
            lanes=c.execute('SELECT * FROM lanes ORDER BY lane').fetchall()
            for index,l in enumerate(lanes,1):
                if should_yield and should_yield():break
                branch=meta(c,'concentrated') if meta(c,'mode')=='CONCENTRATED' else l['branch'];lane=l['lane']
                if c.execute("SELECT 1 FROM missions WHERE lane=? AND status IN ('PREPARING','READY','SENT')",(lane,)).fetchone():continue
                if not branch:continue
                if c.execute('SELECT 1 FROM suspended WHERE branch=?',(branch,)).fetchone():continue
                if meta(c,'mode')=='DEDICATED' and c.execute("SELECT 1 FROM missions WHERE branch=? AND status IN ('PREPARING','READY','SENT')",(branch,)).fetchone():continue
                def report(phase,**details):
                    if progress:progress(phase,lane=lane,branch=branch,position=index,positions=len(lanes),prepared=len(results),**details)
                try:
                    report('screening')
                    with References(self.config) as ref:
                        ref.bind(c);screen(c,ref.wd,branch);r=self.prepare(c,ref,lane,branch,report)
                        discovered=None
                        if not r and meta(c,'discovery_paused:'+branch)!='1':
                            discovered=ref.discover(c,branch,should_yield=should_yield,progress=report)
                            if should_yield and should_yield():break
                            report('screening');screen(c,ref.wd,branch);r=self.prepare(c,ref,lane,branch,report)
                        if r:results.append(r)
                        else:
                            with tx(c):c.execute('UPDATE lanes SET reason=? WHERE lane=?',('DISCOVERY_EXHAUSTED' if discovered and discovered.get('complete') else 'DISCOVERY_PAUSED' if meta(c,'discovery_paused:'+branch)=='1' else 'NO_STOCK_IN_WINDOW',lane))
                except (OSError,ValueError,sqlite3.Error,ET.ParseError) as e:
                    if fatal_sqlite(e) or self.guard.status().get("locked"):raise
                    with tx(c):c.execute('UPDATE lanes SET reason=? WHERE lane=?',('Indisponibilité: '+str(e),lane));event(c,'PREPARATION_ERROR',{'lane':lane,'message':str(e)})
        return results
    def idle_refill_needed(self):
        if self.guard.status().get('locked'):return False
        with self.connection(True) as c:
            if meta(c,'active')!='1':return False
            mode=meta(c,'mode')
            for l in c.execute('SELECT * FROM lanes ORDER BY lane'):
                b=meta(c,'concentrated') if mode=='CONCENTRATED' else l['branch']
                if not b or c.execute('SELECT 1 FROM suspended WHERE branch=?',(b,)).fetchone():continue
                if c.execute("SELECT 1 FROM missions WHERE lane=? AND status IN ('PREPARING','READY','SENT')",(l['lane'],)).fetchone():continue
                if mode=='DEDICATED' and c.execute("SELECT 1 FROM missions WHERE branch=? AND status IN ('PREPARING','READY','SENT')",(b,)).fetchone():continue
                if self.stock(c,b,'SELECTED',1) or self.stock(c,b,'PENDING',1):return True
                if l['reason']!='DISCOVERY_EXHAUSTED' and meta(c,'discovery_paused:'+b)!='1':return True
            return False
    def stock(self,c,b,state,limit):
        return c.execute('''SELECT c.* FROM candidates c WHERE branch=? AND state=? AND NOT EXISTS(SELECT 1 FROM reservations r WHERE r.page=c.page) ORDER BY id LIMIT ?''',(b,state,limit)).fetchall()
    def prepare(self,c,ref,lane,branch,progress=None):
        kind='ENR';rows=self.stock(c,branch,'SELECTED',300)
        if not rows:kind='SEL';rows=self.stock(c,branch,'PENDING',300)
        if not rows:return None
        material=[];words=0;pages=set()
        for index,r in enumerate(rows):
            if progress:progress('materialize',done=index,total=len(rows),unit='candidates',documents=len(material),words=words,mission_kind=kind)
            if r['page'] in pages:continue
            if len(material)>=(60 if kind=='ENR' else 300):break
            try:sid=ref.materialize(c,r)
            except (OSError,ValueError,sqlite3.Error,ET.ParseError) as e:
                if fatal_sqlite(e) or self.guard.status().get("locked"):raise
                with tx(c):c.execute("UPDATE candidates SET state='BLOCKED',reason=? WHERE id=?",(str(e),r['id']))
                continue
            s=c.execute('SELECT * FROM sources WHERE id=?',(sid,)).fetchone()
            if kind=='ENR' and material and words+s['words']>80500:continue
            material.append((r,s));pages.add(r['page']);words+=s['words']
            if kind=='ENR' and words>=70000:break
        if not material:return None
        jid=kind+'-'+uuid.uuid4().hex
        if progress:progress('reserve',documents=len(material),words=words,mission_kind=kind)
        with tx(c):
            if meta(c,'active')!='1' or c.execute('SELECT 1 FROM suspended WHERE branch=?',(branch,)).fetchone():return None
            target=meta(c,'concentrated') if meta(c,'mode')=='CONCENTRATED' else c.execute('SELECT branch FROM lanes WHERE lane=?',(lane,)).fetchone()[0]
            if target!=branch:raise ValueError('Poste hors affectation')
            if meta(c,'mode')=='DEDICATED' and c.execute("SELECT 1 FROM missions WHERE branch=? AND status IN ('PREPARING','READY','SENT')",(branch,)).fetchone():return None
            for r,src in material:
                current=c.execute('SELECT state,source FROM candidates WHERE id=?',(r['id'],)).fetchone()
                if not current or current['state']!=('SELECTED' if kind=='ENR' else 'PENDING') or current['source']!=src['id']:raise ValueError('Stock modifié avant réservation')
            c.execute('INSERT INTO missions(id,branch,lane,kind,status,created) VALUES (?,?,?,?,?,?)',(jid,branch,lane,kind,'PREPARING',utc()))
            for r,s in material:
                c.execute('INSERT INTO reservations VALUES (?,?)',(r['page'],jid));c.execute('INSERT INTO items VALUES (?,?,?)',(jid,r['id'],s['id']))
        try:
            files={};scope=[];candidates=[];facets=set()
            # All catalog facets are available for valid cross-perspective classification.
            facets={tuple(x) for x in c.execute('SELECT branch,concept FROM facets')}
            if kind=='ENR':files['concepts.json']=dumps([dict(x) for x in c.execute('SELECT f.branch,f.concept,c.label_fr,c.label_en FROM facets f JOIN concepts c ON c.id=f.concept ORDER BY f.branch,f.concept')])
            for index,(r,s) in enumerate(material):
                if progress:progress('assemble',done=index,total=len(material),unit='documents',mission_kind=kind)
                routes=[]
                for x in c.execute('SELECT r.*,c.label_fr,c.label_en FROM routes r JOIN concepts c ON c.id=r.concept WHERE candidate=?',(r['id'],)):
                    d=dict(x);d['route_id']=key('route',[r['id'],x['concept'],x['origin'],x['anchor'],x['path']]);routes.append(d)
                if kind=='SEL':candidates.append({'candidate_id':r['id'],'title':s['title'],'source_id':s['id'],'page':s['page'],'revision':s['revision'],'excerpt':s['body'][:3500],'routes':routes,'route_ids':[x['route_id'] for x in routes]})
                else:
                    filename='sources/'+s['id'].split(':')[1]+'.txt';files[filename]=s['body'];nodes=[dict(n) for n in c.execute('SELECT n.id,n.kind,n.label,n.external FROM source_nodes a JOIN nodes n ON n.id=a.node WHERE a.source=?',(s['id'],))];scope.append({'source_id':s['id'],'page':s['page'],'revision':s['revision'],'title':s['title'],'file':filename,'sha256':s['hash'],'words':s['words'],'primary_node':s['node'],'nodes':nodes,'routes':routes})
            if progress:progress('package',documents=len(material),words=words,mission_kind=kind)
            if kind=='SEL':files['candidates.json']=dumps(candidates)
            else:
                from .mesh import mission_context
                files['human_mesh.json']=dumps(mission_context(c,scope))
                files['prior_claims.json']=dumps({'authority':'REFERENCE_ONLY_NOT_SOURCE_EVIDENCE','sources':{s['source_id']:[dict(x) for x in c.execute('SELECT a.id,a.statement,a.predicate,a.object,a.context,e.quote,e.offset FROM evidence e JOIN claims a ON a.id=e.claim WHERE e.source=? ORDER BY e.id LIMIT 5000',(s['source_id'],))] for s in scope}})
            return_name=jid+'_RETURN.zip'
            files['INSTRUCTIONS.md']=('Mission '+jid+'\nNom exact du fichier de retour : '+return_name+'\n\n'+PROMPTS[kind]+('\n\nLis manifest.json. Construis data.json contenant '+('decisions (candidate_id, route_id facultatif si décision sur toutes les routes offertes, decision, reason)' if kind=='SEL' else 'facts et coverage par source ; chaque fait : subject_id, predicate, object {type,value}, statement, context, facets [[branche,concept]], source_id, quote, start_offset (points de code Unicode).')+'.\nSDK : après extraction, python -m encyk_v9.sdk build '+jid+'.zip --data data.json --out '+return_name+'\nSi le ZIP entrant a été renommé au téléchargement, utilise son chemin réel, mais conserve le nom de retour prescrit. Vérifie le mission_id dans manifest.json : ne réutilise jamais un identifiant d’une mission précédente.\nLivraison : crée réellement '+return_name+' et fournis uniquement le lien de téléchargement de ce fichier exact, avec son identifiant complet. Pas de nom générique RETURN.zip, pas de fichier data.json séparé, pas de second ZIP.\n'))
            for n in ('__init__.py','codec.py','validation.py','sdk.py'):files['encyk_v9/'+n]=(Path(__file__).parent/n).read_bytes()
            m={'format':'encyk.v9.pack/1','generation_id':meta(c,'generation'),'mission_id':jid,'kind':kind,'branch':branch,'canonical_admissions':0,'publication_authorized':False,'source_scope':scope,'candidates':[{'candidate_id':x['candidate_id'],'route_ids':x['route_ids']} for x in candidates],'facets':sorted(facets) if kind=='ENR' else [],'files':{n:sha(v) for n,v in files.items()},'source_words':words if kind=='ENR' else None,'count':len(material),'short_lot_reason':('STOCK_OR_SOURCE_LIMIT' if len(material)<300 else None) if kind=='SEL' else None,'library_sha256':meta(c,'library_hash') or sha((Path(__file__).parent.parent/'references'/'bibliotheque_native.zip').read_bytes()),'codec':'python-json-utf8-sorted/1'};m['manifest_sha256']=sha(dumps(m));files['manifest.json']=dumps(m);raw=pack(files);self.persist(self.path(jid),raw)
            with tx(c):c.execute("UPDATE missions SET status='READY',manifest=?,pack_hash=? WHERE id=? AND status='PREPARING'",(dumps(m),sha(raw),jid));c.execute('UPDATE lanes SET reason=NULL WHERE lane=?',(lane,));event(c,'READY',{'mission':jid,'count':len(material),'words':words})
            return {'mission':jid,'lane':lane,'kind':kind,'count':len(material),'words':words,'short_lot_reason':m['short_lot_reason']}
        except BaseException as ex:
            # A failed disk write may leave PREPARING: session recovery handles it.
            if not fatal_sqlite(ex) and not self.guard.status().get('locked'):
                with tx(c):self._cancel(c,jid,'Préparation non publiée')
            raise
    def pack_bytes(self,jid):
        with self.connection(True) as c:
            r=c.execute('SELECT pack_hash FROM missions WHERE id=?',(jid,)).fetchone()
            if not r or not r[0]:raise ValueError('Artefact non publié')
            raw=self.path(jid).read_bytes()
            if sha(raw)!=r[0]:raise ValueError('ZIP altéré')
            return raw
    def deposit(self,raw):
        if not 0<len(raw)<=128*1024*1024:raise ValueError('Taille retour invalide')
        self.guard.check();h=sha(raw);path=self.root/'staging'/(h+'.zip');self.persist(path,raw)
        with self.connection() as c,tx(c):c.execute("INSERT OR IGNORE INTO deposits VALUES (?,'RECEIVED',?,NULL,NULL)",(h,utc()))
        return h
    def drain(self,progress=None):
        with self.connection(True) as c: deposits=c.execute("SELECT d.hash,d.received FROM deposits d WHERE "+READY_DEPOSITS+" ORDER BY d.received,d.hash").fetchall()
        out=[]
        if progress:progress('import',done=0,total=len(deposits),unit='returns',imported=0,reserves=0,refused=0)
        imported=reserves=refused=0
        for index,deposit in enumerate(deposits):
            h=deposit['hash']
            if progress:progress('import',done=index,total=len(deposits),unit='returns',file=h[:12],imported=imported,reserves=reserves,refused=refused)
            started=utc();clock=time.perf_counter()
            try:
                raw=(self.root/'staging'/(h+'.zip')).read_bytes()
                if sha(raw)!=h:
                    self.guard.trip('STAGING_HASH_MISMATCH');raise OSError('Staging altéré : retour conservé pour diagnostic')
                r=self.import_return(raw)
            except OSError:
                # IO failure is not a documentary rejection; leave durable deposit retryable.
                raise
            except (ValueError,KeyError,TypeError,zipfile.BadZipFile,OverflowError,UnicodeError) as e:r={'status':'REFUSED','message':str(e)}
            # Timings are per processing attempt, including read, validation and import commit.
            # A recovered/replayed receipt is not a second semantic acquisition.
            from datetime import datetime
            try:
                wait=(datetime.fromisoformat(started)-datetime.fromisoformat(deposit['received'])).total_seconds()
                if wait<0:wait=None
            except (ValueError,TypeError):wait=None
            measured={**r,'processing':{'started_utc':started,'finished_utc':utc(),'elapsed_seconds':round(time.perf_counter()-clock,6),'wait_seconds':wait}}
            with self.connection() as c,tx(c):c.execute('UPDATE deposits SET status=?,mission=?,result=? WHERE hash=?',(r['status'],r.get('mission_id'),dumps(measured),h))
            out.append(r)
            imported+=int(r['status']=='IMPORTED');reserves+=int(r['status']=='IMPORTED_WITH_RESERVES');refused+=int(r['status']=='REFUSED')
            if progress:progress('import',done=index+1,total=len(deposits),unit='returns',imported=imported,reserves=reserves,refused=refused)
        return out
    def import_return(self,raw):
        # Direct service callers and HTTP deposits share durable bytes.
        if not 0<len(raw)<=128*1024*1024:raise ValueError('Taille retour invalide')
        self.guard.check();staged=self.root/'staging'/(sha(raw)+'.zip')
        if not staged.is_file():self.persist(staged,raw)
        files=unpack(raw)
        if set(files)=={'repair-return.json'}:
            from .quality import repair_import
            return {'status':'IMPORTED',**repair_import(self,raw)}
        if set(files)!={'return.json'}:raise ValueError('ZIP retour: return.json seul attendu')
        data=loads(files['return.json'])
        if not isinstance(data,dict) or data.get('format')!='encyk.v9.return/1' or type(data.get('canonical_admissions')) is not int or data['canonical_admissions']!=0 or data.get('publication_authorized') is not False:raise ValueError('Enveloppe/autorité invalide')
        jid=data.get('mission_id');logical=sha(dumps(data));h=sha(raw)
        with self.connection() as c,tx(c):
            if data.get('generation_id')!=meta(c,'generation'):raise ValueError('GENERATION_MISMATCH')
            j=c.execute('SELECT * FROM missions WHERE id=?',(jid,)).fetchone()
            if not j or not j['manifest']:raise ValueError('Mission inconnue')
            m=loads(j['manifest'])
            if data.get('manifest_sha256')!=m['manifest_sha256'] or data.get('kind')!=j['kind']:raise ValueError('MANIFEST_MISMATCH')
            old=c.execute('SELECT * FROM receipts WHERE mission=?',(jid,)).fetchone()
            if old:
                if logical!=old['logical_hash']:raise ValueError('RETURN_CONFLICT')
                return loads(old['result'])
            if j['status'] not in ('READY','SENT'):raise ValueError('Mission non importable')
            result={'mission_id':jid,'status':'IMPORTED','kind':j['kind'],'new_claims':0,'accepted':0,'invalid':0,'repaired':0}
            if j['kind']=='SEL':self._sel(c,jid,data,m,result)
            else:self._enr(c,jid,data,m,result)
            if result['invalid']:result['status']='IMPORTED_WITH_RESERVES'
            c.execute('INSERT INTO receipts VALUES (?,?,?,?)',(jid,h,logical,dumps(result)));c.execute('UPDATE missions SET status=? WHERE id=?',(result['status'],jid));c.execute('DELETE FROM reservations WHERE mission=?',(jid,));c.execute('DELETE FROM parked WHERE mission=?',(jid,));event(c,'IMPORT',result)
            return result
    def _issue(self,c,jid,i,e,payload,result):
        c.execute('INSERT INTO issues VALUES (?,?,?,?)',(jid,i,str(e),dumps(payload)));result['invalid']+=1
    def _sel(self,c,jid,data,m,result):
        ds=data.get('decisions');allowed={x['candidate_id']:set(x['route_ids']) for x in m['candidates']};seen=set();choices={}
        if not isinstance(ds,list):raise ValueError('Décisions absentes')
        for i,d in enumerate(ds):
            try:
                cid,choice,reason,route=sel_decision(d,allowed);routes={route} if route else allowed[cid]
                if any((cid,r) in seen for r in routes):raise ValueError('Décision répétée')
                for r in routes:
                    seen.add((cid,r));c.execute('INSERT INTO route_decisions VALUES (?,?,?,?,?)',(jid,cid,r,choice,reason))
                choices.setdefault(cid,[]).append((choice,reason));result['accepted']+=1
            except (KeyError,TypeError,ValueError) as e:self._issue(c,jid,i,e,d,result)
        for cid,ds in choices.items():
            states={x[0] for x in ds};complete=all((cid,r) in seen for r in allowed[cid]);choice='SELECT' if 'SELECT' in states else 'HOLD' if 'HOLD' in states else 'REJECT' if complete else None
            if choice:
                reason='; '.join(dict.fromkeys(x[1] for x in ds));c.execute('INSERT INTO decisions VALUES (?,?,?,?)',(jid,cid,choice,reason));c.execute('UPDATE candidates SET state=?,reason=? WHERE id=?',({'SELECT':'SELECTED','REJECT':'REJECTED','HOLD':'HOLD'}[choice],reason,cid))
        result['unanswered']=sum(not all((cid,r) in seen for r in rs) for cid,rs in allowed.items())
    def _enr(self,c,jid,data,m,result):
        fs=data.get('facts');cover=data.get('coverage',{})
        if not isinstance(fs,list) or not isinstance(cover,dict):raise ValueError('Facts/coverage invalides')
        sources={};gains={};facetset={tuple(x) for x in m['facets']};bad=set();accepted_by_source=set()
        for s in m['source_scope']:
            row=c.execute('SELECT body,hash FROM sources WHERE id=?',(s['source_id'],)).fetchone()
            if not row or sha(row['body'])!=s['sha256']:raise ValueError('Source épinglée altérée')
            sources[s['source_id']]={'body':row['body'],'nodes':{n['id'] for n in s['nodes']}}
        for i,f in enumerate(fs):
            try:
                sid,sub,p,o,ctx,statement,facets,q,off,rep=fact(f,sources,facetset)
                identity=[sub,p,o,ctx,statement];cid=key('claim',identity);old=c.execute('SELECT subject,predicate,object,context,statement FROM claims WHERE id=?',(cid,)).fetchone()
                if old and list(old)!=[sub,p,dumps(o),dumps(ctx),statement]:raise ValueError('Collision hash')
            except (ValueError,TypeError,KeyError,OverflowError) as e:
                self._issue(c,jid,i,e,f,result)
                if isinstance(f,dict) and isinstance(f.get('source_id'),str) and f['source_id'] in sources:bad.add(f['source_id'])
                else:bad.update(sources)
                continue
            new=self.add_claim(c,cid,sub,p,o,ctx,statement);result['new_claims']+=new;gains[sid]=gains.get(sid,0)+new
            gains[sid]=gains.get(sid,0)+c.executemany('INSERT OR IGNORE INTO claim_facets VALUES (?,?,?)',[(cid,b,k) for b,k in facets]).rowcount;eid=key('evidence',[cid,sid,off,q]);gains[sid]=gains.get(sid,0)+c.execute('INSERT OR IGNORE INTO evidence VALUES (?,?,?,?,?)',(eid,cid,sid,off,q)).rowcount;c.execute('INSERT INTO occurrences VALUES (?,?,?,?,?)',(jid,i,cid,eid,dumps(f)));result['accepted']+=1;result['repaired']+=int(rep);accepted_by_source.add(sid)
        if set(cover)-set(sources):bad.update(sources)
        for sid in sources:
            obj=cover.get(sid,{});state=obj.get('state') if isinstance(obj,dict) else None
            if state not in ('processed','incomplete','no_relevant_claim','blocked'):state='not_declared'
            if (state=='no_relevant_claim' and sid in accepted_by_source) or (state=='processed' and sid not in accepted_by_source and not c.execute('SELECT 1 FROM evidence WHERE source=? LIMIT 1',(sid,)).fetchone()):
                self._issue(c,jid,len(fs)+result['invalid'],'Couverture contradictoire',{'source_id':sid},result);state='incomplete'
            if sid in bad:state='incomplete'
            c.execute('INSERT INTO coverage VALUES (?,?,?,?)',(jid,sid,state,str(obj.get('note','')) if isinstance(obj,dict) else ''))
            for row in c.execute('SELECT candidate FROM items WHERE mission=? AND source=?',(jid,sid)).fetchall():
                cid=row[0];old=c.execute('SELECT zero_gain,last_source FROM complement_attempts WHERE candidate=?',(cid,)).fetchone();zero=(old['zero_gain'] if old and old['last_source']==sid else 0)+1 if not gains.get(sid) else 0
                c.execute('INSERT INTO complement_attempts VALUES (?,?,?) ON CONFLICT(candidate) DO UPDATE SET zero_gain=excluded.zero_gain,last_source=excluded.last_source',(cid,zero,sid))
                c.execute('UPDATE candidates SET state=?,reason=? WHERE id=?',({'processed':'ENRICHED','no_relevant_claim':'NO_RELEVANT_CLAIM'}.get(state,'PARTIAL'),'COMPLEMENT_ZERO_GAIN' if zero>=2 else None,cid))
        for sid in set(cover)-set(sources):self._issue(c,jid,len(fs)+result['invalid'],'Couverture hors scope',{'source_id':sid},result)
    def retry(self,cid,state,force=False,reason="Réexamen explicite"):
        if state not in ('PENDING','SELECTED') or type(force) is not bool or not isinstance(reason,str) or not reason.strip():raise ValueError('État cible/motif invalide')
        with self.connection() as c,tx(c):
            previous=c.execute('SELECT state,reason FROM candidates WHERE id=?',(cid,)).fetchone()
            guard=c.execute('SELECT zero_gain FROM complement_attempts WHERE candidate=?',(cid,)).fetchone()
            if guard and guard[0]>=2 and not force:raise ValueError('COMPLEMENT_ZERO_GAIN: réexamen explicite requis')
            if c.execute("UPDATE candidates SET state=?,reason=NULL WHERE id=? AND state IN ('HOLD','BLOCKED','PARTIAL') AND page NOT IN (SELECT page FROM reservations)",(state,cid)).rowcount!=1:raise ValueError('Réexamen non admissible')
            event(c,'RETRY',{'candidate':cid,'previous':dict(previous),'target':state,'reason':reason,'force':force})

    def add_claim(self,c,cid,sub,p,o,ctx,statement):
        n=c.execute('INSERT OR IGNORE INTO claims VALUES (?,?,?,?,?,?,?)',(cid,sub,p,dumps(o),dumps(ctx),statement,utc())).rowcount
        t=time_context(ctx)
        if t:c.execute('INSERT OR IGNORE INTO temporal VALUES (?,?,?,?,?,?,?)',(cid,t.get('start'),t.get('end'),t['precision'],t['calendar'],t['uncertainty'],t['original']))
        for place in ctx.get('places',[]):c.execute('INSERT OR IGNORE INTO spatial VALUES (?,?,?)',(cid,place['node_id'],place['role']))
        return n
    def suspend(self,branch,reason,park=True):
        if not isinstance(reason,str) or not reason.strip():raise ValueError('Motif obligatoire')
        with self.connection() as c,tx(c):
            c.execute('INSERT INTO suspended VALUES (?,?,?) ON CONFLICT(branch) DO UPDATE SET reason=excluded.reason',(branch,reason,utc()))
            if park:
                for j in c.execute("SELECT id,lane FROM missions WHERE branch=? AND status IN ('READY','SENT') AND lane IS NOT NULL",(branch,)).fetchall():
                    c.execute('INSERT OR IGNORE INTO parked VALUES (?,?,?)',(j['id'],j['lane'],utc()));c.execute('UPDATE missions SET lane=NULL WHERE id=?',(j['id'],))
            event(c,'SUSPEND',{'branch':branch,'reason':reason})
    def resume(self,branch):
        with self.connection() as c,tx(c):
            c.execute('DELETE FROM suspended WHERE branch=?',(branch,))
            for j in c.execute("SELECT p.mission,p.lane FROM parked p JOIN missions m ON m.id=p.mission WHERE m.branch=? AND m.status IN ('READY','SENT') ORDER BY p.created",(branch,)).fetchall():
                for l in c.execute('SELECT lane,branch FROM lanes ORDER BY lane').fetchall():
                    target=meta(c,'concentrated') if meta(c,'mode')=='CONCENTRATED' else l['branch']
                    if target==branch and not c.execute("SELECT 1 FROM missions WHERE lane=? AND status IN ('READY','SENT','PREPARING')",(l['lane'],)).fetchone():
                        c.execute('UPDATE missions SET lane=? WHERE id=?',(l['lane'],j['mission']));c.execute('DELETE FROM parked WHERE mission=?',(j['mission'],));break
            event(c,'RESUME',{'branch':branch})
    def grouped(self,ids):
        if not isinstance(ids,list) or not 1<=len(ids)<=10 or len(set(ids))!=len(ids):raise ValueError('Lot invalide')
        files={}
        with self.connection(True) as c:
            for jid in ids:
                r=c.execute('SELECT kind,status FROM missions WHERE id=?',(jid,)).fetchone()
                if not r or r['kind']!='SEL' or r['status'] not in ('READY','SENT'):raise ValueError('SEL ouverte requise')
                files[jid+'.zip']=self.pack_bytes(jid)
            files['manifest.json']=dumps({'format':'encyk.v9.batch/1','generation_id':meta(c,'generation'),'files':{k:sha(v) for k,v in files.items()}})
        return pack(files)

    def new_batch(self,expected):
        if type(expected) is not int or not 1<=expected<=100:raise ValueError('Nombre de retours attendu invalide')
        bid='batch-'+uuid.uuid4().hex
        with self.connection() as c,tx(c):c.execute('INSERT INTO return_batches VALUES (?,?,?,0)',(bid,expected,utc()))
        return {'batch_id':bid,'expected':expected}
    def batch_item(self,bid,ordinal,raw):
        if type(ordinal) is not int or not 0<len(raw)<=128*1024*1024:raise ValueError('Retour/ordinal invalide')
        h=sha(raw)
        with self.connection() as c,tx(c):
            r=c.execute('SELECT expected,sealed FROM return_batches WHERE id=?',(bid,)).fetchone()
            if not r or not 0<=ordinal<r['expected']:raise ValueError('Dépôt hors lot')
            old=c.execute('SELECT hash FROM return_batch_items WHERE batch=? AND ordinal=?',(bid,ordinal)).fetchone()
            if old and old[0]!=h:raise ValueError('BATCH_ITEM_CONFLICT')
            if r['sealed'] and not old:raise ValueError('Dépôt hors lot')
            # File is durable before the acknowledgement and DB commit.
            descriptor=self.root/'staging'/f'{bid}-{ordinal}.json'
            if descriptor.is_file():
                previous=loads(descriptor.read_bytes())['hash']
                if previous!=h and (self.root/'staging'/(previous+'.zip')).is_file():raise ValueError('BATCH_ITEM_CONFLICT')
            self.persist(descriptor,dumps({'batch_id':bid,'ordinal':ordinal,'hash':h}).encode('utf8'))
            self.persist(self.root/'staging'/(h+'.zip'),raw)
            c.execute("INSERT OR IGNORE INTO deposits VALUES (?,'RECEIVED',?,NULL,NULL)",(h,utc()));c.execute('INSERT OR IGNORE INTO return_batch_items VALUES (?,?,?,NULL)',(bid,ordinal,h))
        # Committed item is now sufficient for recovery. Cleanup is best-effort.
        try:descriptor.unlink(missing_ok=True)
        except OSError:pass
        return {'hash':h,'batch_id':bid,'ordinal':ordinal}
    def seal_batch(self,bid,allow_incomplete=False):
        if type(allow_incomplete) is not bool:raise ValueError('Confirmation de lot invalide')
        with self.connection() as c,tx(c):
            row=c.execute('SELECT expected,sealed FROM return_batches WHERE id=?',(bid,)).fetchone()
            if not row:raise ValueError('Lot inconnu')
            received=c.execute('SELECT count(*) FROM return_batch_items WHERE batch=?',(bid,)).fetchone()[0]
            if not row['sealed'] and received!=row['expected'] and not allow_incomplete:raise ValueError('BATCH_INCOMPLETE: compléter les fichiers ou confirmer la clôture partielle')
            if not row['sealed']:
                c.execute('UPDATE return_batches SET sealed=1 WHERE id=?',(bid,));event(c,'BATCH_SEALED',{'batch_id':bid,'expected':row['expected'],'received':received,'partial':received!=row['expected']})
        return self.batch_status(bid)
    def batch_status(self,bid=None):
        with self.connection(True) as c:
            c.execute('BEGIN');rows=[]
            for r in c.execute('SELECT * FROM return_batches WHERE (? IS NULL OR id=?) ORDER BY sealed ASC,created DESC,id LIMIT 30',(bid,bid)):
                items=[dict(x) for x in c.execute('SELECT i.ordinal,i.hash,d.status,d.mission FROM return_batch_items i LEFT JOIN deposits d ON d.hash=i.hash WHERE i.batch=? ORDER BY i.ordinal',(r['id'],))];terminal=sum(x['status'] in ('IMPORTED','IMPORTED_WITH_RESERVES','REFUSED') for x in items);rows.append({**dict(r),'received':len(items),'missing_ordinals':[i for i in range(r['expected']) if i not in {x['ordinal'] for x in items}],'distinct_files':len({x['hash'] for x in items}),'terminal':terminal,'all_processed':bool(r['sealed'] and terminal==r['expected']),'items':items})
            return rows
