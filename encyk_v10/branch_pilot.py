"""Single-operator branch first pass over existing V10 engines.
Caller owns collection writer lock. No unattended AI, new knowledge schema,
publication or claims of completion beyond the explicit first pass.
"""
from __future__ import annotations
import collections, hashlib, json, re
from pathlib import Path
from . import mesh, operations, campaign, document_selection
from .production import load, write, digest, safe, receipts, config
from encyk_v9 import sdk

ID=re.compile(r'[a-z0-9][a-z0-9-]{0,15}\Z')
SHA=re.compile(r'[0-9a-f]{64}\Z')

def ident(name):
    if not isinstance(name,str) or not ID.fullmatch(name):raise ValueError('Invalid branch pilot ID (1..16 lowercase letters, digits, hyphens)')
    return name

def folder(root,name):return safe(root/'branch-pilots',ident(name))

def bounded(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError('Invalid pilot window')
    return v

def create(root,name,branch,definition_limit=20,entity_limit=600,sel_limit=300,enr_limit=60):
    m=load(root/'mesh/manifest.json')
    if branch not in m['branches']:raise ValueError('Unknown branch')
    spec={'format':'encyk.v10.branch-pilot/1','pilot_id':ident(name),'branch':branch,'mesh_manifest_sha256':digest(root/'mesh/manifest.json'),'definition_limit':bounded(definition_limit,1,100),'entity_limit':bounded(entity_limit,1,100000),'sel_limit':bounded(sel_limit,1,300),'enr_limit':bounded(enr_limit,1,60),'publication_authorized':False}
    p=folder(root,name)/'spec.json'
    if p.exists():
        if load(p)!=spec:raise ValueError('Pilot already exists with different settings')
    else:write(p,spec)
    return status(root,name)

def spec_for(root,name):
    f=folder(root,name);s=load(f/'spec.json')
    if s.get('format')!='encyk.v10.branch-pilot/1' or s.get('pilot_id')!=name or s.get('publication_authorized') is not False:raise ValueError('Invalid pilot spec')
    if s['mesh_manifest_sha256']!=digest(root/'mesh/manifest.json'):raise ValueError('Pilot catalogue changed; explicit migration required')
    for k,hi in [('definition_limit',100),('entity_limit',100000),('sel_limit',300),('enr_limit',60)]:bounded(s[k],1,hi)
    return f,s

def pending_packet(f):
    p=f/'active-definition.json'
    if not p.exists():return None
    h=load(p)['sha256']
    if not isinstance(h,str) or not SHA.fullmatch(h):raise ValueError('Invalid definition packet pointer')
    packet=f/'definition-packets'/h/'work.json'
    if digest(packet)!=h:raise ValueError('Definition work packet changed')
    if (packet.parent/'result.json').exists() or (packet.parent/'cancelled.json').exists():return None
    return packet

def packet_result(packet):
    return {'state':'WAIT_DEFINITIONS','packet_sha256':digest(packet),'packet_path':str(packet),'work_packet':load(packet),'instruction':'Return a JSON array with one definition per item. Unresolved prerequisites use REVIEWED_SCOPE_ONLY. Import with pilot-import; do not edit the work packet.'}

def deferred(f,key,h):
    # Deferrals are scoped to the exact definition revision (including no definition).
    p=f/'deferrals'/key/'head.json'
    if not p.exists():return None
    v=load(p);sha=v['sha256']
    if not isinstance(sha,str) or not SHA.fullmatch(sha):raise ValueError('Invalid deferral pointer')
    q=p.parent/(sha+'.json')
    if digest(q)!=sha:raise ValueError('Deferral record changed')
    row=load(q)
    if row['dossier_id']!=key:raise ValueError('Deferral dossier mismatch')
    return row if row['definition_sha256']==h and row['deferred'] else None

def set_deferred(root,name,key,reason,enabled=True):
    f,s=spec_for(root,name);key=mesh.cid(key);r=mesh.reference(root,key)
    if s['branch'] not in r['branches']:raise ValueError('Dossier outside branch')
    if not isinstance(reason,str) or not reason.strip() or len(reason)>2000:raise ValueError('Give a reason (1..2000 characters)')
    packet=pending_packet(f)
    if packet and any(x['definition']['dossier_id']==key for x in load(packet)['items']):raise ValueError('Dossier is in outstanding definition packet; import or cancel packet first')
    head=root/'mesh/dossiers'/key/'head.json';h=mesh.definition(root,key)[1] if head.exists() else None
    p=f/'deferrals'/key;prev=load(p/'head.json')['sha256'] if (p/'head.json').exists() else None
    row={'dossier_id':key,'definition_sha256':h,'deferred':enabled,'reason':reason.strip(),'previous_sha256':prev}
    tmp=p/'event.tmp.json';write(tmp,row);sha=digest(tmp);dest=p/(sha+'.json')
    if dest.exists():
        if digest(dest)!=sha:raise ValueError('Deferral history changed')
        tmp.unlink()
    else:tmp.rename(dest)
    write(p/'head.json',{'sha256':sha});return row

def campaign_index(root):
    out=collections.defaultdict(list)
    for p in sorted((root/'document-campaigns').glob('*/campaign.json')):
        s=load(p)
        if s.get('format')!='encyk.v10.document-campaign/1' or s.get('campaign_id')!=p.parent.name or s.get('publication_authorized') is not False:raise ValueError('Invalid documentary campaign manifest')
        if not s.get('followup'):out[s['batch_id']].append(p.parent.name)
    return out

def manual_index(root):
    # Do not silently repeat manually produced documentary work. Explicitly
    # distinguish campaign transport from manual missions.
    out=collections.defaultdict(list)
    for sub in ('selections','missions'):
        for p in sorted((root/sub).glob('*/mission.zip')):
            m,_=sdk.read_pack(p)
            if not m.get('campaign_sha256') and not m.get('repair_parent'):out[m['batch_id']].append(m['mission_id'])
    return out

def pending_index(root):
    out=collections.defaultdict(list)
    for path in sorted((root/'pending').glob('*/plan.json')):
        if not (path.parent/'selection.json').is_file():continue
        # Pending plans from the existing producer carry exact dossier pins.
        # Unrelated or legacy pending plans are not treated as attributed.
        for t in load(path)['topics']:
            evidence=t.get('source_evidence',{});key=evidence.get('encyk_dossier_id');h=evidence.get('encyk_definition_sha256')
            if key and h:out[(key,h)].append(path.parent.name)
    return out

def batch_identity(key,h):
    qid=hashlib.sha256((key+':'+h).encode()).hexdigest()
    return qid,'pilot'+qid[:10]+'-'+qid[:12]

def doc_state(root,rs,r,bybatch,manual):
    bid=r['batch_id'];names=bybatch.get(bid,[])
    if manual.get(bid):return {'state':'REVIEW_MANUAL_DOCUMENTARY_WORK','batch_id':bid,'missions':manual[bid],'campaigns':names}
    if len(names)>1:return {'state':'REVIEW_MULTIPLE_CAMPAIGNS','batch_id':bid,'campaigns':names}
    if names:
        st=campaign.status(root,rs,names[0]);return {'batch_id':bid,'acquisition_document_gaps':r.get('document_gaps',0),**st}
    if not r.get('documents'):
        return {'state':'NO_DOCUMENTARY_SOURCES','batch_id':bid}
    _,pages=document_selection.pages(root,rs,bid)
    if not pages:return {'state':'NO_DOCUMENTARY_SOURCES','batch_id':bid}
    return {'state':'CREATE_DOCUMENT_CAMPAIGN','batch_id':bid}

def status(root,name,rs=None):
    f,s=spec_for(root,name);m=load(root/'mesh/manifest.json');rs=receipts(root) if rs is None else rs
    bybatch=campaign_index(root);manual=manual_index(root);pending=pending_index(root);linked=collections.defaultdict(list)
    for r in rs:
        for k in r.get('dossier_definitions',{}):linked[k].append(r)
    rows=[];tasks=[]
    for key in m['dossiers']:
        ref=mesh.reference(root,key,m)
        if s['branch'] not in ref['branches']:continue
        head=root/'mesh/dossiers'/key/'head.json';d,h=mesh.definition(root,key,m) if head.exists() else (None,None)
        row={'dossier_id':key,'definition_sha256':h,'title':ref['documentary_reference'].get('label_fr') or ref['documentary_reference'].get('label_en'),'historical_batches':[r['batch_id'] for r in linked[key] if r['dossier_definitions'][key]!=h]}
        reserve=deferred(f,key,h)
        if reserve:row.update(state='OPERATOR_DEFERRED',reason=reserve['reason'])
        elif d is None:row.update(state='DEFINE')
        elif d['review_status']!='REVIEWED_FOR_PRIVATE_ACQUISITION':row.update(state='SCOPE_ONLY',reason=d.get('acquisition_reserve'))
        else:
            current=[r for r in linked[key] if r['dossier_definitions'][key]==h]
            single=[r for r in current if len(r['dossier_definitions'])==1]
            shared=[r['batch_id'] for r in current if len(r['dossier_definitions'])!=1]
            row['shared_batches_not_attributed']=shared
            if not single:
                pending_other=[bid for bid in pending.get((key,h),[]) if bid!=batch_identity(key,h)[1]]
                row['other_pending_batches']=pending_other
                row.update(state='REVIEW_SHARED_BATCH' if shared else 'REVIEW_OTHER_PENDING_BATCH' if pending_other else 'ACQUIRE')
            else:
                states=[doc_state(root,rs,r,bybatch,manual) for r in single];row['documentary']=states
                actionable=[x for x in states if x['state'] in ('CREATE_DOCUMENT_CAMPAIGN','PREPARE_SEL','WAIT_SEL_RETURN','PREPARE_ENR','WAIT_ENR_RETURN')]
                if actionable:
                    # Always retrieve outstanding returns first, then bounded work.
                    actionable.sort(key=lambda x:(not x['state'].startswith('WAIT_'),x['batch_id']))
                    row.update(state='DOCUMENTARY',next_documentary=actionable[0])
                elif any(x['state'].startswith('REVIEW_') for x in states):row.update(state='REVIEW_DOCUMENTARY')
                elif shared:row.update(state='REVIEW_SHARED_BATCH')
                elif any(x['state']!='FIRST_PASS_COMPLETE' or x.get('acquisition_document_gaps') for x in states):row.update(state='FIRST_PASS_WITH_RESERVES')
                else:row.update(state='FIRST_PASS_COMPLETE')
        rows.append(row)
        if row['state'] in ('DEFINE','ACQUIRE','DOCUMENTARY'):tasks.append(row)
    counts=dict(collections.Counter(r['state'] for r in rows));packet=pending_packet(f)
    if packet:next_action=packet_result(packet);next_action.pop('work_packet')
    else:
        priority=lambda x: (0 if x['state']=='DOCUMENTARY' and x['next_documentary']['state'].startswith('WAIT_') else 1 if x['state']=='DOCUMENTARY' else 2 if x['state']=='ACQUIRE' else 3,x['dossier_id'])
        tasks.sort(key=priority);next_action=tasks[0] if tasks else {'state':'NO_AUTOMATIC_WORK_REMAINING'}
    return {'format':'encyk.v10.branch-pilot-status/1','pilot_id':name,'branch':s['branch'],'counts':counts,'dossiers':rows,'next':next_action,'publication_authorized':False,'note':'First bounded acquisition and documentary pass only. Reserves, depth, intellectual review and native consolidation remain explicit; not a completed encyclopedia.'}

def partner_config(root,path):
    c,sa,kt=config(path)
    for k in ('skope','kristalizer','arketype','kit','framework','index','dump','wiki','direct','xml','legacy_db'):
        if c.get(k):
            x=Path(c[k]).resolve()
            if root==x or root.is_relative_to(x) or x.is_relative_to(root):raise ValueError('Collection overlaps configured resource: '+k)
    return c,sa,kt

def advance(root,name,config_path=None,discovery_campaign=None,*,rs=None,report=None):
    f,s=spec_for(root,name);rs=receipts(root) if rs is None else rs;report=status(root,name,rs) if report is None else report;action=report['next'];state=action['state']
    if state=='WAIT_DEFINITIONS':return packet_result(pending_packet(f))
    if state=='DEFINE':
        # Existing work() builds intellectual context and library pins. Filter
        # explicitly deferred dossiers before selecting the window, not after.
        eligible={x['dossier_id'] for x in report['dossiers'] if x['state']=='DEFINE'}
        packet=mesh.work(root,s['branch'],s['definition_limit'],'new',discovery_campaign,eligible=eligible)
        if not packet['items']:raise ValueError('No eligible definitions')
        tmp=f/'packet.tmp.json'
        # Reuse an orphaned identical packet after an interruption. A cancelled
        # attempt is retained and receives a distinct, deterministic attempt ID.
        for attempt in range(100000):
            if attempt:packet['pilot_attempt']=attempt
            write(tmp,packet);h=digest(tmp);dest=f/'definition-packets'/h/'work.json';dest.parent.mkdir(parents=True,exist_ok=True)
            if dest.exists():
                if digest(dest)!=h:raise ValueError('Definition work packet changed')
                if (dest.parent/'cancelled.json').exists() or (dest.parent/'result.json').exists():continue
                tmp.unlink();break
            tmp.rename(dest);break
        else:raise ValueError('Definition attempt limit reached')
        write(f/'active-definition.json',{'sha256':h});return packet_result(dest)
    if state=='ACQUIRE':
        if not config_path:return {**action,'requires_partner_config':True}
        c,sa,kt=partner_config(root,config_path);key=action['dossier_id'];h=action['definition_sha256']
        q={'format':'encyk.v10.branch-queue/1','branch':s['branch'],'items':[{'dossier_id':key,'definition_sha256':h}],'publication_authorized':False}
        # Stable across repeated calls and independent pilot names, using the
        # same existing queue engine and its immutable batch IDs.
        qid,_=batch_identity(key,h);path=f/'queues'/(qid+'.json')
        if path.exists() and load(path)!=q:raise ValueError('Pinned pilot queue changed')
        if not path.exists():write(path,q)
        result=operations.execute_queue(root,rs,c,sa,kt,path,'pilot'+qid[:10],s['entity_limit'],1)
        return {'state':'ACQUISITION_STEP_DONE','dossier_id':key,'result':result,'publication_authorized':False}
    if state=='DOCUMENTARY':
        st=action['next_documentary'];bid=st['batch_id']
        if st['state']=='CREATE_DOCUMENT_CAMPAIGN':
            cid='pilot-'+hashlib.sha256(bid.encode()).hexdigest()[:24]
            context={'discovery_campaign':discovery_campaign,'dossier':action['dossier_id']} if discovery_campaign else {}
            campaign.create(root,rs,cid,bid,s['sel_limit'],s['enr_limit'],**context);st=campaign.advance(root,rs,cid)
        elif st['state']=='PREPARE_ENR':
            if not config_path:return {**st,'requires_partner_config':True}
            c,sa,_=partner_config(root,config_path);st=campaign.advance(root,rs,st['campaign_id'],c,sa)
        else:st=campaign.advance(root,rs,st['campaign_id'])
        return {**st,'dossier_id':action['dossier_id']}
    return {'state':state,'counts':report['counts'],'publication_authorized':False}

def import_packet(root,name,source):
    f,_=spec_for(root,name);packet=pending_packet(f)
    if packet is None:
        pointer=f/'active-definition.json'
        if pointer.exists():
            h=load(pointer)['sha256']
            if not isinstance(h,str) or not SHA.fullmatch(h):raise ValueError('Invalid definition packet pointer')
            old=f/'definition-packets'/h/'result.json'
            if old.exists() and load(old)['return_sha256']==digest(source):return load(old)
        raise ValueError('No outstanding definition packet')
    raw=Path(source).read_bytes();return_sha=hashlib.sha256(raw).hexdigest();rows=json.loads(raw.decode('utf-8-sig'));expected={x['definition']['dossier_id'] for x in load(packet)['items']}
    if not isinstance(rows,list) or any(not isinstance(x,dict) for x in rows) or len(rows)!=len(expected) or {x.get('dossier_id') for x in rows}!=expected:raise ValueError('Return exactly one definition for every packet item; use explicit scope reserves')
    from encyk_v9 import codec
    stored=packet.parent/'returns'/(return_sha+'.json')
    if stored.exists() and digest(stored)!=return_sha:raise ValueError('Stored return modified')
    if not stored.exists():codec.atomic(stored,raw)
    result=mesh.import_definitions(root,stored,packet);result['return_sha256']=return_sha;result['packet_sha256']=digest(packet);write(packet.parent/'result.json',result);return result

def cancel_packet(root,name,reason):
    f,_=spec_for(root,name);packet=pending_packet(f)
    if not packet:raise ValueError('No outstanding definition packet')
    if not isinstance(reason,str) or not reason.strip() or len(reason)>2000:raise ValueError('Give a cancellation reason')
    result={'packet_sha256':digest(packet),'reason':reason.strip(),'publication_authorized':False};write(packet.parent/'cancelled.json',result);return result
