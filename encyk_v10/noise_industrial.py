"""Explicit multi-batch NOISE sampling and conservative SEL learning.
Rules are proposals only. Never infer REJECT from a HOLD or an absent decision.
"""
from contextlib import closing
from pathlib import Path
from collections import defaultdict, Counter, deque
from encyk_v9 import noise,codec,sdk
from encyk_v9.references import index_signature
from . import document_selection as sel, noise_lifecycle as lifecycle
from .production import digest, safe, load, QID


def observations(root,rs,batch,index):
    folder,pages=sel.pages(root,rs,batch);epoch=index_signature(index);history=defaultdict(list)
    # Verify each completed SEL against its original packet; preserve contrary decisions.
    for result in sorted((root/'selections').glob('*/result.json')):
        recorded=load(result)
        if recorded['batch_id']!=batch:continue
        verified=sel.ingest(root,rs,result.parent/'mission.zip',result.parent/'return.json')
        for sid,out in verified['outcomes'].items():history[sid].append({'mission_id':verified['mission_id'],**out})
    rows=[];types={}
    with closing(noise.with_wd(index)) as wd:
        for sid,item in pages.items():
            routes=[{'qid':q,'p31':sorted(noise.types_for(wd,q,types))} for q in sorted(item['qids'])]
            rows.append({'source_id':sid,'title':item['row']['title'],'source_sha256':item['row']['body_sha256'],'routes':routes,'decisions':history[sid]})
    if index_signature(index)!=epoch:raise ValueError('NOISE index changed')
    return folder,pages,epoch,rows


def suggestions(batch,rows):
    """Only families with >=3 explicit unanimous rejected witnesses and no
    observed selected/held member of that exact type family. Human review required.
    Unknown/mixed-type routes never imply a new rule.
    """
    groups=defaultdict(list)
    for row in rows:
        if len(row['routes'])!=1:continue
        types=tuple(row['routes'][0]['p31'])
        if types:groups[types].append(row)
    rules=[]
    for types,items in sorted(groups.items()):
        witnesses=[];contrary=False
        for row in items:
            states={d['state'] for d in row['decisions']}
            if states=={'REJECT'}:witnesses.append(row['source_id'])
            elif states:contrary=True
        if len({row['routes'][0]['qid'] for row in items if row['source_id'] in witnesses})>=3 and not contrary and not any(any(d['state']!='REJECT' for d in row['decisions']) and any(r['p31'] and set(r['p31'])<=set(types) for r in row['routes']) for row in rows):
            rules.append({'batch_id':batch,'scope':'BATCH_TYPE_FAMILY','anchor':'*','p31':list(types),'include_subclasses':False,'reason':'Candidate from unanimous explicit SEL rejects; review all matches before activation','witnesses':witnesses[:100]})
    return rules


def export(root,rs,batches,index,output,limit=100):
    if not 1<=len(batches)<=10 or len(set(batches))!=len(batches) or type(limit) is not int or not 1<=limit<=300:raise ValueError('1–10 unique batches; 1–300 samples per batch')
    out=Path(output)
    if out.exists():raise ValueError('Output exists')
    files={};pins={}
    for batch in batches:
        folder,pages,epoch,rows=observations(root,rs,batch,index);rules=suggestions(batch,rows)
        # Negative/ambiguous witnesses first, then round-robin by observed type family.
        chosen=[];chosen_ids=set();groups=defaultdict(deque)
        for row in rows:
            if row['decisions'] and any(d['state']!='SELECT' for d in row['decisions']) and len(chosen)<limit:chosen.append(row);chosen_ids.add(row['source_id'])
            groups[tuple(sorted({q for r in row['routes'] for q in r['p31']}))].append(row)
        while len(chosen)<limit and groups:
            for k in sorted(list(groups)):
                items=groups[k]
                while items and items[0]['source_id'] in chosen_ids:items.popleft()
                if not items:del groups[k];continue
                row=items.popleft();chosen.append(row);chosen_ids.add(row['source_id'])
                if not items:del groups[k]
                if len(chosen)>=limit:break
        for row in chosen:
            p=safe(folder,pages[row['source_id']]['row']['file'])
            if digest(p)!=row['source_sha256']:raise ValueError('Source changed')
            with p.open(encoding='utf8') as f:row['excerpt']=f.read(3000)
        files[batch+'.json']=codec.dumps({'batch_id':batch,'sample':chosen,'stock_count':len(rows),'type_families':len({tuple(sorted({q for r in x['routes'] for q in r['p31']})) for x in rows}),'suggested_rules':rules,'decision_counts':dict(Counter(d['state'] for x in rows for d in x['decisions']))})
        pins[batch]={'batch_receipt_sha256':digest(folder/'receipt.json'),'index_signature':epoch,'samples':len(chosen),'suggestions':len(rules)}
    files['INSTRUCTIONS.md']='Calibrer le bruit de chaque lot dans son contexte. Les règles proposées sont uniquement des hypothèses. Conserver les routes alternatives, les ambiguïtés et les preuves. Proposer un JSON liste par lot, compatible avec noise-calibrate; jamais activer automatiquement. Trois témoins distincts, motif explicite, P31 attestés, scope BATCH_TYPE_FAMILY et anchor * seulement pour une famille de ce lot. Aucun HOLD ne constitue un rejet.'
    manifest={'format':'encyk.v10.noise-calibration-sample/1','batches':pins,'files':{k:codec.sha(v) for k,v in files.items()},'publication_authorized':False};files['manifest.json']=codec.dumps(manifest);raw=codec.pack(files);codec.unpack(raw);codec.atomic(out,raw)
    return {'output':str(out),'sha256':codec.sha(raw),'batches':pins,'publication_authorized':False}


def active_plan(root,rs,batch):
    index,rules=lifecycle.active_inputs(root,rs,batch)
    if not index:raise ValueError('Explicit active NOISE calibration required')
    from .screening import preview
    r=preview(root,rs,batch,index,rules)
    return {'calibration_sha256':lifecycle.status(root,batch)['calibration_sha256'],'preview_sha256':codec.sha(codec.dumps(r)),'excluded_source_ids':[k for k,v in r['suggestions'].items() if v['suggestion']=='REVIEW_NOISE'],'publication_authorized':False}
