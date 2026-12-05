"""Independent counter-analysis of immutable documentary candidates.
Uses V9's material-hash/review pattern without writing its registry. A report
is an attributed opinion, not verified independence or a native modification.
"""
import re
from pathlib import Path
from .production import load,write,digest
from .operations import documentary_receipts,MID
from .document_quality import validated,audit
from encyk_v9 import codec,sdk

RID=re.compile(r'REV-[0-9a-f]{32}\Z')

def material(root,mid):
    if not isinstance(mid,str) or not MID.fullmatch(mid):raise ValueError('Invalid ENR ID')
    rec=next((r for r in documentary_receipts(root) if r['mission_id']==mid),None)
    if rec is None:raise ValueError('Completed documentary result required')
    m,sources,accepted,rejected=validated(root,rec);folder=root/'documentary-candidates'/mid
    # Every original proposal, including rejected/deferred proposals, is in scope.
    d=load(folder/'return.json')
    return {'format':'encyk.v10.review-material/1','mission_id':mid,'batch_id':m['batch_id'],'mission_manifest_sha256':m['manifest_sha256'],'mission_zip_sha256':digest(root/'missions'/mid/'mission.zip'),'receipt_sha256':digest(folder/'receipt.json'),'return_sha256':rec['return_logical_sha256'],'candidate_count':len(d['facts']),'publication_authorized':False}

def export(root,mid):
    mat=material(root,mid);h=codec.sha(codec.dumps(mat));rid='REV-'+h[:32];dest=root/'reviews'/rid/'review.zip'
    folder=root/'documentary-candidates'/mid
    files={'material.json':codec.dumps(mat),'mission.zip':(root/'missions'/mid/'mission.zip').read_bytes(),'return.json':(folder/'return.json').read_bytes(),'coverage.json':(folder/'coverage.json').read_bytes(),'enr-issues.json':(folder/'enr-issues.json').read_bytes(),'document-audit.json':codec.dumps(audit(root,mid)),'INSTRUCTIONS.md':'''Contre-analyse documentaire : comparer chaque proposition pertinente à la source exacte, au contexte, aux identités et au sens du prédicat. Distinguer erreur, incertitude, omission et confirmation. Ne pas modifier le patrimoine. Retour JSON: format encyk.v10.counter-report/1, review_id, material_sha256, author, method, limits, observations [{ordinal (index zéro-based ou null pour observation globale), category (SUPPORTED, QUESTIONABLE, CONTRADICTED, MISSING_CONTEXT, OMITTED_KNOWLEDGE, OTHER), reason, source_id (optionnel)}], canonical_admissions: 0, publication_authorized: false. L'indépendance effective reste à établir; ne pas prétendre à une certification.'''}
    spec={'format':'encyk.v10.counter-pack/1','review_id':rid,'mission_id':mid,'material_sha256':h,'files':{k:codec.sha(v) for k,v in files.items()}}
    files['review.json']=codec.dumps(spec)
    if dest.exists():
        old,_=read_pack(dest)
        if old!=spec:raise ValueError('Conflicting review packet')
    else:
        raw=codec.pack(files);codec.unpack(raw);codec.atomic(dest,raw);read_pack(dest)
    return {'review_id':rid,'mission':str(dest),'material_sha256':h,'publication_authorized':False}

def read_pack(path):
    files=codec.unpack(Path(path).read_bytes());s=codec.loads(files.pop('review.json'))
    if s.get('format')!='encyk.v10.counter-pack/1' or not RID.fullmatch(s.get('review_id','')) or s['files']!={k:codec.sha(v) for k,v in files.items()}:raise ValueError('Invalid review packet')
    if codec.sha(codec.dumps(codec.loads(files['material.json'])))!=s['material_sha256'] or s['review_id']!='REV-'+s['material_sha256'][:32]:raise ValueError('Invalid review material pin')
    return s,files

def ingest(root,request,returned):
    s,files=read_pack(request);rid=s['review_id'];folder=root/'reviews'/rid
    if Path(request).resolve()!=(folder/'review.zip').resolve():raise ValueError('Original review packet required')
    mat=material(root,s['mission_id'])
    if codec.sha(codec.dumps(mat))!=s['material_sha256']:raise ValueError('Review material changed')
    parent=root/'documentary-candidates'/s['mission_id']
    if codec.sha(files['mission.zip'])!=mat['mission_zip_sha256'] or codec.sha(codec.dumps(codec.loads(files['return.json'])))!=mat['return_sha256'] or any(files[k]!=(parent/k).read_bytes() for k in ('coverage.json','enr-issues.json')):raise ValueError('Review packet differs from original evidence')
    p=Path(returned)
    if p.stat().st_size>32*1024*1024:raise ValueError('Review return too large')
    raw=p.read_bytes()
    if p.suffix.lower()=='.zip':
        bundle=codec.unpack(raw)
        if set(bundle)!={'review-return.json'}:raise ValueError('Unexpected review return files')
        raw=bundle['review-return.json']
    d=codec.loads(raw)
    if d.get('format')!='encyk.v10.counter-report/1' or any(d.get(k)!=s[k] for k in ('review_id','material_sha256')) or type(d.get('canonical_admissions')) is not int or d['canonical_admissions']!=0 or d.get('publication_authorized') is not False:raise ValueError('Review envelope mismatch')
    if any(not isinstance(d.get(k),str) or not d[k].strip() for k in ('author','method','limits')) or not isinstance(d.get('observations'),list):raise ValueError('Missing review attribution or observations')
    categories={'SUPPORTED','QUESTIONABLE','CONTRADICTED','MISSING_CONTEXT','OMITTED_KNOWLEDGE','OTHER'}
    m,_=sdk.read_pack(root/'missions'/s['mission_id']/'mission.zip');scope={x['source_id'] for x in m['source_scope']};facts=codec.loads(files['return.json'])['facts']
    for o in d['observations']:
        i=o.get('ordinal');sid=o.get('source_id')
        if i is not None and (type(i) is not int or not 0<=i<len(facts)):raise ValueError('Review observation outside scope')
        if o.get('category') not in categories or not isinstance(o.get('reason'),str) or not o['reason'].strip() or (sid is not None and sid not in scope):raise ValueError('Invalid observation')
        if sid is not None and i is not None and isinstance(facts[i],dict) and facts[i].get('source_id')!=sid:raise ValueError('Observation source differs from proposal')
    h=codec.sha(codec.dumps(d));path=folder/'reports'/(h+'.json')
    if path.exists():
        if load(path)!=d:raise ValueError('Historical review modified')
    else:write(path,d)
    return {'review_id':rid,'report_sha256':h,'observations':len(d['observations']),'status':'REVIEW_RECORDED_NOT_QUALIFIED','publication_authorized':False}

def status(root,mid):
    mat=material(root,mid);h=codec.sha(codec.dumps(mat));rows=[]
    for p in sorted((root/'reviews').glob('REV-*/review.zip')):
        s,_=read_pack(p)
        if s['mission_id']!=mid:continue
        for r in sorted((p.parent/'reports').glob('*.json')):
            d=load(r)
            if codec.sha(codec.dumps(d))!=r.stem or d.get('material_sha256')!=s['material_sha256']:raise ValueError('Review report modified')
            rows.append({'review_id':s['review_id'],'report_sha256':r.stem,'author':d['author'],'observations':len(d['observations']),'status':'CURRENT_MATERIAL' if h==s['material_sha256'] else 'OBSOLETE_MATERIAL'})
    return {'mission_id':mid,'reports':rows,'independence':'NOT_VERIFIED','publication_authorized':False}
