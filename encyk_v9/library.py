"""Content-addressed reference bundles. Native inputs are explicitly authorized.
Compilation never imports private DBs, executable code or document claims.
"""
from pathlib import Path,PurePosixPath
import sqlite3,re
from contextlib import closing
from .codec import loads,dumps,pack,unpack,sha,atomic
from .store import meta,setmeta,tx,event
ROOT=Path(__file__).resolve().parent.parent/'references'
MANIFEST='V9_LIBRARY_MANIFEST.json'
INDEX='V9_LIBRARY_INDEX.json'
FTS='V9_LIBRARY_SEARCH.sqlite'

def verify(raw):
    fs=unpack(raw);m=loads(fs[MANIFEST]);expected=m['files']
    if m.get('format')!='encyk.v9.library/1' or m.get('authority')!='REFERENCE_ONLY_NOT_SOURCE_EVIDENCE' or set(fs)!=set(expected)|{MANIFEST} or any(sha(fs[k])!=h for k,h in expected.items()):raise ValueError('Bibliothèque altérée')
    return fs

def current(engine):
    with engine.connection(True) as c:h=meta(c,'library_hash')
    if h:
        raw=(engine.root/'library'/(h+'.zip')).read_bytes()
        if sha(raw)!=h:raise ValueError('Bibliothèque altérée')
        verify(raw);return raw
    raw=(ROOT/'bibliotheque_native.zip').read_bytes();verify(raw);return raw

def inputs(path):
    """An optional explicit list of native source files (no implicit directory walk)."""
    spec=path/'REFERENCE_INPUTS.json'
    if not spec.exists():return verify((path/'bibliotheque_native.zip').read_bytes())
    m=loads(spec.read_bytes());entries=m.get('files')
    if m.get('format')!='encyk.v9.reference-inputs/1' or not isinstance(entries,dict) or not entries or len(entries)>1000:raise ValueError('Inventaire références invalide')
    out=verify((ROOT/'bibliotheque_native.zip').read_bytes());total=sum(map(len,out.values()));seen=set();baseline={k.casefold():k for k in out}
    for name,h in sorted(entries.items()):
        p=PurePosixPath(name)
        if p.is_absolute() or str(p)!=name or '..' in p.parts or '\\' in name or ':' in name or name.casefold() in seen or p.parts[0] not in ('REFERENCES_NATIVES','REFERENTIELS') or p.suffix.lower() not in ('.md','.txt','.json','.jsonl','.csv','.tsv','.ttl','.xml','.gf','.schema') and p.name!='VERSION':raise ValueError('Référence interdite: '+name)
        if name.casefold() in baseline and baseline[name.casefold()]!=name:raise ValueError('Collision de nom de référence')
        seen.add(name.casefold());f=(path/name).resolve(strict=True)
        if not f.is_relative_to(path) or not f.is_file():raise ValueError('Référence hors dossier')
        total+=f.stat().st_size
        if total>96*1024*1024:raise ValueError('Références trop volumineuses')
        data=f.read_bytes()
        if sha(data)!=h:raise ValueError('Empreinte référence divergente: '+name)
        out[name]=data
    return out

def compile_library(engine,source_dir=None):
    path=Path(source_dir).resolve() if source_dir else ROOT;cat=path/'catalogue.json';catalog=loads(cat.read_bytes())
    if len(catalog['branches'])!=88 or len(catalog['concepts'])!=4500:raise ValueError('Catalogue incomplet')
    with engine.connection(True) as c:
        if sha(cat.read_bytes())!=meta(c,'catalog_hash'):raise ValueError('Catalogue différent : qualification explicite requise')
    files=inputs(path);files.pop(MANIFEST,None);files.pop(INDEX,None);files.pop(FTS,None);files['catalogue.json']=cat.read_bytes()
    files[FTS]=build_search_index(files)
    # Both path and full-text indices are bound to the qualified library hash.
    files[INDEX]=dumps({'format':'encyk.v9.library-index/1','entries':[{'path':k,'bytes':len(v),'sha256':sha(v)} for k,v in sorted(files.items())]})
    files[MANIFEST]=dumps({'format':'encyk.v9.library/1','authority':'REFERENCE_ONLY_NOT_SOURCE_EVIDENCE','catalog_sha256':sha(cat.read_bytes()),'files':{k:sha(v) for k,v in files.items()}})
    new=pack(files);verify(new);h=sha(new);engine.persist(engine.root/'library'/(h+'.zip'),new)
    with engine.connection() as c,tx(c):
        if meta(c,'library_hash')!=h:setmeta(c,'library_hash',h);event(c,'LIBRARY',{'sha256':h})
    return {'sha256':h,'bytes':len(new)}

def build_search_index(files):
    with closing(sqlite3.connect(':memory:')) as c:
        c.execute("CREATE VIRTUAL TABLE refs USING fts5(path,body,tokenize='unicode61 remove_diacritics 2')")
        for name,raw in sorted(files.items()):
            if name in (MANIFEST,INDEX,FTS):continue
            if isinstance(raw,str):text=raw
            else:
                try:text=raw.decode('utf-8-sig')
                except UnicodeDecodeError:continue
            if '\x00' in text:continue
            c.execute('INSERT INTO refs VALUES (?,?)',(name,text))
        c.commit();return c.serialize()

def search(engine,q,limit=100):
    if not isinstance(q,str) or len(q)>500 or not 1<=limit<=500:raise ValueError('Recherche invalide')
    fs=unpack(current(engine));terms=re.findall(r'[^\W_]+',q,flags=re.UNICODE)
    if len(terms)>40:raise ValueError('Trop de termes')
    # Initial bundled library can be searched before the first explicit compilation.
    with closing(sqlite3.connect(':memory:')) as c:
        c.deserialize(fs.get(FTS) or build_search_index(fs));c.execute('PRAGMA query_only=ON')
        if terms:
            literal=' AND '.join('"'+t+'"' for t in terms)
            total=c.execute('SELECT count(*) FROM refs WHERE refs MATCH ?',(literal,)).fetchone()[0]
            rows=c.execute("SELECT path,snippet(refs,1,'[',']',' … ',24) FROM refs WHERE refs MATCH ? ORDER BY rank,path LIMIT ?",(literal,limit)).fetchall()
        else:
            total=c.execute('SELECT count(*) FROM refs').fetchone()[0];rows=c.execute("SELECT path,'' FROM refs ORDER BY path LIMIT ?",(limit,)).fetchall()
        return {'matches':[{'path':p,'bytes':len(fs[p]),'sha256':sha(fs[p]),'excerpt':v} for p,v in rows],'total':total,'method':'FTS5_LITERAL_TERMS','authority':'REFERENCE_ONLY_NOT_SOURCE_EVIDENCE'}
