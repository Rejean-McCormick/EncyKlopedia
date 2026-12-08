"""Rebuildable documentary occurrence index. The immutable receipts/returns remain
its authority. No new native model, no adjudication, no semantic admission.
Caller owns the collection writer lock. Each mission is indexed transactionally.
"""
from contextlib import closing
from datetime import datetime, timezone
import sqlite3, collections
from encyk_v9 import codec, validation, sdk, enr_contract
from .production import digest, load, safe, QID, MESH_PROPS
from .operations import documentary_receipt, MID

ARTERIES = frozenset(MESH_PROPS) | {'P22','P25','P26','P40','P3373','P39','P1365','P1366','P26','P1416','P102','P166','P26','P937','P551','P119','P607','P54','P57','P161','P175'}


def proposal_evidence(p, sources):
    """Check only the exact passage, not whether it entails the proposal."""
    if not isinstance(p,dict):return 'INVALID_STRUCTURE',None
    sid=p.get('source_id');q=p.get('quote');off=p.get('start_offset')
    if not isinstance(sid,str) or sid not in sources:return 'SOURCE_OUT_OF_SCOPE',None
    if not isinstance(q,str) or not 5<=len(q)<=500:return 'INVALID_QUOTE',None
    body=sources[sid]['body']
    if type(off) is int and off>=0 and body[off:off+len(q)]==q:return 'EXACT_QUOTE',off
    pos=body.find(q)
    if pos<0:return 'QUOTE_ABSENT',None
    if body.find(q,pos+1)>=0:return 'QUOTE_AMBIGUOUS',None
    return 'EXACT_QUOTE',pos


def occurrences(m,files,data):
    sources={s['source_id']:{'body':files[s['file']].decode('utf8'),'nodes':{n['id'] for n in s['nodes']},'sha256':s['sha256']} for s in m['source_scope']}
    facets={tuple(x) for x in m['facets']};props=set(codec.loads(files['properties.json']))
    for kind in ('facts','proposals'):
        for ordinal,obj in enumerate(data.get(kind,[])):
            sid=obj.get('source_id') if isinstance(obj,dict) else None
            sid=sid if isinstance(sid,str) else None
            state,offset=proposal_evidence(obj,sources);sub=pred=target=None
            if kind=='facts':
                try:
                    v=enr_contract.validate_fact(obj,sources,facets,props,manifest=m) if enr_contract.enabled(m) else validation.fact(obj,sources,facets)
                    state='VALIDATED_CANDIDATE';offset=v[-2]
                    if v[2] in ARTERIES and QID.fullmatch(v[1]) and v[3]['type']=='entity' and QID.fullmatch(v[3]['value']):sub,pred,target=v[1],v[2],v[3]['value']
                except (ValueError,TypeError,KeyError,OverflowError) as e:state='INVALID_FACT:'+str(e)
            yield {'id':codec.key('occurrence',[m['mission_id'],kind,ordinal]),'mission_id':m['mission_id'],'kind':kind,'ordinal':ordinal,'source_id':sid,'source_sha256':sources.get(sid,{}).get('sha256'),'evidence_state':state,'exact_offset':offset,'subject':sub,'predicate':pred,'object_qid':target,'original':obj}


def projection_annotations(rows, proofs, deferred):
    """Relate exact original payloads to partner proof/reserve records. An
    unmatched occurrence stays UNKNOWN; no inferred native admission."""
    def key(f):
        if not isinstance(f,dict):return None
        return codec.sha(codec.dumps({k:v for k,v in f.items() if k!='original_start_offset'}))
    pmap=collections.defaultdict(list);dmap=collections.defaultdict(list)
    for proof in proofs:
        if isinstance(proof,dict) and isinstance(proof.get('proposal'),dict):pmap[key(proof['proposal'])].append({'KA':proof.get('KA'),'KS':proof.get('KS')})
    for d in deferred:
        if isinstance(d,dict) and isinstance(d.get('proposal'),dict):dmap[key(d['proposal'])].append(d.get('reason','UNKNOWN'))
    for row in rows:
        if row['kind']!='facts':row['projection_status']='PROPOSAL_RESERVE';continue
        if row['evidence_state']!='VALIDATED_CANDIDATE':row['projection_status']='INVALID_OR_OUT_OF_SCOPE';continue
        k=key({**row['original'],'start_offset':row['exact_offset']})
        if k in pmap and k in dmap:row['projection_status']='MIXED_PARTNER_OBSERVATIONS'
        elif k in pmap:row['projection_status']='NATIVE_PROOF_RECORDED'
        elif k in dmap:row['projection_status']='DEFERRED_EXPLICIT'
        else:row['projection_status']='UNKNOWN'
        if k in pmap:row['native_proof_refs']=pmap[k]
        if k in dmap:row['deferred_reasons']=dmap[k]
    return rows


def connect(root):
    path=safe(root,'operational/semantic-stock-v3.sqlite');path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=30)
    try:
        db.execute('PRAGMA foreign_keys=ON')
        db.executescript('''CREATE TABLE IF NOT EXISTS imported(mid TEXT PRIMARY KEY, receipt_hash TEXT NOT NULL, facts INTEGER NOT NULL, proposals INTEGER NOT NULL, projected INTEGER NOT NULL, deferred INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS occurrence(id TEXT PRIMARY KEY, mid TEXT NOT NULL REFERENCES imported(mid), kind TEXT NOT NULL, sid TEXT, state TEXT NOT NULL, projection TEXT NOT NULL, subject TEXT, predicate TEXT, target TEXT, payload TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS stock_subject ON occurrence(subject,id);
        CREATE INDEX IF NOT EXISTS stock_target ON occurrence(target,id);
        CREATE INDEX IF NOT EXISTS stock_source ON occurrence(sid,id);
        CREATE TABLE IF NOT EXISTS passage(mid TEXT NOT NULL REFERENCES imported(mid), sid TEXT NOT NULL, source_hash TEXT NOT NULL, words INTEGER NOT NULL, declared_state TEXT NOT NULL, PRIMARY KEY(mid,sid));
        CREATE INDEX IF NOT EXISTS passage_sid ON passage(sid,source_hash);''')
        return db
    except BaseException:db.close();raise


def sync(root,db):
    paths={p.parent.name:p for p in (root/'documentary-candidates').glob('*/receipt.json')}
    known=dict(db.execute('SELECT mid,receipt_hash FROM imported'))
    if set(known)-set(paths):raise ValueError('Stock index has missing receipts; audit and rebuild explicitly')
    added=0
    for mid,p in sorted(paths.items()):
        if not MID.fullmatch(mid):raise ValueError('Invalid stock receipt identity')
        h=digest(p)
        if mid in known:
            if known[mid]!=h:raise ValueError('Indexed documentary receipt changed: '+mid)
            continue
        rec=documentary_receipt(root,mid);m,files=sdk.read_pack(root/'missions'/mid/'mission.zip');data=load(p.parent/'return.json')
        if m['mission_id']!=mid or m['batch_id']!=rec['batch_id'] or data.get('manifest_sha256')!=m['manifest_sha256'] or codec.sha(codec.dumps(data))!=rec['return_logical_sha256']:raise ValueError('Stock source mismatch: '+mid)
        if not isinstance(data.get('facts'),list) or not isinstance(data.get('proposals',[]),list):raise ValueError('Invalid stock return lists')
        if digest(p)!=h:raise ValueError('Receipt changed during indexing')
        rows=list(occurrences(m,files,data))
        def recorded(rel):return load(p.parent/rel) if rel in rec['files'] else []
        projection_annotations(rows,recorded('candidate/documentary-proofs.json'),recorded('candidate/deferred-proposals.json'))
        cov=load(p.parent/'coverage.json') if 'coverage.json' in rec['files'] else {}
        passages=[(mid,s['source_id'],s['sha256'],len(files[s['file']].decode('utf8').split()),cov.get(s['source_id'],{}).get('state','not_declared')) for s in m['source_scope']]
        with db:
            db.execute('INSERT INTO imported VALUES (?,?,?,?,?,?)',(mid,h,len(data['facts']),len(data.get('proposals',[])),rec['assertions'],rec['deferred']))
            db.executemany('INSERT INTO occurrence VALUES (?,?,?,?,?,?,?,?,?,?)',[(r['id'],mid,r['kind'],r['source_id'],r['evidence_state'],r['projection_status'],r['subject'],r['predicate'],r['object_qid'],codec.dumps(r)) for r in rows])
            db.executemany('INSERT INTO passage VALUES (?,?,?,?,?)',passages)
        added+=1
    return added


def report(root):
    with closing(connect(root)) as db:
        added=sync(root,db)
        n,f,p,a,d=db.execute('SELECT count(*),coalesce(sum(facts),0),coalesce(sum(proposals),0),coalesce(sum(projected),0),coalesce(sum(deferred),0) FROM imported').fetchone()
        return {'format':'encyk.v10.semantic-stock-report/1','missions':n,'newly_indexed':added,'facts':f,'proposals':p,'native_projected_occurrences':a,'reported_deferred':d,'source_occurrences':db.execute('SELECT count(*) FROM passage').fetchone()[0],'unique_source_revisions':db.execute('SELECT count(*) FROM (SELECT DISTINCT sid,source_hash FROM passage)').fetchone()[0],'source_words_occurrences':db.execute('SELECT coalesce(sum(words),0) FROM passage').fetchone()[0],'declared_coverage':dict(db.execute('SELECT declared_state,count(*) FROM passage GROUP BY declared_state')),'projection_observations':dict(db.execute('SELECT projection,count(*) FROM occurrence GROUP BY projection')),'evidence_states':{kind+':'+state:count for kind,state,count in db.execute('SELECT kind,state,count(*) FROM occurrence GROUP BY kind,state')},'publication_authorized':False,'authority':'DERIVED_INDEX_NOT_NATIVE_KNOWLEDGE'}


def snapshot(root,scope,max_relations=4000,max_per_source=200,max_bytes=1024000):
    """Only structural relations from valid candidate facts, preserving context.
    No proposals or ordinary prior claims in the AI prompt, no truth arbitration.
    """
    with closing(connect(root)) as db:
        sync(root,db)
        pins=list(db.execute('SELECT mid,receipt_hash FROM imported ORDER BY mid'))
        result={'format':'encyk.v10.documentary-arteries/1','authority':'REFERENCE_ONLY_NOT_SOURCE_EVIDENCE','state':'CANDIDATES_NOT_CANONICAL','generation_sha256':codec.sha(codec.dumps(pins)),'indexed_missions':len(pins),'generated_utc':datetime.now(timezone.utc).isoformat(),'sources':{}}
        remaining=max_relations;budget=max_bytes
        for s in scope:
            nodes=sorted({n['id'] for n in s['nodes'] if QID.fullmatch(n['id'])});rows=[];seen=set();truncated=False
            for q in nodes:
                if len(rows)>=max_per_source or not remaining or budget<=0:truncated=True;break
                for column in ('subject','target'):
                    for (raw,) in db.execute(f'SELECT payload FROM occurrence WHERE {column}=? ORDER BY id LIMIT ?', (q,max_per_source+1)):
                        r=codec.loads(raw);f=r['original']
                        if r['id'] in seen:continue
                        row={'occurrence_id':r['id'],'mission_id':r['mission_id'],'source_id':r['source_id'],'source_sha256':r['source_sha256'],'subject':r['subject'],'property':r['predicate'],'object':r['object_qid'],'context':f.get('context',{}),'projection_status':r.get('projection_status','UNKNOWN')}
                        size=len(codec.dumps(row).encode('utf8'))
                        if len(rows)>=max_per_source or not remaining or size>budget:truncated=True;break
                        seen.add(r['id']);rows.append(row);remaining-=1;budget-=size
            result['sources'][s['source_id']]={'relations':rows,'truncated':truncated}
        return result
