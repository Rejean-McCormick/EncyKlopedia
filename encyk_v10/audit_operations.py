"""Measured operational metrics; no invented historical timings or truth scores."""
from collections import Counter, defaultdict
from datetime import datetime
from math import ceil, isfinite
from statistics import median
from .production import load, digest
from encyk_v9 import codec


def metrics(root,rs,ds):
    timing=[]; waits=[]; actions=Counter(); failures=[]; interrupted=[]; errors=[]; reasons=Counter(); source_rows=0; reused_rows=0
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
    return {'scope':'GLOBAL_COLLECTION','job_counts':dict(actions),'job_duration':stats(timing),'job_wait':stats(waits),'failed_jobs':failures,'jobs_without_exit_record':interrupted,'job_metadata_errors':errors,'documentary_route_occurrences':source_rows,'reused_documentary_route_occurrences':reused_rows,'enr_issue_reasons':dict(reasons),'note':'Historical jobs without explicit timing are excluded; absent exit record may mean active or interrupted. Counts are occurrences, not qualified knowledge.'}


def export(root,output,report):
    from pathlib import Path
    out=Path(output)
    if out.exists():raise ValueError('Audit output exists')
    files={'smartaudit.json':codec.dumps(report),'LISEZ_MOI.md':'SmartAudit V10. Diagnostics uniquement. Aucun corpus, aucune preuve privée complète, aucun journal brut, aucune autorisation de publication. Les chemins et métadonnées locales peuvent être présents; examiner avant transmission.'}
    files['manifest.json']=codec.dumps({'format':'encyk.v10.audit-export/1','publication_authorized':False,'files':{k:codec.sha(v) for k,v in files.items()}})
    raw=codec.pack(files);codec.unpack(raw);codec.atomic(out,raw)
    return {'archive':str(out),'sha256':digest(out),'publication_authorized':False}
