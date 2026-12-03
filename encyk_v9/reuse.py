"""Reclassification against a resolved proof, never a new acquisition."""
from .store import tx,event
from .codec import sha

def inspect(engine,source_id,limit=100,after=''):
    if type(limit) is not int or not 1<=limit<=500:raise ValueError('Pagination')
    with engine.connection(True) as c:
        c.execute('BEGIN')
        s=c.execute('SELECT id,page,revision,title,hash,words FROM sources WHERE id=?',(source_id,)).fetchone()
        if not s:raise ValueError('Source inconnue')
        rows=c.execute('SELECT DISTINCT a.id,a.subject,a.predicate,a.statement FROM evidence e JOIN claims a ON a.id=e.claim WHERE e.source=? AND a.id>? ORDER BY a.id LIMIT ?',(source_id,after,limit+1)).fetchall();claims=[]
        for row in rows[:limit]:
            a=dict(row);a['facets']=[list(r) for r in c.execute('SELECT branch,concept FROM claim_facets WHERE claim=? ORDER BY branch,concept',(a['id'],))];a['proofs']=[dict(r) for r in c.execute('SELECT id,offset,quote FROM evidence WHERE claim=? AND source=? ORDER BY id LIMIT 20',(a['id'],source_id))];claims.append(a)
        return {'source':dict(s),'claims':claims,'next_cursor':claims[-1]['id'] if len(rows)>limit else None,'coverage':[dict(r) for r in c.execute('SELECT v.mission,m.branch,v.state FROM coverage v JOIN missions m ON m.id=v.mission WHERE v.source=? ORDER BY v.mission',(source_id,))],'authority':'PRIVATE_DRAFT_ONLY'}

def classify(engine,claim,proof,branch,concept,reason):
    if not isinstance(reason,str) or not reason.strip() or len(reason)>4000:raise ValueError('Justification de pertinence obligatoire')
    with engine.connection() as c,tx(c):
        if not c.execute('SELECT 1 FROM facets WHERE branch=? AND concept=?',(branch,concept)).fetchone():raise ValueError('Facette inconnue')
        r=c.execute('SELECT e.claim,e.offset,e.quote,s.id source,s.body,s.hash FROM evidence e JOIN sources s ON s.id=e.source WHERE e.id=?',(proof,)).fetchone()
        if not r or r['claim']!=claim:raise ValueError('Preuve hors assertion')
        if r['offset']<0 or sha(r['body'])!=r['hash'] or r['body'][r['offset']:r['offset']+len(r['quote'])]!=r['quote']:raise ValueError('Preuve non résoluble')
        added=c.execute('INSERT OR IGNORE INTO claim_facets VALUES (?,?,?)',(claim,branch,concept)).rowcount
        if added:event(c,'REUSE_FACET',{'claim':claim,'evidence':proof,'source':r['source'],'source_hash':r['hash'],'branch':branch,'concept':concept,'reason':reason.strip(),'authority':'PRIVATE_DRAFT_ONLY'})
        return {'claim':claim,'branch':branch,'concept':concept,'added':bool(added),'new_claims':0,'new_evidence':0,'new_occurrences':0,'publication_authorized':False}
