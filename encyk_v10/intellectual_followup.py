"""Prepare an explicit, review-directed documentary complement.
Never infer that a source covers a dimension; selection stays with the operator/IA.
All execution uses the existing campaign engine. Historical review pins remain valid
for a campaign even after the campaign itself adds evidence and ages that review.
"""
from . import mesh, intellectual_review as ir, document_selection as sel
from .production import load, digest
from encyk_v9 import codec
import re

GAPS={'PARTIAL','NO_EVIDENCE_IDENTIFIED'}
SHA=re.compile(r'[a-f0-9]{64}\Z')

def plan(root,rs,key):
    key=mesh.cid(key);d,h=mesh.definition(root,key);review=ir.status(root,key,rs=rs)
    current=review['state']=='REVIEW_CURRENT'
    gaps=[x for x in review['dimensions'] if x['state'] in GAPS] if current else []
    unassessed=[x['index'] for x in review['dimensions'] if x['state']=='NOT_ASSESSED']
    batches=[]
    for r in rs:
        if r.get('dossier_definitions')!={key:h}:continue
        folder,pages=sel.pages(root,rs,r['batch_id'])
        batches.append({'batch_id':r['batch_id'],'receipt_sha256':digest(folder/'receipt.json'),
                        'sources':[{'source_id':k,'title':x['row']['title'],'body_sha256':x['row']['body_sha256']} for k,x in pages.items()]})
    state=('REVIEW_REQUIRED' if not current else 'NO_REVIEWED_GAPS' if not gaps else
           'SOURCE_SELECTION_REQUIRED' if any(b['sources'] for b in batches) else 'NEW_ACQUISITION_REQUIRED')
    return {'format':'encyk.v10.intellectual-followup-plan/1','dossier_id':key,'definition_sha256':h,
            'review_sha256':review.get('review_sha256'),'review_state':review['state'],'state':state,
            'gaps':gaps,'unassessed_dimension_indices':unassessed,'batches':batches,'publication_authorized':False,
            'note':'Sources are candidates for explicit selection, not evidence that a gap is covered. Shared and historical batches are excluded. New sources require normal acquisition.'}

def context(root,rs,key,batch_id,source_ids,indices):
    p=plan(root,rs,key)
    if p['state']!='SOURCE_SELECTION_REQUIRED':raise ValueError('Current intellectual review with explicit gaps and available sources required')
    if not isinstance(indices,list) or not indices or any(type(i) is not int for i in indices) or len(indices)!=len(set(indices)):raise ValueError('Select distinct gap dimension indices')
    gaps={x['index']:x for x in p['gaps']}
    if not set(indices).issubset(gaps):raise ValueError('Only explicitly reviewed gaps can drive followup')
    b=next((x for x in p['batches'] if x['batch_id']==batch_id),None)
    if not b:raise ValueError('Batch is not individually attributed to the current dossier definition')
    if not isinstance(source_ids,list) or not source_ids or any(not isinstance(x,str) for x in source_ids) or len(source_ids)!=len(set(source_ids)) or not set(source_ids).issubset({x['source_id'] for x in b['sources']}):raise ValueError('Select distinct acquired source IDs explicitly')
    return {'format':'encyk.v10.intellectual-followup-context/1','dossier_id':key,'definition_sha256':p['definition_sha256'],
            'review_sha256':p['review_sha256'],'batch_id':batch_id,'batch_receipt_sha256':b['receipt_sha256'],
            'dimensions':[gaps[i] for i in sorted(indices)],'sources':[x for x in b['sources'] if x['source_id'] in source_ids],
            'publication_authorized':False,'note':'A historical review directs this private complement; examine relevance and exact evidence. No automatic maturity upgrade.'}

def validate(root,rs,batch_id,ctx):
    if ctx.get('format')!='encyk.v10.intellectual-followup-context/1' or ctx.get('publication_authorized') is not False or ctx.get('batch_id')!=batch_id:raise ValueError('Invalid intellectual followup context')
    key=mesh.cid(ctx['dossier_id']);h=ctx['definition_sha256'];rh=ctx['review_sha256']
    if not all(isinstance(x,str) and SHA.fullmatch(x) for x in (h,rh)):raise ValueError('Invalid historical review pins')
    d=root/'mesh/dossiers'/key/'definitions'/(h+'.json');review=load(root/'intellectual-reviews'/key/(rh+'.json'))
    if digest(d)!=h or codec.sha(codec.dumps(review))!=rh or review['definition_sha256']!=h or review['dossier_id']!=key or review.get('publication_authorized') is not False:raise ValueError('Historical review or definition changed')
    dims=ctx['dimensions'];allowed={x['index']:x for x in review['dimensions'] if x['state'] in GAPS}
    if not dims or len({x['index'] for x in dims})!=len(dims) or any(allowed.get(x['index'])!=x for x in dims):raise ValueError('Intellectual followup gap mismatch')
    r=next((r for r in rs if r['batch_id']==batch_id),None)
    folder,pages=sel.pages(root,rs,batch_id)
    if r.get('dossier_definitions')!={key:h} or digest(folder/'receipt.json')!=ctx['batch_receipt_sha256']:raise ValueError('Intellectual followup batch pin mismatch')
    expected=[{'source_id':k,'title':x['row']['title'],'body_sha256':x['row']['body_sha256']} for k,x in pages.items()]
    ids=[x['source_id'] for x in ctx['sources']]
    if not ids or ctx['sources']!=[x for x in expected if x['source_id'] in ids]:raise ValueError('Intellectual followup source pin mismatch')
    return ids
