"""Monotonic FOUNDATION traversal using committed selection receipts as checkpoints.
A checkpoint is valid only for the exact local index generation. No new store.
"""
from .production import load, digest, QID
from encyk_v9.references import index_signature

SQL='SELECT DISTINCT subject_id FROM entity_edge WHERE target_id=5 AND property_id=31 AND best_rank>0 AND subject_id>? ORDER BY subject_id LIMIT ?'


def frontier(root, rs, epoch):
    after=0
    for r in rs:
        if r['phase']!='FOUNDATION' or 'selection.json' not in r['files']:continue
        path=root/'batches'/r['batch_id']/'selection.json'
        if digest(path)!=r['files']['selection.json']:raise ValueError('FOUNDATION checkpoint source changed')
        scan=load(path).get('foundation_scan')
        if not scan or scan.get('index_signature')!=epoch or scan.get('mode')!='INDEXED_KEYSET':continue
        n=scan.get('after')
        if type(n) is not int or n<0:raise ValueError('Invalid FOUNDATION checkpoint')
        after=max(after,n)
    return after


def query_plan(db):
    plan=[str(row[3]) for row in db.execute('EXPLAIN QUERY PLAN '+SQL,(0,1000))]
    indexed=any('SEARCH' in x and 'target_id=' in x and 'subject_id>?' in x for x in plan)
    return plan,indexed and not any('TEMP B-TREE' in x for x in plan)

def fill(db, root, rs, index, seen, ids, limit, *, require_keyset=False):
    """Fill remaining positions, retaining priority seeds. Never advance past an unselected human."""
    epoch=index_signature(index)
    plan,indexed=query_plan(db)
    if require_keyset and not indexed:raise ValueError("FOUNDATION automatic feed requires existing subject keyset index; no scan started")
    start=frontier(root,rs,epoch) if indexed else 0
    after=start; examined=0; exhausted=False; chosen=set(ids)
    if len(ids)<limit:
        if indexed:
            while len(ids)<limit:
                rows=db.execute(SQL,(after,min(10000,max(1000,limit-len(ids))))).fetchall()
                if not rows:exhausted=True;break
                for row in rows:
                    after=int(row[0]);examined+=1;q='Q'+str(after)
                    if q not in seen and q not in chosen and QID.fullmatch(q):
                        ids.append(q);chosen.add(q)
                        if len(ids)==limit:break
        else:
            # Compatibility for older/synthetic indexes. No persisted cursor or performance claim.
            for row in db.execute('SELECT DISTINCT subject_id FROM entity_edge WHERE target_id=5 AND property_id=31 AND best_rank>0 ORDER BY subject_id'):
                examined+=1;q='Q'+str(row[0])
                if q not in seen and q not in chosen and QID.fullmatch(q):
                    ids.append(q);chosen.add(q)
                    if len(ids)==limit:break
            else:exhausted=True
    if index_signature(index)!=epoch:raise ValueError('FOUNDATION index changed during selection')
    return {'format':'encyk.v10.foundation-scan/1','index_signature':epoch,'mode':'INDEXED_KEYSET' if indexed else 'COMPATIBILITY_SCAN','start_after':start,'after':after,'examined':examined,'exhausted_observed':exhausted,'selected':len(ids)}
