"""Bounded local orchestration, not an autonomous AI or an unbounded scheduler.
One explicit tick imports available returns, refills the existing workstations,
and optionally acquires at most one explicit or automatically named FOUNDATION batch.
"""
from pathlib import Path
from types import SimpleNamespace
from zipfile import BadZipFile
import re
from encyk_v9 import codec
from .production import digest,load,write,lock,receipts,config,batch,summarize,safe,BATCH
from . import posts,transfer


def inbox(root,directory,config_path,*,scan_renamed=False):
    directory=Path(directory).resolve(strict=True)
    if not directory.is_dir():raise ValueError('Inbox must be a directory')
    if directory==root.resolve() or directory.is_relative_to(root.resolve()) or root.resolve().is_relative_to(directory):raise ValueError('Inbox must be separate from collection')
    with lock(root):
        state=posts.report(root,receipts(root));wanted={x['mission']['mission_id'] for x in state['lanes'] if x['mission']}
    grouped={};invalid=[]
    # Named mode is inexpensive in Downloads. Explicit dedicated inbox mode
    # also accepts renamed ZIP/JSON, never assigning work by its filename.
    ignored=0
    if not wanted:return {'results':[],'failed':0,'invalid_files':[],'conflicting_missions':[],'ignored_files':0,'originals_preserved':True,'publication_authorized':False}
    for p in sorted(directory.iterdir()):
        if not p.is_file() or p.suffix.lower() not in ('.zip','.json'):continue
        named=any(p.name.startswith(mid+'_RETURN') for mid in wanted)
        if not named and not scan_renamed:continue
        try:
            if scan_renamed:
                envelope=transfer.return_envelope(p)
                if envelope.get('mission_id') not in wanted:
                    if named:raise ValueError('Filename suggests an assigned mission but envelope does not match')
                    ignored+=1;continue
            action,mid,pack=transfer.return_target(root,p)
            if mid not in wanted:raise ValueError('Envelope is not an assigned mission')
            h=digest(p);grouped.setdefault(mid,{}).setdefault(h,p)
        except (OSError,ValueError,KeyError,TypeError,RuntimeError,BadZipFile) as e:invalid.append({'file':str(p),'reason':str(e)})
    staged=[];conflicts=[]
    for mid,variants in sorted(grouped.items()):
        if len(variants)!=1:conflicts.append({'mission_id':mid,'variants':list(variants)});continue
        h,p=next(iter(variants.items()))
        try:
            if p.stat().st_size>transfer.MAX:raise ValueError('Return exceeds transport limit')
            raw=p.read_bytes()
            if codec.sha(raw)!=h:raise ValueError('Return changed during staging')
            dest=safe(root,'operational/inbox/'+mid+'/'+h+p.suffix.lower())
            if dest.exists():
                if digest(dest)!=h:raise ValueError('Staged return changed')
            else:codec.atomic(dest,raw)
            # Validate the exact staged bytes, not a mutable external file.
            _,actual,_=transfer.return_target(root,dest)
            if actual!=mid:raise ValueError('Staged return identity changed')
            staged.append(str(dest))
        except (OSError,ValueError,KeyError,TypeError,RuntimeError,BadZipFile) as e:invalid.append({'file':str(p),'reason':str(e)})
    result=transfer.import_many(root,staged,config_path) if staged else {'results':[],'failed':0,'publication_authorized':False}
    return {**result,'invalid_files':invalid,'conflicting_missions':conflicts,'originals_preserved':True,'ignored_files':ignored}


def tick(root,config_path,*,directory=None,acquire_batch=None,auto_foundation=False,entity_limit=1000,sel_limit=300,enr_limit=60,scan_renamed=False,apply_active_noise=False):
    if auto_foundation and acquire_batch is not None:raise ValueError('Choose automatic FOUNDATION or explicit batch, not both')
    if acquire_batch is not None and not BATCH.fullmatch(acquire_batch):raise ValueError('Invalid explicit batch ID')
    if type(entity_limit) is not int or not 1<=entity_limit<=100000 or type(sel_limit) is not int or not 1<=sel_limit<=300 or type(enr_limit) is not int or not 1<=enr_limit<=60:raise ValueError('Invalid bounded production budget')
    result={'format':'encyk.v10.industrial-tick/1','publication_authorized':False,'acquired_batch':None}
    if directory is not None:result['inbox']=inbox(root,directory,config_path,scan_renamed=scan_renamed)
    if result.get('inbox',{}).get('storage_interrupted'):
        result['reason']='STORAGE_INTERRUPTED';return result
    check=transfer.storage_guard(root,config_path)
    backend=None
    def provider():
        nonlocal backend
        if backend is None:backend=config(config_path)
        return backend[:2]
    with lock(root):
        check();rs=receipts(root);s=posts.state(root)
        if not s['active']:
            result['reason']='PAUSED';result['posts']=posts.report(root,rs);return result
        if auto_foundation and (s['mode']!='CONCENTRATED' or s['concentrated']!='FOUNDATION' or 'FOUNDATION' in s.get('suspended',[])):
            result['reason']='FOUNDATION_NOT_ACTIVE';result['posts']=posts.report(root,rs);return result
        targets={posts.target(s,i) for i in range(10)}-{''};enrolled={}
        for scope in sorted(targets):
            check()
            if scope not in s.get('suspended',[]):enrolled.update(posts.enroll_batches(root,rs,scope,sel_limit,enr_limit,apply_active_noise=apply_active_noise))
        result['enrolled']=enrolled;result['renewal']=posts.fill(root,rs,provider)
        check();current=posts.report(root,rs)
        if auto_foundation:
            from . import foundation_feed
            free=[x for x in current['lanes'] if not x['mission']]
            if any(result.get('inbox',{}).get(k) for k in ('failed','invalid_files','conflicting_missions')):result['foundation_feed']={'state':'INBOX_REVIEW_REQUIRED','acquired':False}
            elif not free:result['foundation_feed']={'state':'POSTS_FULL','acquired':False}
            elif not any(x['reason'] in ('NO_MATCHING_CAMPAIGN','NO_AVAILABLE_WINDOW') for x in free):result['foundation_feed']={'state':'WAITING_FOR_EXISTING_WORK','acquired':False}
            else:
                if backend is None:backend=config(config_path)
                result['foundation_feed']=foundation_feed.step(root,rs,config_path,backend,entity_limit,check)
                result['acquired_batch']=result['foundation_feed']['batch_id']
                if result['acquired_batch'] is not None:
                    check();rs=receipts(root);summarize(root,rs)
                    result['enrolled'].update(posts.enroll_batches(root,rs,'FOUNDATION',sel_limit,enr_limit,apply_active_noise=apply_active_noise))
                    check();result['renewal_after_acquisition']=posts.fill(root,rs,provider)
        if acquire_batch is not None and current['open_count']<10:
            if s['mode']!='CONCENTRATED' or s['concentrated']!='FOUNDATION' or 'FOUNDATION' in s.get('suspended',[]):raise ValueError('Bounded auto-acquisition requires active concentrated FOUNDATION')
            # Existing/pending batch IDs resume the same selection; new IDs never
            # arise from an unbounded background loop.
            if backend is None:backend=config(config_path)
            c,sa,kt=backend
            a=SimpleNamespace(batch_id=acquire_batch,phase='FOUNDATION',limit=entity_limit,plan=None,reuse_campaign=None,dossier=None)
            result['acquired_batch']=batch(a,c,sa,kt,root,rs)['batch_id'];rs=receipts(root);summarize(root,rs)
            result['enrolled'].update(posts.enroll_batches(root,rs,'FOUNDATION',sel_limit,enr_limit,apply_active_noise=apply_active_noise));result['renewal_after_acquisition']=posts.fill(root,rs,provider)
        check();result['posts']=posts.report(root,rs)
    return result
