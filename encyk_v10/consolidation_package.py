"""Portable private handoff of the actual pinned artifacts, not a Manager import.
Stream bytes and verify hashes; no extraction, admission, merge or publication.
"""
from pathlib import Path, PurePosixPath
import hashlib, os, re, stat, tempfile, zipfile
from . import consolidation_handoff, mesh, operations
from .production import digest, load, receipts, safe
from encyk_v9 import codec

MANIFEST='PACKAGE_MANIFEST.json'
HANDOFF='HANDOFF.json'
DEFAULT_MAX=1024**3
HEX=re.compile(r'[a-f0-9]{64}\Z')
MAX_FILES=100000

def path_ok(name):
    if not isinstance(name,str) or not name or '\\' in name or ':' in name or any(ord(c)<32 for c in name):raise ValueError('Invalid archive path')
    p=PurePosixPath(name)
    if p.is_absolute() or str(p)!=name or '..' in p.parts or any(x in ('.','') or x.endswith(('.', ' ')) for x in p.parts):raise ValueError('Invalid archive path: '+name)
    return name

def hash_stream(stream,output=None):
    h=hashlib.sha256();n=0
    while True:
        b=stream.read(1024*1024)
        if not b:break
        h.update(b);n+=len(b)
        if output is not None:output.write(b)
    return h.hexdigest(),n

def bound(n):
    if type(n) is not int or not 1<=n<=64*1024**3:raise ValueError('Invalid archive byte limit')
    return n

def export(root,key,output,include_history=False,max_bytes=DEFAULT_MAX):
    root=Path(root).resolve();key=mesh.cid(key);output=Path(output).resolve();bound(max_bytes)
    if output.exists():raise ValueError('Output exists')
    handoff=consolidation_handoff.prepare(root,key,include_history)
    evidence=handoff['evidence']; files={};total=0;names=set()
    def add(name,h):
        nonlocal total
        name=path_ok(name)
        if not isinstance(h,str) or not HEX.fullmatch(h):raise ValueError('Invalid pinned hash')
        if name in files:
            if files[name][0]!=h:raise ValueError('Conflicting artifact pins')
            return
        if name.casefold() in names or name in (MANIFEST,HANDOFF):raise ValueError('Duplicate archive path')
        p=safe(root,name)
        if not p.is_file():raise ValueError('Missing pinned artifact: '+name)
        n=p.stat().st_size;total+=n
        if total>max_bytes or len(files)>=MAX_FILES-2:raise ValueError('Package limit exceeded; select one dossier or increase explicit byte limit')
        names.add(name.casefold());files[name]=(h,n)
    ref=f'mesh/dossiers/{key}/reference.json';m=load(root/'mesh/manifest.json');add(ref,m['dossiers'][key])
    # Preserve all definitions used by included lots, and the current definition.
    hashes={b['definition_sha256'] for b in evidence['batches']}
    if handoff['definition_sha256']:hashes.add(handoff['definition_sha256'])
    for h in hashes:
        if not isinstance(h,str) or not HEX.fullmatch(h):raise ValueError('Invalid definition hash')
        name=f'mesh/dossiers/{key}/definitions/{h}.json';add(name,h)
        d=load(safe(root,name));pin=d.get('archetype_evidence')
        if pin:
            from . import reference_library
            sha,_,_=reference_library.current(root,pin['library_sha256']);add(f'reference-library/{sha}.zip',sha)
    # Whole pinned batches are included: partial copying cannot validate receipts.
    for b in evidence['batches']:
        bid=b['batch_id'];prefix=f'batches/{bid}/';r=load(safe(root,prefix+'receipt.json'))
        add(prefix+'receipt.json',b['receipt_sha256'])
        for name,h in r['files'].items():add(prefix+name,h)
    for mid in evidence['missions']:
        r=operations.documentary_receipt(root,mid);prefix=f'documentary-candidates/{mid}/'
        add(prefix+'receipt.json',digest(safe(root,prefix+'receipt.json')))
        for name,h in r['files'].items():add(prefix+name,h)
        mission=f'missions/{mid}/mission.zip';add(mission,digest(safe(root,mission)))
    raw=codec.dumps(handoff).encode('utf-8');total+=len(raw)
    pins={name:{'sha256':h,'bytes':n} for name,(h,n) in files.items()};pins[HANDOFF]={'sha256':codec.sha(raw),'bytes':len(raw)}
    manifest={'format':'encyk.v10.consolidation-package/1','dossier_id':key,'definition_sha256':handoff['definition_sha256'],'publication_authorized':False,'canonical_admission':False,'files':pins,'note':'Transport only; verify against local trusted inputs and use native consolidation tools. Not a signed manifest.'}
    meta=codec.dumps(manifest).encode('utf-8')
    if total+len(meta)>max_bytes:raise ValueError('Package byte limit exceeded')
    output.parent.mkdir(parents=True,exist_ok=True);fd,tmp=tempfile.mkstemp(dir=output.parent,prefix='.consolidation-',suffix='.zip');os.close(fd)
    try:
        with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=4,allowZip64=True) as z:
            z.writestr(MANIFEST,meta);z.writestr(HANDOFF,raw)
            for name,(h,n) in sorted(files.items()):
                with safe(root,name).open('rb') as f,z.open(name,'w',force_zip64=True) as dest:
                    if hash_stream(f,dest)!=(h,n):raise ValueError('Pinned artifact changed: '+name)
        result=verify(tmp,max_bytes)
        if output.exists():raise ValueError('Output exists')
        os.replace(tmp,output)
        return {**result,'output':str(output),'archive_sha256':digest(output)}
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def verify(package,max_bytes=DEFAULT_MAX):
    bound(max_bytes)
    with zipfile.ZipFile(package) as z:
        infos=z.infolist();seen=set();total=0
        if len(infos)>MAX_FILES:raise ValueError('Too many archive entries')
        for i in infos:
            path_ok(i.filename);name=i.filename.casefold();total+=i.file_size
            if name in seen or i.is_dir() or stat.S_ISLNK(i.external_attr>>16) or i.flag_bits&1 or total>max_bytes:raise ValueError('Invalid or oversized archive')
            seen.add(name)
        def read_json(name,limit=32*1024**2):
            if z.getinfo(name).file_size>limit:raise ValueError('JSON metadata too large: '+name)
            return codec.loads(z.read(name))
        m=read_json(MANIFEST);pins=m.get('files')
        if m.get('format')!='encyk.v10.consolidation-package/1' or m.get('publication_authorized') is not False or m.get('canonical_admission') is not False or not isinstance(pins,dict) or HANDOFF not in pins or set(z.namelist())!=set(pins)|{MANIFEST}:raise ValueError('Invalid package manifest')
        key=mesh.cid(m['dossier_id'])
        for name,pin in pins.items():
            if not isinstance(pin,dict) or type(pin.get('bytes')) is not int or not isinstance(pin.get('sha256'),str) or not HEX.fullmatch(pin['sha256']):raise ValueError('Invalid manifest pin')
            with z.open(name) as f:
                if hash_stream(f)!=(pin['sha256'],pin['bytes']):raise ValueError('Archive artifact hash mismatch: '+name)
        if pins[HANDOFF]['bytes']>64*1024**2:raise ValueError('Handoff too large')
        h=read_json(HANDOFF,64*1024**2)
        if h.get('format')!='encyk.v10.consolidation-handoff/1' or h.get('dossier_id')!=key or h.get('definition_sha256')!=m.get('definition_sha256') or h.get('publication_authorized') is not False or h.get('canonical_admission') is not False:raise ValueError('Handoff mismatch')
        ref=f'mesh/dossiers/{key}/reference.json'
        if ref not in pins:raise ValueError('Missing dossier reference')
        expected_defs={b['definition_sha256'] for b in h['evidence']['batches']}
        if h['definition_sha256']:expected_defs.add(h['definition_sha256'])
        for sha in expected_defs:
            if not isinstance(sha,str) or not HEX.fullmatch(sha):raise ValueError('Invalid definition pin')
            name=f'mesh/dossiers/{key}/definitions/{sha}.json';d=read_json(name)
            if pins[name]['sha256']!=sha or d['dossier_id']!=key or d['reference_sha256']!=pins[ref]['sha256']:raise ValueError('Definition pin mismatch')
            pin=d.get('archetype_evidence')
            if pin and pins[f'reference-library/{pin["library_sha256"]}.zip']['sha256']!=pin['library_sha256']:raise ValueError('Library pin mismatch')
        for b in h['evidence']['batches']:
            prefix=f'batches/{b["batch_id"]}/';name=prefix+'receipt.json'
            if pins[name]['sha256']!=b['receipt_sha256']:raise ValueError('Batch receipt pin mismatch')
            r=read_json(name)
            if r.get('batch_id')!=b['batch_id'] or r.get('dossier_definitions')!={key:b['definition_sha256']} or r.get('publication_authorized') is not False:raise ValueError('Batch attribution mismatch')
            for n,sha in r['files'].items():
                if pins[prefix+n]['sha256']!=sha:raise ValueError('Batch artifact pin mismatch')
        for mid in h['evidence']['missions']:
            prefix=f'documentary-candidates/{mid}/';r=read_json(prefix+'receipt.json')
            if r['mission_id']!=mid or r.get('publication_authorized') is not False or f'missions/{mid}/mission.zip' not in pins:raise ValueError('Documentary receipt mismatch')
            for n,sha in r['files'].items():
                if pins[prefix+n]['sha256']!=sha:raise ValueError('Documentary artifact pin mismatch')
        for c in h['candidates']:
            for n,sha in c['files'].items():
                if pins[c['path']+n]['sha256']!=sha:raise ValueError('Candidate artifact pin mismatch')
        return {'format':'encyk.v10.package-verification/1','dossier_id':key,'files':len(pins),'uncompressed_bytes':total,'integrity':'HASHES_VERIFIED','publication_authorized':False,'canonical_admission':False,'independent_qualification':'NOT_ESTABLISHED'}
