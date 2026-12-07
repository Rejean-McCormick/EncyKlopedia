"""Versioned replay of already imported ENR material using the installed partner.
No fabricated native graph schema; original candidates remain immutable. The
replay is an alternative candidate version, never a second additive result.
"""
from pathlib import Path
from contextlib import closing
import sys, uuid, inspect
from encyk_v9 import codec,sdk,validation,enr_contract
from .production import load,write,digest,safe,run_cmd,assert_native
from .operations import documentary_receipt,MID
from .semantic_stock import occurrences


def pins(config):
    """Pin actual implementation files, not inferred partner capabilities."""
    result={}
    for key,paths in {'kristalizer':['kristalizer/documentary.py','kristalizer/wikidata_topics.py'], 'framework':['VERSION','tools/v11/qualify_batch_local.py'], 'kit':['VERSION','contracts/v11-framework-pin.json'], 'arketype':['catalogue.json']}.items():
        base=Path(config[key]).resolve(strict=True)
        for rel in paths:
            p=safe(base,rel)
            if not p.is_file():raise ValueError('Missing partner projection reference '+key+'/'+rel)
            result[key+'/'+rel]=digest(p)
        # Pin Python dependencies and known contract files, not arbitrary data.
        dirs={'kristalizer':['kristalizer'],'framework':['schemas','contracts','tools/v11'],'kit':['schemas','contracts'],'arketype':['schemas','contracts']}[key]
        for name in dirs:
            d=safe(base,name)
            if d.is_dir():
                for path in sorted(d.rglob('*')):
                    if path.is_file() and path.suffix in ('.py','.json') and '__pycache__' not in path.parts:
                        path=safe(base,path.relative_to(base));result[key+'/'+path.relative_to(base).as_posix()]=digest(path)
    return result


def material(root,mid):
    if not MID.fullmatch(mid):raise ValueError('Invalid mission ID')
    rec=documentary_receipt(root,mid)
    if rec is None:raise ValueError('Completed original documentary result required')
    origin=root/'documentary-candidates'/mid;m,files=sdk.read_pack(root/'missions'/mid/'mission.zip');data=load(origin/'return.json')
    if m['mission_id']!=mid or m['batch_id']!=rec['batch_id'] or data.get('manifest_sha256')!=m['manifest_sha256'] or codec.sha(codec.dumps(data))!=rec['return_logical_sha256']:raise ValueError('Original result mismatch')
    batch=root/'batches'/m['batch_id']
    if digest(batch/'receipt.json')!=m['batch_receipt_sha256']:raise ValueError('Original batch changed')
    docs={};sources={}
    for s in m['source_scope']:
        path=safe(batch,s['batch_document']);nodes={n['id'] for n in s['nodes']}
        if digest(path)!=s['sha256'] or codec.sha(files[s['file']])!=s['sha256']:raise ValueError('Pinned source changed')
        docs[s['source_id']]={'path':path,'qids':nodes,'sha256':s['sha256'],'url':s['url'],'language':s['language']};sources[s['source_id']]={'body':files[s['file']].decode('utf8'),'nodes':nodes}
    return rec,m,files,data,docs,sources


def replay_inputs(m,files,data):
    rows=list(occurrences(m,files,data));approved=[];reserves=[];mapping=[]
    for r in rows:
        if r['kind']=='facts' and r['evidence_state']=='VALIDATED_CANDIDATE':
            obj={**r['original'],'start_offset':r['exact_offset']};approved.append(obj);mapping.append(r['id'])
        else:reserves.append(r)
    # Unstructured proposals cannot be promoted mechanically. Every one remains
    # addressable in the reserve, with complete original qualifications.
    return approved,reserves,mapping


def replay(root,config,mid):
    rec,m,files,data,docs,_=material(root,mid);producer=pins(config);origin=root/'documentary-candidates'/mid;origin_hash=digest(origin/'receipt.json')
    version=codec.sha(codec.dumps({'source_receipt_sha256':origin_hash,'partner_files':producer,'procedure':'encyk.v10.reprojection/1'}));base=root/'documentary-reprojections'/mid;dest=base/version
    if dest.exists():
        result=load(dest/'receipt.json')
        if result['version_sha256']!=version or result['original_receipt_sha256']!=origin_hash:raise ValueError('Replay identity changed')
        for n,h in result['files'].items():
            if digest(safe(dest,n))!=h:raise ValueError('Reprojection changed: '+n)
        return result
    from kristalizer import documentary as kd
    if Path(kd.__file__).resolve()!=Path(config['kristalizer']).resolve()/'kristalizer/documentary.py':raise ValueError('Unexpected documentary projector import')
    approved,reserves,mapping=replay_inputs(m,files,data)
    args=(None,'enr-'+mid[4:],'Documentary acquisition '+m['batch_id'],docs,approved,set(codec.loads(files['properties.json'])),config['arketype'],config['kit'],config['framework'])
    inspect.signature(kd.project).bind(*args) # reject incompatible contract before writing
    pending=base/('pending-'+uuid.uuid4().hex);pending.mkdir(parents=True,exist_ok=False)
    write(pending/'input-occurrences.json',{'original_mission_id':mid,'original_receipt_sha256':origin_hash,'submitted_occurrence_ids':mapping,'reserves':reserves})
    report=kd.project(pending/'candidate',*args[1:]);cases=[{'id':mid,**{k:'candidate/'+k+'.json' for k in ('registry','graph','crosswalk','catalog')},'locales':['fr','en']}];write(pending/'native-cases.json',cases)
    nr=pending/'native-report.json';run_cmd([sys.executable,'-B',Path(config['framework'])/'tools/v11/qualify_batch_local.py',pending/'native-cases.json','--output',nr]);assert_native(nr,{mid})
    if pins(config)!=producer or digest(origin/'receipt.json')!=origin_hash:raise ValueError('Partner or original receipt changed during replay')
    result={'format':'encyk.v10.reprojection/1','mission_id':mid,'version_sha256':version,'original_receipt_sha256':origin_hash,'original_assertions':rec['assertions'],'reprojected_assertions':report['assertions'],'reprojected_deferred':report['deferred'],'submitted_facts':len(approved),'retained_reserves':len(reserves),'partner_files':producer,'native_checks':'PASS','publication_authorized':False,'canonical_admission':False,'independent_qualification':'NOT_ESTABLISHED','accumulation_semantics':'ALTERNATIVE_VERSION_NOT_ADDITIVE','files':{p.relative_to(pending).as_posix():digest(p) for p in pending.rglob('*') if p.is_file()}}
    write(pending/'receipt.json',result);pending.rename(dest);return result


def export_probe(config,output):
    """Collect relevant real partner contracts for review, without importing or
    executing any partner. Only source/contract files from named partner trees.
    """
    out=Path(output)
    if out.exists():raise ValueError('Output exists')
    p=pins(config);files={};total=0
    for name,h in p.items():
        key,rel=name.split('/',1);path=safe(Path(config[key]),rel);raw=path.read_bytes();total+=len(raw)
        if codec.sha(raw)!=h:raise ValueError('Partner changed during export')
        if len(files)>=950 or total>96*1024*1024:raise ValueError('Partner probe exceeds transport budget; narrow explicit inputs')
        files[name]=raw
    files['MANIFEST.json']=codec.dumps({'format':'encyk.v10.partner-projection-probe/1','files':p,'publication_authorized':False,'qualification':'NOT_EXECUTED'})
    raw=codec.pack(files);codec.unpack(raw);codec.atomic(out,raw);return {'output':str(out),'sha256':codec.sha(raw),'files':len(p),'publication_authorized':False}
