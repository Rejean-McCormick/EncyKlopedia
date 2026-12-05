"""Verify documentary Arketype citations, not semantic fitness or native validity.
Only explicit library entries are inspected. Never infer an Arketype from a title.
Legacy definitions remain readable; this is an additional readiness diagnostic.
"""
import re
from collections import Counter, OrderedDict
from zipfile import BadZipFile
from . import mesh, reference_library as library
from .production import load
from encyk_v9 import codec

HEX=re.compile(r'[a-f0-9]{64}\Z')

def inspect(d, resources=None):
    t=d['topic']; ark=t.get('archetype_id'); pin=d.get('archetype_evidence')
    if not ark:return 'NO_ARCHETYPE_SELECTED'
    if not pin:return 'DECLARED_REFERENCE_ONLY'
    if not isinstance(pin,dict) or any(not isinstance(pin.get(k),str) for k in ('library_sha256','path','sha256','quote')) or not HEX.fullmatch(pin['library_sha256']) or not HEX.fullmatch(pin['sha256']) or not pin['quote'].strip() or len(pin['quote'])>4000:
        return 'INVALID_REFERENCE_PIN'
    if resources is None:return 'LIBRARY_NOT_VERIFIED'
    fs,m=resources
    path=pin['path'];raw=fs.get(path)
    if not library.permitted(path) or path not in m['origins'] or raw is None or codec.sha(raw)!=pin['sha256']:return 'REFERENCE_FILE_NOT_VERIFIED'
    try: text=raw.decode('utf-8-sig')
    except UnicodeDecodeError:return 'REFERENCE_NOT_UTF8'
    quote=pin['quote']
    if quote not in text or not re.search(r'(?<![\w-])'+re.escape(ark)+r'(?![\w-])',quote):return 'ARCHETYPE_CITATION_NOT_FOUND'
    return 'EXACT_REFERENCE_CITATION_VERIFIED'

def report(root,branch=None,dossier=None):
    m=load(root/'mesh/manifest.json')
    if branch is not None and branch not in m['branches']:raise ValueError('Unknown branch')
    if dossier is not None and (mesh.cid(dossier) not in m['dossiers'] or branch is not None):raise ValueError('Invalid dossier scope')
    rows=[];cache=OrderedDict();counts=Counter()
    for k in ([dossier] if dossier else m['dossiers']):
        r=mesh.reference(root,k,m)
        if branch and branch not in r['branches']:continue
        head=root/'mesh/dossiers'/k/'head.json'
        if not head.exists():row={'dossier_id':k,'definition_sha256':None,'review_status':'UNDEFINED','reference_status':'UNDEFINED'}
        else:
            d,h=mesh.definition(root,k,m);pin=d.get('archetype_evidence');resources=None
            if isinstance(pin,dict) and isinstance(pin.get('library_sha256'),str) and HEX.fullmatch(pin['library_sha256']):
                sha=pin['library_sha256']
                if sha not in cache:
                    try:_,fs,lm=library.current(root,sha);cache[sha]=(fs,lm)
                    except (OSError,ValueError,KeyError,BadZipFile):cache[sha]=None
                    if len(cache)>2:cache.popitem(last=False)
                else:cache.move_to_end(sha)
                resources=cache[sha]
            row={'dossier_id':k,'definition_sha256':h,'review_status':d['review_status'],'archetype_id':d['topic'].get('archetype_id'),'dimensions':len(d['dimensions']),'seed_count':len(d['topic']['seeds']),'reference_status':inspect(d,resources)}
        counts[row['reference_status']]+=1;rows.append(row)
    return {'format':'encyk.v10.definition-readiness/1','branch':branch,'dossier':dossier,'counts':dict(counts),'dossiers':rows,'publication_authorized':False,'note':'Exact citation verification only, not Arketype compatibility, intellectual suitability, or native qualification. Existing acquisition gates unchanged.'}
