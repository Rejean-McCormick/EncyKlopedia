"""Shared service dispatcher: HTTP and CLI use identical mutation paths."""
from pathlib import Path
from . import quality,noise,library,mesh,projections,reuse
from .admin import audit,audit_zip,backup,explorer,person,proof
from .store import tx,meta,event,utc,setmeta
from .codec import loads,pack,dumps,sha,atomic,unpack
import re

def command(e,kind,p,should_yield=None,progress=None):
    def fill():
        if progress:progress('refill')
        return e.refill(should_yield,progress=progress)
    if kind=='configure':
        r=e.configure(p['mode'],p.get('concentrated'),p.get('assignments'));r['new_jobs']=fill();return r
    if kind=='pause':e.pause();return {'active':False}
    if kind=='refill':return fill()
    if kind=='discover':
        def report(phase,**details):
            if progress:progress(phase,branch=p['branch'],**details)
        return e.discovery(p['branch'],should_yield,progress=report)
    if kind=='discovery-pause':
        if type(p['paused']) is not bool:raise ValueError('Pause invalide')
        with e.connection() as c,tx(c):
            if not c.execute('SELECT 1 FROM branches WHERE id=?',(p['branch'],)).fetchone():raise ValueError('Perspective inconnue')
            setmeta(c,'discovery_paused:'+p['branch'],'1' if p['paused'] else '0');event(c,'DISCOVERY_PAUSE',p)
        return p
    if kind=='sent':e.sent(p['mission']);return {'status':'SENT'}
    if kind=='cancel':e.cancel(p['mission'],p['reason'],p.get('confirm_sent',False));return {'new_jobs':fill()}
    if kind=='returns':return {'returns':e.drain(progress=progress),'new_jobs':fill()}
    if kind=='retry':e.retry(p['candidate'],p['state'],p.get('force',False),p.get('reason','Réexamen explicite'));return {'status':'REARMED'}
    if kind=='suspend':e.suspend(p['branch'],p['reason'],p.get('park',True));return {'status':'SUSPENDED'}
    if kind=='resume':e.resume(p['branch']);return {'new_jobs':fill()}
    if kind=='noise-simulate':return noise.simulate(e,p)
    if kind=='noise-activate':return noise.activate(e,p['simulation_id'])
    if kind=='noise-deactivate':return noise.deactivate(e,p['rule'])
    if kind=='noise-calibration':return noise.calibration_batch(e,p['branches'],p.get('discover',False))
    if kind=='noise-batch':return noise.rule_batch(e,p['action'],p['items'])
    if kind=='noise-renew':return noise.renew_ready(e,p['branch'],p.get('confirm',False),p.get('preview_hash'))
    if kind=='reuse-facet':return reuse.classify(e,p['claim'],p['proof'],p['branch'],p['concept'],p['reason'])
    if kind=='triage':return quality.triage(e,p['mission'],p['ordinal'],p['status'],p['note'])
    if kind=='repair-request':return quality.repair_pack(e,p['mission'],p['ordinals'])
    if kind=='record-maturity':return quality.record_maturity(e,p.get('branch'))
    if kind=='review':return quality.review(e,p)
    if kind=='objective':return quality.objective(e,p['branch'],p['claims_target'],p['covered_target'],p['note'])
    if kind=='demo':return quality.demo(e,p['branch'],p['criteria'],p['reviewer'],p['note'])
    if kind=='compile-library':return library.compile_library(e)
    if kind=='external-people-count':
        from .references import count_external_people
        return count_external_people(e)
    if kind=='backup':
        # No remote user-supplied path; unique sibling of registry.
        return {'path':backup(e,e.root/'backups'/('backup-'+utc().replace(':','-')))}
    raise ValueError('Commande inconnue')
COMMANDS={'external-people-count','reuse-facet','objective','discovery-pause','configure','pause','refill','discover','sent','cancel','returns','retry','suspend','resume','noise-simulate','noise-activate','noise-deactivate','noise-calibration','noise-batch','noise-renew','triage','repair-request','record-maturity','review','demo','compile-library','backup'}

def artifact(e,name):
    if not re.fullmatch(r'(?:noise|repair)-[0-9a-f]{32}',name):raise ValueError('Artefact invalide')
    p=e.root/('repairs' if name.startswith('repair-') else 'exports')/(name+'.zip')
    raw=p.read_bytes()
    # verify original per-file manifest for exchange artifacts.
    fs=unpack(raw);m=loads(fs['repair.json' if name.startswith('repair-') else 'manifest.json']);expected=m['files'];manifest_name='repair.json' if name.startswith('repair-') else 'manifest.json'
    if set(fs)!=set(expected)|{manifest_name} or any(sha(fs[k])!=v for k,v in expected.items()):raise ValueError('Artefact altéré')
    if name.startswith('repair-') and sha(dumps({k:v for k,v in m.items() if k!='manifest_sha256'}))!=m['manifest_sha256']:raise ValueError('Manifeste réparation altéré')
    return raw

def read(e,kind,p):
    if kind=='library-search':return library.search(e,p.get('q',''),int(p.get('limit',100)))
    if kind=='reuse':return reuse.inspect(e,p['source'],int(p.get('limit',100)),p.get('after',''))
    if kind=='proof':return proof(e,p['id'])
    if kind=='objective-status':return quality.objective_status(e,p['branch'])
    if kind=='timeline':return mesh.timeline(e,p['id'])
    if kind=='geography':return mesh.geography(e,p['id'])
    if kind=='reference':return mesh.full_reference(e,p['qid'])
    if kind=='issues':return quality.issues(e,p.get('mission'),p.get('branch'),int(p.get('offset',0)),int(p.get('limit',100)))
    if kind=='maturity':return quality.maturity(e,p.get('branch'))
    if kind=='rendement':return quality.rendimento(e,p['mission'])
    if kind=='reviews':
        with e.connection(True) as c:
            rows=[]
            for r in c.execute('SELECT * FROM reviews WHERE (? IS NULL OR scope=?) ORDER BY created DESC LIMIT 100',(p.get('branch'),p.get('branch'))):
                d=dict(r);d['status']=quality.review_status(c,d);rows.append(d)
            return rows
    if kind=='demos':
        with e.connection(True) as c:
            rows=[]
            for r in c.execute('SELECT * FROM demos ORDER BY branch'):
                d=dict(r);d['status']='OBSOLETE' if quality.material_hash(c,d['branch'])!=d['material_hash'] else 'REVIEWED' if all(loads(d['payload'])['criteria'].values()) else 'INCOMPLETE';rows.append(d)
            return rows
    if kind=='return-batches':return e.batch_status(p.get('id'))
    if kind=='batches':
        with e.connection(True) as c:return [dict(x) for x in c.execute('SELECT * FROM batches ORDER BY created DESC LIMIT 100')]
    if kind=='missions':
        with e.connection(True) as c:return [dict(x) for x in c.execute('SELECT id,branch,lane,kind,status,created,reason FROM missions ORDER BY created DESC LIMIT 200')]
    if kind=='stock':
        with e.connection(True) as c:
            b=p['branch'];c.execute('BEGIN')
            if not c.execute('SELECT 1 FROM branches WHERE id=?',(b,)).fetchone():raise ValueError('Perspective inconnue')
            states=dict(c.execute('SELECT state,count(*) FROM candidates WHERE branch=? GROUP BY state',(b,)))
            admissible=dict(c.execute("SELECT state,count(*) FROM candidates a WHERE branch=? AND state IN ('PENDING','SELECTED') AND NOT EXISTS(SELECT 1 FROM reservations r WHERE r.page=a.page) GROUP BY state",(b,)))
            reserved={k:states.get(k,0)-admissible.get(k,0) for k in ('PENDING','SELECTED')}
            return {'branch':b,'stock':states,'admissible':admissible,'reserved':reserved,'blocked_reasons':dict(c.execute("SELECT coalesce(reason,'N/D'),count(*) FROM candidates WHERE branch=? AND state='BLOCKED' GROUP BY reason",(b,))),'all_concepts':True,'discovery_paused':meta(c,'discovery_paused:'+b)=='1','cursors':[dict(x) for x in c.execute('SELECT route,cursor,done FROM cursors WHERE branch=? ORDER BY route LIMIT 200',(b,))]}
    raise ValueError('Lecture inconnue')
READS={'reuse','library-search','proof','objective-status','return-batches','timeline','geography','reference','issues','maturity','rendement','reviews','demos','batches','missions','stock'}
