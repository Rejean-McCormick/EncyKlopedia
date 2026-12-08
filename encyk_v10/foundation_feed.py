"""Explicit, one-batch FOUNDATION feed. Operational intent, not a knowledge registry.
Caller holds the collection writer lock. Existing batch receipts remain authoritative.
"""
from pathlib import Path
from contextlib import closing
import sqlite3
from types import SimpleNamespace
import re
from encyk_v9.references import index_signature
from . import production as p

FILE='operational/foundation-feed.json'
ID=re.compile(r'foundation-auto-[0-9]{8}\Z')


def state(root):
    path=root/FILE
    if not path.exists():return {'format':'encyk.v10.foundation-feed/1','next_sequence':1,'pending':None,'last':None,'exhausted_index_signature':None,'publication_authorized':False}
    s=p.load(path)
    if s.get('format')!='encyk.v10.foundation-feed/1' or s.get('publication_authorized') is not False or type(s.get('next_sequence')) is not int or not 1<=s['next_sequence']<=100000000:raise ValueError('Invalid FOUNDATION feed state')
    x=s.get('pending')
    if x is not None and (not isinstance(x,dict) or not ID.fullmatch(x.get('batch_id','')) or type(x.get('entity_limit')) is not int or not 1<=x['entity_limit']<=100000 or not isinstance(x.get('config_sha256'),str) or not isinstance(x.get('index_signature'),str)):raise ValueError('Invalid FOUNDATION feed intent')
    return s


def step(root,rs,config_path,backend,entity_limit,check):
    """At most one batch; resume a persisted intent before allocating another."""
    c,sa,kt=backend;check();epoch=index_signature(c['index']);cfg_sha=p.digest(config_path)
    s=state(root);intent=s['pending']
    if not intent and s['exhausted_index_signature']==epoch:
        return {'state':'INDEX_EXHAUSTED','batch_id':None,'acquired':False,'index_signature':epoch}
    if intent:
        if intent['config_sha256']!=cfg_sha or intent['index_signature']!=epoch:
            raise ValueError('Pending FOUNDATION feed inputs changed; inspect the saved intent before resuming')
        if intent['entity_limit']!=entity_limit:raise ValueError('Pending FOUNDATION feed requires original entity limit '+str(intent['entity_limit']))
    # A manually interrupted selection may overlap the next automatic one.
    # Refuse rather than guessing which one the operator wants to keep.
    for folder in sorted((root/'pending').glob('*')):
        if not folder.is_dir() or (intent and folder.name==intent['batch_id']):continue
        selected=folder/'selection.json'
        if selected.is_file() and p.load(selected).get('pin',{}).get('phase')=='FOUNDATION':
            raise ValueError('Resume manual/pending FOUNDATION batch first: '+folder.name)
    if not intent:
        seq=s['next_sequence']
        while seq<=99999999:
            bid=f'foundation-auto-{seq:08d}'
            if not (root/'batches'/bid).exists() and not (root/'pending'/bid).exists():break
            seq+=1
        else:raise ValueError('FOUNDATION feed identifier range exhausted')
        intent={'batch_id':bid,'entity_limit':entity_limit,'config_sha256':cfg_sha,'index_signature':epoch}
        s['pending']=intent;s['next_sequence']=seq+1;check();p.write(root/FILE,s)
    bid=intent['batch_id'];already=any(r['batch_id']==bid for r in rs)
    a=SimpleNamespace(batch_id=bid,phase='FOUNDATION',limit=intent['entity_limit'],plan=None,reuse_campaign=None,dossier=None,_require_indexed_foundation=True)
    try:
        check();r=p.batch(a,c,sa,kt,root,rs);check()
    except p.FoundationExhausted:
        check()
        if index_signature(c['index'])!=epoch:raise ValueError('FOUNDATION source changed during exhaustion check')
        folder=root/'pending'/bid
        # Only our empty attempt can be removed. Never delete evidence.
        if folder.is_dir() and not any(folder.iterdir()):folder.rmdir()
        s['pending']=None;s['exhausted_index_signature']=epoch;s['last']={'batch_id':bid,'state':'INDEX_EXHAUSTED'};p.write(root/FILE,s)
        return {'state':'INDEX_EXHAUSTED','batch_id':None,'acquired':False,'index_signature':epoch}
    if r['batch_id']!=bid or r['phase']!='FOUNDATION':raise ValueError('Unexpected FOUNDATION batch receipt')
    s['pending']=None;s['exhausted_index_signature']=None;s['last']={'batch_id':bid,'state':'COMMITTED','subjects':len(r['qids']),'documents':r['documents']};check();p.write(root/FILE,s)
    return {'state':'REUSED_COMMITTED' if already else 'COMMITTED','batch_id':bid,'acquired':not already,'subjects':len(r['qids']),'documents':r['documents']}


def status(root,config_path):
    """Read only: existing source signature and EXPLAIN, never run the query."""
    from .foundation import query_plan
    path=Path(p.load(config_path)['index']).resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=2)) as db:
        db.execute('PRAGMA query_only=ON');plan,ok=query_plan(db)
    return {'format':'encyk.v10.foundation-feed-status/1','index_signature':index_signature(path),'keyset_available':ok,'query_plan':plan,'intent':state(root),'publication_authorized':False}


def acquire(root, config_path, *, entity_limit=1000, batch_count=1):
    """Explicit independent acquisition budget. No posts/campaign mutations.

    The existing batch builder also acquires documentary originals. This is
    independent of *AI processing*, not a new Wikidata-only storage contract.
    Each iteration releases the collection writer lock; stop on any failure.
    """
    from .transfer import storage_guard
    if type(entity_limit) is not int or not 1 <= entity_limit <= 100000:
        raise ValueError('Invalid entity limit')
    if type(batch_count) is not int or not 1 <= batch_count <= 10:
        raise ValueError('Choose 1 to 10 batches per explicit acquisition')
    root=Path(root).resolve(strict=True);config_path=Path(config_path).resolve(strict=True)
    if not root.is_dir():raise ValueError('Collection absent')
    check_storage=storage_guard(root,config_path)
    cfg_sha=p.digest(config_path)
    def check():
        check_storage()
        if p.digest(config_path)!=cfg_sha:raise ValueError('Configuration changed during acquisition')
    check();backend=p.config(config_path);check()
    rows=[]
    for _ in range(batch_count):
        check()
        with p.lock(root):
            check();rs=p.receipts(root)
            row=step(root,rs,config_path,backend,entity_limit,check)
            check()
            if row['batch_id'] is not None:
                # Also recover the derived collection summary if a preceding
                # attempt committed before finalizing its intent.
                p.summarize(root,p.receipts(root));check()
            rows.append(row)
            print('FOUNDATION ACQUISITION:',row['state'],row.get('batch_id'),row.get('subjects',0),flush=True)
        if row['state']=='INDEX_EXHAUSTED':break
    return {'format':'encyk.v10.foundation-independent-acquisition/1',
            'requested_batches':batch_count,'entity_limit':entity_limit,
            'results':rows,'new_batches':sum(x['acquired'] for x in rows),
            'new_subjects':sum(x.get('subjects',0) for x in rows if x['acquired']),
            'new_documents':sum(x.get('documents',0) for x in rows if x['acquired']),
            'state':'INDEX_EXHAUSTED' if rows[-1]['state']=='INDEX_EXHAUSTED' else 'BUDGET_COMPLETED',
            'ai_posts_unchanged':True,'publication_authorized':False}
