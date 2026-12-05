"""Sequential first pass across branches, delegating every operation to branch_pilot.
Checkpoints describe historical first passes, not current maturity or publication.
Caller holds the existing collection lock.
"""
import hashlib
from . import branch_pilot as bp
from .production import load, write, digest, safe


def location(root,name):
    return safe(root/'global-pilots',bp.ident(name))


def create(root,name,branches=None):
    m=root/'mesh/manifest.json';available=load(m)['branches']
    ordered=list(branches) if branches is not None else sorted(available,key=lambda k:tuple(int(x.removeprefix('mt')) for x in k.split('.')[1:]))
    if not ordered or len(ordered)!=len(set(ordered)) or any(k not in available for k in ordered):raise ValueError('Provide distinct known branches')
    f=location(root,name);spec={'format':'encyk.v10.global-pilot/1','global_id':name,'mesh_manifest_sha256':digest(m),'branches':ordered,'publication_authorized':False}
    p=f/'spec.json'
    if p.exists() and load(p)!=spec:raise ValueError('Global pilot already exists with different order')
    if not p.exists():write(p,spec)
    return status(root,name)


def spec_for(root,name):
    f=location(root,name);s=load(f/'spec.json');m=root/'mesh/manifest.json'
    if s.get('format')!='encyk.v10.global-pilot/1' or s.get('global_id')!=name or s.get('publication_authorized') is not False or s['mesh_manifest_sha256']!=digest(m):raise ValueError('Global pilot reference changed')
    branches=s['branches'];available=load(m)['branches']
    if not branches or len(branches)!=len(set(branches)) or any(k not in available for k in branches):raise ValueError('Invalid global branch order')
    return f,s


def status(root,name):
    f,s=spec_for(root,name);rows=[];active=None
    for branch in s['branches']:
        p=f/'passes'/(branch+'.json');binding=f/'bindings'/(branch+'.json')
        if p.exists():
            row=load(p)
            if row.get('branch')!=branch or row.get('state')!='FIRST_PASS_RECORDED' or row.get('publication_authorized') is not False or not binding.exists() or row.get('pilot_id')!=load(binding)['pilot_id']:raise ValueError('Invalid first-pass checkpoint')
        else:
            row={'branch':branch,'state':'PENDING','pilot_id':load(binding)['pilot_id'] if binding.exists() else None}
            if active is None:active=row
        rows.append(row)
    return {'format':'encyk.v10.global-pilot-status/1','global_id':name,'branches':rows,'first_passes_recorded':sum(r['state']=='FIRST_PASS_RECORDED' for r in rows),'total_branches':len(rows),'next':active or {'state':'NO_AUTOMATIC_WORK_REMAINING'},'publication_authorized':False,'note':'Recorded passes are historical snapshots, not a current coverage measure. Create a new global pilot for another pass.'}


def bind(root,f,branch):
    p=f/'bindings'/(branch+'.json');existing=[]
    for q in sorted((root/'branch-pilots').glob('*/spec.json')):
        _,s=bp.spec_for(root,q.parent.name)
        if s['branch']==branch:existing.append(s['pilot_id'])
    if p.exists():
        name=load(p)['pilot_id']
        if existing!=[name]:raise ValueError('Branch pilot binding ambiguous or missing; resolve explicitly')
        return name
    if len(existing)>1:raise ValueError('Multiple existing pilots for branch; no automatic selection')
    name=existing[0] if existing else 'g'+hashlib.sha256(branch.encode()).hexdigest()[:15]
    if not existing:bp.create(root,name,branch)
    write(p,{'branch':branch,'pilot_id':name});return name


def advance(root,name,config_path=None):
    f,_=spec_for(root,name);n=status(root,name)['next']
    if n['state']=='NO_AUTOMATIC_WORK_REMAINING':return status(root,name)
    branch=n['branch'];pilot=bind(root,f,branch)
    from .production import receipts
    rs=receipts(root);report=bp.status(root,pilot,rs)
    if report['next']['state']=='NO_AUTOMATIC_WORK_REMAINING':
        row={'branch':branch,'pilot_id':pilot,'state':'FIRST_PASS_RECORDED','counts':report['counts'],'publication_authorized':False}
        write(f/'passes'/(branch+'.json'),row)
        return {**row,'next':status(root,name)['next'],'note':'Reserves retained; no claim of complete intellectual coverage.'}
    result=bp.advance(root,pilot,config_path,rs=rs,report=report)
    return {**result,'global_id':name,'branch':branch,'pilot_id':pilot,'publication_authorized':False}


def import_packet(root,name,pilot_id,packet_sha256,source):
    f,_=spec_for(root,name);n=status(root,name)['next']
    if n['state']=='NO_AUTOMATIC_WORK_REMAINING' or n['pilot_id']!=pilot_id:raise ValueError('Return is not for active global branch')
    pilot=bind(root,f,n['branch']);pf,_=bp.spec_for(root,pilot)
    pointer=load(pf/'active-definition.json')
    if not isinstance(packet_sha256,str) or not bp.SHA.fullmatch(packet_sha256) or pointer['sha256']!=packet_sha256:raise ValueError('Return packet pin mismatch')
    return bp.import_packet(root,pilot,source)
