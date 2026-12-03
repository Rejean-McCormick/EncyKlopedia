"""Exact, typed, reversible route-level screening; no semantic guessing."""
import re
from contextlib import closing
from .store import ro,tx,event,utc,meta
from .codec import dumps,loads,key,sha

def normalize(c,spec):
    if not isinstance(spec,dict):raise ValueError('Règle non objet')
    required={'branch','concept','origin','anchor','path','p31','reason','witnesses'}
    if not required<=set(spec) or set(spec)-required-{'include_subclasses'}:raise ValueError('Champs exacts requis : '+', '.join(sorted(required)))
    b=spec['branch'];co=spec['concept']
    if not c.execute('SELECT 1 FROM facets WHERE branch=? AND concept=?',(b,co)).fetchone():raise ValueError('Concept hors branche')
    if any(not isinstance(spec[k],str) for k in ('origin','anchor','path','reason')) or not spec['origin'] or not spec['reason'].strip():raise ValueError('Route/motif invalide')
    types=spec['p31'];w=spec['witnesses']
    if not isinstance(types,list) or not types or any(not isinstance(t,str) or not re.fullmatch(r'Q[1-9][0-9]*',t) for t in types):raise ValueError('P31 exact requis')
    if not isinstance(w,list) or len(set(w))<3 or any(not isinstance(x,str) for x in w):raise ValueError('Trois témoins distincts minimum')
    if type(spec.get('include_subclasses',False)) is not bool:raise ValueError('include_subclasses booléen requis')
    return {**spec,'p31':sorted(set(types)),'witnesses':sorted(set(w))}
def types_for(wd,qid,cache):
    if not qid or not re.fullmatch(r'Q[1-9][0-9]*',qid):return set()
    if qid not in cache:cache[qid]={'Q'+str(r[0]) for r in wd.execute('SELECT target_id FROM entity_edge WHERE subject_id=? AND property_id=31',(int(qid[1:]),))}
    return cache[qid]
def match(s,r,types,wd=None,cache=None):
    if not all(r[k]==s[k] for k in ('concept','origin','anchor','path')) or not types:return False
    targets=set(s['p31'])
    if types<=targets:return True
    if not s.get('include_subclasses') or wd is None:return False
    def qualifies(t):
        k=(t,tuple(sorted(targets)))
        if k in cache:return cache[k]
        seen=set();todo=[t]
        while todo and len(seen)<1000:
            q=todo.pop()
            if q in targets:cache[k]=True;return True
            if q in seen:continue
            seen.add(q);todo.extend('Q'+str(x[0]) for x in wd.execute('SELECT target_id FROM entity_edge WHERE subject_id=? AND property_id=279',(int(q[1:]),)) if 'Q'+str(x[0]) not in seen)
        cache[k]=False;return False
    return all(qualifies(t) for t in types)
def calculate(c,wd,b,extra=None,exclude=None):
    specs=[loads(r['spec']) for r in c.execute('SELECT id,spec FROM noise_rules WHERE branch=? AND active=1',(b,)) if r['id']!=exclude]
    if extra:specs.append(extra)
    cache={};ancestry={};filtered=[];restored=[];protected=0;witness=set();finger=[]
    for cand in c.execute("SELECT * FROM candidates WHERE branch=? ORDER BY id",(b,)):
        if cand['state'] not in ('PENDING','NOISE_FILTERED') or c.execute('SELECT 1 FROM reservations WHERE page=?',(cand['page'],)).fetchone():protected+=1;continue
        rs=c.execute('SELECT concept,origin,anchor,path FROM routes WHERE candidate=? ORDER BY concept,origin,anchor,path',(cand['id'],)).fetchall()
        t=types_for(wd,cand['qid'],cache)
        if extra and any(match(extra,r,t,wd,ancestry) for r in rs):witness.add(cand['id'])
        blocked=bool(rs) and all(any(match(s,r,t,wd,ancestry) for s in specs) for r in rs)
        if blocked and cand['state']=='PENDING':filtered.append(cand['id'])
        elif not blocked and cand['state']=='NOISE_FILTERED':restored.append(cand['id'])
        finger.append([cand['id'],cand['state'],[list(x) for x in rs],sorted(t)])
    signature=sha(dumps([specs,finger,meta(c,'source_epoch'),sorted((str(k),v) for k,v in ancestry.items())]))
    return {'filtered':filtered,'restored':restored,'protected':protected,'witnesses_valid':sorted(witness),'digest':signature}
def with_wd(path):
    c=ro(path)
    try:
        if str(dict(c.execute('SELECT key,value FROM meta')).get('complete')).lower() not in ('1','true'):raise ValueError('Wikidata incomplet')
        return c
    except BaseException:c.close();raise

def simulate(engine,spec):
    with engine.connection() as c,closing(with_wd(engine.config['wikidata'])) as wd,tx(c):
        s=normalize(c,spec);r=calculate(c,wd,s['branch'],s)
        if not set(s['witnesses'])<=set(r['witnesses_valid']):raise ValueError('Témoins non confirmés dans le stock admissible')
        sid=key('simulation',[s,r['digest']]);c.execute('INSERT OR IGNORE INTO noise_simulations VALUES (?,?,?,?,?,?)',(sid,s['branch'],dumps(s),r['digest'],dumps(r),utc()));return {'simulation_id':sid,'new_filtered':len(r['filtered']),'restored':len(r['restored']),'protected':r['protected']}
def apply_result(c,r):
    c.executemany("UPDATE candidates SET state='NOISE_FILTERED',reason='NOISE_TYPED_ROUTE' WHERE id=? AND state='PENDING'",[(x,) for x in r['filtered']]);c.executemany("UPDATE candidates SET state='PENDING',reason=NULL WHERE id=? AND state='NOISE_FILTERED'",[(x,) for x in r['restored']])
def activate(engine,sid):
    with engine.connection() as c,closing(with_wd(engine.config['wikidata'])) as wd,tx(c):
        row=c.execute('SELECT * FROM noise_simulations WHERE id=?',(sid,)).fetchone()
        if not row:raise ValueError('Simulation inconnue')
        s=loads(row['spec']);r=calculate(c,wd,s['branch'],s)
        if r['digest']!=row['digest']:raise ValueError('SIMULATION_STALE')
        rid=key('noise',s);c.execute('INSERT INTO noise_rules VALUES (?,?,?,1,?) ON CONFLICT(id) DO UPDATE SET active=1',(rid,s['branch'],dumps(s),utc()));apply_result(c,r);event(c,'NOISE_ACTIVATED',{'rule':rid,'filtered':len(r['filtered'])});return {'rule':rid,'filtered':len(r['filtered']),'restored':len(r['restored'])}
def deactivate(engine,rid):
    with engine.connection() as c,closing(with_wd(engine.config['wikidata'])) as wd,tx(c):
        row=c.execute('SELECT branch FROM noise_rules WHERE id=? AND active=1',(rid,)).fetchone()
        if not row:raise ValueError('Règle inactive ou inconnue')
        r=calculate(c,wd,row[0],exclude=rid);c.execute('UPDATE noise_rules SET active=0 WHERE id=?',(rid,));apply_result(c,r);event(c,'NOISE_DISABLED',{'rule':rid,'restored':len(r['restored'])});return {'rule':rid,'restored':len(r['restored'])}
def screen(c,wd,branch):
    if not c.execute('SELECT 1 FROM noise_rules WHERE branch=? AND active=1',(branch,)).fetchone():return
    with tx(c):apply_result(c,calculate(c,wd,branch))
def inventory(engine,b):
    with engine.connection(True) as c:
        return {'format':'encyk.v9.noise-inventory/1','branch':b,'rules':[dict(x) for x in c.execute('SELECT * FROM noise_rules WHERE branch=?',(b,))],'candidates':[dict(x) for x in c.execute('SELECT c.id,c.title,c.qid,c.state,r.concept,r.origin,r.anchor,r.path FROM candidates c JOIN routes r ON r.candidate=c.id WHERE c.branch=? ORDER BY c.id LIMIT 5000',(b,))],'limit':5000,'canonical_admissions':0,'publication_authorized':False}


def calibration_batch(engine,branches,discover=False):
    from .codec import pack,atomic
    import uuid
    if not isinstance(branches,list) or not 1<=len(branches)<=10 or len(set(branches))!=len(branches):raise ValueError('1 à 10 perspectives distinctes')
    bid='noise-'+uuid.uuid4().hex;result=[];files={}
    for b in branches:
        try:
            with engine.connection(True) as c:
                if not c.execute('SELECT 1 FROM branches WHERE id=?',(b,)).fetchone():raise ValueError('Perspective inconnue')
            d=engine.discovery(b) if discover else None;data=inventory(engine,b)
            with engine.connection(True) as c:
                data['generation_id']=meta(c,'generation');data['source_epoch']=meta(c,'source_epoch');data['sel_learning']=[dict(x) for x in c.execute('SELECT d.decision,d.reason,count(*) n FROM route_decisions d JOIN candidates c ON c.id=d.candidate WHERE c.branch=? GROUP BY d.decision,d.reason ORDER BY n DESC',(b,))]
                data['stock']=dict(c.execute('SELECT state,count(*) FROM candidates WHERE branch=? GROUP BY state',(b,)))
            files[b+'.json']=dumps(data);result.append({'branch':b,'status':'DONE','discovery':d})
        except Exception as e:result.append({'branch':b,'status':'ERROR','message':str(e)})
    files['manifest.json']=dumps({'format':'encyk.v9.noise-calibration/1','batch_id':bid,'results':result,'files':{k:sha(v) for k,v in files.items()}});engine.persist(engine.root/'exports'/(bid+'.zip'),pack(files))
    with engine.connection() as c,tx(c):c.execute('INSERT INTO batches VALUES (?,?,?,?)',(bid,'NOISE',utc(),dumps(result)))
    return {'batch_id':bid,'results':result}

def rule_batch(engine,action,items):
    import uuid
    if action not in ('simulate','activate','deactivate') or not isinstance(items,list) or not 1<=len(items)<=10:raise ValueError('Lot NOISE invalide')
    result=[];fn={'simulate':simulate,'activate':activate,'deactivate':deactivate}[action]
    for item in items:
        try:result.append({'status':'DONE','result':fn(engine,item)})
        except Exception as e:result.append({'status':'ERROR','message':str(e)})
    bid='noise-'+uuid.uuid4().hex
    with engine.connection() as c,tx(c):c.execute('INSERT INTO batches VALUES (?,?,?,?)',(bid,'NOISE_'+action.upper(),utc(),dumps(result)))
    return {'batch_id':bid,'results':result}

def renew_ready(engine,branch,confirm=False,preview_hash=None):
    with engine.connection() as c,tx(c):
        ready=[dict(r) for r in c.execute("SELECT id,pack_hash FROM missions WHERE branch=? AND status='READY' AND kind='SEL' ORDER BY id",(branch,))];sent=c.execute("SELECT count(*) FROM missions WHERE branch=? AND status='SENT'",(branch,)).fetchone()[0];signature=sha(dumps([branch,ready,sent,[list(x) for x in c.execute('SELECT id,active FROM noise_rules WHERE branch=? ORDER BY id',(branch,))]]))
        if not confirm:return {'ready':ready,'sent_preserved':sent,'preview_hash':signature}
        if signature!=preview_hash:raise ValueError('SIMULATION_STALE')
        for r in ready:engine._cancel(c,r['id'],'Renouvellement NOISE explicite')
    return {'cancelled':[r['id'] for r in ready],'sent_preserved':sent,'new_jobs':engine.refill()}
