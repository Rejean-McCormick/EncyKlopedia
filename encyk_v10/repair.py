"""Targeted repairs via the existing V9 repair SDK; immutable child ENR builds."""
from __future__ import annotations
import re,uuid
from pathlib import Path
from .production import load,write,digest
from .operations import documentary_receipts,MID
from encyk_v9 import codec,sdk,validation

RID=re.compile(r'repair-[0-9a-f]{32}\Z')

def export(root,mission_id,ordinals):
    if not MID.fullmatch(mission_id) or not isinstance(ordinals,list) or not ordinals or any(type(x) is not int for x in ordinals) or len(set(ordinals))!=len(ordinals):raise ValueError('Invalid repair target')
    rec=next((r for r in documentary_receipts(root) if r['mission_id']==mission_id),None)
    if not rec:raise ValueError('Completed documentary result required')
    parent=root/'documentary-candidates'/mission_id;original=root/'missions'/mission_id/'mission.zip';m,files=sdk.read_pack(original)
    d=load(parent/'return.json')
    if codec.sha(codec.dumps(d))!=rec['return_logical_sha256'] or d['manifest_sha256']!=m['manifest_sha256']:raise ValueError('Parent return mismatch')
    issues={x['ordinal']:x for x in load(parent/'enr-issues.json') if 'ordinal' in x};scope={x['source_id']:x for x in m['source_scope']};selected=[]
    for i in ordinals:
        x=issues.get(i);fact=x.get('proposal') if x else None
        if not isinstance(fact,dict) or fact.get('source_id') not in scope:raise ValueError('Issue not individually repairable: '+str(i))
        selected.append({'ordinal':i,'source_id':fact['source_id'],'code':x['reason'],'payload':fact})
    subset=[scope[s] for s in sorted({x['source_id'] for x in selected})];rid='repair-'+uuid.uuid4().hex
    payload={s['file']:files[s['file']] for s in subset};payload['properties.json']=files['properties.json']
    if 'mesh-definitions.json' in files:payload['mesh-definitions.json']=files['mesh-definitions.json']
    payload['INSTRUCTIONS.md']='Corriger uniquement les erreurs listées, avec les sources et identités autorisées. Retour SDK V9 : corrections [{ordinal,fact}]. Le résultat sera un candidat documentaire distinct, non publié.'
    from .mission_support import add_sdk
    add_sdk(payload)
    payload['INSTRUCTIONS.md']+='\nSDK autonome après extraction : python -m encyk_v9.sdk build repair.zip --data data.json --out repair-return.zip.\n'
    spec={'format':'encyk.v9.repair-pack/1','generation_id':m['generation_id'],'request_id':rid,'mission_id':mission_id,'original_return_hash':rec['return_logical_sha256'],'original_manifest_sha256':m['manifest_sha256'],'parent_receipt_sha256':digest(parent/'receipt.json'),'issues':selected,'source_scope':subset,'facets':m['facets'],'files':{k:codec.sha(v) for k,v in payload.items()}}
    if 'reference_library' in m:spec['reference_library']=m['reference_library']
    spec['manifest_sha256']=codec.sha(codec.dumps(spec));payload['repair.json']=codec.dumps(spec);raw=codec.pack(payload);codec.unpack(raw)
    dest=root/'repairs'/rid;dest.mkdir(parents=True,exist_ok=False);codec.atomic(dest/'repair.zip',raw);sdk.read_pack(dest/'repair.zip')
    return {'request_id':rid,'mission':str(dest/'repair.zip'),'issues':len(selected)}

def prepare_return(root,request,returned):
    spec,payload=sdk.read_pack(request);rid=spec.get('request_id','')
    if not RID.fullmatch(rid) or Path(request).resolve()!=(root/'repairs'/rid/'repair.zip').resolve():raise ValueError('Original repair packet required')
    parent_id=spec['mission_id']
    if not MID.fullmatch(parent_id):raise ValueError('Invalid parent mission')
    parent=root/'documentary-candidates'/parent_id
    if digest(parent/'receipt.json')!=spec['parent_receipt_sha256']:raise ValueError('Parent receipt changed')
    if not any(r['mission_id']==parent_id for r in documentary_receipts(root)):raise ValueError('Parent absent')
    m,files=sdk.read_pack(root/'missions'/parent_id/'mission.zip')
    if m['manifest_sha256']!=spec['original_manifest_sha256']:raise ValueError('Parent manifest changed')
    p=Path(returned)
    if p.stat().st_size>128*1024*1024:raise ValueError('Return too large')
    raw=p.read_bytes()
    if p.suffix.lower()=='.zip':
        bundle=codec.unpack(raw)
        if set(bundle)!={'repair-return.json'}:raise ValueError('Unexpected repair return files')
        raw=bundle['repair-return.json']
    d=codec.loads(raw)
    if d.get('format')!='encyk.v9.repair/1' or any(d.get(k)!=spec[k] for k in ('generation_id','request_id','manifest_sha256','original_return_hash')) or type(d.get('canonical_admissions')) is not int or d['canonical_admissions']!=0 or d.get('publication_authorized') is not False:raise ValueError('Repair envelope mismatch')
    if not isinstance(d.get('corrections'),list) or not d['corrections']:raise ValueError('Missing corrections')
    allowed={x['ordinal']:x['source_id'] for x in spec['issues']};sources={s['source_id']:{'body':payload[s['file']].decode('utf8'),'nodes':{n['id'] for n in s['nodes']}} for s in spec['source_scope']};seen=set();facts=[];facets={tuple(x) for x in spec['facets']}
    for x in d['corrections']:
        i=x['ordinal'];f=x['fact']
        if type(i) is not int or i not in allowed or i in seen or f.get('source_id')!=allowed[i]:raise ValueError('Repair outside original issue')
        validation.fact(f,sources,facets);seen.add(i);facts.append(f)
    # Same repair return always maps to the same child mission. The original is immutable.
    child='ENR-'+rid[7:];out={k:v for k,v in files.items() if k!='manifest.json'};new={k:v for k,v in m.items() if k not in ('manifest_sha256','files')};new.update(mission_id=child,repair_parent=parent_id,repair_request=rid,repair_return_sha256=codec.sha(codec.dumps(d)),repair_ordinals=sorted(seen),source_scope=[s for s in m['source_scope'] if s['source_id'] in {f['source_id'] for f in facts}],publication_authorized=False)
    new['files']={k:codec.sha(v) for k,v in out.items()};new['manifest_sha256']=codec.sha(codec.dumps(new));out['manifest.json']=codec.dumps(new);packed=codec.pack(out);codec.unpack(packed)
    dest=root/'missions'/child/'mission.zip'
    if dest.exists():
        if dest.read_bytes()!=packed:raise ValueError('Conflicting child repair')
    else:codec.atomic(dest,packed)
    result={'format':'encyk.v9.return/1','kind':'ENR','generation_id':new['generation_id'],'mission_id':child,'manifest_sha256':new['manifest_sha256'],'canonical_admissions':0,'publication_authorized':False,'facts':facts,'coverage':{s['source_id']:{'state':'incomplete','note':'Targeted correction, not full source review'} for s in new['source_scope']}}
    ret=root/'repairs'/rid/'child-return.json';original=root/'repairs'/rid/'return.json'
    if original.exists() and load(original)!=d:raise ValueError('Conflicting repair return')
    if not original.exists():write(original,d)
    if ret.exists() and load(ret)!=result:raise ValueError('Conflicting child return')
    if not ret.exists():write(ret,result)
    return dest,ret
