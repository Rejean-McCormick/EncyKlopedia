"""Native quality workflows, isolated from the ordinary acquisition queue."""
import csv,io,uuid,re
from .store import tx,meta,event,utc,setmeta
from .codec import dumps,loads,key,sha,pack,unpack
from .validation import fact

def material_hash(c,branch):
    rows=c.execute('SELECT cf.claim,cf.concept,e.id FROM claim_facets cf LEFT JOIN evidence e ON e.claim=cf.claim WHERE cf.branch=? ORDER BY cf.claim,cf.concept,e.id',(branch,))
    import hashlib
    h=hashlib.sha256()
    for r in rows:h.update((dumps(list(r))+'\n').encode())
    return h.hexdigest()

def issues(engine,mission=None,branch=None,offset=0,limit=100):
    if not 0<=offset or not 1<=limit<=500:raise ValueError('Pagination')
    with engine.connection(True) as c:
        return [dict(x) for x in c.execute('''SELECT i.*,m.branch,coalesce(r.status,'OPEN') status,r.note,r.claim,r.updated,rec.raw_hash FROM issues i JOIN missions m ON m.id=i.mission LEFT JOIN issue_resolution r ON r.mission=i.mission AND r.ordinal=i.ordinal LEFT JOIN receipts rec ON rec.mission=i.mission WHERE (? IS NULL OR i.mission=?) AND (? IS NULL OR m.branch=?) ORDER BY i.mission,i.ordinal LIMIT ? OFFSET ?''',(mission,mission,branch,branch,limit,offset))]

def triage(engine,mission,ordinal,status,note):
    if status not in ('OPEN','REVIEWED','DEFERRED','NON_REPAIRABLE') or not isinstance(note,str) or not note.strip():raise ValueError('Triage invalide')
    with engine.connection() as c,tx(c):
        if not c.execute('SELECT 1 FROM issues WHERE mission=? AND ordinal=?',(mission,ordinal)).fetchone():raise ValueError('Incident inconnu')
        if c.execute("SELECT 1 FROM issue_resolution WHERE mission=? AND ordinal=? AND status='RESOLVED'",(mission,ordinal)).fetchone():raise ValueError('Incident résolu')
        c.execute('INSERT INTO issue_resolution VALUES (?,?,?,?,NULL,?) ON CONFLICT(mission,ordinal) DO UPDATE SET status=excluded.status,note=excluded.note,updated=excluded.updated',(mission,ordinal,status,note,utc()))
    return {'status':status}

def repair_pack(engine,mission,ordinals):
    if not isinstance(ordinals,list) or not ordinals or len(set(ordinals))!=len(ordinals) or any(type(x) is not int for x in ordinals):raise ValueError('Issues invalides')
    original=unpack(engine.pack_bytes(mission));m=loads(original['manifest.json']);rid='repair-'+uuid.uuid4().hex
    with engine.connection() as c,tx(c):
        rec=c.execute('SELECT raw_hash FROM receipts WHERE mission=?',(mission,)).fetchone()
        if not rec or m['kind']!='ENR':raise ValueError('Reçu ENR requis')
        scope={s['source_id']:s for s in m['source_scope']};selected=[];files={}
        for i in ordinals:
            row=c.execute('SELECT * FROM issues WHERE mission=? AND ordinal=?',(mission,i)).fetchone()
            if not row or c.execute("SELECT 1 FROM issue_resolution WHERE mission=? AND ordinal=? AND status IN ('RESOLVED','NON_REPAIRABLE','REPAIR_REQUESTED')",(mission,i)).fetchone():raise ValueError('Issue non admissible')
            f=loads(row['payload']);sid=f.get('source_id') if isinstance(f,dict) else None
            if not isinstance(f,dict) or not {'subject_id','predicate','object','statement','quote'}<=set(f) or sid not in scope:raise ValueError('Issue sans fait et source réparables')
            s=scope[sid];files[s['file']]=original[s['file']];selected.append({'ordinal':i,'source_id':sid,'code':row['code'],'payload':f});c.execute("INSERT INTO issue_resolution VALUES (?,?,'REPAIR_REQUESTED',?,NULL,?) ON CONFLICT(mission,ordinal) DO UPDATE SET status='REPAIR_REQUESTED',note=excluded.note,updated=excluded.updated",(mission,i,rid,utc()))
        for n,v in original.items():
            if n.startswith('encyk_v9/') or n=='concepts.json':files[n]=v
        files['INSTRUCTIONS.md']='Corrige uniquement les issues listées dans repair.json, sans changer leur source ni inventer une preuve. Construis data.json avec corrections: [{ordinal, fact}]. SDK : python -m encyk_v9.sdk build REPAIR.zip --data data.json --out REPAIR_RETURN.zip. Retourne uniquement le ZIP.'
        spec={'format':'encyk.v9.repair-pack/1','generation_id':meta(c,'generation'),'request_id':rid,'mission_id':mission,'original_return_hash':rec[0],'original_manifest_sha256':m['manifest_sha256'],'issues':selected,'source_scope':[scope[s] for s in sorted({x['source_id'] for x in selected})],'facets':m['facets'],'files':{n:sha(v) for n,v in files.items()}}
        h=sha(dumps(spec));spec['manifest_sha256']=h;files['repair.json']=dumps(spec);raw=pack(files)
        from .codec import atomic
        engine.persist(engine.root/'repairs'/(rid+'.zip'),raw)
        c.execute('INSERT INTO repair_requests VALUES (?,?,?,?,NULL,NULL)',(rid,mission,dumps(spec),h));event(c,'REPAIR_REQUEST',{'id':rid,'issues':ordinals})
    return {'request_id':rid,'sha256':sha(raw)}

def repair_import(engine,raw):
    files=unpack(raw)
    if set(files)!={'repair-return.json'}:raise ValueError('Contrat de réparation')
    d=loads(files['repair-return.json']);h=sha(dumps(d))
    if d.get('format')!='encyk.v9.repair/1' or type(d.get('canonical_admissions')) is not int or d['canonical_admissions']!=0 or d.get('publication_authorized') is not False:raise ValueError('Autorité')
    with engine.connection() as c,tx(c):
        r=c.execute('SELECT * FROM repair_requests WHERE id=?',(d.get('request_id'),)).fetchone()
        if not r or d.get('generation_id')!=meta(c,'generation') or d.get('manifest_sha256')!=r['hash']:raise ValueError('Périmètre réparation')
        if r['result']:
            if r['return_hash']!=h:raise ValueError('REPAIR_CONFLICT')
            return loads(r['result'])
        spec=loads(r['spec']);jid=r['mission'];allowed={x['ordinal']:x['source_id'] for x in spec['issues']};sources={}
        if d.get('original_return_hash')!=spec['original_return_hash']:raise ValueError('Reçu original différent')
        for s in spec['source_scope']:
            body=c.execute('SELECT body FROM sources WHERE id=?',(s['source_id'],)).fetchone()[0]
            if sha(body)!=s['sha256']:raise ValueError('Source altérée')
            sources[s['source_id']]={'body':body,'nodes':{x['id'] for x in s['nodes']}}
        seen=set();result={'request_id':r['id'],'accepted':0,'remaining':len(allowed),'canonical_admissions':0,'publication_authorized':False}
        corrections=d.get('corrections')
        if not isinstance(corrections,list):raise ValueError('Corrections invalides')
        ordinal=c.execute('SELECT coalesce(max(ordinal),-1)+1 FROM occurrences WHERE mission=?',(jid,)).fetchone()[0]
        for item in corrections:
            i=item['ordinal'];f=item['fact']
            if i not in allowed or i in seen or f.get('source_id')!=allowed[i]:raise ValueError('Correction hors issue')
            if c.execute("SELECT 1 FROM issue_resolution WHERE mission=? AND ordinal=? AND status='RESOLVED'",(jid,i)).fetchone():raise ValueError('Issue déjà résolue')
            seen.add(i);sid,sub,p,o,ctx,statement,facets,q,off,rep=fact(f,sources,{tuple(x) for x in spec['facets']});cid=key('claim',[sub,p,o,ctx,statement]);engine.add_claim(c,cid,sub,p,o,ctx,statement);eid=key('evidence',[cid,sid,off,q]);c.execute('INSERT OR IGNORE INTO evidence VALUES (?,?,?,?,?)',(eid,cid,sid,off,q));c.executemany('INSERT OR IGNORE INTO claim_facets VALUES (?,?,?)',[(cid,b,k) for b,k in facets]);c.execute('INSERT INTO occurrences VALUES (?,?,?,?,?)',(jid,ordinal,cid,eid,dumps({'repair_request':r['id'],'issue':i,'fact':f})));ordinal+=1;c.execute("UPDATE issue_resolution SET status='RESOLVED',claim=?,updated=? WHERE mission=? AND ordinal=?",(cid,utc(),jid,i));result['accepted']+=1
        for i in set(allowed)-seen:c.execute("UPDATE issue_resolution SET status='OPEN',updated=? WHERE mission=? AND ordinal=? AND status='REPAIR_REQUESTED'",(utc(),jid,i))
        result['remaining']-=result['accepted'];c.execute('UPDATE repair_requests SET result=?,return_hash=? WHERE id=?',(dumps(result),h,r['id']));event(c,'REPAIR_IMPORT',result);return result

def section_ranges(body):
    headings=list(re.finditer(r'^(={2,6})[ \t]*(.*?)[ \t]*\1[ \t]*$',body,re.M))
    starts=([0] if not headings or headings[0].start()>0 else [])+[m.start() for m in headings]
    return [(a,b) for a,b in zip(starts,starts[1:]+[len(body)]) if b>a]

def rendimento(engine,mission,connection=None):
    from contextlib import nullcontext
    from bisect import bisect_right
    with (nullcontext(connection) if connection is not None else engine.connection(True)) as c:
        if connection is None:c.execute('BEGIN')
        m=c.execute('SELECT manifest,kind FROM missions WHERE id=?',(mission,)).fetchone()
        if not m or not m['manifest'] or m['kind']!='ENR':raise ValueError('Mission ENR inconnue')
        scope=loads(m['manifest'])['source_scope'];out=[]
        fs=unpack(engine.pack_bytes(mission));prior=loads(fs.get('prior_claims.json',b'{"sources":{}}'))['sources']
        for s in scope:
            body=c.execute('SELECT body FROM sources WHERE id=?',(s['source_id'],)).fetchone()[0]
            if sha(body)!=s['sha256']:raise ValueError('Source altérée')
            ranges=section_ranges(body);starts=[a for a,b in ranges]
            def locate(offsets):return {bisect_right(starts,off)-1 for off in offsets if 0<=off<len(body) and starts}
            offsets=[r[0] for r in c.execute('SELECT DISTINCT e.offset FROM evidence e JOIN occurrences o ON o.evidence=e.id WHERE o.mission=? AND e.source=?',(mission,s['source_id']))]
            current=locate(offsets);before=locate([r['offset'] for r in prior.get(s['source_id'],[]) if type(r.get('offset')) is int and isinstance(r.get('quote'),str) and body[r['offset']:r['offset']+len(r['quote'])]==r['quote']]);combined=current|before
            state=c.execute('SELECT state FROM coverage WHERE mission=? AND source=?',(mission,s['source_id'])).fetchone()
            out.append({'source_id':s['source_id'],'words':s['words'],'sections':len(ranges),'sections_cited':len(current),'sections_previously_cited':len(before),'sections_cited_either':len(combined),'coverage':state[0] if state else 'not_declared','uncited_large_sections':sum(len(body[a:b].split())>=250 and i not in combined for i,(a,b) in enumerate(ranges)),'prior_context_limit':5000})
        distinct=c.execute('SELECT count(DISTINCT claim) FROM occurrences WHERE mission=?',(mission,)).fetchone()[0]
        object_types=dict(c.execute("SELECT json_extract(a.object,'$.type'),count(DISTINCT a.id) FROM occurrences o JOIN claims a ON a.id=o.claim WHERE o.mission=? GROUP BY 1",(mission,)))
        words=sum(s['words'] for s in out)
        return {'mission':mission,'sources':out,'source_words':words,'distinct_claims':distinct,'claims_per_1000_words':1000*distinct/words if words else None,'object_types':object_types,'issues':c.execute('SELECT count(*) FROM issues WHERE mission=?',(mission,)).fetchone()[0],'interpretation':'Signaux documentaires, pas une preuve de lecture exhaustive'}

def counter_material(c,mission):
    row=c.execute("SELECT branch,pack_hash,status FROM missions WHERE id=? AND kind='ENR'",(mission,)).fetchone()
    if not row or not row['pack_hash'] or row['status'] not in ('IMPORTED','IMPORTED_WITH_RESERVES'):raise ValueError('ENR importée requise')
    data={'format':'encyk.v9.review-material/1','generation_id':meta(c,'generation'),'mission_id':mission,'branch':row['branch'],'pack_sha256':row['pack_hash'],'occurrences':[dict(r) for r in c.execute('SELECT * FROM occurrences WHERE mission=? ORDER BY ordinal',(mission,))],'coverage':[dict(r) for r in c.execute('SELECT * FROM coverage WHERE mission=? ORDER BY source',(mission,))]}
    data['material_hash']=sha(dumps(data));return data

def counter_pack(engine,mission):
    raw=engine.pack_bytes(mission)
    with engine.connection(True) as c:
        c.execute('BEGIN');data=counter_material(c,mission)
        if sha(raw)!=data['pack_sha256']:raise ValueError('Corpus altéré')
        return pack({'material.json':dumps(data),'mission.zip':raw,'rendement.json':dumps(rendimento(engine,mission,c)),'INSTRUCTIONS.md':'Contre-analyse indépendante. Compare les assertions et leur provenance au corpus épinglé. Rends un JSON en format encyk.v9.counter-report/1, avec generation_id, mission_id, branch, pack_sha256, material_hash, author, method, limits, observations (liste), canonical_admissions: 0, publication_authorized: false. Ne corrige pas le patrimoine. Les observations sont des suggestions, pas des preuves.'})

def counter_review(engine,data):
    required=('generation_id','mission_id','branch','pack_sha256','material_hash','author','method','limits')
    if not isinstance(data,dict) or data.get('format')!='encyk.v9.counter-report/1' or any(not isinstance(data.get(k),str) or not data[k].strip() for k in required) or not isinstance(data.get('observations'),list) or type(data.get('canonical_admissions')) is not int or data['canonical_admissions']!=0 or data.get('publication_authorized') is not False:raise ValueError('Contre-analyse invalide')
    with engine.connection() as c,tx(c):
        current=counter_material(c,data['mission_id']);rid=key('counter-review',data)
        if any(data[k]!=current[k] for k in ('generation_id','branch','pack_sha256')):raise ValueError('Corpus ou périmètre divergent')
        already=c.execute('SELECT 1 FROM reviews WHERE id=?',(rid,)).fetchone()
        if data['material_hash']!=current['material_hash'] and not already:raise ValueError('Matériau différent : réexporter la contre-analyse')
        c.execute('INSERT OR IGNORE INTO reviews VALUES (?,?,?,?,?)',(rid,data['branch'],data['material_hash'],dumps(data),utc()))
        return {'id':rid,'status':'CURRENT' if data['material_hash']==current['material_hash'] else 'OBSOLETE','publication_authorized':False}

def review_status(c,row):
    data=loads(row['payload'])
    if data.get('format')=='encyk.v9.counter-report/1':
        h=counter_material(c,data['mission_id'])['material_hash']
    else:h=material_hash(c,row['scope'])
    return 'CURRENT' if h==row['material_hash'] else 'OBSOLETE'


def maturity(engine,branch=None,connection=None):
    from contextlib import nullcontext
    def proxy(n,d,method):return {'numerator':n,'denominator':d,'value':100*n/d if d else None,'method':method,'status':'PROXY' if d else 'N/D'}
    with (nullcontext(connection) if connection is not None else engine.connection(True)) as c:
        if connection is None:c.execute('BEGIN')
        if branch is not None and not c.execute('SELECT 1 FROM branches WHERE id=?',(branch,)).fetchone():raise ValueError('Perspective inconnue')
        out=[]
        for b in c.execute('SELECT id,title FROM branches WHERE (? IS NULL OR id=?) ORDER BY id',(branch,branch)):
            bid=b[0];total=c.execute('SELECT count(*) FROM facets WHERE branch=?',(bid,)).fetchone()[0];covered=c.execute('SELECT count(DISTINCT f.concept) FROM claim_facets f WHERE f.branch=? AND EXISTS(SELECT 1 FROM evidence e WHERE e.claim=f.claim)',(bid,)).fetchone()[0];n=c.execute('SELECT count(DISTINCT claim) FROM claim_facets WHERE branch=?',(bid,)).fetchone()[0];proved=c.execute('SELECT count(DISTINCT f.claim) FROM claim_facets f WHERE f.branch=? AND EXISTS(SELECT 1 FROM evidence e WHERE e.claim=f.claim)',(bid,)).fetchone()[0];stock=dict(c.execute('SELECT state,count(*) FROM candidates WHERE branch=? GROUP BY state',(bid,)));used=stock.get('ENRICHED',0)+stock.get('PARTIAL',0)+stock.get('NO_RELEVANT_CLAIM',0);div=c.execute('SELECT count(*) FROM (SELECT f.concept FROM claim_facets f JOIN evidence e ON e.claim=f.claim WHERE f.branch=? GROUP BY f.concept HAVING count(DISTINCT e.source)>=2)',(bid,)).fetchone()[0];valid=c.execute('SELECT count(*) FROM occurrences o JOIN missions m ON m.id=o.mission WHERE m.branch=?',(bid,)).fetchone()[0];invalid=c.execute('SELECT count(*) FROM issues i JOIN missions m ON m.id=i.mission WHERE m.branch=? AND m.kind=\'ENR\'',(bid,)).fetchone()[0]
            signals=c.execute("""WITH scoped AS (SELECT DISTINCT a.id,a.subject,a.predicate,a.object,a.context FROM claim_facets f JOIN claims a ON a.id=f.claim WHERE f.branch=?) SELECT count(*) FROM (SELECT subject,predicate,context FROM scoped WHERE json_extract(object,'$.type')='boolean' GROUP BY subject,predicate,context HAVING count(DISTINCT json_extract(object,'$.value'))>1)""",(bid,)).fetchone()[0]
            metrics=c.execute('SELECT count(DISTINCT a.predicate),count(DISTINCT e.source),count(DISTINCT a.subject) FROM claim_facets f JOIN claims a ON a.id=f.claim LEFT JOIN evidence e ON e.claim=a.id WHERE f.branch=?',(bid,)).fetchone()
            h=material_hash(c,bid);reviews=[{'id':r['id'],'created':r['created'],'status':review_status(c,r)} for r in c.execute('SELECT * FROM reviews WHERE scope=? ORDER BY created DESC LIMIT 100',(bid,))]
            out.append({'signals':{'opposite_boolean_groups':signals,'distinct_predicates':metrics[0],'distinct_sources':metrics[1],'distinct_subjects':metrics[2],'interpretation':'Signaux de revue seulement, pas une contradiction établie'},'reviews':reviews,'branch':bid,'title':b[1],'method':'v9-proxy/1','utc':utc(),'axes':{'coverage':proxy(covered,total,'concepts couverts'),'depth':proxy(used,used+stock.get('SELECTED',0),'stock sélectionné exploité'),'reliability':proxy(valid,valid+invalid,'conformité technique des items'),'diversity':proxy(div,total,'concepts avec deux sources ou plus'),'coherence':proxy(0,0,'cohérence non mesurée sans revue'),'traceability':proxy(proved,n,'assertions avec preuve enregistrée')},'stock':stock,'claims':n,'material_hash':h})
        return out

def record_maturity(engine,branch=None):
    rows=maturity(engine,branch)
    with engine.connection() as c,tx(c):
        for r in rows:c.execute('INSERT OR IGNORE INTO maturity_history VALUES (?,?,?,?)',(r['utc'][:10],r['branch'],r['method'],dumps(r)))
    return rows

def history_csv(engine):
    f=io.StringIO();w=csv.writer(f);w.writerow(['day','branch','method','axis','numerator','denominator','value'])
    with engine.connection(True) as c:
        for r in c.execute('SELECT * FROM maturity_history ORDER BY day,branch,method'):
            for k,a in loads(r['report'])['axes'].items():w.writerow([r['day'],r['branch'],r['method'],k,a['numerator'],a['denominator'],a['value']])
    return f.getvalue()

def review(engine,data):
    if data.get('format')=='encyk.v9.counter-report/1':return counter_review(engine,data)
    if data.get('format')!='encyk.v9.review/1' or any(not isinstance(data.get(k),str) or not data[k].strip() for k in ('author','method','limits','branch','material_hash')):raise ValueError('Revue invalide')
    with engine.connection() as c,tx(c):
        if data.get('generation_id')!=meta(c,'generation') or not c.execute('SELECT 1 FROM branches WHERE id=?',(data['branch'],)).fetchone():raise ValueError('Scope revue')
        rid=key('review',data);c.execute('INSERT OR IGNORE INTO reviews VALUES (?,?,?,?,?)',(rid,data['branch'],data['material_hash'],dumps(data),utc()));return {'id':rid,'status':'CURRENT' if material_hash(c,data['branch'])==data['material_hash'] else 'OBSOLETE'}

def demo(engine,branch,criteria,reviewer,note):
    if set(criteria)!= {'parcours','preuves','transparence','technique'} or any(type(v) is not bool for v in criteria.values()) or not reviewer.strip() or not note.strip():raise ValueError('Revue démo incomplète')
    with engine.connection() as c,tx(c):
        h=material_hash(c,branch);d={'criteria':criteria,'reviewer':reviewer,'note':note};c.execute('INSERT INTO demos VALUES (?,?,?,?) ON CONFLICT(branch) DO UPDATE SET material_hash=excluded.material_hash,payload=excluded.payload,created=excluded.created',(branch,h,dumps(d),utc()));return {'branch':branch,'material_hash':h,'status':'REVIEWED' if all(criteria.values()) else 'INCOMPLETE','publication_authorized':False}


def objective(engine,branch,claims_target,covered_target,note):
    if type(claims_target) is not int or claims_target<0 or type(covered_target) is not int or covered_target<0 or not isinstance(note,str) or not note.strip():raise ValueError('Objectif invalide')
    with engine.connection() as c,tx(c):
        total=c.execute('SELECT count(*) FROM facets WHERE branch=?',(branch,)).fetchone()[0]
        if not total or covered_target>total:raise ValueError('Perspective ou cible invalide')
        data={'claims_target':claims_target,'covered_target':covered_target,'note':note,'automatic_stop':False}
        setmeta(c,'objective:'+branch,dumps(data));event(c,'OBJECTIVE',{'branch':branch,**data})
    return objective_status(engine,branch)

def objective_status(engine,branch):
    with engine.connection(True) as c:
        c.execute('BEGIN');raw=meta(c,'objective:'+branch)
        if not raw:return {'branch':branch,'status':'UNSET','automatic_stop':False}
        d=loads(raw);n,k=c.execute('SELECT count(DISTINCT claim),count(DISTINCT concept) FROM claim_facets WHERE branch=?',(branch,)).fetchone();return {'branch':branch,**d,'claims':n,'covered':k,'status':'TARGET_REACHED' if n>=d['claims_target'] and k>=d['covered_target'] else 'IN_PROGRESS'}

def demo_pack(engine,branch):
    with engine.connection(True) as c:
        c.execute('BEGIN');row=c.execute('SELECT * FROM demos WHERE branch=?',(branch,)).fetchone()
        if not row:raise ValueError('Démonstration non planifiée')
        current=material_hash(c,branch);d=dict(row);d['review']=loads(d.pop('payload'));d['status']='OBSOLETE' if current!=row['material_hash'] else 'REVIEWED' if all(d['review']['criteria'].values()) else 'INCOMPLETE';d['generation_id']=meta(c,'generation');d['current_material_hash']=current;d['publication_authorized']=False
        files={'demo.json':dumps(d)}
        files['manifest.json']=dumps({'format':'encyk.v9.demo/1','files':{k:sha(v) for k,v in files.items()}});return pack(files)

def issue_export(engine,mission=None,branch=None):
    from .admin import safe_csv
    with engine.connection(True) as c:
        c.execute('BEGIN');rows=[dict(x) for x in c.execute('''SELECT i.*,m.branch,coalesce(r.status,'OPEN') status,r.note,r.claim,r.updated,rec.raw_hash FROM issues i JOIN missions m ON m.id=i.mission LEFT JOIN issue_resolution r ON r.mission=i.mission AND r.ordinal=i.ordinal LEFT JOIN receipts rec ON rec.mission=i.mission WHERE (? IS NULL OR i.mission=?) AND (? IS NULL OR m.branch=?) ORDER BY i.mission,i.ordinal''',(mission,mission,branch,branch))]
        f=io.StringIO();fields=['mission','ordinal','branch','code','status','note','claim','updated','raw_hash'];w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader()
        for r in rows:w.writerow({k:safe_csv(v) if isinstance(v,str) else v for k,v in r.items()})
        fs={'issues.json':dumps(rows),'issues.csv':f.getvalue()};fs['manifest.json']=dumps({'format':'encyk.v9.issues/1','generation_id':meta(c,'generation'),'mission':mission,'branch':branch,'count':len(rows),'files':{k:sha(v) for k,v in fs.items()}});return pack(fs)
