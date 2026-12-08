"""Resumable private HUMAN projection using native candidates and compact storage."""
from __future__ import annotations
import shutil, tempfile, time
from contextlib import closing
from pathlib import Path
from . import human_global as h, human_materialize as m, human_compact as c, production as p
from .transfer import storage_guard
from encyk_v9.lock import writer_lock
from encyk_v9.references import index_signature

REL='projection-compact-v1'
FORMAT='encyk.v10.human-compact-campaign/1'
COUNTS=('humans','source_bytes','output_bytes','assertions','deferred','filtered_statements')

def bytes_in(path):return sum(f.stat().st_size for f in path.rglob('*') if f.is_file())

def run(root,config,*,max_shards=None,min_free_gib=100,level=3):
    root=Path(root).resolve(strict=True);config=Path(config).resolve(strict=True)
    if (max_shards is not None and max_shards<1) or min_free_gib<0 or not 1<=level<=9:raise ValueError('Invalid bounds')
    base=root/h.REL;work=base/'acquisition';dest=base/REL;sp=dest/'state.json';check_storage=storage_guard(root,config);index=Path(p.load(config)['index']);index_pin=index_signature(index)
    floor=min_free_gib*1024**3
    def space(extra=0):
        check_storage()
        if shutil.disk_usage(root).free<floor+extra:raise ValueError('Free disk floor or temporary headroom reached')
    space()
    with writer_lock(base/'profile.sqlite'),closing(h.open_ro(base/'profile.sqlite')) as db:
        source_path,st=m._settings(root,config,db);source_sha=p.digest(source_path)
        pins,partner_check,convert=m._projector(config)
        framework=Path(p.load(config)['framework']).resolve(strict=True)
        code_paths=[Path(x.__file__).resolve() for x in (h,m,c,p)]+[Path(__file__).resolve()]
        code_pins={x.name:p.digest(x) for x in code_paths}
        settings={'format':FORMAT,'source_state_sha256':source_sha,'mode':'NATIVE_COMPACT_CANDIDATE','partner_sha256':pins,'code_sha256':code_pins,'gzip_level':level,'properties':sorted(set(p.HUMAN_PROPS)|p.MESH_PROPS|{'P61','P710'})}
        def check():
            space()
            if p.digest(source_path)!=source_sha or index_signature(index)!=index_pin:raise ValueError('Source generation changed')
            if any(p.digest(x)!=code_pins[x.name] for x in code_paths):raise ValueError('Compact code changed; preserve existing generation')
            partner_check()
        check();dest.mkdir(exist_ok=True)
        if sp.is_file():
            s=p.load(sp)
            if s['settings']!=settings or s['publication_authorized'] is not False or s['canonical_admission'] is not False:raise ValueError('Compact generation changed')
        else:
            if any(dest.iterdir()):raise ValueError('Compact files without state')
            s={'settings':settings,'state':'RUNNING','shards':0,'after':0,**dict.fromkeys(COUNTS,0),'compact_parts_bytes':0,'manifests':{},'elapsed_seconds':0.0,'publication_authorized':False,'canonical_admission':False};p.write(sp,s)
        if not 0<=s['shards']<=st['shards'] or set(s['manifests'])!={f'part-{i:08d}' for i in range(1,s['shards']+1)}:raise ValueError('Invalid compact checkpoint')
        # Check all committed directory names and the latest checkpoint envelope; individual restore checks every byte.
        existing={x.name for x in dest.glob('part-*')}
        if not set(s['manifests'])<=existing or existing-set(s['manifests'])-{f"part-{s['shards']+1:08d}"}:raise ValueError('Unexpected compact partitions')
        if s['shards']:
            last=f"part-{s['shards']:08d}";r=c.verify_packed(dest/last,s['manifests'][last])
            if r['settings']!=settings or r['after']!=s['after']:raise ValueError('Checkpoint receipt mismatch')
        n=0;start=time.monotonic()
        while s['shards']<st['shards'] and (max_shards is None or n<max_shards):
            check();number=s['shards']+1;name=f'part-{number:08d}';target=dest/name
            records,after,rec,mh=m.read_shard(work,db,st,number,s['after'])
            # Advisory preflight: native projector has no hard byte-quota API.
            space(max(2*1024**3,8*sum(x['raw_bytes'] for x in rec['records']))) if min_free_gib else space()
            with tempfile.TemporaryDirectory(prefix='pending-compact-',dir=dest) as td:
                stage=Path(td);restored=stage/'restored'
                if target.exists():
                    manifest_sha=p.digest(target/'compact.json');receipt=c.verify_packed(target,manifest_sha)
                    if receipt['settings']!=settings or receipt['source_manifest_sha256']!=mh or receipt['source_gzip_sha256']!=rec['sha256'] or receipt['humans']!=len(records) or receipt['after']!=after or receipt['source_bytes']!=rec['compressed_bytes']:raise ValueError('Recovered compact receipt mismatch')
                    space(receipt['output_bytes']+1024**2);c.unpack_part(base,target,restored,manifest_sha);c.run_native(framework,restored,stage/'recheck.json')
                    part_bytes=bytes_in(target)
                else:
                    original=stage/'native';original.mkdir();extra=convert(records,rec,number,original)
                    files={x.relative_to(original).as_posix():p.digest(x) for x in original.rglob('*') if x.is_file()};outbytes=sum((original/x).stat().st_size for x in files)
                    receipt={'settings':settings,'source_manifest_sha256':mh,'source_gzip_sha256':rec['sha256'],'humans':len(records),'after':after,'source_bytes':rec['compressed_bytes'],'output_bytes':outbytes,'files':files,'publication_authorized':False,**extra}
                    p.write(original/'receipt.json',receipt)
                    space(2*outbytes+1024**2);packed=stage/name;manifest_sha=c.pack_part(original,packed,level)
                    c.unpack_part(base,packed,restored,manifest_sha);c.run_native(framework,restored,stage/'recheck.json')
                    part_bytes=bytes_in(packed);check();packed.rename(target)
                check()
            s={**s,'shards':number,'after':after,'elapsed_seconds':s['elapsed_seconds']+time.monotonic()-start,'compact_parts_bytes':s['compact_parts_bytes']+part_bytes,'manifests':{**s['manifests'],name:manifest_sha}}
            start=time.monotonic()
            for k in COUNTS:s[k]+=receipt[k]
            p.write(sp,s);n+=1
            print('HUMAN NATIVE_COMPACT_CANDIDATE:',s['humans'],'/',st['acquired'],'shards',number,'assertions',s['assertions'],'compact bytes',s['compact_parts_bytes'],flush=True)
        if s['shards']==st['shards']:
            if s['humans']!=st['acquired'] or s['source_bytes']!=st['bytes'] or s['after']!=st['after']:raise ValueError('Materialization totals mismatch')
            s['state']='COMPLETE';p.write(sp,s)
        return {**s,'source_total':st['acquired'],'source_shards':st['shards'],'native_checks':'PASS_PER_COMMITTED_SHARD' if s['shards'] else 'NOT_RUN','independent_qualification':'NOT_ESTABLISHED','scope_note':'Private compact native candidates; no Kit build, no canonical admission. Previous projections unchanged. Committed shards individually roundtripped, not a fresh whole-store audit.'}


def restore(root,number,output,*,min_free_gib=100):
    root=Path(root).resolve(strict=True);base=root/h.REL;dest=base/REL;output=Path(output).resolve();sp=dest/'state.json'
    if number<1 or min_free_gib<0 or output.exists() or not output.parent.is_dir() or output.is_relative_to(base):raise ValueError('Choose a new external restoration directory')
    with writer_lock(base/'profile.sqlite'):
        sh=p.digest(sp);s=p.load(sp);name=f'part-{number:08d}'
        if s['settings']['format']!=FORMAT or s['publication_authorized'] is not False or s['canonical_admission'] is not False or number>s['shards']:raise ValueError('No committed compact partition')
        source=base/'acquisition/state.json';source_sha=s['settings']['source_state_sha256']
        if p.digest(source)!=source_sha:raise ValueError('Source generation changed')
        packed=dest/name;mh=s['manifests'][name];r=c.verify_packed(packed,mh)
        if r['settings']!=s['settings']:raise ValueError('Receipt generation mismatch')
        if shutil.disk_usage(output.parent).free<min_free_gib*1024**3+r['output_bytes']+1024**2:raise ValueError('Insufficient space for restoration')
        with tempfile.TemporaryDirectory(prefix='restore-compact-',dir=output.parent) as td:
            stage=Path(td)/'native';count=c.unpack_part(base,packed,stage,mh)
            if p.digest(sp)!=sh or p.digest(source)!=source_sha or output.exists():raise ValueError('Generation or output changed')
            stage.rename(output)
        return {'state':'RESTORE_PASS','part':name,'files_identical_including_receipt':count,'output':str(output),'publication_authorized':False,'canonical_admission':False,'independent_qualification':'NOT_ESTABLISHED'}
