"""Explicit review of defined intellectual dimensions against pinned evidence.
A review is an editorial assessment, not a scientific or native qualification.
"""
from . import mesh, dossier_evidence
from .production import load, write, digest
from encyk_v9 import codec

STATES={'NOT_ASSESSED','NO_EVIDENCE_IDENTIFIED','PARTIAL','COVERED_BY_REVIEW'}

def packet(root,key,*,rs=None,ds=None):
    key=mesh.cid(key);d,h=mesh.definition(root,key);e=dossier_evidence.build(root,key,rs=rs,ds=ds)
    dimensions=[{'index':i,'label':label,'state':'NOT_ASSESSED','proposal_sha256':[],'reason':''} for i,label in enumerate(d['dimensions'])]
    data={'format':'encyk.v10.intellectual-review-work/1','dossier_id':key,'definition_sha256':h,'definition':d,'dimensions':dimensions,'evidence':e,'publication_authorized':False,'instructions':'Return dossier_id, packet_sha256 and dimensions (one row per index). Each row contains index, state, proposal_sha256 (list), reason. Allowed states: NOT_ASSESSED, NO_EVIDENCE_IDENTIFIED, PARTIAL, COVERED_BY_REVIEW. Positive assessments require exact proposal IDs from this packet. Review relevance, coverage and limits; do not infer truth, native completeness or publication authorization. Native batches are references, not reviewed native claims.'}
    return {**data,'packet_sha256':codec.sha(codec.dumps(data))}


def store(root,key,source):
    w=packet(root,key);v=load(source)
    if not isinstance(v,dict) or v.get('packet_sha256')!=w['packet_sha256'] or v.get('dossier_id')!=key:raise ValueError('Review packet stale or mismatched')
    rows=v.get('dimensions');expected=w['dimensions'];groups={x['proposal_sha256'] for x in w['evidence']['groups']}
    if not isinstance(rows,list) or len(rows)!=len(expected) or any(not isinstance(x,dict) or type(x.get('index')) is not int for x in rows) or {x['index'] for x in rows}!=set(range(len(expected))):raise ValueError('Return exactly one review per dimension index')
    checked=[]
    for row in sorted(rows,key=lambda x:x['index']):
        i=row['index'];state=row.get('state');refs=row.get('proposal_sha256');reason=row.get('reason')
        if not isinstance(state,str) or state not in STATES or not isinstance(reason,str) or not reason.strip() or len(reason)>4000:raise ValueError('Explicit review state and reason required')
        if not isinstance(refs,list) or any(not isinstance(r,str) or r not in groups for r in refs) or len(refs)!=len(set(refs)):raise ValueError('Unknown or duplicate proposal evidence')
        if state in ('PARTIAL','COVERED_BY_REVIEW') and not refs:raise ValueError('Positive documentary assessment requires cited proposals')
        if state in ('NOT_ASSESSED','NO_EVIDENCE_IDENTIFIED') and refs:raise ValueError('Unassessed/no-evidence dimension cannot cite positive evidence')
        checked.append({'index':i,'label':expected[i]['label'],'state':state,'proposal_sha256':refs,'reason':reason.strip()})
    result={'format':'encyk.v10.intellectual-review/1','dossier_id':key,'definition_sha256':w['definition_sha256'],'packet_sha256':w['packet_sha256'],'dimensions':checked,'publication_authorized':False,'independent_qualification':'NOT_ESTABLISHED'}
    sha=codec.sha(codec.dumps(result));f=root/'intellectual-reviews'/key;p=f/(sha+'.json')
    if p.exists() and load(p)!=result:raise ValueError('Historical review changed')
    if not p.exists():write(p,result)
    write(f/'head.json',{'sha256':sha});return {**result,'review_sha256':sha}


def status(root,key,*,rs=None,ds=None):
    w=packet(root,key,rs=rs,ds=ds);f=root/'intellectual-reviews'/key;p=f/'head.json'
    if not p.exists():return {'state':'NOT_REVIEWED','packet_sha256':w['packet_sha256'],'dimensions':w['dimensions'],'publication_authorized':False}
    import re
    h=load(p)['sha256']
    if not isinstance(h,str) or not re.fullmatch('[a-f0-9]{64}',h):raise ValueError('Invalid review pointer')
    r=load(f/(h+'.json'))
    if codec.sha(codec.dumps(r))!=h or r['dossier_id']!=key:raise ValueError('Review history changed')
    current=r['packet_sha256']==w['packet_sha256']
    return {'state':'REVIEW_CURRENT' if current else 'REVIEW_STALE','review_sha256':h,'packet_sha256':w['packet_sha256'],'dimensions':r['dimensions'] if current else w['dimensions'],'historical_review':None if current else r,'publication_authorized':False,'note':'Documentary proposals only, not native or independent qualification.'}
