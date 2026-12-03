"""Canonical UTF-8 JSON and bounded ZIP transport shared with the offline SDK."""
import hashlib, json, zipfile, io, os, tempfile
from pathlib import Path, PurePosixPath

def dumps(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def sha(x):
    return hashlib.sha256(x.encode('utf-8') if isinstance(x,str) else x).hexdigest()
def key(prefix,x): return prefix+':'+sha(dumps(x))
def loads(x):
    def pairs(items):
        r={}
        for k,v in items:
            if k in r: raise ValueError('Clé JSON dupliquée: '+k)
            r[k]=v
        return r
    def invalid(x): raise ValueError('Nombre non fini: '+x)
    def number(x):
        import math
        v=float(x)
        if not math.isfinite(v): raise ValueError('Nombre non fini')
        return v
    return json.loads(x.decode('utf-8') if isinstance(x,bytes) else x,object_pairs_hook=pairs,parse_constant=invalid,parse_float=number)
def unpack(raw,limit=128*1024*1024):
    if len(raw)>limit: raise ValueError('ZIP trop volumineux')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files={}; total=0; seen=set()
        if len(z.infolist())>1024: raise ValueError('Trop de fichiers')
        for i in z.infolist():
            n=i.filename; p=PurePosixPath(n)
            if not n or p.is_absolute() or '\\' in n or ':' in n or '..' in p.parts or str(p)!=n or n.casefold() in seen or i.is_dir() or (i.external_attr>>16)&0o170000==0o120000 or i.flag_bits&1: raise ValueError('Nom ZIP interdit: '+n)
            seen.add(n.casefold());total+=i.file_size
            if total>limit: raise ValueError('Décompression trop volumineuse')
            files[n]=z.read(i)
        return files
def pack(files):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for n,v in sorted(files.items()):
            i=zipfile.ZipInfo(n,(2026,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(i,v.encode('utf8') if isinstance(v,str) else v)
    return out.getvalue()
def atomic(path,data):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=p.parent,prefix='.tmp-')
    try:
        with os.fdopen(fd,'wb') as f: f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
