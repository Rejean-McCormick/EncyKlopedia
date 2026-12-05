"""Explicit, reversible batch-local calibration using V10 preview and V9 matcher.
No exclusion from stock. Active profile is used for new SEL campaigns only.
"""
from pathlib import Path
import re
from encyk_v9 import codec
from .production import BATCH, load, write, digest, safe
from .screening import preview

HASH=re.compile('[a-f0-9]{64}\\Z')

def folder(root,batch):
    if not BATCH.fullmatch(batch):raise ValueError('Invalid batch')
    return safe(root,'noise-profiles/'+batch)

def calibration(root,rs,batch,index,rules_path):
    f=folder(root,batch);index=Path(index).resolve(strict=True)
    raw=Path(rules_path).read_bytes()
    if len(raw)>2*1024*1024:raise ValueError('Rules too large')
    report=preview(root,rs,batch,index,rules_path)
    if codec.sha(raw)!=report['rules_sha256']:raise ValueError('Rules changed during preview')
    spec={'index':str(index),'report':report,'rules':codec.loads(raw)}
    h=codec.sha(codec.dumps(spec));dest=f/'calibrations'/(h+'.json')
    if dest.exists() and load(dest)!=spec:raise ValueError('Calibration changed')
    if not dest.exists():write(dest,spec)
    return {'calibration_sha256':h,'review_noise':sum(v['suggestion']=='REVIEW_NOISE' for v in report['suggestions'].values()),'kept_alternative':sum(v['suggestion']=='KEEP_ALTERNATIVE_ROUTE' for v in report['suggestions'].values()),'publication_authorized':False}

def _spec(root,batch,h):
    if not isinstance(h,str) or not HASH.fullmatch(h):raise ValueError('Invalid calibration ID')
    spec=load(folder(root,batch)/'calibrations'/(h+'.json'))
    if codec.sha(codec.dumps(spec))!=h:raise ValueError('Calibration changed')
    return spec

def _record(root,batch,state,h,reason):
    if not isinstance(reason,str) or not reason.strip() or len(reason)>2000:raise ValueError('Explicit reason required')
    f=folder(root,batch);head=f/'head.json';previous=load(head)['event'] if head.exists() else None
    event={'state':state,'calibration_sha256':h,'reason':reason,'previous_event':previous}
    eh=codec.sha(codec.dumps(event));dest=f/'events'/(eh+'.json')
    if not dest.exists():write(dest,event)
    write(head,{'event':eh});return event

def status(root,batch):
    f=folder(root,batch);head=f/'head.json'
    if not head.exists():return {'state':'INACTIVE','calibration_sha256':None}
    h=load(head)['event']
    if not isinstance(h,str) or not HASH.fullmatch(h):raise ValueError('Invalid noise history')
    e=load(f/'events'/(h+'.json'))
    if codec.sha(codec.dumps(e))!=h:raise ValueError('Noise history changed')
    return e

def activate(root,rs,batch,h,reason):
    spec=_spec(root,batch,h);f=folder(root,batch);rules=f/'rules'/(h+'.json')
    # Preserve original bytes for the pinned preview. Calibration also stores
    # the exact rules SHA; canonical serialization may differ from the input.
    # Revalidate with a canonical file, comparing all other observations.
    canonical=codec.dumps(spec['rules']).encode('utf8')
    if rules.exists() and rules.read_bytes()!=canonical:raise ValueError('Stored rules changed')
    if not rules.exists():codec.atomic(rules,canonical)
    r=preview(root,rs,batch,spec['index'],rules)
    if {k:v for k,v in r.items() if k!='rules_sha256'}!={k:v for k,v in spec['report'].items() if k!='rules_sha256'}:raise ValueError('Calibration stale; simulate again')
    return _record(root,batch,'ACTIVE',h,reason)

def deactivate(root,batch,reason):
    e=status(root,batch)
    if e['state']!='ACTIVE':raise ValueError('No active calibration')
    return _record(root,batch,'INACTIVE',e['calibration_sha256'],reason)

def active_inputs(root,rs,batch):
    e=status(root,batch)
    if e['state']!='ACTIVE':return None,None
    h=e['calibration_sha256'];s=_spec(root,batch,h);rules=folder(root,batch)/'rules'/(h+'.json')
    if rules.read_bytes()!=codec.dumps(s['rules']).encode('utf8'):raise ValueError('Active noise rules changed')
    r=preview(root,rs,batch,s['index'],rules)
    if {k:v for k,v in r.items() if k!='rules_sha256'}!={k:v for k,v in s['report'].items() if k!='rules_sha256'}:raise ValueError('Active calibration stale; recalibrate or deactivate')
    return s['index'],rules
