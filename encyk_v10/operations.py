"""Local orchestration and audit of V10 artifacts, without a second knowledge store."""
from __future__ import annotations
import collections, csv, html, io, json, re
from pathlib import Path
from .production import load, digest, safe, write, receipts, BATCH
from . import mesh
from encyk_v9 import codec, sdk, quality

MID=re.compile(r'ENR-[0-9a-f]{32}\Z')

def documentary_receipt(root,mid):
    """Read and verify one exact committed result; no collection-wide scan."""
    if not isinstance(mid,str) or not MID.fullmatch(mid):raise ValueError('Invalid documentary mission ID')
    path=safe(root/'documentary-candidates',mid+'/receipt.json')
    if not path.exists():return None
    r=load(path)
    if r.get('mission_id')!=mid or r.get('publication_authorized') is not False:raise ValueError('Invalid documentary receipt: '+str(path))
    for name,h in r['files'].items():
        if digest(safe(path.parent,name))!=h:raise ValueError('Documentary artifact modified: '+name)
    return r

def documentary_receipts(root):
    return [documentary_receipt(root,path.parent.name) for path in sorted((root/'documentary-candidates').glob('*/receipt.json'))]

def inventory(root,rs=None,ds=None):
    rs=receipts(root) if rs is None else rs
    ds=documentary_receipts(root) if ds is None else ds;batchmap={r['batch_id']:r for r in rs}
    m=load(root/'mesh/manifest.json') if (root/'mesh/manifest.json').is_file() else None
    links=collections.defaultdict(list);subjects=collections.defaultdict(set)
    for r in rs:
        for k,h in r.get('dossier_definitions',{}).items():
            links[k].append({'batch_id':r['batch_id'],'definition_sha256':h});subjects[k].update(r.get('logical_topic_qids',{}).get('unesco-'+k,[]))
    bybranch={};rows=[];orphans=[]
    if m:
        bybranch={k:{'branch_id':k,'title':b['title'],'referenced':0,'defined':0,'current_definition_acquired':0,'acquired':0,'without_mapping':0} for k,b in m['branches'].items()}
        for k in m['dossiers']:
            r=mesh.reference(root,k,m);h=None;ready=False
            if (root/'mesh/dossiers'/k/'head.json').exists():
                d,h=mesh.definition(root,k,m);ready=d['review_status']=='REVIEWED_FOR_PRIVATE_ACQUISITION'
            linked=links.pop(k,[]);current=bool(h and any(x['definition_sha256']==h for x in linked))
            row={'dossier_id':k,'title':r['documentary_reference']['label_en'] or r['documentary_reference']['label_fr'],'title_fr':r['documentary_reference']['label_fr'],'branches':r['branches'],'mapping_candidates':len(r['mapping_candidates']),'definition_sha256':h,'ready_for_acquisition':ready,'state':'CURRENT_DEFINITION_HAS_BATCH' if current else 'PRIOR_DEFINITION_HAS_BATCH' if linked else 'DEFINED' if ready else 'SCOPE_ONLY' if h else 'REFERENCED','private_batches':linked,'unique_selected_subjects':len(subjects[k])}
            rows.append(row)
            for b in r['branches']:
                z=bybranch[b];z['referenced']+=1;z['defined']+=bool(h);z['current_definition_acquired']+=current;z['acquired']+=bool(linked);z['without_mapping']+=not r['mapping_candidates']
    orphans=sorted(links)
    docs={};gaps=collections.Counter();doc_rows=[]
    for r in rs:
        p=root/'batches'/r['batch_id']/'documentary-sources.json'
        if not p.exists():continue
        d=load(p)
        for x in d['documents']:
            key=(str(x['page_id']),str(x['revision_id']),x['body_sha256']);docs[key]=x
        gaps.update(x.get('reason','UNKNOWN') for x in d['gaps'])
    for d in ds:
        p=root/'documentary-candidates'/d['mission_id'];cov=load(p/'coverage.json');doc_rows.append({'mission_id':d['mission_id'],'batch_id':d['batch_id'],'batch_known':d['batch_id'] in batchmap,'assertions':d['assertions'],'deferred':d['deferred'],'coverage':dict(collections.Counter(v['state'] for v in cov.values()))})
    missions=[];done={r['mission_id'] for r in ds}
    for p in sorted((root/'missions').glob('*/mission.zip')):
        mid=p.parent.name
        if not MID.fullmatch(mid):continue
        mm,_=sdk.read_pack(p)
        if mm['mission_id']!=mid:raise ValueError('Mission ID mismatch')
        missions.append({'mission_id':mid,'batch_id':mm['batch_id'],'state':'BUILT_PRIVATE' if mid in done else 'PENDING_IMPORT','sources':len(mm['source_scope'])})
    return {'format':'encyk.v10.inventory/1','publication_authorized':False,'independent_qualification':'NOT_ESTABLISHED','counts':{'batches':len(rs),'unique_source_entities':len({q for r in rs for q in r['qids']}),'unique_document_revisions':len(docs),'native_assertion_occurrences':sum(r['assertions'] for r in rs),'documentary_assertion_occurrences':sum(r['assertions'] for r in ds),'dossiers':len(rows),'defined':sum(bool(x['definition_sha256']) for x in rows),'current_definition_has_batch':sum(x['state']=='CURRENT_DEFINITION_HAS_BATCH' for x in rows),'documentary_missions':len(missions)},'phase_batches':dict(collections.Counter(r['phase'] for r in rs)),'branches':list(bybranch.values()),'dossiers':rows,'document_gaps':dict(gaps),'documentary_results':doc_rows,'missions':missions,'orphan_dossier_references':orphans,'pending_batches':sorted(p.name for p in (root/'pending').glob('*') if p.is_dir()),'pending_documentary':sorted(p.name for p in (root/'documentary-pending').glob('*') if p.is_dir()),'limits':'Counts of occurrences are not counts of distinct truths; selected subjects and native checks do not measure intellectual maturity.'}

def branch_queue(root,branch,limit=100,rs=None,include_acquired=False):
    if type(limit) is not int or not 1<=limit<=4500:raise ValueError('Invalid queue limit')
    inv=inventory(root,rs)
    if branch not in {x['branch_id'] for x in inv['branches']}:raise ValueError('Unknown branch')
    rows=[x for x in inv['dossiers'] if branch in x['branches'] and x['ready_for_acquisition'] and (include_acquired or x['state']!='CURRENT_DEFINITION_HAS_BATCH')][:limit]
    return {'format':'encyk.v10.branch-queue/1','branch':branch,'items':[{'dossier_id':x['dossier_id'],'definition_sha256':x['definition_sha256'],'state':x['state']} for x in rows],'publication_authorized':False,'note':'Private acquisition queue only; no automatic execution or claim admission.'}

def report(root,output,kind='json'):
    result=inventory(root);output=Path(output)
    if output.exists():raise ValueError('Report output exists')
    if kind=='json':write(output,result)
    elif kind=='csv':
        out=io.StringIO();w=csv.writer(out);w.writerow(['dossier_id','title_fr','branches','state','definition_sha256','unique_selected_subjects'])
        def cell(x):
            s=str(x or '');return "'"+s if s.startswith(('=','+','-','@','\t','\r')) else s
        for r in result['dossiers']:w.writerow([cell(r[k]) if k!='branches' else ';'.join(r[k]) for k in ('dossier_id','title_fr','branches','state','definition_sha256','unique_selected_subjects')])
        codec.atomic(output,out.getvalue().encode('utf-8-sig'))
    elif kind=='html':
        e=lambda x:html.escape(str(x),quote=True)
        counts=''.join(f'<div class="metric"><b>{e(v)}</b><span>{e(k)}</span></div>' for k,v in result['counts'].items())
        branches=''.join('<tr>'+''.join('<td>'+e(b[k])+'</td>' for k in ('branch_id','title','referenced','defined','current_definition_acquired','without_mapping'))+'</tr>' for b in result['branches'])
        dossiers=''.join('<tr>'+''.join('<td>'+e(v)+'</td>' for v in (d['dossier_id'],d['title_fr'],', '.join(d['branches']),d['state'],d['unique_selected_subjects']))+'</tr>' for d in result['dossiers'])
        doc=''.join('<tr>'+''.join('<td>'+e(v)+'</td>' for v in (d['mission_id'],d['batch_id'],d['state'],d['sources']))+'</tr>' for d in result['missions'])
        page='''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>EncyKlopedia V10 — inventaire local</title><style>body{font:15px system-ui;margin:2rem;color:#233042;background:#f6f8fb}h1,h2{color:#203d5c}.metrics{display:flex;flex-wrap:wrap;gap:10px}.metric{background:white;padding:16px;border:1px solid #dbe1ea;border-radius:8px;min-width:130px}.metric b,.metric span{display:block}.metric b{font-size:25px}table{border-collapse:collapse;width:100%;background:white}td,th{padding:8px;text-align:left;border-bottom:1px solid #ddd}th{background:#e8eef6;position:sticky;top:0}input{padding:10px;width:min(90%,480px);margin:12px 0}.scroll{max-height:65vh;overflow:auto}small{color:#596679}</style><h1>EncyKlopedia V10 — état local</h1><p>Inventaire privé en lecture seule. Aucun déploiement ni qualification indépendante.</p>'''
        page+=f'<div class="metrics">{counts}</div><h2>Branches</h2><div class="scroll"><table><thead><tr><th>ID</th><th>Branche</th><th>Référencés</th><th>Définis</th><th>Acquis (version actuelle)</th><th>Sans mapping</th></tr></thead><tbody>{branches}</tbody></table></div><h2>Dossiers</h2><input id="filter" placeholder="Filtrer les dossiers"><div class="scroll"><table id="dossiers"><thead><tr><th>ID</th><th>Titre</th><th>Branches</th><th>État</th><th>Sujets</th></tr></thead><tbody>{dossiers}</tbody></table></div><h2>Missions documentaires</h2><div class="scroll"><table><thead><tr><th>Mission</th><th>Lot</th><th>État</th><th>Sources</th></tr></thead><tbody>{doc}</tbody></table></div><p><small>{e(result["limits"])}</small></p><script>document.getElementById("filter").addEventListener("input",function(){{let q=this.value.toLowerCase();for(let r of document.querySelectorAll("#dossiers tbody tr"))r.hidden=!r.textContent.toLowerCase().includes(q)}})</script></html>'
        codec.atomic(output,page.encode('utf-8'))
    else:raise ValueError('Unknown report format')
    return {'output':str(output),'counts':result['counts']}


def execute_queue(root,rs,c,sa,kt,queue_path,campaign_id,limit,take):
    """Single-operator execution. Preflight all definition pins; resume by stable IDs.
    Completed results are never deleted. A real failure stops this invocation.
    """
    from types import SimpleNamespace
    import hashlib
    from .production import batch,summarize
    if not isinstance(campaign_id,str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,15}',campaign_id) or type(limit) is not int or not 1<=limit<=100000 or type(take) is not int or not 1<=take<=4500:raise ValueError('Invalid campaign bounds')
    q=load(queue_path)
    if q.get('format')!='encyk.v10.branch-queue/1' or q.get('publication_authorized') is not False or not isinstance(q.get('items'),list) or len(q['items'])>4500:raise ValueError('Invalid queue')
    seen=set();tasks=[]
    for item in q['items']:
        k=mesh.cid(item['dossier_id']);d,h=mesh.definition(root,k)
        if k in seen or h!=item['definition_sha256'] or d['review_status']!='REVIEWED_FOR_PRIVATE_ACQUISITION' or q['branch'] not in mesh.reference(root,k)['branches']:raise ValueError('Stale or invalid queue item: '+k)
        seen.add(k);bid=campaign_id+'-'+hashlib.sha256((k+':'+h).encode()).hexdigest()[:12];plan,_=mesh.plan(root,[k]);ph=hashlib.sha256(json.dumps(plan,sort_keys=True).encode()).hexdigest();path=root/'mesh/plans'/(ph+'.json')
        tasks.append((k,bid,plan,path))
    # All inputs validated before production. The completed ID itself is verified by batch().
    completed={r['batch_id'] for r in rs};results=[];skipped=0;remaining=[]
    for k,bid,plan,path in tasks:
        if path.exists() and load(path)!=plan:raise ValueError('Frozen plan modified')
        if bid in completed:
            old=load(root/'batches'/bid/'selection.json')['pin']
            if old['limit']!=limit or old.get('plan')!=str(path) or not path.exists() or old.get('input_plan_sha256')!=digest(path):raise ValueError('Campaign ID already used with different parameters: '+bid)
            skipped+=1
        else:remaining.append((k,bid,plan,path))
    for k,bid,plan,path in remaining[:take]:
        if not path.exists():write(path,plan)
        a=SimpleNamespace(phase='MASSIVE',batch_id=bid,limit=limit,plan=str(path),reuse_campaign=None,dossier=[k]);r=batch(a,c,sa,kt,root,rs)
        rs=receipts(root);summarize(root,rs);results.append({'dossier_id':k,'batch_id':r['batch_id']})
    return {'campaign_id':campaign_id,'completed_now':results,'previously_completed':skipped,'remaining':len(tasks)-skipped-len(results),'publication_authorized':False}
