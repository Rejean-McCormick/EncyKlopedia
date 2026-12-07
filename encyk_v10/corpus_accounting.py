"""Explicit full local index inventory. Read-only source connection, no guessed
Wikipedia size, no change to a source, no claim that a returned page is exhaustive.
"""
from contextlib import closing
from pathlib import Path
from collections import Counter, defaultdict
import re,sqlite3
from encyk_v9.references import index_signature
from .production import load
from .semantic_stock import connect,sync

SID=re.compile(r'wiki-en:([0-9]+):([0-9]+)\Z')


def inventory(root,rs,wiki_path):
    path=Path(wiki_path).resolve(strict=True);epoch=index_signature(path)
    acquired={};gaps=Counter()
    for r in rs:
        f=root/'batches'/r['batch_id']/'documentary-sources.json'
        if not f.is_file():continue
        d=load(f)
        for row in d['documents']:
            key=(str(row['page_id']),str(row['revision_id']));h=row['body_sha256']
            if key in acquired and acquired[key]!=h:raise ValueError('Conflicting bytes for same page revision')
            acquired[key]=h
        gaps.update(x.get('reason','UNKNOWN') for x in d['gaps'])
    with closing(connect(root)) as stock:
        sync(root,stock);returned={};words=0;conflicts=[];declarations=defaultdict(set)
        for sid,h,w in stock.execute('SELECT sid,source_hash,max(words) FROM passage GROUP BY sid,source_hash'):
            match=SID.fullmatch(sid)
            if not match:continue
            key=match.groups()
            if key in returned and returned[key]!=h:conflicts.append(sid)
            returned[key]=h;words+=w
        for sid,h,state in stock.execute('SELECT DISTINCT sid,source_hash,declared_state FROM passage'):
            match=SID.fullmatch(sid)
            if match:declarations[match.groups()].add(state)
    if conflicts or any(key in acquired and acquired[key]!=h for key,h in returned.items()):raise ValueError('Conflicting page revision evidence')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=30)) as db:
        db.execute('PRAGMA query_only=ON')
        total=db.execute('SELECT count(*) FROM wiki_pages WHERE ns=0 AND redirect=0').fetchone()[0]
        query='SELECT count(*) FROM wiki_pages p WHERE p.ns=0 AND p.redirect=0 AND EXISTS (SELECT 1 FROM wiki_qid q WHERE q.page_id=p.page_id)'
        if not any('SEARCH' in r[3] and 'page_id=' in r[3] for r in db.execute('EXPLAIN QUERY PLAN '+query)):raise ValueError('Indexed wiki_qid page lookup required for full inventory')
        linked=db.execute(query).fetchone()[0]
        def current_keys(keys):
            # Chunk exact page lookups, not title similarity and not a second full scan.
            page_ids=sorted({int(k[0]) for k in keys});found=set()
            for start in range(0,len(page_ids),500):
                chunk=page_ids[start:start+500];sql='SELECT page_id,latest_revision FROM wiki_pages WHERE ns=0 AND redirect=0 AND page_id IN ('+','.join('?' for _ in chunk)+')'
                found.update((str(a),str(b)) for a,b in db.execute(sql,chunk) if (str(a),str(b)) in keys)
            return found
        current_acquired=len(current_keys(acquired));current_return_keys=current_keys(returned);current_returned=len(current_return_keys)
        state_counts=Counter()
        for key in current_return_keys:
            states=declarations[key]
            # Preserve disagreement rather than adjudicating declarations.
            if len(states)!=1:state_counts['mixed_declarations']+=1
            else:state_counts[next(iter(states))]+=1
    if index_signature(path)!=epoch:raise ValueError('Wiki index changed during inventory')
    return {'format':'encyk.v10.corpus-accounting/1','wiki_index_signature':epoch,'indexed_main_nonredirect_pages':total,'indexed_pages_with_qid':linked,'indexed_pages_without_qid':total-linked,'current_revisions_acquired':current_acquired,'current_revisions_with_enr_return':current_returned,'current_revisions_not_acquired':total-current_acquired,'current_revisions_without_enr_return':total-current_returned,'current_revision_coverage_declarations':dict(state_counts),'historical_or_outside_acquired_revisions':len(acquired)-current_acquired,'historical_or_outside_returned_revisions':len(returned)-current_returned,'returned_unique_revision_words':words,'document_gaps':dict(gaps),'publication_authorized':False,'note':'Current revision with a return is not exhaustive extraction. Main namespace nonredirect inventory is an index-based upper scope; disambiguation/noise not removed. No extrapolation of full dump words; no unsupported page-without-QID acquisition.'}


def foundation_count(index):
    path=Path(index).resolve(strict=True);epoch=index_signature(path)
    sql='SELECT count(DISTINCT subject_id) FROM entity_edge WHERE target_id=5 AND property_id=31 AND best_rank>0'
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=30)) as db:
        db.execute('PRAGMA query_only=ON')
        marker=db.execute("SELECT value FROM meta WHERE key='complete'").fetchone()
        if not marker or str(marker[0]).lower() not in ('1','true'):raise ValueError('Wikidata index incomplete')
        plan=[str(r[3]) for r in db.execute('EXPLAIN QUERY PLAN '+sql)]
        if not any('SEARCH' in s and 'target_id=' in s for s in plan):raise ValueError('Indexed inverse human lookup required')
        n=db.execute(sql).fetchone()[0]
    if index_signature(path)!=epoch:raise ValueError('Wikidata index changed')
    return {'indexed_human_subjects':n,'definition':'DISTINCT_P31_Q5_BEST_RANK_POSITIVE','index_signature':epoch,'query_plan':plan}


def residual_window(root,wiki_path,limit=300,after=0,epoch=None,scan_budget=10000):
    """Read-only residual page lead window. No implicit dossier or fabricated QID.
    Cursor is valid only for this source index epoch; no canonical admissions.
    """
    if type(limit) is not int or not 1<=limit<=1000 or type(after) is not int or after<0 or type(scan_budget) is not int or not limit<=scan_budget<=100000:raise ValueError('Invalid residual window budget')
    path=Path(wiki_path).resolve(strict=True);h=index_signature(path)
    if after and epoch!=h:raise ValueError('Residual cursor needs matching source index signature')
    sql='SELECT page_id,latest_revision,title FROM wiki_pages WHERE page_id>? AND ns=0 AND redirect=0 ORDER BY page_id LIMIT ?'
    candidates=[];examined=0;last=after;exhausted=False
    with closing(connect(root)) as stock,closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=30)) as db:
        sync(root,stock);db.execute('PRAGMA query_only=ON')
        if not any('SEARCH' in str(r[3]) and ('page_id>?' in str(r[3]) or 'rowid>?' in str(r[3])) for r in db.execute('EXPLAIN QUERY PLAN '+sql,(after,1))):raise ValueError('Indexed page keyset required')
        while len(candidates)<limit and examined<scan_budget:
            rows=db.execute(sql,(last,min(500,scan_budget-examined))).fetchall()
            if not rows:exhausted=True;break
            for page,rev,title in rows:
                last=int(page);examined+=1;sid=f'wiki-en:{page}:{rev}'
                if stock.execute('SELECT 1 FROM passage WHERE sid=? LIMIT 1',(sid,)).fetchone():continue
                qids=sorted({q for (q,) in db.execute('SELECT qid FROM wiki_qid WHERE page_id=?',(page,)) if isinstance(q,str) and re.fullmatch(r'Q[1-9][0-9]*',q)})
                candidates.append({'source_id':sid,'page_id':page,'revision_id':rev,'title':title,'qids':qids,'route':'QID_LEAD' if qids else 'NO_QID_REQUIRES_PAGE_ACQUISITION_CONTRACT'})
                if len(candidates)>=limit:break
    if index_signature(path)!=h:raise ValueError('Wiki index changed during residual window')
    return {'format':'encyk.v10.residual-leads/1','index_signature':h,'after_page_id':after,'next_after_page_id':last,'rows_examined':examined,'exhausted_observed':exhausted,'candidates':candidates,'publication_authorized':False,'note':'No return at observation time; existing open missions may reserve pages. Leads only, not an acquisition plan. A returned but incomplete page is not a proof of exhaustive coverage.'}
