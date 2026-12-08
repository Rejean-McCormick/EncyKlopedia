"""Ten local documentary workstations. Native campaigns/packs/receipts own work;
this file stores only assignment and operator transmission metadata. Caller locks collection.
"""
from pathlib import Path
from . import campaign, document_selection as sel, operations, mesh
from .production import load, write, digest, BATCH
from encyk_v9 import sdk

PRESET=['unesco.mt2.75','unesco.mt3.35','unesco.mt7.05','unesco.mt6.35','unesco.mt4.10','unesco.mt5.40','unesco.mt1.05','unesco.mt3.45','unesco.mt6.10','unesco.mt2.30']
FILE='station/posts.json'
MODES=('CONCENTRATED','DISTRIBUTED')

class BusySource(ValueError):pass

def scopes(root):
    p=root/'mesh/manifest.json'
    return {'FOUNDATION':'FOUNDATION — Human Mesh','MESH':'MESH — lots sans branche commune','MASSIVE':'MASSIVE — lots sans branche commune',**({k:b['title'] for k,b in load(p)['branches'].items()} if p.is_file() else {})}

def state(root):
    p=root/FILE
    if not p.exists():return {'format':'encyk.v10.posts/1','mode':'CONCENTRATED','active':False,'concentrated':'FOUNDATION','distributed':[x if x in scopes(root) else '' for x in PRESET],'queue':{},'lanes':[{'number':i+1,'mission':None} for i in range(10)],'publication_authorized':False}
    s=load(p)
    if s.get('format')!='encyk.v10.posts/1' or s.get('publication_authorized') is not False or s.get('mode') not in MODES or type(s.get('active')) is not bool or [x.get('number') for x in s['lanes']]!=list(range(1,11)) or len(s['distributed'])!=10:raise ValueError('Invalid workstation state')
    return s

def save(root,s):write(root/FILE,s)
def target(s,i):return s['concentrated'] if s['mode']=='CONCENTRATED' else s['distributed'][i]

def configure(root,mode,concentrated=None,distributed=None):
    s=state(root);opts=scopes(root)
    if mode not in MODES:raise ValueError('Invalid mode')
    if mode=='CONCENTRATED':
        if concentrated not in opts:raise ValueError('Choose an available perspective')
        s['concentrated']=concentrated
    else:
        if not isinstance(distributed,list) or len(distributed)!=10 or any(not isinstance(x,str) or (x and x not in opts) for x in distributed):raise ValueError('Ten explicit perspectives required')
        values=[x for x in distributed if x]
        if len(values)!=len(set(values)):raise ValueError('Duplicate perspectives: assign or exchange explicitly')
        s['distributed']=distributed
    s['mode']=mode;s['active']=False;save(root,s)

def batch_scopes(root,r):
    if r['phase']=='FOUNDATION':return ['FOUNDATION']
    keys=r.get('dossier_definitions',{})
    if not keys:return [r['phase']]
    groups=[set(mesh.reference(root,k)['branches']) for k in keys]
    return sorted(set.intersection(*groups)) or [r['phase']]

def enroll(root,rs,cid,scope):
    spec,pin=campaign._spec(root,rs,cid);r=next(x for x in rs if x['batch_id']==spec['batch_id'])
    if scope not in batch_scopes(root,r):raise ValueError('Campaign does not attest the requested perspective')
    s=state(root);old=s['queue'].get(cid);entry={'scope':scope,'campaign_sha256':pin,'batch_id':spec['batch_id']}
    if old and old!=entry:raise ValueError('Campaign already assigned; keep its original perspective')
    s['queue'][cid]=entry;save(root,s)

def enroll_batches(root,rs,scope,sel_limit=300,enr_limit=60,*,apply_active_noise=False):
    """Explicit bulk enrollment of already acquired lots, not automatic acquisition."""
    if scope not in scopes(root):raise ValueError('Unknown perspective')
    registered={};existing={}
    for path in sorted((root/'document-campaigns').glob('*/campaign.json')):
        spec=load(path);existing.setdefault(spec['batch_id'],[]).append(spec)
    for r in rs:
        bid=r['batch_id']
        if not r['documents'] or scope not in batch_scopes(root,r):continue
        queue=state(root)['queue']
        if any(x['batch_id']==bid for x in queue.values()):continue
        old=existing.get(bid,[])
        if old:
            # Never silently create a competing first pass or enroll a complement.
            first=[x for x in old if not x.get('followup') and not x.get('intellectual_context_sha256') and not x.get('noise_recovery')]
            if len(first)!=1:registered[bid]='MANUAL_CAMPAIGN_CHOICE';continue
            cid=first[0]['campaign_id']
        else:
            import hashlib
            cid='post-'+hashlib.sha256(bid.encode()).hexdigest()[:25]
            from .noise_lifecycle import status as noise_status
            screen=apply_active_noise and noise_status(root,bid)['state']=='ACTIVE'
            campaign.create(root,rs,cid,bid,sel_limit,enr_limit,apply_noise=screen)
        enroll(root,rs,cid,scope);registered[bid]=cid
    return registered

def source_keys(m):
    ids=[x['candidate_id'] for x in m['candidates']] if m['kind']=='SEL' else [x['source_id'] for x in m['source_scope']]
    return {x.rsplit(':',1)[0] for x in ids}

def completed(root,rs,mid,m):
    if m['kind']=='SEL':
        if not (root/'selections'/mid/'result.json').is_file():return False
        sel.selected(root,rs,mid,m['batch_id']);return True
    r=operations.documentary_receipt(root,mid)
    if r is None:return False
    from .document_quality import validated
    validated(root,r);return True

def open_packs(root,rs):
    """Actual manifests, including work prepared outside this UI. No second registry."""
    for sub in ('selections','missions'):
        for p in sorted((root/sub).glob('*/mission.zip')):
            mid=p.parent.name
            # Historical receipts are checked by the campaign or lane when consumed.
            # An existing receipt is never an indication of a pending reservation.
            receipt=(p.parent/'result.json') if sub=='selections' else root/'documentary-candidates'/mid/'receipt.json'
            if receipt.is_file():continue
            m,_=sdk.read_pack(p)
            if m.get('mission_id')!=mid or m.get('kind')!=('SEL' if sub=='selections' else 'ENR'):raise ValueError('Invalid open mission identity')
            yield mid,m

def assert_available(root,rs,m):
    # Existing installations keep their sequential behavior until the pool is configured.
    if not (root/FILE).is_file():return
    keys=source_keys(m)
    for mid,other in open_packs(root,rs):
        if mid!=m['mission_id'] and keys & source_keys(other):raise BusySource('Pages already reserved by '+mid)

def windows(root,rs,cid):
    """Same deterministic campaign windows and pins as sequential advance.
    Existing ENR offsets, including word-boundary splits, are authoritative.
    Yield ENR before SEL; new ENR offsets only known after actual export.
    """
    s,pin=campaign._spec(root,rs,cid);bid=s['batch_id'];pending_sel=[]
    for offset in range(0,len(s['source_ids']),s['sel_limit']):
        expected=s['source_ids'][offset:offset+s['sel_limit']];mid=campaign._mid('SEL',pin,offset);m,path=campaign._packet(root,mid,pin,bid,offset)
        base={'campaign_id':cid,'campaign_sha256':pin,'batch_id':bid,'offset':offset,'limit':s['sel_limit'],'mission_id':mid}
        if m is None:pending_sel.append({**base,'state':'PREPARE_SEL'});continue
        if [x['candidate_id'] for x in m['candidates']]!=expected:raise ValueError('SEL scope changed')
        if not (path.parent/'result.json').is_file():
            if (path.parent/'return.json').is_file():sel.ingest(root,rs,path,path.parent/'return.json')
            else:pending_sel.append({**base,'state':'WAIT_SEL_RETURN','manifest':m});continue
        selected=sel.selected(root,rs,mid,bid);ordered=[k for k in expected if k in selected];pos=0
        while pos<len(ordered):
            eid=campaign._mid('ENR',pin,pos,mid);em,ep=campaign._packet(root,eid,pin,bid,pos,mid)
            item={'campaign_id':cid,'campaign_sha256':pin,'batch_id':bid,'mission_id':eid,'selection':mid,'offset':pos,'limit':s['enr_limit']}
            if em is None:yield {**item,'state':'PREPARE_ENR'};break
            end=em['next_offset'];ids=[x['source_id'] for x in em['source_scope']]
            if type(end) is not int or not pos<end<=len(ordered) or end-pos>s['enr_limit'] or ids!=ordered[pos:end]:raise ValueError('ENR scope changed')
            if not completed(root,rs,eid,em):yield {**item,'state':'WAIT_ENR_RETURN','manifest':em}
            pos=end
    yield from pending_sel

def reconcile(root,rs,s):
    for lane in s['lanes']:
        job=lane['mission']
        if not job:continue
        from .transfer import mission
        _,m,_=mission(root,job['mission_id'])
        if m['manifest_sha256']!=job['manifest_sha256']:raise ValueError('Assigned mission changed')
        if completed(root,rs,job['mission_id'],m):
            lane['last']={**job,'state':'IMPORTED'};lane['mission']=None

def fill(root,rs,provider=None):
    s=state(root);reconcile(root,rs,s);save(root,s)
    if not s['active']:return {'prepared':0,'reason':'PAUSED'}
    assigned={x['mission']['mission_id'] for x in s['lanes'] if x['mission']};prepared=0;reasons={};backend=None
    for i,lane in enumerate(s['lanes']):
        if lane['mission']:continue
        scope=target(s,i);reason='NO_MATCHING_CAMPAIGN' if scope else 'UNASSIGNED'
        if not scope:reasons[str(i+1)]=reason;continue
        if scope in s.get('suspended',[]):reasons[str(i+1)]='PERSPECTIVE_SUSPENDED';continue
        options=[]
        for cid,entry in s['queue'].items():
            if entry['scope']!=scope:continue
            if digest(campaign.location(root,cid))!=entry['campaign_sha256']:raise ValueError('Assigned campaign changed')
            options.extend(x for x in windows(root,rs,cid) if x['mission_id'] not in assigned)
            reason='NO_AVAILABLE_WINDOW'
        options.sort(key=lambda x:(not x['state'].endswith('ENR') and x['state']!='WAIT_ENR_RETURN',not x['state'].startswith('WAIT'),x['campaign_id'],x['offset']))
        for item in options:
            mid=item['mission_id'];m=item.get('manifest')
            try:
                if m is None:
                    if item['state']=='PREPARE_ENR':
                        if provider is None:reason='CONFIG_REQUIRED';continue
                        if backend is None:backend=provider()
                    campaign.prepare_window(root,rs,item,*(backend or (None,None)))
                    from .transfer import mission
                    _,m,_=mission(root,mid)
                assert_available(root,rs,m)
            except BusySource as exc:reason=str(exc);continue
            lane['mission']={'mission_id':mid,'manifest_sha256':m['manifest_sha256'],'campaign_id':item['campaign_id'],'scope':scope,'state':'READY','sources':len(m.get('candidates',[]) if m['kind']=='SEL' else m['source_scope']),'words':m.get('source_words'),'kind':m['kind'],'reference_library':m.get('reference_library',{})}
            assigned.add(mid);save(root,s);prepared+=1;break
        if not lane['mission']:reasons[str(i+1)]=reason
    s['reasons']=reasons;save(root,s)
    return {'prepared':prepared,'reasons':reasons}

def suspend(root,scope,paused):
    if scope not in scopes(root):raise ValueError('Unknown perspective')
    s=state(root);values=set(s.get('suspended',[]))
    if paused:values.add(scope)
    else:values.discard(scope)
    s['suspended']=sorted(values);save(root,s)

def note_copied(root,mid,manifest_sha256,pack_sha256):
    """Record a confirmed clipboard copy, NOT a confirmed delivery to an AI."""
    if not (root/FILE).is_file():return
    s=state(root)
    for lane in s['lanes']:
        job=lane['mission']
        if job and job['mission_id']==mid and job['manifest_sha256']==manifest_sha256:
            job['copied_sha256']=pack_sha256
            save(root,s)
            return


def mark_sent(root,rs,lane_no,mid):
    s=state(root);reconcile(root,rs,s)
    if type(lane_no) is not int or not 1<=lane_no<=10:raise ValueError('Invalid workstation')
    job=s['lanes'][lane_no-1]['mission']
    if not job or job['mission_id']!=mid:raise ValueError('Workstation mission changed')
    job['state']='SENT';save(root,s)

def report(root,rs):
    s=state(root);reconcile(root,rs,s);opts=scopes(root)
    for i,lane in enumerate(s['lanes']):
        lane['target']=target(s,i);lane['transition']=bool(lane['mission'] and lane['mission']['scope']!=lane['target']);lane['reason']='PAUSED' if not s['active'] else 'PERSPECTIVE_SUSPENDED' if lane['target'] in s.get('suspended',[]) else 'MISSION_OPEN' if lane['mission'] else s.get('reasons',{}).get(str(i+1),'REFILL_REQUIRED')
    available=[]
    for path in sorted((root/'document-campaigns').glob('*/campaign.json')):
        spec=load(path);r=next((x for x in rs if x['batch_id']==spec['batch_id']),None)
        if r:available.append({'campaign_id':spec['campaign_id'],'batch_id':r['batch_id'],'scopes':batch_scopes(root,r),'enrolled':spec['campaign_id'] in s['queue']})
    return {**s,'scopes':opts,'available_campaigns':available,'open_count':sum(bool(x['mission']) for x in s['lanes'])}
