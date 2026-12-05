"""Evidence-oriented documentary metrics and bounded prior candidate context.
V9 exact quote validator and section segmentation are reused unchanged.
"""
from __future__ import annotations
import collections
from bisect import bisect_right
from .production import load,digest,safe,BATCH
from .operations import documentary_receipts,MID
from encyk_v9 import codec,sdk,validation,quality

def validated(root,receipt):
    mid=receipt['mission_id'];m,files=sdk.read_pack(root/'missions'/mid/'mission.zip');d=load(root/'documentary-candidates'/mid/'return.json')
    if d.get('manifest_sha256')!=m['manifest_sha256'] or codec.sha(codec.dumps(d))!=receipt['return_logical_sha256']:raise ValueError('Documentary return no longer matches receipt')
    if m.get('mission_id')!=mid or m.get('batch_id')!=receipt['batch_id'] or not BATCH.fullmatch(m['batch_id']):raise ValueError('Documentary batch/mission mismatch')
    batch=root/'batches'/m['batch_id']
    if digest(batch/'receipt.json')!=m['batch_receipt_sha256']:raise ValueError('Original batch receipt changed')
    for item in m['source_scope']:
        if codec.sha(files[item['file']])!=item['sha256'] or digest(safe(batch,item['batch_document']))!=item['sha256']:raise ValueError('Original documentary source changed')
    sources={s['source_id']:{'body':files[s['file']].decode('utf8'),'nodes':{n['id'] for n in s['nodes']},'sha256':s['sha256']} for s in m['source_scope']};facets={tuple(x) for x in m['facets']};accepted=collections.defaultdict(list);rejected=0
    for f in d['facts']:
        try:v=validation.fact(f,sources,facets)
        except (ValueError,TypeError,KeyError,OverflowError):rejected+=1;continue
        accepted[v[0]].append({**f,'start_offset':v[-2]})
    return m,sources,accepted,rejected

def audit(root,mid):
    if not MID.fullmatch(mid):raise ValueError('Invalid ENR mission ID')
    rec=next((r for r in documentary_receipts(root) if r['mission_id']==mid),None)
    if not rec:raise ValueError('Completed ENR result required')
    m,sources,accepted,rejected=validated(root,rec);cov=load(root/'documentary-candidates'/mid/'coverage.json');rows=[]
    for sid,s in sources.items():
        ranges=quality.section_ranges(s['body']);starts=[r[0] for r in ranges];hits=collections.Counter(bisect_right(starts,f['start_offset'])-1 for f in accepted[sid]);rows.append({'source_id':sid,'words':len(s['body'].split()),'sections':len(ranges),'sections_with_validated_citation':sum(i in hits for i in range(len(ranges))),'citation_validated_candidates':len(accepted[sid]),'declared_coverage':cov.get(sid,{}),'sections_without_citation':[{'start_offset':a,'end_offset':b} for i,(a,b) in enumerate(ranges) if i not in hits]})
    return {'format':'encyk.v10.documentary-audit/1','mission_id':mid,'batch_id':m['batch_id'],'native_candidate_assertions':rec['assertions'],'rejected_by_citation_and_scope_validator':rejected,'deferred':rec['deferred'],'sources':rows,'publication_authorized':False,'note':'Section citation coverage is an operational indicator, not proof of intellectual coverage, semantic correctness, or independent qualification.'}

def prior_context(root,batch_id,scope,max_bytes=512000,*,rs=None):
    wanted={s['source_id']:s['sha256'] for s in scope};result=collections.defaultdict(list);seen=set();size=0;omitted=0
    # Same source revision + shared logical dossier across batches. Never admit
    # claims by reuse; prior proposals are context only.
    from .production import receipts
    rs={r['batch_id']:r for r in (receipts(root) if rs is None else rs)}
    target=set(rs.get(batch_id,{}).get('dossier_definitions',{}))
    for r in documentary_receipts(root):
        if r['batch_id']!=batch_id and not (target & set(rs.get(r['batch_id'],{}).get('dossier_definitions',{}))):continue
        m,sources,accepted,_=validated(root,r)
        for sid,h in wanted.items():
            if sid not in sources or sources[sid]['sha256']!=h:continue
            for f in accepted[sid]:
                # Deduplicate only the context transport, not knowledge or source receipts.
                k=codec.sha(codec.dumps(f))
                if k in seen:continue
                seen.add(k);row={'origin_batch':r['batch_id'],'origin_mission':r['mission_id'],'origin_receipt_sha256':digest(root/'documentary-candidates'/r['mission_id']/'receipt.json'),'candidate':f};n=len(codec.dumps(row).encode('utf8'))
                if size+n>max_bytes or len(result[sid])>=100:omitted+=1;continue
                size+=n;result[sid].append(row)
    return {'format':'encyk.v10.prior-documentary-context/1','status':'VALIDATED_CITATIONS_NOT_QUALIFIED_KNOWLEDGE','sources':dict(result),'omitted_candidates':omitted}
