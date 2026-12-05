"""Read-only preflight for the real environment, without launching partners or scanning dumps."""
from pathlib import Path
from contextlib import closing
import sys, sqlite3, shutil, platform
from .production import load
from . import __version__

BASE=Path(__file__).resolve().parents[1]
RESOURCE_KEYS=('skope','kristalizer','arketype','kit','framework','index','dump','wiki','direct','xml','legacy_db')

def overlaps(a,b):
    return a==b or a.is_relative_to(b) or b.is_relative_to(a)

def collection_conflicts(collection, config=None):
    """Reject accidental writes to source trees and known V9/native stores.
    An independent data subdirectory of the repo remains possible.
    No directories are created and no partner is imported.
    """
    root=Path(collection).resolve();issues=[]
    if BASE.is_relative_to(root) or any(overlaps(root,BASE/k) for k in ('encyk_v9','encyk_v10','references','tests','docs','tools')):
        issues.append('Collection overlaps EncyKlopedia source tree')
    if any((p/'kristal.workspace.json').exists() for p in (root,*root.parents)):
        issues.append('Collection overlaps Kristal workspace')
    if any((p/'mesh.sqlite').is_file() for p in (root,*root.parents)):
        issues.append('Collection overlaps default V9 registry (mesh.sqlite)')
    if config is not None:
        if not isinstance(config,dict):raise ValueError('Configuration must be an object')
        for k in RESOURCE_KEYS:
            value=config.get(k)
            if isinstance(value,str) and value.strip() and overlaps(root,Path(value).resolve()):
                issues.append('Collection overlaps configured resource: '+k)
    return issues

def guard(collection, config_file=None):
    issues=collection_conflicts(collection,load(config_file) if config_file is not None else None)
    if issues:raise ValueError('; '.join(issues))

PARTNERS={
 'skope':('skope/source_access.py',),
 'kristalizer':('kristalizer.py','kristalizer/wikidata_topics.py'),
 'arketype':(), # the actual model catalogue must be checked by the partner
 'kit':('VERSION','contracts/v11-framework-pin.json'),
 'framework':('VERSION','tools/v11/qualify_batch_local.py'),
}
SCHEMAS={
 'index':{'meta':{'key','value'},'entity':{'id','wid','label_en','label_fr'},'entity_edge':{'subject_id','property_id','target_id','best_rank'}},
 'wiki':{'wiki_qid':{'qid','page_id'},'wiki_pages':{'page_id','title','latest_revision','ns','redirect'}},
 'direct':{'pages':{'page_id','byte_offset','byte_length','namespace','title','revision_id','is_redirect'}},
}

def report(collection, config_file=None):
    root=Path(collection).resolve();rows=[]
    def check(name,ok,detail,level='BLOCKER'):
        rows.append({'check':name,'state':'PASS' if ok else level,'detail':str(detail)})
    check('python',sys.version_info>=(3,11),platform.python_version())
    try:
        with closing(sqlite3.connect(':memory:')) as db:db.execute('CREATE VIRTUAL TABLE probe USING fts5(content)')
        check('sqlite_fts5',True,sqlite3.sqlite_version)
    except sqlite3.Error as e:check('sqlite_fts5',False,e)
    ancestor=next((p for p in (root,*root.parents) if p.exists()),None)
    check('collection_directory',ancestor is not None and ancestor.is_dir(),str(root))
    check('collection_not_native_workspace',not any((p/'kristal.workspace.json').exists() for p in (root,*root.parents)),str(root))
    conflicts=collection_conflicts(root)
    check('collection_separation',not conflicts,'; '.join(conflicts) or 'No known source or registry overlap')
    if ancestor and ancestor.is_dir():
        try:check('collection_free_space',True,shutil.disk_usage(ancestor).free)
        except OSError as e:check('collection_free_space',False,e,'WARNING')
    if config_file is None:
        check('configuration',False,'No local partner configuration supplied','WARNING')
        c=None
    else:
        try:
            c=load(config_file)
            if not isinstance(c,dict):raise ValueError('Configuration must be an object')
            check('configuration',True,str(Path(config_file).resolve()))
        except (ValueError,OSError,TypeError) as e:
            check('configuration',False,e);c=None
    if c is not None:
        for k,files in PARTNERS.items():
            v=c.get(k);p=Path(v).resolve() if isinstance(v,str) and v.strip() else None
            ok=p is not None and p.is_dir();check('partner:'+k,ok,p or 'Missing path')
            if not ok:continue
            check('separation:'+k,not(root==p or root.is_relative_to(p) or p.is_relative_to(root)),p)
            for name in files:check(k+':'+name,(p/name).is_file(),p/name)
        for k in ('index','dump','wiki','direct','xml','legacy_db'):
            if k=='legacy_db' and not c.get(k):continue
            v=c.get(k);p=Path(v).resolve() if isinstance(v,str) and v.strip() else None
            ok=p is not None and p.is_file();check('source:'+k,ok,p or 'Missing path')
            if not ok:continue
            check('separation:'+k,not(root==p or root.is_relative_to(p) or p.is_relative_to(root)),p)
            if k not in SCHEMAS:continue
            try:
                with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=2)) as db:
                    db.execute('PRAGMA query_only=ON')
                    for table,cols in SCHEMAS[k].items():
                        actual={x[1] for x in db.execute('PRAGMA table_info('+table+')')}
                        check('schema:'+k+':'+table,cols<=actual,'Missing: '+', '.join(sorted(cols-actual)) if cols-actual else 'Required columns present')
                    if k=='index':
                        meta=db.execute("SELECT value FROM meta WHERE key='complete' LIMIT 1").fetchone();check('index_complete_marker',meta is not None and str(meta[0]).lower() in ('1','true'),'Index metadata marker only')
            except sqlite3.Error as e:check('sqlite:'+k,False,e)
    blockers=sum(x['state']=='BLOCKER' for x in rows);warnings=sum(x['state']=='WARNING' for x in rows)
    return {'format':'encyk.v10.terrain-preflight/1','release':__version__,'collection':str(root),'platform':platform.system(),'state':'BLOCKED' if blockers else 'LOCAL_ONLY' if c is None else 'PREFLIGHT_PASSED','blockers':blockers,'warnings':warnings,'checks':rows,'publication_authorized':False,'note':'Read-only path and minimal schema checks; no partner imports, full dump reads, production, or native qualification. Run the field recipe next.'}
