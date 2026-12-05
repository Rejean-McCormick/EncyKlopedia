"""Bounded dossier discovery using V9's indexed source coordinates.
No admission, mapping approval, or source materialization occurs here.
"""
from contextlib import closing, ExitStack
from pathlib import Path
from . import mesh
from .production import QID, digest
from encyk_v9 import codec
from encyk_v9.references import ro, index_signature


def checked(db, sql, params, table, key):
    plan = [r[3] for r in db.execute('EXPLAIN QUERY PLAN '+sql, params)]
    if not any('SEARCH '+table in x and (key+'=' in x or (table=='wiki_pages' and key=='page_id' and 'USING INTEGER PRIMARY KEY (rowid=?)' in x)) for x in plan):
        raise ValueError('Required indexed lookup unavailable: '+table+'.'+key)
    return db.execute(sql,params).fetchall()


def tasks(ref, definition):
    # UNESCO matches remain candidates. Reviewed acquisition seeds are separate.
    seeds = {q: 'CATALOGUE_CANDIDATE' for q in
             (m['qid'] for m in ref['mapping_candidates'])}
    if definition and definition['review_status']=='REVIEWED_FOR_PRIVATE_ACQUISITION':
        seeds.update({q:'REVIEWED_SEED' for q in definition['topic']['seeds']})
    labels = {ref['documentary_reference'].get('label_en')}
    # Only English labels in the English Wikipedia index; no guessed translations.
    for a in ref['aliases']:
        if a.get('lang',a.get('language'))=='en':
            labels.add(a.get('alias'))
    rows=[]
    for title in sorted(x for x in labels if isinstance(x,str) and x.strip()):
        rows.append(['TITLE',title.replace(' ','_'),None,'DOCUMENTARY_LABEL'])
    for q,kind in sorted(seeds.items()):
        if not QID.fullmatch(q):raise ValueError('Invalid seed')
        rows.append(['DIRECT',q,None,kind])
        for prop in (31,279,361,106,101):
            if (q,prop)==('Q5',31):continue
            rows.append(['HUMAN' if prop in (106,101) else 'GRAPH',q,prop,kind])
    return rows


def window(root,key,wiki,index,limit=100,cursor=None):
    """At most limit index rows per window, one deterministic route at a time.
    A route may return zero usable candidates without being exhausted.
    """
    if type(limit) is not int or not 1<=limit<=1000:raise ValueError('Invalid discovery limit')
    ref=mesh.reference(root,key);folder=root/'mesh/dossiers'/key
    d,h=mesh.definition(root,key) if (folder/'head.json').exists() else (None,None)
    routes=tasks(ref,d);wiki=Path(wiki).resolve(strict=True);index=Path(index).resolve(strict=True)
    pin={'dossier_id':key,'reference_sha256':digest(folder/'reference.json'),
         'definition_sha256':h,'wiki_signature':index_signature(wiki),'index_signature':index_signature(index),
         'routes_sha256':codec.sha(codec.dumps(routes))}
    pos=0;after=0
    if cursor is not None:
        if not isinstance(cursor,dict) or cursor.get('pin')!=pin:raise ValueError('Discovery cursor stale or unrelated')
        pos=cursor.get('route');after=cursor.get('after')
        if type(pos) is not int or not 0<=pos<=len(routes) or type(after) is not int or after<0:raise ValueError('Invalid discovery cursor')
    out=[];examined=0;route_info=None
    if pos<len(routes):
        family,anchor,prop,kind=routes[pos];route_info={'family':family,'anchor':anchor,'property':('P'+str(prop)) if prop else None,'anchor_status':kind}
        with ExitStack() as stack:
            w=stack.enter_context(closing(ro(wiki)));wd=stack.enter_context(closing(ro(index)))
            if str(dict(wd.execute('SELECT key,value FROM meta')).get('complete')).lower() not in ('1','true'):raise ValueError('Incomplete Wikidata index')
            if family=='TITLE':
                sql='SELECT DISTINCT page_id,title,latest_revision FROM wiki_pages WHERE title=? AND page_id>? AND ns=0 AND redirect=0 ORDER BY page_id LIMIT ?'
                rows=checked(w,sql,(anchor,after,limit+1),'wiki_pages','title')
                for r in rows[:limit]:
                    qs=checked(w,'SELECT DISTINCT qid FROM wiki_qid WHERE page_id=? ORDER BY qid LIMIT 2',(r[0],),'wiki_qid','page_id')
                    out.append({'page_id':str(r[0]),'title':r[1],'revision_id':str(r[2]) if r[2] is not None else None,'qid':qs[0][0] if len(qs)==1 and QID.fullmatch(qs[0][0] or '') else None,'route':route_info,'state':'DISCOVERY_CANDIDATE'})
            elif family=='DIRECT':
                sql='SELECT DISTINCT page_id FROM wiki_qid WHERE qid=? AND page_id>? ORDER BY page_id LIMIT ?'
                rows=checked(w,sql,(anchor,after,limit+1),'wiki_qid','qid')
                for r in rows[:limit]:
                    ps=checked(w,'SELECT title,latest_revision FROM wiki_pages WHERE page_id=? AND ns=0 AND redirect=0 LIMIT 2',(r[0],),'wiki_pages','page_id')
                    if len(ps)==1:out.append({'page_id':str(r[0]),'title':ps[0][0],'revision_id':str(ps[0][1]) if ps[0][1] is not None else None,'qid':anchor,'route':route_info,'state':'DISCOVERY_CANDIDATE'})
            else:
                sql='SELECT DISTINCT subject_id FROM entity_edge WHERE target_id=? AND property_id=? AND subject_id>? AND best_rank>0 ORDER BY subject_id LIMIT ?'
                rows=checked(wd,sql,(int(anchor[1:]),prop,after,limit+1),'entity_edge','target_id')
                for r in rows[:limit]:
                    if family=='HUMAN' and not checked(wd,'SELECT 1 FROM entity_edge WHERE subject_id=? AND property_id=31 AND target_id=5 AND best_rank>0 LIMIT 1',(r[0],),'entity_edge','subject_id'):continue
                    q='Q'+str(r[0])
                    if QID.fullmatch(q):out.append({'qid':q,'route':route_info,'edge':{'subject':q,'property':'P'+str(prop),'object':anchor},'state':'DISCOVERY_CANDIDATE'})
            examined=min(len(rows),limit)
            if len(rows)>limit:after=rows[limit-1][0]
            else:pos+=1;after=0
    if index_signature(wiki)!=pin['wiki_signature'] or index_signature(index)!=pin['index_signature']:raise ValueError('Source index changed during discovery')
    return {'format':'encyk.v10.dossier-discovery/1','pin':pin,'route':route_info,'routes_total':len(routes),'rows_examined':examined,'candidates':out,'complete':pos==len(routes),'cursor':{'pin':pin,'route':pos,'after':after},'publication_authorized':False,'note':'Read-only candidate coordinates; no mapping, semantic equivalence or evidence admission. Graph candidates require subsequent acquisition.'}
