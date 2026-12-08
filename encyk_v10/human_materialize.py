"""Verify the acquired HUMAN source cache and use the existing native projector.
No dump access, no canonical admission, no Kit build or source overwrite.
"""
from __future__ import annotations
import gzip, hashlib, importlib, json, shutil, sys, tempfile, time
from contextlib import closing
from pathlib import Path
from . import human_global as h, production as p
from .transfer import storage_guard
from encyk_v9.lock import writer_lock
from encyk_v9.references import index_signature


def _settings(root,config,db):
    path=root/h.REL/'acquisition/state.json'; st=p.load(path); settings=st['settings']; pol=settings['policy']; s=h._state(db)
    _,pin,_=h._epoch(config)
    if (settings.get('format')!='encyk.v10.human-global-acquisition/1' or st['publication_authorized'] is not False or st['state']!='ACQUISITION_COMPLETE' or st['acquired']!=st['priority_total'] or s['state']!='PROFILE_COMPLETE'
        or settings['profile_pin']!=pin or s['pin']!=pin or pol!=h.policy(pol['incoming_min'],pol['outgoing_min'])
        or st['shards']!=(st['acquired']+settings['shard_size']-1)//settings['shard_size']):raise ValueError('Complete matching acquisition required')
    return path,st


def read_shard(work,db,st,number,after):
    """Verify gzip hash, exact original record hash, QIDs and policy keyset."""
    folder=p.safe(work,f'part-{number:08d}'); manifest=folder/'manifest.json'; mh=p.digest(manifest); rec=p.load(manifest); settings=st['settings'];where,args=h._where(settings['policy'])
    expected=[r[0] for r in db.execute('SELECT qid FROM humans WHERE qid>? AND '+where+' ORDER BY qid LIMIT ?',(after,*args,settings['shard_size']))]
    rawpath=folder/'entities.jsonl.gz'; sha=hashlib.sha256(json.dumps(settings,sort_keys=True).encode()).hexdigest()
    if (not expected or rec['format']!='encyk.v10.human-source-shard/1' or rec['publication_authorized'] is not False or rec['settings_sha256']!=sha or rec['qids']!=expected or rec['compressed_bytes']!=rawpath.stat().st_size or rec['sha256']!=p.digest(rawpath)):raise ValueError('Shard manifest mismatch: '+folder.name)
    meta={x['qid']:x for x in rec['records']};records={}
    if len(meta)!=len(expected) or len(rec['records'])!=len(expected) or set(meta)!={'Q'+str(n) for n in expected}:raise ValueError('Shard record membership mismatch')
    # Bound inflated source bytes per partition; refuse, never truncate. Actual
    # partner projection may allocate several times this amount.
    raw_total=0
    with gzip.open(rawpath,'rb') as f:
        while True:
            line=f.readline(25000002)
            if not line:break
            raw_total+=len(line)
            if len(line)>25000001 or raw_total>512*1024**2:raise ValueError('Source partition exceeds safe raw byte budget')
            if not line.endswith(b'\n'):raise ValueError('Missing source line boundary')
            raw=line[:-1];obj=json.loads(raw);qid=obj.get('id');m=meta.get(qid)
            if not m or qid in records or m['raw_bytes']!=len(raw) or m['sha256']!=hashlib.sha256(raw).hexdigest() or obj.get('type')!='item' or not isinstance(obj.get('claims'),dict):raise ValueError('Invalid source record: '+str(qid))
            records[qid]=obj
    if set(records)!=set(meta):raise ValueError('Incomplete source shard')
    if p.digest(manifest)!=mh or p.digest(rawpath)!=rec['sha256']:raise ValueError('Source shard changed during read')
    return records,expected[-1],rec,mh


def _projector(config):
    c=p.load(config);kr=Path(c['kristalizer']).resolve(strict=True);ark=Path(c['arketype']).resolve(strict=True);fw=Path(c['framework']).resolve(strict=True)
    sys.path.insert(0,str(kr));kt=importlib.import_module('kristalizer.wikidata_topics')
    if Path(kt.__file__).resolve()!=kr/'kristalizer/wikidata_topics.py':raise ValueError('Unexpected Kristalizer module')
    entry=next(x for x in p.load(ark/'catalogue.json')['archetypes'] if x['id']=='ARK-01')
    paths=[*sorted((kr/'kristalizer').glob('*.py')),ark/'catalogue.json',p.safe(ark,entry['file']),fw/'VERSION',*sorted((fw/'tools/v11').glob('*.py')),*sorted((fw/'schemas/v11').glob('*.json'))]
    tool=fw/'tools/v11/qualify_batch_local.py'
    if not tool.is_file():raise ValueError('Missing native Framework qualification')
    pins={str(x):p.digest(x) for x in paths}
    def check():
        if any(p.digest(x)!=v for x,v in pins.items()):raise ValueError('Native partner changed; preserve existing generation')
    def project(records,rec,number,stage):
        # Same native FOUNDATION design and stable per-shard namespace; richer structural vocabulary.
        slug='human-global-'+str(number).zfill(8)
        topic=p.topic(slug,'Human Mesh — '+slug,sorted(records,key=lambda q:int(q[1:])),sorted(set(p.HUMAN_PROPS)|p.MESH_PROPS|{'P61','P710'}))
        rep=kt.project(topic,records,'wikidata-extract-gzip-sha256:'+rec['sha256'],stage/'candidate',['fr','en'],ark,entry)
        if rep['entities_retrieved']!=len(records) or rep['publication_authorized'] is not False or rep['canonical_mutation'] is not False:raise ValueError('Invalid native candidate report')
        cases=[{'id':slug,**{k:'candidate/'+k+'.json' for k in ('registry','graph','crosswalk','catalog')},'locales':['fr','en']}]
        p.write(stage/'native-cases.json',cases);p.run_cmd([sys.executable,'-B',tool,stage/'native-cases.json','--output',stage/'native-report.json']);p.assert_native(stage/'native-report.json',{slug})
        return {k:rep[k] for k in ('assertions','deferred','filtered_statements','namespace_id')}
    return pins,check,project


def run(root,config,*,project=False,max_shards=None,min_free_gib=100):
    root=Path(root).resolve(strict=True);config=Path(config).resolve(strict=True)
    if (max_shards is not None and max_shards<1) or min_free_gib<0:raise ValueError('Invalid bounds')
    base=root/h.REL;work=base/'acquisition';check_storage=storage_guard(root,config);index=Path(p.load(config)['index']);index_pin=index_signature(index)
    check_storage()
    with writer_lock(base/'profile.sqlite'),closing(h.open_ro(base/'profile.sqlite')) as db:
        state_path,st=_settings(root,config,db);source_sha=p.digest(state_path)
        pins,check_partner,convert=_projector(config) if project else ({},lambda:None,None)
        dest=base/('projection-v1' if project else 'audit-v1');dest.mkdir(exist_ok=True);sp=dest/'state.json'
        settings={'source_state_sha256':source_sha,'mode':'NATIVE_CANDIDATE' if project else 'SOURCE_AUDIT','partner_sha256':pins,'properties':sorted(set(p.HUMAN_PROPS)|p.MESH_PROPS|{'P61','P710'}) if project else [],'format':'encyk.v10.human-materialization/1'}
        def check():
            check_storage()
            if p.digest(state_path)!=source_sha or index_signature(index)!=index_pin:raise ValueError('Source generation changed')
            if shutil.disk_usage(root).free<min_free_gib*1024**3:raise ValueError('Free disk floor reached')
        check();check_partner()
        if sp.is_file():
            s=p.load(sp)
            if s['settings']!=settings:raise ValueError('Materialization generation changed')
        else:
            if any(dest.iterdir()):raise ValueError('Materialization files without state')
            s={'settings':settings,'state':'RUNNING','shards':0,'after':0,'humans':0,'source_bytes':0,'output_bytes':0,'assertions':0,'deferred':0,'filtered_statements':0,'elapsed_seconds':0.0,'publication_authorized':False,'canonical_admission':False};p.write(sp,s)
        n=0;start=time.monotonic()
        while s['shards']<st['shards'] and (max_shards is None or n<max_shards):
            check();number=s['shards']+1;records,after,rec,mh=read_shard(work,db,st,number,s['after']);target=dest/f'part-{number:08d}'
            if target.exists():
                receipt=p.load(target/'receipt.json')
                if receipt['source_manifest_sha256']!=mh or receipt['settings']!=settings or receipt['humans']!=len(records) or receipt['after']!=after:raise ValueError('Recovered receipt mismatch')
                for rel,sha in receipt['files'].items():
                    if p.digest(p.safe(target,rel))!=sha:raise ValueError('Recovered output changed')
            else:
                stage=Path(tempfile.mkdtemp(prefix='pending-',dir=dest));extra=convert(records,rec,number,stage) if project else {'assertions':0,'deferred':0,'filtered_statements':0}
                files={x.relative_to(stage).as_posix():p.digest(x) for x in stage.rglob('*') if x.is_file()};outbytes=sum((stage/x).stat().st_size for x in files)
                receipt={'settings':settings,'source_manifest_sha256':mh,'source_gzip_sha256':rec['sha256'],'humans':len(records),'after':after,'source_bytes':rec['compressed_bytes'],'output_bytes':outbytes,'files':files,'publication_authorized':False,**extra}
                p.write(stage/'receipt.json',receipt);check();check_partner();stage.rename(target)
            check();s={**s,'shards':number,'after':after,'elapsed_seconds':s['elapsed_seconds']+time.monotonic()-start};start=time.monotonic()
            for k in ('humans','source_bytes','output_bytes','assertions','deferred','filtered_statements'):s[k]+=receipt[k]
            p.write(sp,s);n+=1
            print('HUMAN '+settings['mode']+':',s['humans'],'/',st['acquired'],'shards',number,'assertions',s['assertions'],'output bytes',s['output_bytes'],flush=True)
        if s['shards']==st['shards']:
            if s['humans']!=st['acquired'] or s['source_bytes']!=st['bytes'] or s['after']!=st['after']:raise ValueError('Materialization totals mismatch')
            s['state']='COMPLETE';p.write(sp,s)
        return {**s,'source_total':st['acquired'],'source_shards':st['shards'],'native_checks':'PASS_PER_PROJECTED_SHARD' if project and s['shards'] else 'NOT_RUN','independent_qualification':'NOT_ESTABLISHED','scope_note':'Verified source cache or private native candidate partition; no Kit build, no canonical admission, no aggregation with earlier batches. Filtered/deferred statements retained in original source.'}
