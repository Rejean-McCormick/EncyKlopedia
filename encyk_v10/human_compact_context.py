"""Bounded, opt-in navigation context from a committed Human Mesh index.
Never authorizes a claim, changes source scope, or writes to the index or source.
"""
from __future__ import annotations
import argparse, json, os
from contextlib import closing
from pathlib import Path
from . import human_compact_index as ix

FORMAT='encyk.v10.human-compact-context/1'
AUTHORITY='DISCOVERY_ONLY_NOT_SOURCE_EVIDENCE_NOT_INDEPENDENT_CORROBORATION'
LIMITS={'anchors_total':40,'anchors_per_group':12,'relations_per_direction':3,'proof_shards':4,'relations_total':80}

def enabled():
    value=os.environ.get('ENCYK_HUMAN_COMPACT_CONTEXT','0')
    ix.need(value in ('0','1'),'Invalid ENCYK_HUMAN_COMPACT_CONTEXT (expected 0 or 1)')
    return value=='1'

def default_db(root):return Path(root)/'operational/human-global-index-v1/index.sqlite'

def build(root,groups,*,db_path=None,index_epoch=None,proof_shard_budget=None):
    """Groups are ordered (source/dossier ID, existing QIDs); one read snapshot.
    Only entity-to-entity candidates; no literal or qualifier reverse coverage.
    Selected shards are checked against their source and compact receipts.
    """
    ix.need(len(groups)<=100 and len({g for g,_ in groups})==len(groups),'Invalid context groups')
    base,path=ix.base_path(root,db_path or default_db(root)); s,acq,pin=ix.snapshot(base)
    if index_epoch is not None:
        ix.need(acq['settings']['profile_pin']['index_signature']==index_epoch,'Context source epoch mismatch')
    groups=[(g,list(dict.fromkeys(qs))) for g,qs in groups]
    for g,qs in groups:
        ix.need(isinstance(g,str) and bool(g),'Invalid group ID')
        for q in qs:ix.num(q,'Q')
    out={g:{'anchors':[],'relations':[],'truncated':len(qs)>LIMITS['anchors_per_group']} for g,qs in groups}
    limits=dict(LIMITS)
    if proof_shard_budget is not None:
        ix.need(type(proof_shard_budget) is int and 1<=proof_shard_budget<=12,'Invalid proof shard budget')
        limits['proof_shards']=proof_shard_budget
    selected=[]; requested=set(); tasks={}; relation_count=0; hydrated={}
    candidates={g:[] for g,_ in groups}; seen={g:set() for g,_ in groups}
    with closing(ix.connect(path)) as db:
        db.execute('BEGIN'); rows=ix.prefix(db,s,pin); coverage=ix.report(db,s,acq,rows)
        # Fair first pass across documents/dossiers; do not spend the entire budget on the first one.
        for i in range(LIMITS['anchors_per_group']):
            for g,qs in groups:
                if i>=len(qs):continue
                q=qs[i]
                if q not in requested and len(requested)>=LIMITS['anchors_total']:
                    out[g]['truncated']=True;continue
                requested.add(q);selected.append((g,q))
        cache={}
        for g,q in selected:
            item=out[g]; n=ix.num(q,'Q')
            if q not in cache:
                member=db.execute('SELECT 1 FROM members WHERE q=?',(n,)).fetchone() is not None
                found={}
                for direction,col in [('outgoing','subject'),('incoming','target')]:
                    found[direction]=db.execute(f'SELECT * FROM edges WHERE {col}=? AND target IS NOT NULL ORDER BY part,pos LIMIT ?',(n,LIMITS['relations_per_direction']+1)).fetchall()
                cache[q]=(member,found)
            member,found=cache[q]; item['anchors'].append({'qid':q,'membership':'INDEXED_SOURCE_SUBJECT' if member else 'NOT_FOUND_IN_INDEXED_SOURCE_SUBJECTS'})
            for direction,edges in found.items():
                if len(edges)>LIMITS['relations_per_direction']:item['truncated']=True
                for e in edges[:LIMITS['relations_per_direction']]:
                    part,pos=e['part'],e['pos']
                    if (part,pos) in seen[g]:continue
                    candidates[g].append(e);seen[g].add((part,pos))
        # Round-robin over groups, one accepted relation per turn. A blocked
        # new shard never prevents later candidates in an already opened shard.
        cursors={g:0 for g,_ in groups}
        while any(cursors[g]<len(candidates[g]) for g,_ in groups):
            for g,_ in groups:
                item=out[g]; queue=candidates[g]
                while cursors[g]<len(queue):
                    e=queue[cursors[g]];cursors[g]+=1;part,pos=e['part'],e['pos']
                    if relation_count>=limits['relations_total'] or (part not in tasks and len(tasks)>=limits['proof_shards']):
                        item['truncated']=True;continue
                    tasks.setdefault(part,{})[pos]=e;item['relations'].append({'part':part,'pos':pos});relation_count+=1
                    break
        for n,wanted in tasks.items():
            receipt,_,edges,graph,proofs=ix.part_data(base,s,n)
            name=f'part-{n:08d}'
            for pos,e in wanted.items():
                ix.need(0<=pos<len(edges) and tuple(e)==edges[pos],'Derived index pointer mismatch')
                a=graph['assertions'][pos];proof=proofs[pos]
                hydrated[n,pos]={'subject':'Q'+str(e['subject']),'property':'P'+str(e['predicate']),'object':'Q'+str(e['target']),
                    'locator':{'part':name,'position':pos,'namespace_id':receipt['namespace_id'],'assertion_id':a['id'],'source_id':proof['KS'],'manifest_sha256':s['manifests'][name], 'source_manifest_sha256':receipt['source_manifest_sha256'],'statement_sha256':proof['statement_sha256']},
                    'has_wikidata_references':proof['has_wikidata_references']}
            del edges,graph,proofs
        for item in out.values():item['relations']=[hydrated[x['part'],x['pos']] for x in item['relations']]
        # Appends are fine; any alteration of the pinned prefix is not.
        now,_,newpin=ix.snapshot(base)
        ix.need(newpin==pin and all(now['manifests'].get(k)==v for k,v in s['manifests'].items()),'Context projection prefix changed')
    return {'format':FORMAT,'authority':AUTHORITY,'coverage':coverage,'limits':limits,'groups':out,'proof_shards_read':len(tasks),
        'scope':'Bounded entity relations only; qualifiers, ranks, literals and reference bodies are not reproduced. Missing relations are not evidence of absence. Never extend authorized IDs or suppress corpus extraction. Resolve full proof via locator.', 'publication_authorized':False,'canonical_admission':False}

def enr(root,scope,index_epoch,*,primary_by_source=None):
    """Use only attested article subjects, never incidental linked nodes.
    Without preparation, only a single authorized node is a bounded fallback;
    production and historical replay always pass explicit primary mappings.
    """
    groups=[]; origins={}
    for s in scope:
        sid=s['source_id']; allowed=list(dict.fromkeys(n['id'] for n in s['nodes'] if isinstance(n.get('id'),str) and n['id'].startswith('Q')))
        q=primary_by_source.get(sid) if primary_by_source is not None else (allowed[0] if len(allowed)==1 else None)
        ix.need(q is None or q in allowed,'Primary outside authorized source scope: '+sid)
        # A generic human class is not an individual article subject for this mesh.
        groups.append((sid,[q] if q and q!='Q5' else []))
        origins[sid]='ATTESTED_PRIMARY' if q and q!='Q5' and primary_by_source is not None else ('SOLE_AUTHORIZED_ANCHOR' if q and q!='Q5' else 'NO_USABLE_PRIMARY')
    result=build(root,groups,index_epoch=index_epoch,proof_shard_budget=12)
    result['selection_policy']='PRIMARY_ONLY_ROUND_ROBIN/1'
    for sid,origin in origins.items():result['groups'][sid]['anchor_origin']=origin
    return result

def mesh(root,rows):
    result=build(root,[(r['definition']['dossier_id'],r['definition']['topic']['seeds']+[x['qid'] for x in r['reference']['mapping_candidates']]) for r in rows],proof_shard_budget=12)
    result['selection_policy']='DOSSIER_ROUND_ROBIN/1'
    return result

def preview_mission(root,path):
    from encyk_v9 import sdk,codec
    m,files=sdk.read_pack(path)
    ix.need(m.get('kind')=='ENR','Expected ENR mission')
    human=codec.loads(files['human_mesh.json']);epoch=human.get('index_signature')
    ix.need(bool(epoch),'Mission missing index epoch')
    scope=m['source_scope'];by_id={s['source_id']:s for s in scope};primary={}
    if 'preparation.json' in files:
        prep=codec.loads(files['preparation.json'])
        for s in prep['sources']:
            sid=s['source_id']
            ix.need(sid in by_id and sid not in primary and s['source_sha256']==by_id[sid]['sha256'],'Preparation scope/hash mismatch')
            old=s.get('primary_qid')
            q=s.get('navigation_primary_qid',old)
            ix.need(old is None or old=='Q5' and q is None or old==q,'Conflicting preparation subjects: '+sid)
            ix.need(q is None or (isinstance(q,str) and q in {n['id'] for n in by_id[sid]['nodes']}),'Preparation subject outside authorized scope: '+sid)
            primary[sid]=q
    context=enr(root,scope,epoch,primary_by_source=primary)
    return {'mission_id':m['mission_id'],'manifest_sha256':m['manifest_sha256'],'source_count':len(scope),'context':context,'sources':[{'source_id':s['source_id'],'title':s['title'],'primary_qid':primary.get(s['source_id']),'relations':len(context['groups'][s['source_id']]['relations']),'truncated':context['groups'][s['source_id']]['truncated']} for s in scope]}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--collection',required=True);p.add_argument('--db');g=p.add_mutually_exclusive_group(required=True);g.add_argument('--qid',action='append');g.add_argument('--mission');p.add_argument('--output')
    a=p.parse_args(argv)
    if a.mission:
        ix.need(a.db is None,'Mission preview uses collection default index');r=preview_mission(a.collection,a.mission)
    else:
        ix.need(len(a.qid)<=LIMITS['anchors_per_group'],'Too many preview anchors');r=build(a.collection,[('preview',a.qid)],db_path=a.db)
    if a.output:
        path=Path(a.output).resolve();ix.need(not path.is_relative_to(Path(a.collection).resolve()),'Preview output must be outside collection')
        with path.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False,indent=2);f.write('\n')
        context=r.get('context',r);print(json.dumps({'output':str(path),'coverage':context['coverage'],'proof_shards_read':context['proof_shards_read'],'sources':r.get('sources',[]),'relations_total':sum(len(g['relations']) for g in context['groups'].values())},ensure_ascii=False,indent=2))
    else:print(json.dumps(r,ensure_ascii=False,indent=2))
    return 0
if __name__=='__main__':raise SystemExit(main())
