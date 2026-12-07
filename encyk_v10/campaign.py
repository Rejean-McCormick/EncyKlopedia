"""Resumable SEL→ENR first-pass campaigns over a pinned private batch.
No new source store, no unattended AI calls, no canonical admissions.
Caller holds the collection writer lock for all operations.
"""
from pathlib import Path
import hashlib,re
from .production import load,write,digest,safe,BATCH
from . import document_selection as sel, documentary, operations
from encyk_v9 import sdk,codec

CID=re.compile(r'[a-z0-9][a-z0-9-]{0,30}\Z')

def location(root,cid):
    if not isinstance(cid,str) or not CID.fullmatch(cid):raise ValueError('Invalid documentary campaign ID')
    return root/'document-campaigns'/cid/'campaign.json'

def create(root,rs,cid,batch_id,sel_limit=300,enr_limit=60,noise_index=None,noise_rules=None,*,discovery_campaign=None,dossier=None,link_wiki=None,followup=None,intellectual_context=None,override_reason=None,apply_noise=False,recover_noise_from=None):
    folder,pages=sel.pages(root,rs,batch_id)
    if not pages:raise ValueError('No documentary sources')
    if type(sel_limit) is not int or not 1<=sel_limit<=300 or type(enr_limit) is not int or not 1<=enr_limit<=60:raise ValueError('Invalid mission window')
    spec={'format':'encyk.v10.document-campaign/1','campaign_id':cid,'batch_id':batch_id,'batch_receipt_sha256':digest(folder/'receipt.json'),'source_ids':list(pages),'sel_limit':sel_limit,'enr_limit':enr_limit,'publication_authorized':False}
    path=location(root,cid)
    context=None
    if apply_noise and recover_noise_from:raise ValueError('Choose screening or recovery')
    if (apply_noise or recover_noise_from) and (followup or intellectual_context is not None):raise ValueError('NOISE scope is for a first documentary pass')
    if apply_noise:
        if noise_index or noise_rules:raise ValueError('Activate the reviewed profile before applying it')
        if path.exists():
            plan=load(path).get('noise_application')
            if not plan:raise ValueError('Existing campaign was not screened')
        else:
            from .noise_industrial import active_plan
            plan=active_plan(root,rs,batch_id)
        spec['noise_application']=plan
        spec['source_ids']=[k for k in pages if k not in set(plan['excluded_source_ids'])]
    if recover_noise_from:
        parent,pin=_spec(root,rs,recover_noise_from)
        if parent['batch_id']!=batch_id or not parent.get('noise_application'):raise ValueError('No screened parent campaign of this batch')
        if not path.exists():
            from .noise_lifecycle import status as noise_status
            if noise_status(root,batch_id)['state']=='ACTIVE':raise ValueError('Deactivate the filter before recovery')
            if not status(root,rs,recover_noise_from)['state'].startswith('FIRST_PASS_COMPLETE'):raise ValueError('Complete the screened first pass before recovery')
        spec['noise_recovery']={'campaign_id':recover_noise_from,'campaign_sha256':pin}
        excluded=set(parent['noise_application']['excluded_source_ids']);spec['source_ids']=[k for k in pages if k in excluded]
        if not spec['source_ids']:raise ValueError('No screened sources to recover')
    if intellectual_context is not None:
        if followup:raise ValueError('Choose either a review-directed or a source-reserve complement')
        from .intellectual_followup import validate
        spec['source_ids']=validate(root,rs,batch_id,intellectual_context)
        spec['intellectual_context_sha256']=codec.sha(codec.dumps(intellectual_context))
    if followup:
        if followup==cid:raise ValueError('A campaign cannot follow itself')
        parent=status(root,rs,followup)
        if parent['batch_id']!=batch_id or not parent['state'].startswith('FIRST_PASS_COMPLETE'):raise ValueError('Followup requires a completed campaign of the same batch')
        reasons=parent['followup_sources']
        if not reasons:raise ValueError('No unresolved sources for complementary campaign')
        spec['source_ids']=[k for k in pages if k in reasons]
        spec['followup']={'campaign_id':followup,'campaign_sha256':parent['campaign_sha256'],'reasons':reasons}
        if not spec['source_ids']:raise ValueError('No available followup source')
        previous=load(location(root,followup))
        if not path.exists():
            from .campaign_progress import no_gain
            stalled=no_gain(root,rs,followup)
            if stalled and (not isinstance(override_reason,str) or not override_reason.strip()):raise ValueError('Repeated complementary passes without observed gain; review sources or provide an explicit override reason')
        if previous.get('intellectual_context_sha256'):
            # Retain the original reviewed dimensions while narrowing the source
            # scope to this pass's reserves; the review may now be historical.
            from .intellectual_followup import validate
            intellectual_context=load(location(root,followup).parent/'intellectual-context.json')
            intellectual_context['sources']=[x for x in intellectual_context['sources'] if x['source_id'] in reasons]
            if validate(root,rs,batch_id,intellectual_context)!=spec['source_ids']:raise ValueError('Complement intellectual context scope changed')
            spec['intellectual_context_sha256']=codec.sha(codec.dumps(intellectual_context))
        if not (discovery_campaign or dossier or link_wiki):
            previous=load(location(root,followup))
            if previous.get('discovery_context_sha256'):
                context=load(location(root,followup).parent/'discovery-context.json')
                spec['discovery_context_sha256']=previous['discovery_context_sha256']
    if discovery_campaign or dossier or link_wiki:
        if not discovery_campaign or not dossier:raise ValueError('Discovery campaign and dossier required')
        from .discovery_context import build
        context=build(root,rs,batch_id,discovery_campaign,dossier,link_wiki)
        spec['discovery_context_sha256']=codec.sha(codec.dumps(context))
    if override_reason is not None:
        if not followup or not isinstance(override_reason,str) or not override_reason.strip() or len(override_reason)>2000:raise ValueError('Invalid followup override reason')
        spec['override_reason']=override_reason
    if not noise_index and not noise_rules and not path.exists():
        from .noise_lifecycle import active_inputs
        noise_index,noise_rules=active_inputs(root,rs,batch_id)
    elif not noise_index and not noise_rules and path.exists():
        # Replaying a campaign preserves its original calibration, not the current head.
        prior=load(path).get('noise')
        if prior:noise_index,noise_rules=prior['index'],path.parent/'noise-rules.json'
    if noise_index or noise_rules:
        if not noise_index or not noise_rules:raise ValueError('Both NOISE index and rules required')
        from .screening import preview
        from encyk_v9.references import index_signature
        idx=Path(noise_index).resolve(strict=True);rules=Path(noise_rules).resolve(strict=True)
        if rules.stat().st_size>2*1024*1024:raise ValueError('NOISE rules too large')
        raw=rules.read_bytes();r=preview(root,rs,batch_id,idx,rules)
        if codec.sha(raw)!=r['rules_sha256'] or index_signature(idx)!=r['index_signature']:raise ValueError('NOISE inputs changed')
        spec['noise']={'index':str(idx),'index_signature':r['index_signature'],'rules_sha256':r['rules_sha256']}
    if path.exists():
        if load(path)!=spec:raise ValueError('Campaign ID already used with different inputs')
    else:
        if 'noise' in spec:
            rules_dest=path.parent/'noise-rules.json'
            if rules_dest.exists() and digest(rules_dest)!=spec['noise']['rules_sha256']:raise ValueError('Conflicting pending NOISE rules')
            if not rules_dest.exists():codec.atomic(rules_dest,raw)
        if context is not None:
            dest=path.parent/'discovery-context.json'
            if dest.exists() and codec.sha(codec.dumps(load(dest)))!=spec['discovery_context_sha256']:raise ValueError('Conflicting pending discovery context')
            if not dest.exists():write(dest,context)
        if intellectual_context is not None:
            dest=path.parent/'intellectual-context.json'
            if dest.exists() and codec.sha(codec.dumps(load(dest)))!=spec['intellectual_context_sha256']:raise ValueError('Conflicting pending intellectual context')
            if not dest.exists():write(dest,intellectual_context)
        write(path,spec)
    return status(root,rs,cid)

def _spec(root,rs,cid):
    path=location(root,cid);s=load(path)
    if s.get('format')!='encyk.v10.document-campaign/1' or s.get('campaign_id')!=cid or s.get('publication_authorized') is not False:raise ValueError('Invalid campaign manifest')
    folder,pages=sel.pages(root,rs,s['batch_id'])
    if digest(folder/'receipt.json')!=s['batch_receipt_sha256']:raise ValueError('Pinned campaign batch changed')
    follow=s.get('followup')
    if follow:
        parent=location(root,follow['campaign_id'])
        if not follow['reasons'] or not set(follow['reasons']).issubset(pages) or digest(parent)!=follow['campaign_sha256'] or s['source_ids']!=[k for k in pages if k in follow['reasons']]:raise ValueError('Pinned complementary campaign changed')
    elif 'noise_application' in s:
        plan=s['noise_application'];excluded=plan['excluded_source_ids']
        if not isinstance(excluded,list) or len(set(excluded))!=len(excluded) or not set(excluded)<=set(pages) or s['source_ids']!=[k for k in pages if k not in set(excluded)]:raise ValueError('Pinned screened stock changed')
        from .noise_lifecycle import _spec as noise_spec
        calibration=noise_spec(root,s['batch_id'],plan['calibration_sha256'])
        expected={k for k,v in calibration['report']['suggestions'].items() if v['suggestion']=='REVIEW_NOISE'}
        if expected!=set(excluded):raise ValueError('Screening differs from approved preview')
    elif 'noise_recovery' in s:
        parent=location(root,s['noise_recovery']['campaign_id'])
        if digest(parent)!=s['noise_recovery']['campaign_sha256']:raise ValueError('Pinned screened parent changed')
        old=load(parent)
        if old['batch_id']!=s['batch_id'] or s['source_ids']!=[k for k in pages if k in set(old['noise_application']['excluded_source_ids'])]:raise ValueError('Pinned recovery scope changed')
    elif 'intellectual_context_sha256' not in s and list(pages)!=s['source_ids']:raise ValueError('Pinned campaign source scope changed')
    if 'intellectual_context_sha256' in s:
        from .intellectual_followup import validate
        ctx=load(path.parent/'intellectual-context.json')
        if codec.sha(codec.dumps(ctx))!=s['intellectual_context_sha256'] or validate(root,rs,s['batch_id'],ctx)!=s['source_ids']:raise ValueError('Pinned intellectual followup context changed')
    if 'discovery_context_sha256' in s:
        from .discovery_context import validate
        ctx=load(path.parent/'discovery-context.json')
        if codec.sha(codec.dumps(ctx))!=s['discovery_context_sha256']:raise ValueError('Pinned discovery context changed')
        validate(root,rs,s['batch_id'],ctx)
    if type(s['sel_limit']) is not int or not 1<=s['sel_limit']<=300 or type(s['enr_limit']) is not int or not 1<=s['enr_limit']<=60:raise ValueError('Invalid pinned windows')
    if 'noise' in s:
        from encyk_v9.references import index_signature
        n=s['noise'];rules=path.parent/'noise-rules.json'
        if digest(rules)!=n['rules_sha256'] or index_signature(n['index'])!=n['index_signature']:raise ValueError('Pinned NOISE source or rules changed')
    return s,digest(path)

def _mid(prefix,pin,offset,selection=''):
    return prefix+'-'+hashlib.sha256(f'{pin}:{prefix}:{selection}:{offset}'.encode()).hexdigest()[:32]

def _packet(root,mid,pin,batch,offset,selection=None):
    path=root/('selections' if mid.startswith('SEL-') else 'missions')/mid/'mission.zip'
    if not path.exists():return None,path
    m,files=sdk.read_pack(path)
    folder=root/'batches'/batch
    if m.get('batch_receipt_sha256')!=digest(folder/'receipt.json'):raise ValueError('Campaign mission batch receipt changed')
    if m.get('mission_id')!=mid or m.get('campaign_sha256')!=pin or m.get('batch_id')!=batch or m.get('publication_authorized') is not False:raise ValueError('Campaign mission pin mismatch')
    if selection is None:
        if m.get('kind')!='SEL' or m.get('offset')!=offset:raise ValueError('Invalid SEL position')
    elif m.get('kind')!='ENR' or m.get('document_offset')!=offset or m.get('selection_mission_id')!=selection:raise ValueError('Invalid ENR position')
    if selection is not None:
        for item in m['source_scope']:
            if codec.sha(files[item['file']])!=item['sha256'] or digest(safe(folder,item['batch_document']))!=item['sha256']:raise ValueError('Campaign documentary source changed')
    return m,path

def status(root,rs,cid):
    s,pin=_spec(root,rs,cid);batch=s['batch_id'];counts={'sources':len(s['source_ids']),'selected':0,'rejected':0,'hold':0,'enr_sources_returned':0,'enr_sources_requiring_followup':0,'sel_missions_completed':0,'enr_missions_completed':0}
    counts['noise_filtered']=len(s.get('noise_application',{}).get('excluded_source_ids',[]))
    followup_sources={}
    def result(state,**kwargs):return {'campaign_id':cid,'campaign_sha256':pin,'batch_id':batch,'state':state,'counts':counts,'publication_authorized':False,'qualification':'NOT_ESTABLISHED','followup_sources':followup_sources,**kwargs}
    # Sequential windows: complete SEL then all bounded ENR windows for that selection.
    for offset in range(0,len(s['source_ids']),s['sel_limit']):
        mid=_mid('SEL',pin,offset);m,path=_packet(root,mid,pin,batch,offset)
        if m is None:return result('PREPARE_SEL',mission_id=mid,offset=offset,limit=s['sel_limit'])
        expected=s['source_ids'][offset:offset+s['sel_limit']]
        if [x['candidate_id'] for x in m['candidates']]!=expected:raise ValueError('SEL scope differs from pinned window')
        if not (path.parent/'result.json').is_file():return result('WAIT_SEL_RETURN',mission_id=mid,mission=str(path))
        selected=sel.selected(root,rs,mid,batch);r=load(path.parent/'result.json');counts['sel_missions_completed']+=1
        for state,key in [('SELECT','selected'),('REJECT','rejected'),('HOLD','hold')]:counts[key]+=r['counts'].get(state,0)
        for k,outcome in r['outcomes'].items():
            if outcome['state']=='HOLD':followup_sources[k]=['SEL_HOLD']
        selected_order=[k for k in expected if k in selected];pos=0
        while pos<len(selected_order):
            eid=_mid('ENR',pin,pos,mid);em,ep=_packet(root,eid,pin,batch,pos,mid)
            if em is None:return result('PREPARE_ENR',mission_id=eid,selection=mid,offset=pos,limit=s['enr_limit'])
            ids=[x['source_id'] for x in em['source_scope']];end=em['next_offset']
            if type(end) is not int or not pos<end<=len(selected_order) or end-pos>s['enr_limit'] or ids!=selected_order[pos:end]:raise ValueError('ENR scope differs from selected window')
            completed=operations.documentary_receipt(root,eid)
            if completed is None:return result('WAIT_ENR_RETURN',mission_id=eid,mission=str(ep))
            from .document_quality import validated
            validated(root,completed);coverage=load(root/'documentary-candidates'/eid/'coverage.json')
            counts['enr_sources_returned']+=len(ids);counts['enr_missions_completed']+=1
            counts['enr_sources_requiring_followup']+=sum(coverage.get(k,{}).get('state') not in ('processed','no_relevant_claim') for k in ids)
            for k in ids:
                state=coverage.get(k,{}).get('state')
                if state not in ('processed','no_relevant_claim'):followup_sources[k]=['ENR_'+str(state or 'MISSING_COVERAGE').upper()]
            pos=end
    return result('FIRST_PASS_COMPLETE_WITH_RESERVES' if counts['hold'] or counts['enr_sources_requiring_followup'] or counts['noise_filtered'] else 'FIRST_PASS_COMPLETE',note='First documentary pass only; no claim of exhaustive coverage, intellectual validation or publication.')

def prepare_window(root,rs,r,c=None,sa=None):
    """Prepare one pinned window. Caller derives it from status or the parallel traversal."""
    state=r['state'];cid=r['campaign_id']
    if state=='PREPARE_SEL':
        s,_=_spec(root,rs,cid);n=s.get('noise');kwargs={'index':n['index'],'noise_rules':location(root,cid).parent/'noise-rules.json'} if n else {}
        if s.get('intellectual_context_sha256'):kwargs.update(source_ids=s['source_ids'],intellectual_context=load(location(root,cid).parent/'intellectual-context.json'))
        if s.get('noise_application') or s.get('noise_recovery'):kwargs['source_ids']=s['source_ids']
        if s.get('followup'):kwargs.update(source_ids=s['source_ids'],followup_reasons=s['followup']['reasons'])
        if s.get('discovery_context_sha256'):kwargs['discovery_context']=load(location(root,cid).parent/'discovery-context.json')
        sel.export(root,rs,r['batch_id'],r['offset'],r['limit'],**kwargs,mission_id=r['mission_id'],campaign_sha256=r['campaign_sha256'])
    elif state=='WAIT_SEL_RETURN':
        # A crash between the return and result writes is recoverable without
        # creating another mission. An absent return remains an ordinary wait.
        path=Path(r['mission']);ret=path.parent/'return.json'
        if not ret.is_file():return r
        sel.ingest(root,rs,path,ret)
    elif state=='PREPARE_ENR':
        if c is None or sa is None:return {**r,'requires_partner_config':True}
        documentary.export(root,rs,c,sa,r['batch_id'],r['offset'],r['limit'],r['selection'],mission_id=r['mission_id'],campaign_sha256=r['campaign_sha256'])
    else:return r
    return None


def advance(root,rs,cid,c=None,sa=None):
    r=status(root,rs,cid)
    outcome=prepare_window(root,rs,r,c,sa)
    return outcome if outcome is not None else status(root,rs,cid)


def context_report(root,rs,cid):
    """Expose the full pinned discovery reserve, including unacquired leads."""
    spec,pin=_spec(root,rs,cid)
    context=load(location(root,cid).parent/'discovery-context.json') if 'discovery_context_sha256' in spec else None
    return {'format':'encyk.v10.campaign-context-report/1','campaign_id':cid,'campaign_sha256':pin,'batch_id':spec['batch_id'],'discovery_context':context,'followup':spec.get('followup'),'intellectual_context':load(location(root,cid).parent/'intellectual-context.json') if 'intellectual_context_sha256' in spec else None,'publication_authorized':False}
