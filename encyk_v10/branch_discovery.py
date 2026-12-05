"""Sequential, resumable branch discovery. Journal is operational metadata, not knowledge."""
from pathlib import Path
import re
from . import mesh, discovery
from .production import load, write, digest, safe
from encyk_v9 import codec
from encyk_v9.references import index_signature

ID=re.compile(r'[a-z0-9][a-z0-9-]{0,30}\Z')

def folder(root, name):
    if not isinstance(name,str) or not ID.fullmatch(name):raise ValueError('Invalid discovery campaign ID')
    return safe(root/'discovery-campaigns',name)

def pins(root,key,m):
    mesh.reference(root,key,m)
    h=mesh.definition(root,key,m)[1] if (root/'mesh/dossiers'/key/'head.json').exists() else None
    return {'dossier_id':key,'reference_sha256':m['dossiers'][key],'definition_sha256':h}

def create(root,name,branch,wiki,index,limit=100):
    if type(limit) is not int or not 1<=limit<=1000:raise ValueError('Invalid discovery limit')
    m=load(root/'mesh/manifest.json')
    if branch not in m['branches']:raise ValueError('Unknown branch')
    w,i=map(lambda x:Path(x).resolve(strict=True),(wiki,index))
    f=folder(root,name)
    spec={'format':'encyk.v10.branch-discovery/1','campaign_id':name,'branch':branch,'limit':limit,'wiki':str(w),'index':str(i),'wiki_signature':index_signature(w),'index_signature':index_signature(i),'mesh_manifest_sha256':digest(root/'mesh/manifest.json'),'items':[pins(root,k,m) for k in sorted(m['dossiers']) if branch in mesh.reference(root,k,m)['branches']],'publication_authorized':False}
    if (f/'spec.json').exists():
        if load(f/'spec.json')!=spec:raise ValueError('Campaign already exists with different inputs; choose new ID')
    else:write(f/'spec.json',spec)
    return status(root,name)

def read_spec(root,name):
    f=folder(root,name);p=f/'spec.json';s=load(p)
    if s.get('format')!='encyk.v10.branch-discovery/1' or s.get('campaign_id')!=name or s.get('publication_authorized') is not False:raise ValueError('Invalid discovery campaign')
    return f,s,digest(p)

def genesis(h):return {'sequence':0,'spec_sha256':h,'position':0,'cursor':None,'windows':0,'rows_examined':0,'candidate_occurrences':0,'previous_sha256':None,'result':None}

def journal(f,h,deep=False):
    paths=sorted((f/'windows').glob('*.json'))
    if not paths:return genesis(h),None
    # Fast operational resume checks last event and its predecessor; deep status verifies the entire chain.
    def read(n):
        p=paths[n];v=load(p)
        if p.name!=f'{n+1:09d}.json' or v.get('sequence')!=n+1 or v.get('spec_sha256')!=h:raise ValueError('Discovery journal discontinuity')
        if v.get('previous_sha256')!=(digest(paths[n-1]) if n else None):raise ValueError('Discovery journal hash mismatch')
        return v
    if deep:
        for n in range(len(paths)):read(n)
    return read(len(paths)-1),digest(paths[-1])

def summary(s,j):
    return {'campaign_id':s['campaign_id'],'branch':s['branch'],'dossiers_total':len(s['items']),'dossiers_completed':j['position'],'next_dossier':s['items'][j['position']]['dossier_id'] if j['position']<len(s['items']) else None,'windows':j['windows'],'rows_examined':j['rows_examined'],'candidate_occurrences':j['candidate_occurrences'],'complete':j['position']==len(s['items']),'publication_authorized':False}

def status(root,name,deep=False):
    f,s,h=read_spec(root,name);j,_=journal(f,h,deep);return summary(s,j)

def advance(root,name,take=1):
    if type(take) is not int or not 1<=take<=100:raise ValueError('Invalid window budget')
    f,s,h=read_spec(root,name);j,prev=journal(f,h)
    if digest(root/'mesh/manifest.json')!=s['mesh_manifest_sha256'] or index_signature(s['wiki'])!=s['wiki_signature'] or index_signature(s['index'])!=s['index_signature']:raise ValueError('Discovery campaign source generation changed')
    m=load(root/'mesh/manifest.json')
    for _ in range(take):
        pos=j['position']
        if pos==len(s['items']):break
        item=s['items'][pos];key=item['dossier_id']
        if pins(root,key,m)!=item:raise ValueError('Definition changed: '+key+'; create a new campaign')
        r=discovery.window(root,key,s['wiki'],s['index'],s['limit'],j['cursor'])
        if any(r['pin'][k]!=item[k] for k in item) or r['pin']['wiki_signature']!=s['wiki_signature'] or r['pin']['index_signature']!=s['index_signature']:raise ValueError('Discovery inputs changed')
        if not r['complete'] and r['cursor']==j['cursor']:raise ValueError('Discovery cursor did not advance')
        n=j['sequence']+1
        new={'sequence':n,'spec_sha256':h,'position':pos+int(r['complete']),'cursor':None if r['complete'] else r['cursor'],'windows':n,'rows_examined':j['rows_examined']+r['rows_examined'],'candidate_occurrences':j['candidate_occurrences']+len(r['candidates']),'previous_sha256':prev,'result':r}
        dest=f/'windows'/f'{n:09d}.json'
        if dest.exists():raise ValueError('Concurrent discovery write')
        write(dest,new);j=new;prev=digest(dest)
    return summary(s,j)


def dossier_report(root,name,key,limit=100):
    """Bounded review context; retain alternative route occurrences, not approved mappings."""
    if type(limit) is not int or not 1<=limit<=1000:raise ValueError('Invalid report limit')
    key=mesh.cid(key);f,s,h=read_spec(root,name);journal(f,h,True)
    item=next((x for x in s['items'] if x['dossier_id']==key),None)
    if item is None:raise ValueError('Dossier not in campaign')
    m=load(root/'mesh/manifest.json');current=pins(root,key,m)
    stale=current!=item or digest(root/'mesh/manifest.json')!=s['mesh_manifest_sha256'] or index_signature(s['wiki'])!=s['wiki_signature'] or index_signature(s['index'])!=s['index_signature']
    groups={};total=0;windows=0;complete=False;returned=0
    for path in sorted((f/'windows').glob('*.json')):
        entry=load(path);r=entry['result']
        if r['pin']['dossier_id']!=key:continue
        windows+=1;complete=r['complete'];total+=len(r['candidates'])
        for row in r['candidates']:
            coord={k:row.get(k) for k in ('qid','page_id','revision_id')}
            k=codec.sha(codec.dumps(coord));g=groups.get(k)
            if g is None and len(groups)<limit:
                g=groups[k]={'coordinate':coord,'title':row.get('title'),'routes':[]}
            if g is not None and returned<limit*10:
                g['routes'].append({'window':entry['sequence'],'route':row['route'],'edge':row.get('edge')});returned+=1
    return {'format':'encyk.v10.discovery-review/1','campaign_id':name,'campaign_spec_sha256':h,'dossier_id':key,'definition_sha256':item['definition_sha256'],'stale':stale,'complete':complete,'windows':windows,'candidate_occurrences':total,'returned_occurrences':returned,'preview_truncated':returned<total,'candidates':list(groups.values()),'publication_authorized':False,'note':'Documentary candidate coordinates only; source windows remain in the journal. No approval of a mapping, seed or semantic equivalence.'}
