"""Reuse discovery reserves and native MASSIVE plans, without auto-approving identities."""
from . import campaign, mesh
from .production import QID


def candidates(root,rs,cid):
    spec,pin=campaign._spec(root,rs,cid)
    ctx=campaign.context_report(root,rs,cid)['discovery_context']
    if not ctx:raise ValueError('Campaign has no pinned discovery context')
    key=ctx['dossier_id'];definition,h=mesh.definition(root,key)
    if h!=ctx['definition_sha256'] or definition['review_status']!='REVIEWED_FOR_PRIVATE_ACQUISITION':raise ValueError('Refill requires the same reviewed definition')
    acquired={q for r in rs if r.get('dossier_definitions',{}).get(key)==h for q in r['qids']}
    out={};unknown=[];already=[]
    for row in ctx['unacquired_leads']:
        q=row['coordinate'].get('qid')
        if not isinstance(q,str) or not QID.fullmatch(q):unknown.append(row);continue
        if q in acquired:already.append(row);continue
        out.setdefault(q,[]).append(row)
    return {'format':'encyk.v10.refill-review/1','campaign_id':cid,'campaign_sha256':pin,'dossier_id':key,'definition_sha256':h,'candidates':out,'unresolved':unknown,'already_acquired':already,'publication_authorized':False,'note':'Candidate leads only. Explicit approval for source acquisition required, not identity equivalence or canonical admission.'}


def plan(root,rs,cid,approved):
    if not isinstance(approved,list) or not approved or len(approved)>600 or any(not isinstance(q,str) or not QID.fullmatch(q) for q in approved) or len(set(approved))!=len(approved):raise ValueError('Select 1–600 distinct QIDs explicitly')
    report=candidates(root,rs,cid)
    if not set(approved)<=set(report['candidates']):raise ValueError('Refill selection outside the currently available pinned leads')
    key=report['dossier_id'];p,pins=mesh.plan(root,[key]);t=p['topics'][0]
    t.update(seeds=approved,routes=[],max_entities=len(approved))
    t['source_evidence']={**t.get('source_evidence',{}),'encyk_refill_campaign':cid,'encyk_refill_campaign_sha256':report['campaign_sha256'],'encyk_refill_approved_candidates':{q:report['candidates'][q] for q in approved}}
    return p,key
