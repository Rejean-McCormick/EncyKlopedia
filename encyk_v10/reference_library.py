"""Local, explicitly pinned reference library; reuse V9 FTS5 and ZIP codec.
No reference text becomes documentary evidence or native knowledge by import.
"""
from pathlib import Path, PurePosixPath
from contextlib import closing
import re, sqlite3, tempfile
from encyk_v9 import codec, library as legacy
from .production import load, digest, write, safe
from .mesh import BASE

MANIFEST='V10_LIBRARY_MANIFEST.json'
INDEX='V10_LIBRARY_INDEX.sqlite'
CONTEXT='CONTEXTE_POSTE_IA_V1.md'
CONTEXT_VERSION='1.1'
CONSTITUTION='KRISTAL_CONSTITUTION_1.0.md'
BUILTINS={CONTEXT:BASE/'docs/v10'/CONTEXT,CONSTITUTION:BASE/'docs/v10'/CONSTITUTION}
# Explicit allowlist observed in the Windows diagnostics. No repository crawl.
PARTNER_REFERENCES={
    'arketype':('catalogue.json','contracts/structural-profiles.json',
                'schemas/archetype.schema.json','schemas/assembly-recipe.schema.json',
                'schemas/use-case-profile.schema.json','wiki/Composition-Recipes.md',
                'wiki/Use-Case-Profiles.md','outils/authoring_v11/VERSION'),
    'kit':('VERSION','contracts/v11-framework-pin.json'),
    'framework':('VERSION',),
}

HEX=re.compile(r'[a-f0-9]{64}\Z')
MAX=96*1024*1024
SUFFIXES={'.md','.txt','.json','.jsonl','.csv','.tsv','.ttl','.xml','.gf','.schema'}

WINDOWS_DEVICE=re.compile(r'(?i)(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)')

def portable_part(part):
    return bool(part) and not part.endswith(('.', ' ')) and not WINDOWS_DEVICE.match(part) and not any(ord(c)<32 or c in '<>:"/\\|?*' for c in part)

def permitted(name):
    if not isinstance(name,str):return False
    p=PurePosixPath(name)
    if not all(portable_part(part) for part in p.parts):return False
    return (str(p)==name and not p.is_absolute() and len(p.parts)>=2 and '..' not in p.parts and '\\' not in name and ':' not in name and p.parts[0] in ('REFERENCES_NATIVES','REFERENTIELS') and (p.suffix.lower() in SUFFIXES or p.name=='VERSION'))

def compile(root, spec=None, v9_bundle=None, *, preserve=False, partner_config=None):
    cat=BASE/'references/catalogue.json'; files={'catalogue.json':cat.read_bytes()}; origins={'catalogue.json':'LOCAL_UNESCO_CATALOGUE'}
    mesh=root/'mesh/manifest.json'
    if mesh.is_file() and load(mesh)['catalogue_sha256']!=codec.sha(files['catalogue.json']):raise ValueError('Library catalogue differs from MESH')
    if preserve and (root/'reference-library/head.json').is_file():
        _,previous,m=current(root)
        for name in m['origins']:
            if permitted(name):files[name]=previous[name];origins[name]=m['origins'][name]
    if partner_config is not None:
        c=load(partner_config)
        if not isinstance(c,dict):raise ValueError('Invalid partner configuration')
        for key,paths in PARTNER_REFERENCES.items():
            if not isinstance(c.get(key),str) or not c[key].strip():raise ValueError('Missing partner reference root: '+key)
            base=Path(c[key]).resolve(strict=True)
            for rel in paths:
                name='REFERENCES_NATIVES/'+key+'/'+rel
                p=safe(base,rel)
                if not p.is_file() or p.stat().st_size>MAX:raise ValueError('Missing or oversized partner reference: '+key+'/'+rel)
                raw=p.read_bytes()
                if len(raw)>MAX:raise ValueError('Oversized partner reference: '+name)
                if codec.sha(raw)!=digest(p):raise ValueError('Partner reference changed during read: '+name)
                files[name]=raw;origins[name]='EXPLICIT_CONFIGURED_PARTNER_REFERENCE'
                if sum(map(len,files.values()))>MAX:raise ValueError('Reference size limit')
    if v9_bundle:
        old=Path(v9_bundle)
        if old.stat().st_size>128*1024*1024:raise ValueError('Legacy bundle too large')
        for name,raw in legacy.verify(old.read_bytes()).items():
            if permitted(name):files[name]=raw;origins[name]='VERIFIED_V9_BUNDLE'
    if spec:
        spec=Path(spec).resolve(strict=True); m=load(spec); entries=m.get('files')
        if m.get('format') not in ('encyk.v9.reference-inputs/1','encyk.v10.reference-inputs/1') or not isinstance(entries,dict) or not 1<=len(entries)<=1000:raise ValueError('Invalid reference input manifest')
        seen={k.casefold():k for k in files}
        for name,h in sorted(entries.items()):
            if not permitted(name) or not isinstance(h,str) or not HEX.fullmatch(h) or (name.casefold() in seen and seen[name.casefold()]!=name):raise ValueError('Invalid reference path or hash: '+name)
            p=safe(spec.parent,name)
            if not p.is_file() or p.stat().st_size>MAX or digest(p)!=h:raise ValueError('Missing or changed reference: '+name)
            files[name]=p.read_bytes();origins[name]='EXPLICIT_HASHED_INPUT';seen[name.casefold()]=name
            if sum(map(len,files.values()))>MAX:raise ValueError('Reference size limit')
    for name,p in BUILTINS.items():
        files[name]=p.read_bytes();origins[name]='BUILTIN_PRODUCTION_CONTEXT'
    if len({k.casefold() for k in files})!=len(files):raise ValueError('Reference name collision')
    if len(files)>1000 or sum(map(len,files.values()))>MAX:raise ValueError('Reference library too large')
    files[INDEX]=legacy.build_search_index(files)
    if sum(map(len,files.values()))>128*1024*1024:raise ValueError('Indexed library too large')
    manifest={'format':'encyk.v10.reference-library/1','authority':'REFERENCE_ONLY_NOT_SOURCE_EVIDENCE','catalogue_sha256':codec.sha(files['catalogue.json']),'files':{k:codec.sha(v) for k,v in files.items()},'origins':origins,'context_version':CONTEXT_VERSION}
    files[MANIFEST]=codec.dumps(manifest); raw=codec.pack(files); h=codec.sha(raw); verify(raw)
    dest=root/'reference-library'/(h+'.zip')
    if dest.exists():
        if digest(dest)!=h:raise ValueError('Stored library changed')
    else:codec.atomic(dest,raw)
    write(root/'reference-library/head.json',{'sha256':h})
    return {'sha256':h,'entries':len(origins),'native_reference_entries':sum(permitted(k) for k in origins),'context_version':CONTEXT_VERSION,'context_sha256':codec.sha(files[CONTEXT]),'authority':manifest['authority'],'path':str(dest)}

def verify(raw):
    fs=codec.unpack(raw); m=codec.loads(fs[MANIFEST]); expected=m['files']
    if m.get('format')!='encyk.v10.reference-library/1' or m.get('authority')!='REFERENCE_ONLY_NOT_SOURCE_EVIDENCE' or set(fs)!=set(expected)|{MANIFEST} or any(codec.sha(fs[k])!=h for k,h in expected.items()) or m['catalogue_sha256']!=codec.sha(fs['catalogue.json']) or set(m['origins'])!=set(expected)-{INDEX}:raise ValueError('Reference library invalid')
    return fs,m

def current(root,h=None):
    if h is None:h=load(root/'reference-library/head.json')['sha256']
    if not isinstance(h,str) or not HEX.fullmatch(h):raise ValueError('Invalid library ID')
    p=root/'reference-library'/(h+'.zip')
    if p.stat().st_size>128*1024*1024:raise ValueError('Library too large')
    raw=p.read_bytes()
    if codec.sha(raw)!=h:raise ValueError('Library hash mismatch')
    fs,m=verify(raw);return h,fs,m

def pin(root):
    if not (root/'reference-library/head.json').is_file():return {'status':'NOT_CONFIGURED','authority':'REFERENCE_ONLY_NOT_SOURCE_EVIDENCE'}
    h,_,m=current(root);return {'status':'PINNED','sha256':h,'entries':len(m['origins']),'native_reference_entries':sum(permitted(k) for k in m['origins']),'context_version':m.get('context_version','1.0') if CONTEXT in m['origins'] else None,'context_sha256':m['files'].get(CONTEXT),'authority':m['authority']}

def search(root,query,limit=30,h=None):
    if not isinstance(query,str) or len(query)>500 or type(limit) is not int or not 1<=limit<=100:raise ValueError('Invalid search')
    h,fs,m=current(root,h);terms=re.findall(r'[^\W_]+',query,flags=re.UNICODE)
    if len(terms)>40:raise ValueError('Too many search terms')
    with closing(sqlite3.connect(':memory:')) as c:
        c.deserialize(fs[INDEX]);c.execute('PRAGMA query_only=ON')
        if terms:
            q=' AND '.join('"'+t+'"' for t in terms);rows=c.execute("SELECT path,snippet(refs,1,'[',']',' … ',24) FROM refs WHERE refs MATCH ? ORDER BY rank,path LIMIT ?",(q,limit)).fetchall()
        else:rows=c.execute("SELECT path,'' FROM refs ORDER BY path LIMIT ?",(limit,)).fetchall()
    return {'sha256':h,'authority':m['authority'],'matches':[{'path':p,'excerpt':s,'sha256':codec.sha(fs[p]),'bytes':len(fs[p])} for p,s in rows]}

def export(root,paths,output,h=None):
    h,fs,m=current(root,h)
    if not paths or len(set(paths))!=len(paths) or any(p not in m['origins'] for p in paths):raise ValueError('Invalid reference selection')
    out={p:fs[p] for p in paths};out['REFERENCE_SELECTION.json']=codec.dumps({'library_sha256':h,'authority':m['authority'],'files':{p:codec.sha(v) for p,v in out.items()}})
    p=Path(output)
    if p.exists():raise ValueError('Output exists')
    codec.atomic(p,codec.pack(out));return {'output':str(p),'library_sha256':h,'entries':len(paths)}


def compile_bundle(root, bundle):
    """An explicitly hashed reference-input package; not a source of assertions."""
    bundle=Path(bundle)
    if bundle.stat().st_size>128*1024*1024:raise ValueError('Reference bundle too large')
    files=codec.unpack(bundle.read_bytes(),limit=MAX)
    name='REFERENCE_INPUTS.json'
    if name not in files:raise ValueError('Missing REFERENCE_INPUTS.json')
    spec=codec.loads(files[name]);entries=spec.get('files') if isinstance(spec,dict) else None
    if not isinstance(entries,dict) or set(files)!=set(entries)|{name}:raise ValueError('Reference bundle manifest mismatch')
    for path,h in entries.items():
        if not permitted(path) or codec.sha(files[path])!=h:raise ValueError('Invalid reference file: '+path)
    with tempfile.TemporaryDirectory(prefix='encyk-references-') as d:
        base=Path(d)
        for path,raw in files.items():codec.atomic(safe(base,path),raw)
        return compile(root,base/name)


def prepare_inputs(directory, output):
    """Hash only files explicitly staged by the operator in the two allowed trees."""
    base=Path(directory).resolve(strict=True);dest=Path(output).resolve()
    if not base.is_dir() or dest.exists():raise ValueError('Input directory required and output must not exist')
    files={};seen=set();total=0
    for prefix in ('REFERENCES_NATIVES','REFERENTIELS'):
        tree=base/prefix
        if not tree.exists():continue
        if tree.is_symlink() or not tree.is_dir():raise ValueError('Use a real staged directory')
        for p in sorted(tree.rglob('*')):
            if p.is_symlink() or not p.resolve().is_relative_to(base):raise ValueError('Links outside reference inputs not accepted')
            if p.is_dir():continue
            name=p.relative_to(base).as_posix()
            if not p.is_file() or not permitted(name) or name.casefold() in seen:raise ValueError('Invalid staged reference: '+name)
            total+=p.stat().st_size
            if total>MAX or len(files)>=1000:raise ValueError('Reference inputs too large')
            files[name]=p.read_bytes();seen.add(name.casefold())
    if not files:raise ValueError('Stage authorized reference files under REFERENCES_NATIVES or REFERENTIELS')
    count=len(files);files['REFERENCE_INPUTS.json']=codec.dumps({'format':'encyk.v10.reference-inputs/1','files':{k:codec.sha(v) for k,v in files.items()}})
    raw=codec.pack(files);codec.unpack(raw,limit=MAX);codec.atomic(dest,raw)
    return {'output':str(dest),'entries':count,'sha256':codec.sha(raw),'publication_authorized':False}


def context_info(root,h=None):
    """Read-only preview, or exact context bound to an immutable library version."""
    if h is None and not (root/'reference-library/head.json').is_file():
        return {'ready':False,'prompt':BUILTINS[CONTEXT].read_text(encoding='utf-8'),'reason':'Compiler le contexte et sa bibliothèque.'}
    h,fs,m=current(root,h)
    if CONTEXT not in fs or CONSTITUTION not in fs:
        return {'ready':False,'sha256':h,'prompt':BUILTINS[CONTEXT].read_text(encoding='utf-8'),'reason':'Bibliothèque ancienne : préparer le contexte sans perdre ses références.'}
    prompt=fs[CONTEXT].decode('utf-8')+'\n\nBibliothèque jointe : SHA-256 '+h+'.\nEmpreinte du contexte : '+m['files'][CONTEXT]+'.\n'
    return {'ready':True,'sha256':h,'context_sha256':m['files'][CONTEXT],'prompt':prompt,'native_reference_entries':sum(permitted(k) for k in m['origins']),'authority':m['authority']}
