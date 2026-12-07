"""Private V10 documentary selection, using the V9 SEL transport and validator.
Selection is per immutable batch and route, never a global exclusion.
"""
from __future__ import annotations
import re, uuid, collections
from pathlib import Path
from .production import load, write, digest, safe, BATCH
from encyk_v9 import codec, sdk, validation

SEL=re.compile(r'SEL-[0-9a-f]{32}\Z')

def pages(root,rs,batch_id):
    if not BATCH.fullmatch(batch_id) or not any(r['batch_id']==batch_id for r in rs):raise ValueError('Unknown batch')
    folder=root/'batches'/batch_id;result={}
    for row in load(folder/'documentary-sources.json')['documents']:
        key='wiki-en:'+str(row['page_id'])+':'+str(row['revision_id'])
        r=result.setdefault(key,{'row':row,'qids':set()})
        if row['body_sha256']!=r['row']['body_sha256']:raise ValueError('Conflicting source revision')
        r['qids'].add(row['qid'])
    return folder,result

def export(root,rs,batch_id,offset=0,limit=300,index=None,noise_rules=None,*,mission_id=None,campaign_sha256=None,source_ids=None,discovery_context=None,followup_reasons=None,intellectual_context=None):
    if type(offset) is not int or offset<0 or type(limit) is not int or not 1<=limit<=300:raise ValueError('Invalid SEL window')
    folder,stock=pages(root,rs,batch_id);candidates=[]
    if source_ids is not None:
        if not isinstance(source_ids,list) or len(set(source_ids))!=len(source_ids) or not set(source_ids).issubset(stock):raise ValueError('Invalid SEL source subset')
        wanted=set(source_ids)
        if source_ids!=[k for k in stock if k in wanted]:raise ValueError('SEL source subset order differs from batch')
        stock={k:stock[k] for k in source_ids}
    for key,x in list(stock.items())[offset:offset+limit]:
        row=x['row'];p=safe(folder,row['file'])
        if digest(p)!=row['body_sha256']:raise ValueError('Source changed')
        with p.open(encoding='utf-8') as f: excerpt=f.read(3000)
        routes=[{'route_id':codec.key('route',[key,q]),'qid':q,'origin':'ATTESTED_BATCH_PAGE_QID'} for q in sorted(x['qids'])]
        candidates.append({'candidate_id':key,'title':row['title'],'source_id':key,'route_ids':[r['route_id'] for r in routes],'routes':routes,'excerpt':excerpt,'body_sha256':row['body_sha256']})
    if not candidates:raise ValueError('No source in requested SEL window')
    mid=mission_id or 'SEL-'+uuid.uuid4().hex
    if not SEL.fullmatch(mid):raise ValueError('Invalid mission ID')
    files={'INSTRUCTIONS.md':'Sélection documentaire privée V10. Examine les titres, extraits, routes et définitions. SELECT : source pertinente; REJECT : bruit attesté; HOLD : ambiguïté. Une décision peut viser une route ou toutes les routes du candidat. Ne transforme pas une absence de preuve en rejet. Aucune publication. Retour via SDK V9: decisions [{candidate_id,decision,reason,route_id facultatif}].'}
    if index or noise_rules:
        if not index or not noise_rules:raise ValueError('Both index and noise rules required')
        from .screening import preview
        screening=preview(root,rs,batch_id,index,noise_rules)
        files['noise-preview.json']=codec.dumps({**screening,'suggestions':{k:v for k,v in screening['suggestions'].items() if k in {x['candidate_id'] for x in candidates}}})
        files['INSTRUCTIONS.md']+=' Consulter noise-preview.json : suggestions contextuelles à réexaminer; aucune exclusion automatique.'
    if discovery_context is not None:
        from .discovery_context import validate
        ctx=validate(root,rs,batch_id,discovery_context)
        window_ids={x['candidate_id'] for x in candidates}
        files['discovery-context.json']=codec.dumps({k:v for k,v in ctx.items() if k not in ('matched','unacquired_leads','link_windows')}|{'matched':{k:v for k,v in ctx['matched'].items() if k in window_ids},'unacquired_leads_count':len(ctx['unacquired_leads'])})
        files['INSTRUCTIONS.md']+=' Les observations de discovery-context.json sont des pistes, pas des identités attestées ni des preuves. Sélectionner uniquement les sources du lot.'
    if intellectual_context is not None:
        from .intellectual_followup import validate
        ids=validate(root,rs,batch_id,intellectual_context)
        if source_ids!=ids:raise ValueError('Intellectual context scope differs from SEL scope')
        window={x['candidate_id'] for x in candidates}
        files['intellectual-context.json']=codec.dumps({**intellectual_context,'sources':[x for x in intellectual_context['sources'] if x['source_id'] in window]})
        files['INSTRUCTIONS.md']+=' Consulter intellectual-context.json : dimensions explicitement à approfondir, sélectionner selon la pertinence réelle sans présumer leur couverture.'
    if followup_reasons:
        files['followup.json']=codec.dumps({x['candidate_id']:followup_reasons[x['candidate_id']] for x in candidates})
        files['INSTRUCTIONS.md']+=' Réexaminer les réserves de followup.json; ne pas répéter les sources déjà traitées sans nécessité.'
    defs={p.stem:load(p) for p in sorted((folder/'mesh-definitions').glob('*.json'))}
    if defs:files['mesh-definitions.json']=codec.dumps(defs)
    from .mission_support import add_sdk
    add_sdk(files)
    files['INSTRUCTIONS.md']+='\nSDK autonome après extraction : python -m encyk_v9.sdk build mission.zip --data data.json.\n'
    m={'format':'encyk.v9.pack/1','kind':'SEL','generation_id':'v10-private-'+digest(folder/'receipt.json')[:32],'mission_id':mid,'batch_id':batch_id,'batch_receipt_sha256':digest(folder/'receipt.json'),'producer':'EncyKlopedia V10','source_scope':[],'facets':[],'candidates':candidates,'offset':offset,'next_offset':offset+len(candidates),'publication_authorized':False,'files':{k:codec.sha(v) for k,v in files.items()}}
    from .reference_library import pin
    m['reference_library']=pin(root)
    if campaign_sha256:m['campaign_sha256']=campaign_sha256
    from .posts import assert_available
    assert_available(root,rs,m)
    m['manifest_sha256']=codec.sha(codec.dumps(m));files['manifest.json']=codec.dumps(m);raw=codec.pack(files);codec.unpack(raw)
    dest=root/'selections'/mid;dest.mkdir(parents=True,exist_ok=True)
    if (dest/'mission.zip').exists():raise ValueError('SEL mission already exists')
    codec.atomic(dest/'mission.zip',raw);sdk.read_pack(dest/'mission.zip')
    return {'mission':str(dest/'mission.zip'),'candidates':len(candidates),'next_offset':m['next_offset']}

def ingest(root,rs,mission,returned):
    m,_=sdk.read_pack(mission);mid=m.get('mission_id','')
    if not SEL.fullmatch(mid) or m['kind']!='SEL' or Path(mission).resolve()!=(root/'selections'/mid/'mission.zip').resolve():raise ValueError('Original SEL mission required')
    folder,_=pages(root,rs,m['batch_id'])
    if digest(folder/'receipt.json')!=m['batch_receipt_sha256']:raise ValueError('Source batch changed')
    p=Path(returned)
    if p.stat().st_size>128*1024*1024:raise ValueError('Return too large')
    raw=p.read_bytes()
    if p.suffix.lower()=='.zip':
        files=codec.unpack(raw)
        if set(files)!={'return.json'}:raise ValueError('Invalid return bundle')
        raw=files['return.json']
    d=codec.loads(raw)
    if d.get('format')!='encyk.v9.return/1' or any(d.get(k)!=m[k] for k in ('mission_id','generation_id','manifest_sha256','kind')) or type(d.get('canonical_admissions')) is not int or d['canonical_admissions']!=0 or d.get('publication_authorized') is not False:raise ValueError('SEL envelope mismatch')
    if not isinstance(d.get('decisions'),list):raise ValueError('Missing decisions')
    allowed={x['candidate_id']:set(x['route_ids']) for x in m['candidates']};states={k:{} for k in allowed}
    for item in d['decisions']:
        cid,choice,reason,route=validation.sel_decision(item,allowed)
        for r in ({route} if route else allowed[cid]):
            if r in states[cid]:raise ValueError('Duplicate decision')
            states[cid][r]={'decision':choice,'reason':reason}
    outcomes={}
    for k,routes in allowed.items():
        r={r:states[k].get(r,{'decision':'HOLD','reason':'No explicit decision'}) for r in sorted(routes)};choices={x['decision'] for x in r.values()}
        outcomes[k]={'state':'SELECT' if 'SELECT' in choices else 'REJECT' if choices=={'REJECT'} else 'HOLD','routes':r}
    result={'format':'encyk.v10.sel-result/1','mission_id':mid,'batch_id':m['batch_id'],'manifest_sha256':m['manifest_sha256'],'return_sha256':codec.sha(codec.dumps(d)),'counts':dict(collections.Counter(r['state'] for r in outcomes.values())),'outcomes':outcomes,'publication_authorized':False}
    dest=root/'selections'/mid/'result.json'
    if dest.exists():
        if load(dest)!=result:raise ValueError('Conflicting or changed SEL result')
    else:
        write(root/'selections'/mid/'return.json',d);write(dest,result)
    return result

def selected(root,rs,mid,batch_id):
    if not SEL.fullmatch(mid):raise ValueError('Invalid SEL ID')
    folder=root/'selections'/mid
    result=ingest(root,rs,folder/'mission.zip',folder/'return.json')
    if result['batch_id']!=batch_id:raise ValueError('SEL belongs to different batch')
    return {k for k,r in result['outcomes'].items() if r['state']=='SELECT'}
