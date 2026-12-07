"""Measured operational metrics; no invented historical timings or truth scores."""
from collections import Counter, defaultdict
from datetime import datetime
from math import ceil, isfinite
from statistics import median
from .production import load, digest
from encyk_v9 import codec


def metrics(root,rs,ds):
    timing=[]; waits=[]; actions=Counter(); failures=[]; interrupted=[]; errors=[]; reasons=Counter(); source_rows=0; reused_rows=0;facts=proposals=0;coverage=Counter();deferred_reasons=Counter();object_types=Counter();raw_words=0;known_returns=0
    for p in sorted((root/'station/jobs').glob('*/action.json')):
        try:
            a=load(p);exit=p.parent/'exit.json';actions[a['action']]+=1
            if not exit.exists():interrupted.append(p.parent.name);continue
            e=load(exit)
            if e['exit_code']!=0:failures.append({'job_id':p.parent.name,'action':a['action'],'exit_code':e['exit_code']})
            t=e.get('elapsed_seconds')
            if type(t) in (float,int) and isfinite(t) and t>=0:timing.append(t)
            if e.get('started_at') and a.get('created_at'):
                t=(datetime.fromisoformat(e['started_at'])-datetime.fromisoformat(a['created_at'])).total_seconds()
                if t>=0:waits.append(t)
        except (ValueError,OSError,KeyError,TypeError) as exc:errors.append({'job_id':p.parent.name,'reason':str(exc)})
    def stats(values):
        v=sorted(values)
        return {'measured_count':len(v),'median_seconds':median(v) if v else None,'p95_seconds':v[ceil(.95*len(v))-1] if v else None}
    for r in rs:
        path=root/'batches'/r['batch_id']/'documentary-sources.json'
        if path.is_file():
            docs=load(path)['documents'];source_rows+=len(docs);reused_rows+=sum(bool(x.get('reused_from_batch')) for x in docs)
    for r in ds:
        p=root/'documentary-candidates'/r['mission_id']/'enr-issues.json'
        if p.is_file():reasons.update(x.get('reason','UNKNOWN') for x in load(p))
        base=p.parent
        ret=base/'return.json'
        if 'return.json' in r['files']:
            data=load(ret);known_returns+=1;facts+=len(data.get('facts',[]));proposals+=len(data.get('proposals',[]))
            object_types.update((f.get('object') or {}).get('type','UNKNOWN') if isinstance(f,dict) and isinstance(f.get('object'),dict) else 'UNKNOWN' for f in data.get('facts',[]))
        if 'coverage.json' in r['files']:coverage.update(x.get('state','UNKNOWN') for x in load(base/'coverage.json').values())
        rel='candidate/deferred-proposals.json'
        if rel in r['files']:deferred_reasons.update(x.get('reason','UNKNOWN') for x in load(base/rel))
    return {'scope':'GLOBAL_COLLECTION','job_counts':dict(actions),'job_duration':stats(timing),'job_wait':stats(waits),'failed_jobs':failures,'jobs_without_exit_record':interrupted,'job_metadata_errors':errors,'documentary_route_occurrences':source_rows,'reused_documentary_route_occurrences':reused_rows,'enr_issue_reasons':dict(reasons),'semantic_production':{'returned_facts':facts,'returned_proposals':proposals,'returns_with_raw_data':known_returns,'native_assertion_occurrences':sum(r['assertions'] for r in ds),'reported_deferred':sum(r['deferred'] for r in ds),'fact_object_types':dict(object_types),'projector_deferred_reasons':dict(deferred_reasons),'coverage_declarations':dict(coverage)},'note':'Historical jobs without explicit timing are excluded; absent exit record may mean active or interrupted. Counts are occurrences, not qualified knowledge.'}


def export(root,output,report):
    from pathlib import Path
    out=Path(output)
    if out.exists():raise ValueError('Audit output exists')
    files={'smartaudit.json':codec.dumps(report),'LISEZ_MOI.md':'SmartAudit V10. Diagnostics uniquement. Aucun corpus, aucune preuve privée complète, aucun journal brut, aucune autorisation de publication. Les chemins et métadonnées locales peuvent être présents; examiner avant transmission.'}
    files['manifest.json']=codec.dumps({'format':'encyk.v10.audit-export/1','publication_authorized':False,'files':{k:codec.sha(v) for k,v in files.items()}})
    raw=codec.pack(files);codec.unpack(raw);codec.atomic(out,raw)
    return {'archive':str(out),'sha256':digest(out),'publication_authorized':False}


def cycle_export(root,mids,output):
    """Exact original pack + committed ENR evidence, explicitly selected by ID."""
    from pathlib import Path
    from .operations import documentary_receipt,MID
    from .production import safe
    from encyk_v9 import sdk
    out=Path(output)
    if out.exists():raise ValueError('Audit output exists')
    if not 1<=len(mids)<=30 or len(set(mids))!=len(mids) or any(not MID.fullmatch(x) for x in mids):raise ValueError('Choose 1–30 distinct completed ENR missions')
    files={};total=0
    names=('return.json','coverage.json','enr-issues.json','native-report.json','candidate/graph.json','candidate/deferred-proposals.json','candidate/documentary-proofs.json','candidate/report.json')
    for mid in mids:
        rec=documentary_receipt(root,mid)
        if rec is None:raise ValueError('Completed documentary result required: '+mid)
        pack=root/'missions'/mid/'mission.zip';m,_=sdk.read_pack(pack)
        if m['mission_id']!=mid or m['batch_id']!=rec['batch_id']:raise ValueError('Original mission mismatch')
        files[mid+'/'+mid+'.zip']=pack.read_bytes();base=root/'documentary-candidates'/mid
        for name in names:
            if name not in rec['files']:raise ValueError('Missing pinned cycle evidence: '+name)
            raw=safe(base,name).read_bytes()
            if codec.sha(raw)!=rec['files'][name]:raise ValueError('Cycle evidence changed: '+name)
            files[mid+'/'+name]=raw
        total=sum(map(len,files.values()))
        if total>96*1024*1024:raise ValueError('Cycle audit too large; choose fewer missions')
    files['AUDIT_MANIFEST.json']=codec.dumps({'format':'encyk.v10.cycle-audit/1','missions':mids,'files':{k:codec.sha(v) for k,v in files.items()},'publication_authorized':False});raw=codec.pack(files);codec.unpack(raw);codec.atomic(out,raw)
    return {'output':str(out),'sha256':codec.sha(raw),'missions':len(mids),'publication_authorized':False}
