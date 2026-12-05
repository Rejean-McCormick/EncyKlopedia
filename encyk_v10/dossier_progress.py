"""Explainable next-work recommendations, not a new qualification authority."""
from . import mesh, document_quality
from .production import receipts, load, digest
from .operations import documentary_receipts
from .document_selection import pages
from encyk_v9 import sdk


def report(root,key):
    key=mesh.cid(key);ref=mesh.reference(root,key);folder=root/'mesh/dossiers'/key
    d,h=mesh.definition(root,key) if (folder/'head.json').exists() else (None,None)
    rs=receipts(root);single=[];shared=[];old=[]
    for r in rs:
        pins=r.get('dossier_definitions',{})
        if key not in pins:continue
        if pins[key]!=h:old.append(r['batch_id']);continue
        if len(pins)!=1:shared.append(r['batch_id']);continue
        single.append(r)
    batches={r['batch_id'] for r in single};documents=set();gaps=[];sources_by_batch={};source_hashes={}
    for r in single:
        bid=r['batch_id'];p,stock=pages(root,rs,bid);sources_by_batch[bid]={sid:x['row']['body_sha256'] for sid,x in stock.items()}
        for sid,sha in sources_by_batch[bid].items():
            if sid in source_hashes and source_hashes[sid]!=sha:raise ValueError('Conflicting bytes for same page revision: '+sid)
            source_hashes[sid]=sha
        documents.update(stock)
        gaps.extend({'batch_id':bid,**g} for g in load(p/'documentary-sources.json')['gaps'])
    recs={r['mission_id']:r for r in documentary_receipts(root) if r['batch_id'] in batches}
    returned=set();pending=set();validated=set();missions=[]
    for p in sorted((root/'missions').glob('*/mission.zip')):
        m,_=sdk.read_pack(p)
        if m.get('batch_id') not in batches:continue
        mid=m['mission_id']; ids={s['source_id'] for s in m['source_scope']}
        if digest(root/'batches'/m['batch_id']/'receipt.json')!=m['batch_receipt_sha256'] or any(sources_by_batch[m['batch_id']].get(s['source_id'])!=s['sha256'] for s in m['source_scope']):raise ValueError('Mission scope no longer matches acquired sources')
        if mid in recs:
            mm,src,facts,bad=document_quality.validated(root,recs[mid]);returned.update(src);validated.update(s for s,f in facts.items() if f)
            missions.append({'mission_id':mid,'status':'RETURNED','validated_occurrences':sum(map(len,facts.values())),'invalid_occurrences':bad})
        else:
            pending.update(ids);missions.append({'mission_id':mid,'status':'PENDING_RETURN'})
    # V10 ENR source IDs are exact page/revision keys. Do not count any
    # unexpected transport ID as an acquired source.
    unprocessed=documents-returned-pending
    actions=[]
    if not d:actions.append('DEFINE_SCOPE_AND_REVIEW_ARKETYPE')
    elif d['review_status']=='REVIEWED_SCOPE_ONLY':actions.append('RESOLVE_ACQUISITION_PREREQUISITES')
    elif not single:actions.append('ACQUIRE_CURRENT_DEFINITION' if not shared else 'REVIEW_SHARED_BATCH_ATTRIBUTION')
    if gaps:actions.append('REVIEW_DOCUMENT_ACQUISITION_GAPS')
    if any(m['status']=='PENDING_RETURN' for m in missions):actions.append('COMPLETE_PENDING_ENR')
    if unprocessed:actions.append('REVIEW_REMAINING_SOURCES_AND_SEL_DECISIONS')
    if recs:actions.append('REVIEW_DIMENSION_COVERAGE_AND_PLAN_COMPLEMENTS')
    return {'format':'encyk.v10.dossier-progress/1','dossier_id':key,'definition_sha256':h,'current_single_dossier_batches':sorted(batches),'current_shared_batches_not_attributed':shared,'historical_batches':old,'documentary_page_revisions':len(documents),'document_gaps':gaps,'missions':missions,'enr_returned_source_ids':sorted(returned),'enr_validated_source_ids':sorted(validated),'enr_pending_source_ids':sorted(pending-returned),'sources_without_enr_return_or_pending':sorted(unprocessed),'dimensions':[{'name':x,'status':'REVIEW_REQUIRED_NOT_MEASURED'} for x in d['dimensions']] if d else [],'recommended_actions':actions,'publication_authorized':False,'note':'Operational coverage only; no inference of intellectual completeness or independent qualification.'}
