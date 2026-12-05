"""Read-only evidence reconciliation for one logical dossier, across revisions.
Exact proposal grouping is not semantic equivalence or native consolidation.
Multi-dossier batch candidates are not automatically attributed to a dossier.
"""
from collections import defaultdict
from . import mesh, document_quality
from .production import receipts,digest,load
from .operations import documentary_receipts
from encyk_v9 import codec

def build(root,key,include_history=False,*,rs=None,ds=None):
    key=mesh.cid(key);ref=mesh.reference(root,key);head=root/'mesh/dossiers'/key/'head.json'
    current=mesh.definition(root,key)[1] if head.is_file() else None
    eligible={};shared=[];historical=[];batches=[]
    for r in (receipts(root) if rs is None else rs):
        pins=r.get('dossier_definitions',{})
        if key not in pins:continue
        bid=r['batch_id'];h=pins[key]
        if h!=current:historical.append(bid)
        if len(pins)!=1:shared.append(bid);continue
        if h!=current and not include_history:continue
        if not current and not include_history:continue
        eligible[bid]=h
        batches.append({'batch_id':bid,'definition_sha256':h,'current_definition':h==current,'receipt_sha256':digest(root/'batches'/bid/'receipt.json'),'native_candidate_paths':['batches/'+bid+'/candidate/topics/'+t for t in r['topic_slugs']],'native_assertion_occurrences':r['assertions']})
    groups={};rejected=0;reserve=0;missions=[]
    for r in (documentary_receipts(root) if ds is None else ds):
        bid=r['batch_id']
        if bid not in eligible:continue
        mid=r['mission_id'];m,sources,accepted,bad=document_quality.validated(root,r);rejected+=bad;reserve+=r['deferred'];missions.append(mid)
        for sid,facts in accepted.items():
            for f in facts:
                # Do not equate two differently expressed or contextualized claims.
                claim={k:f.get(k) for k in ('subject_id','predicate','object','statement','context')};h=codec.sha(codec.dumps(claim));g=groups.setdefault(h,{'proposal_sha256':h,'proposal':claim,'occurrences':[]})
                if g['proposal']!=claim:raise ValueError('Proposal digest collision')
                g['occurrences'].append({'batch_id':bid,'definition_sha256':eligible[bid],'mission_id':mid,'receipt_sha256':digest(root/'documentary-candidates'/mid/'receipt.json'),'source_id':sid,'source_sha256':sources[sid]['sha256'],'quote':f['quote'],'start_offset':f['start_offset'],'facets':f['facets']})
    return {'format':'encyk.v10.dossier-evidence/1','dossier_id':key,'reference':ref['documentary_reference'],'current_definition_sha256':current,'include_history':bool(include_history),'batches':batches,'shared_batches_not_attributed':shared,'historical_batches':historical,'missions':missions,'counts':{'exact_proposal_groups':len(groups),'citation_validated_occurrences':sum(len(g['occurrences']) for g in groups.values()),'rejected_citation_or_scope':rejected,'deferred_occurrences_reported':reserve},'groups':[groups[k] for k in sorted(groups)],'publication_authorized':False,'independent_qualification':'NOT_ESTABLISHED','note':'Exact grouping of documentary candidates only; all occurrences retained. Native candidates referenced, not merged. Different formulations, contexts and historical versions remain distinguishable.'}
