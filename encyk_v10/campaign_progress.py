"""A conservative V9 complement guard, using only completed, pinned passes."""
from . import campaign, operations, document_quality
from .production import load
from encyk_v9 import codec


def observations(root,rs,cid):
    spec,pin=campaign._spec(root,rs,cid)
    st=campaign.status(root,rs,cid)
    if not st['state'].startswith('FIRST_PASS_COMPLETE'):return None
    seen=set()
    for offset in range(0,len(spec['source_ids']),spec['sel_limit']):
        sel=campaign._mid('SEL',pin,offset)
        selection=load(root/'selections'/sel/'result.json')
        n=sum(x['state']=='SELECT' for x in selection['outcomes'].values());pos=0
        while pos<n:
            mid=campaign._mid('ENR',pin,pos,sel)
            rec=operations.documentary_receipt(root,mid)
            m,_,accepted,_=document_quality.validated(root,rec)
            for sid,facts in accepted.items():
                for f in facts:
                    # Preserve new context and new citations as real operational gains.
                    fields=('subject_id','predicate','object','context','statement','quote','start_offset')
                    seen.add(codec.sha(codec.dumps([sid,{k:f.get(k) for k in fields}])))
            pos=m['next_offset']
    return st,seen


def no_gain(root,rs,cid):
    """Two consecutive completed complements must show no improvement.
    A guard for repeated work, not a measure of scientific completeness.
    """
    chain=[];visited=set();current=cid
    for _ in range(3):
        if current in visited:raise ValueError('Cyclic campaign lineage')
        visited.add(current);spec=load(campaign.location(root,current));chain.append(current)
        parent=spec.get('followup')
        if not parent:break
        current=parent['campaign_id']
    if len(chain)!=3:return False
    rows=[observations(root,rs,x) for x in reversed(chain)]
    if any(x is None for x in rows):return False
    (a,old),(b,second),(c,third)=rows
    return (a['followup_sources']==b['followup_sources']==c['followup_sources'] and not (second-old) and not (third-(old|second)))
