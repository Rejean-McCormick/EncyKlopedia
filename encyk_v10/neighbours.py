"""Bounded, read-only Human Mesh discovery on the same indexed source as V9.
Routes are candidates with attested edge coordinates, not admitted assertions.
"""
from pathlib import Path
from contextlib import closing
from .production import QID
from encyk_v9.references import ro, index_signature

# V9 expand_mesh property sets, kept as the documented discovery policy.
INCOMING=(50,57,61,86,170,176,178,184,185,287,710,112)
OUTGOING=(69,108,800,937,166,463,106,101,19,20,27,1344)

def window(index,anchor,direction='in',limit=100,cursor=None):
    if not isinstance(anchor,str) or not QID.fullmatch(anchor) or direction not in ('in','out') or type(limit) is not int or not 1<=limit<=10000:raise ValueError('Invalid route window')
    index=Path(index).resolve(strict=True);epoch=index_signature(index)
    if cursor is None:after=(0,0)
    else:
        if cursor.get('anchor')!=anchor or cursor.get('direction')!=direction or cursor.get('index_signature')!=epoch:raise ValueError('Cursor belongs to another source or route')
        after=cursor['after']
        if not isinstance(after,list) or len(after)!=2 or any(type(x) is not int or x<0 for x in after):raise ValueError('Invalid cursor')
    props=INCOMING if direction=='in' else OUTGOING
    target,other=('target_id','subject_id') if direction=='in' else ('subject_id','target_id')
    sql=f'SELECT DISTINCT property_id,{other} FROM entity_edge WHERE {target}=? AND property_id IN ({",".join("?" for _ in props)}) AND best_rank>0 AND (property_id>? OR (property_id=? AND {other}>?)) ORDER BY property_id,{other} LIMIT ?'
    with closing(ro(index)) as db:
        info=dict(db.execute('SELECT key,value FROM meta'))
        if str(info.get('complete')).lower() not in ('1','true'):raise ValueError('Wikidata index incomplete')
        plan=[str(x[3]) for x in db.execute('EXPLAIN QUERY PLAN '+sql,(int(anchor[1:]),*props,after[0],after[0],after[1],limit+1))]
        if not any('SEARCH' in x and target+'=' in x for x in plan):raise ValueError('Required source index unavailable; refusing unbounded scan')
        rows=db.execute(sql,(int(anchor[1:]),*props,after[0],after[0],after[1],limit+1)).fetchall()
    if index_signature(index)!=epoch:raise ValueError('Index changed during discovery')
    out=[]
    for p,q in rows[:limit]:
        qid='Q'+str(q)
        if not QID.fullmatch(qid):continue
        out.append({'anchor':anchor,'direction':direction,'property':'P'+str(p),'qid':qid,'subject':qid if direction=='in' else anchor,'object':anchor if direction=='in' else qid,'state':'DISCOVERY_CANDIDATE'})
    last=list(rows[min(limit,len(rows))-1]) if rows else list(after)
    return {'format':'encyk.v10.mesh-neighbours/1','anchor':anchor,'direction':direction,'index_signature':epoch,'routes':out,'complete':len(rows)<=limit,'cursor':{'anchor':anchor,'direction':direction,'index_signature':epoch,'after':last},'publication_authorized':False}
