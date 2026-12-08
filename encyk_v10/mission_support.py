"""Recover the portable V9 SDK and bounded Human Mesh reference context."""
from pathlib import Path
from .production import QID, MESH_PROPS


def add_sdk(files):
    from encyk_v9 import sdk
    base = Path(sdk.__file__).parent
    for name in ('__init__.py', 'codec.py', 'validation.py', 'sdk.py'):
        files['encyk_v9/'+name] = (base/name).read_bytes()


def human_context(wd, rs, scope, *, root=None, index_epoch=None):
    # Read only the complete, pinned derived inventory; do not load millions of QIDs.
    if root is None:
        return _human_context(wd, rs, scope)
    from contextlib import closing
    from . import human_global as hg
    from .production import load, digest
    path=Path(root)/hg.REL/'profile.sqlite'
    state_path=path.parent/'acquisition/state.json'
    if not path.is_file() or not state_path.is_file():
        return _human_context(wd, rs, scope)
    st=load(state_path)
    if st.get('state')!='ACQUISITION_COMPLETE':
        return _human_context(wd, rs, scope)
    with closing(hg.open_ro(path)) as db:
        db.execute('BEGIN')
        state=hg._state(db);settings=st['settings'];pol=settings['policy']
        if (not state or state['state']!='PROFILE_COMPLETE' or state['pin']!=settings['profile_pin']
            or state['pin']['index_signature']!=index_epoch or st['acquired']!=st['priority_total']
            or pol!=hg.policy(pol['incoming_min'],pol['outgoing_min'])):
            raise ValueError('Global Human Mesh acquisition is stale or inconsistent; no mixed context')
        where,args=hg._where(pol);cache={}
        def member(q):
            if q not in cache:
                cache[q]=bool(db.execute('SELECT 1 FROM humans WHERE qid=? AND '+where,(int(q[1:]),*args)).fetchone())
            return cache[q]
        result=_human_context(wd,rs,scope,member=member)
        result['global_reference']={'format':'encyk.v10.human-global-context/1','profiled':state['profiled_humans'],'selected':st['priority_total'],'acquisition_state':st['state'],'acquisition_state_sha256':digest(state_path),'index_signature':index_epoch,'policy':pol,'authority':'DISCOVERY_ONLY_NOT_SOURCE_EVIDENCE'}
        return result


def _human_context(wd, rs, scope, member=None):
    """Indexed observations only; never extend ENR allowed nodes or claims."""
    humans = {q for r in rs if r['phase']=='FOUNDATION' for q in r['qids']}
    result = {'authority':'REFERENCE_ONLY_NOT_SOURCE_EVIDENCE', 'sources':{},
              'limits':{'max_nodes_per_source':100,'max_edges_per_node_direction':30,'max_relations_per_source':200,'max_relations_per_mission':4000}}
    if not humans and member is None:
        result['state']='NO_FOUNDATION_BATCH'; return result
    if not wd.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='entity_edge'").fetchone():
        result['state']='INDEX_UNAVAILABLE'; return result
    def is_human(q):return q in humans or (member is not None and member(q))
    props=sorted({int(p[1:]) for p in MESH_PROPS}|({61,710} if member is not None else set()))
    remaining=4000
    cache={}
    for s in scope:
        ids=sorted({n['id'] for n in s['nodes'] if QID.fullmatch(n['id'])})
        people={q for q in (ids[:100] if member is not None else ids) if is_human(q)}; links=set(); truncated=len(ids)>100; unavailable=False
        for q in ids[:100]:
            if len(links)>=min(200,remaining):truncated=True;break
            for anchor,other in [('subject_id','target_id'),('target_id','subject_id')]:
                sql=f'SELECT property_id,{other} FROM entity_edge WHERE {anchor}=? AND property_id IN ({",".join("?" for _ in props)}) AND best_rank>0 ORDER BY property_id,{other} LIMIT 31'
                args=(int(q[1:]),*props)
                key=(q,anchor)
                if key not in cache:
                    indexed=any('SEARCH' in str(x[3]) and anchor+'=' in str(x[3]) for x in wd.execute('EXPLAIN QUERY PLAN '+sql,args))
                    cache[key]=wd.execute(sql,args).fetchall() if indexed else None
                rows=cache[key]
                if rows is None:
                    unavailable=True;continue
                truncated |= len(rows)>30
                for p,n in rows[:30]:
                    v='Q'+str(n)
                    if not QID.fullmatch(v) or not 0<n<1000000000 or not (is_human(v) or is_human(q)):continue
                    people.update(x for x in (v,q) if is_human(x));links.add((q,'P'+str(p),v) if anchor=='subject_id' else (v,'P'+str(p),q))
        chosen=sorted(links)[:min(200,remaining)];truncated |= len(chosen)<len(links);remaining-=len(chosen)
        result['sources'][s['source_id']]={'people':sorted(people),'relations':[{'subject':a,'property':b,'object':c} for a,b,c in chosen],'truncated':truncated,'index_route_unavailable':unavailable}
    result['state']='BOUNDED_OBSERVATIONS';return result
