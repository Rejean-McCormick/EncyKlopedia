"""Prepare a private, read-only handoff to the native ecosystem consolidation authority.
No new native schema, no automatic merging, no publication.
"""
from . import dossier_evidence, mesh
from .production import receipts, digest, safe, load


def prepare(root,key,include_history=False):
    evidence=dossier_evidence.build(root,key,include_history)
    rs={r['batch_id']:r for r in receipts(root)}
    candidates=[];reserves=[]
    for b in evidence['batches']:
        r=rs[b['batch_id']];folder=safe(root/'batches',r['batch_id'])
        for topic in r['topic_slugs']:
            prefix=f'candidate/topics/{topic}/'
            native={name[len(prefix):]:h for name,h in r['files'].items() if name.startswith(prefix)}
            if not all(n+'.json' in native for n in ('registry','graph','crosswalk','catalog')):
                reserves.append({'batch_id':r['batch_id'],'topic':topic,'reason':'NATIVE_ARTIFACT_SET_INCOMPLETE'});continue
            candidates.append({'kind':'WIKIDATA_NATIVE_CANDIDATE','batch_id':r['batch_id'],'definition_sha256':b['definition_sha256'],'receipt_sha256':b['receipt_sha256'],'path':f'batches/{r["batch_id"]}/{prefix}','files':native,'native_checks':r.get('native_checks','NOT_RECORDED')})
    # Documentary results are listed as evidence/inputs; do not claim native qualification.
    from .operations import documentary_receipts
    for r in documentary_receipts(root):
        if r['mission_id'] not in evidence['missions']:continue
        folder=safe(root/'documentary-candidates',r['mission_id']);candidates.append({'kind':'DOCUMENTARY_CANDIDATE_RESULT','batch_id':r['batch_id'],'mission_id':r['mission_id'],'path':f'documentary-candidates/{r["mission_id"]}/','receipt_sha256':digest(folder/'receipt.json'),'files':r['files'],'native_checks':r.get('native_checks','NOT_RECORDED')})
    return {'format':'encyk.v10.consolidation-handoff/1','dossier_id':mesh.cid(key),'definition_sha256':evidence['current_definition_sha256'],'include_history':bool(include_history),'candidates':candidates,'reserves':reserves,'shared_batches_not_attributed':evidence['shared_batches_not_attributed'],'evidence':evidence,'publication_authorized':False,'canonical_admission':False,'independent_qualification':'NOT_ESTABLISHED','note':'Review input for Kristal Manager and native tools. Paths are relative to the same private collection. No claim of a verified Manager import contract; no fusion or modification of native candidates.'}
