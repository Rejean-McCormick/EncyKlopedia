"""Recover the portable V9 SDK and bounded Human Mesh reference context."""
from pathlib import Path
from .production import QID, MESH_PROPS


def add_sdk(files):
    from encyk_v9 import sdk
    base = Path(sdk.__file__).parent
    for name in ('__init__.py', 'codec.py', 'validation.py', 'sdk.py'):
        files['encyk_v9/'+name] = (base/name).read_bytes()


def human_context(wd, rs, scope):
    """Indexed observations only; never extend ENR allowed nodes or claims."""
    humans = {q for r in rs if r['phase']=='FOUNDATION' for q in r['qids']}
    result = {'authority':'REFERENCE_ONLY_NOT_SOURCE_EVIDENCE', 'sources':{},
              'limits':{'max_nodes_per_source':100,'max_edges_per_node_direction':30,'max_relations_per_source':200,'max_relations_per_mission':4000}}
    if not humans:
        result['state']='NO_FOUNDATION_BATCH'; return result
    if not wd.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='entity_edge'").fetchone():
        result['state']='INDEX_UNAVAILABLE'; return result
    props=sorted(int(p[1:]) for p in MESH_PROPS)
    remaining=4000
    cache={}
    for s in scope:
        ids=sorted({n['id'] for n in s['nodes'] if QID.fullmatch(n['id'])})
        people=set(ids)&humans; links=set(); truncated=len(ids)>100; unavailable=False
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
                    if not QID.fullmatch(v) or not (v in humans or q in humans):continue
                    people.update({v,q}&humans);links.add((q,'P'+str(p),v) if anchor=='subject_id' else (v,'P'+str(p),q))
        chosen=sorted(links)[:min(200,remaining)];truncated |= len(chosen)<len(links);remaining-=len(chosen)
        result['sources'][s['source_id']]={'people':sorted(people),'relations':[{'subject':a,'property':b,'object':c} for a,b,c in chosen],'truncated':truncated,'index_route_unavailable':unavailable}
    result['state']='BOUNDED_OBSERVATIONS';return result
