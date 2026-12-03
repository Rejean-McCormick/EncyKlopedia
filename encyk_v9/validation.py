"""Pure validation, copied into mission SDK without registry access."""
from datetime import date
import re,math
from .codec import dumps

def validate_refs(value,nodes):
    if isinstance(value,dict):
        if value.get('type')=='entity' and value.get('value') not in nodes:raise ValueError('IDENTITY_OUT_OF_SCOPE')
        for k,v in value.items():
            if k in ('node_id','subject_id','place_id','actor_id','event_id','object_id') and v not in nodes:raise ValueError('IDENTITY_OUT_OF_SCOPE')
            validate_refs(v,nodes)
    elif isinstance(value,list):
        for v in value:validate_refs(v,nodes)
    elif isinstance(value,str) and (value.startswith('node:') or re.fullmatch(r'(?:wd:|wikidata:)?Q[1-9][0-9]*',value)) and value not in nodes:raise ValueError('IDENTITY_OUT_OF_SCOPE')

def time_context(ctx):
    t=ctx.get('time')
    if t is None:return None
    if not isinstance(t,dict) or not isinstance(t.get('original'),str) or not t['original'].strip():raise ValueError('TIME_CONTEXT')
    if t.get('precision') not in ('day','month','year','decade','century','unknown') or t.get('uncertainty') not in ('exact','approximate','uncertain','unknown') or not isinstance(t.get('calendar'),str):raise ValueError('TIME_CONTEXT')
    for k in ('start','end'):
        v=t.get(k)
        if v is not None:
            if not isinstance(v,str) or not re.fullmatch(r'-?\d{4,}(?:-\d{2}(?:-\d{2})?)?',v):raise ValueError('TIME_BOUND')
            if re.fullmatch(r'\d{4}(?:-\d{2}(?:-\d{2})?)?',v) and t['calendar']=='gregorian':date.fromisoformat(v+('-01-01' if len(v)==4 else '-01' if len(v)==7 else ''))
    return t

def validate_context(ctx,nodes):
    validate_refs(ctx,nodes);time_context(ctx)
    places=ctx.get('places',[])
    if not isinstance(places,list) or any(not isinstance(p,dict) or p.get('node_id') not in nodes or not isinstance(p.get('role'),str) or not p['role'].strip() for p in places):raise ValueError('PLACE_CONTEXT')

def sel_decision(d,allowed):
    cid=d['candidate_id'];choice=d['decision'];reason=d['reason'];route=d.get('route_id')
    if cid not in allowed or choice not in ('SELECT','REJECT','HOLD') or not isinstance(reason,str) or not reason.strip():raise ValueError('Décision invalide')
    if route is not None and route not in allowed[cid]:raise ValueError('ROUTE_OUT_OF_SCOPE')
    return cid,choice,reason,route

def fact(f,sources,facets):
    if not isinstance(f,dict):raise ValueError('Fait non objet')
    sid=f.get('source_id');s=sources.get(sid)
    if not s:raise ValueError('SOURCE_OUT_OF_SCOPE')
    sub=f.get('subject_id');o=f.get('object');p=f.get('predicate');statement=f.get('statement');ctx=f.get('context',{})
    if sub not in s['nodes']:raise ValueError('IDENTITY_OUT_OF_SCOPE')
    if not isinstance(p,str) or not p.strip() or len(p)>200 or not isinstance(statement,str) or not statement.strip() or len(statement)>10000 or not isinstance(ctx,dict):raise ValueError('STRUCTURE')
    if not isinstance(o,dict) or 'value' not in o:raise ValueError('OBJECT')
    t=o.get('type');v=o['value']
    if t=='entity':
        if v not in s['nodes']:raise ValueError('IDENTITY_OUT_OF_SCOPE')
    elif t=='text':
        if not isinstance(v,str) or not v.strip():raise ValueError('TEXT')
    elif t=='number':
        if type(v) not in (int,float) or not math.isfinite(v):raise ValueError('NUMBER')
    elif t=='boolean':
        if type(v) is not bool:raise ValueError('BOOLEAN')
    elif t=='date':
        if not isinstance(v,str) or not re.fullmatch(r'\d{4}(?:-\d{2}(?:-\d{2})?)?',v):raise ValueError('DATE')
        date.fromisoformat(v+('-01-01' if len(v)==4 else '-01' if len(v)==7 else ''))
    else:raise ValueError('TYPE')
    fs=f.get('facets');q=f.get('quote');off=f.get('start_offset')
    if not isinstance(fs,list) or not fs or any(not isinstance(x,list) or len(x)!=2 or tuple(x) not in facets for x in fs):raise ValueError('FACET_OUT_OF_SCOPE')
    if not isinstance(q,str) or not 5<=len(q)<=500:raise ValueError('QUOTE')
    body=s['body'];repaired=False
    if type(off) is not int or off<0 or body[off:off+len(q)]!=q:
        off=body.find(q)
        if off<0:raise ValueError('QUOTE_ABSENT')
        if body.find(q,off+1)>=0:raise ValueError('QUOTE_AMBIGUOUS')
        repaired=True
    validate_context(ctx,s['nodes']);validate_refs({k:v for k,v in o.items() if k not in ('type','value')},s['nodes']);dumps(ctx);dumps(o)
    return sid,sub,p,o,ctx,statement,fs,q,off,repaired
