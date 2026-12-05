"""Six V9 maturity axes, adapted to V10 evidence without claiming scientific validity."""
from collections import defaultdict, Counter
from pathlib import Path
import datetime, shutil, platform, sqlite3, re
from .production import load, digest, write, receipts, safe
from .operations import inventory, documentary_receipts
from . import mesh, document_quality, reference_library
from encyk_v9 import codec


def ratio(n,d,method):
    return {'numerator':n,'denominator':d,'value':100*n/d if d else None,'status':'PROXY' if d else 'N/D','method':method}


def maturity(root,scope='all',key=None,deep=False,rs=None,inv=None,ds=None):
    if scope not in ('all','domain','branch','dossier'):raise ValueError('Invalid maturity scope')
    rs=receipts(root) if rs is None else rs; inv=inventory(root,rs) if inv is None else inv
    branches={b['branch_id'] for b in inv['branches']}; domains={b.split('.')[1] for b in branches}
    if (scope=='branch' and key not in branches) or (scope=='domain' and key not in domains) or (scope=='dossier' and key not in {d['dossier_id'] for d in inv['dossiers']}) or (scope=='all' and key is not None):raise ValueError('Unknown scope')
    rows=[d for d in inv['dossiers'] if scope=='all' or scope=='dossier' and d['dossier_id']==key or scope=='branch' and key in d['branches'] or scope=='domain' and any(b.split('.')[1]==key for b in d['branches'])]
    ids={r['dossier_id'] for r in rows};current={r['dossier_id']:r['definition_sha256'] for r in rows if r['definition_sha256']}; selected={}; shared=[];sources=defaultdict(set)
    for r in rs:
        pins=r.get('dossier_definitions',{}); members={k for k,h in pins.items() if k in ids and current.get(k)==h}
        if scope=='all' and not pins:continue # unassigned historical lots are reported separately
        if not members:continue
        selected[r['batch_id']]=r
        if len(pins)!=1:shared.append(r['batch_id']);continue # do not invent attribution
        k=next(iter(members));p=root/'batches'/r['batch_id']/'documentary-sources.json'
        if p.exists():
            if 'documentary-sources.json' not in r['files']:raise ValueError('Unpinned source manifest')
            for d in load(p)['documents']:sources[k].add((str(d['page_id']),str(d['revision_id']),d['body_sha256']))
    eligible={r['batch_id'] for r in selected.values() if len(r.get('dossier_definitions',{}))==1}; accepted=invalid=0; section_hits=defaultdict(set); section_total={}; evidence_missions=[]
    if deep:
        from bisect import bisect_right
        from encyk_v9 import quality
        for rec in (documentary_receipts(root) if ds is None else ds):
            if rec['batch_id'] not in eligible:continue
            m,src,facts,bad=document_quality.validated(root,rec);invalid+=bad;accepted+=sum(map(len,facts.values()));evidence_missions.append(rec['mission_id'])
            for sid,s in src.items():
                ident=(sid,s['sha256']);ranges=quality.section_ranges(s['body']);section_total[ident]=len(ranges);starts=[x[0] for x in ranges]
                section_hits[ident].update(i for f in facts[sid] if 0<=(i:=bisect_right(starts,f['start_offset'])-1)<len(ranges))
    n=len(rows);acquired=sum(r['state']=='CURRENT_DEFINITION_HAS_BATCH' for r in rows)
    axes={'coverage':ratio(acquired,n,'Dossiers with a batch for current definition / referenced dossiers; not knowledge completeness'),
          'depth':ratio(sum(map(len,section_hits.values())),sum(section_total.values()),'Distinct source revision sections with exact validated citation / sections in reviewed ENR corpus; deep audit only'),
          'reliability':ratio(accepted,accepted+invalid,'ENR candidate occurrences passing exact citation and scope validator; not scientific truth'),
          'diversity':ratio(sum(len({x[0] for x in v})>=2 for v in sources.values()),n,'Dossiers with at least two distinct acquired Wikipedia pages (single-dossier attribution only)'),
          'coherence':ratio(0,0,'Requires explicit intellectual review; not inferred'),
          'traceability':ratio(0,0,'Native claim-to-evidence completeness not measured by this adapter; exact ENR citation check is reported under reliability')}
    return {'format':'encyk.v10.maturity/1','scope':scope,'key':key,'method':'v10-operational-proxy/1','axes':axes,'counts':{'dossiers':n,'defined':len(current),'current_definition_has_batch':acquired,'current_batches':len(selected),'unassigned_batches':sum(not r.get('dossier_definitions') for r in rs),'shared_batches_excluded_from_source_attribution':len(shared),'citation_validated_occurrences':accepted if deep else None,'invalid_occurrences':invalid if deep else None,'distinct_audited_revisions':len(section_total) if deep else None},'shared_batches':shared,'audited_missions':evidence_missions,'deep':deep,'publication_authorized':False,'independent_qualification':'NOT_ESTABLISHED'}


def audit(root,scope='all',key=None,deep=False,record=False):
    rs=receipts(root);ds=documentary_receipts(root);inv=inventory(root,rs,ds);profile=maturity(root,scope,key,deep,rs,inv,ds);issues=[]
    for r in rs:
        for k,h in r.get('dossier_definitions',{}).items():
            p=root/'mesh/dossiers'/mesh.cid(k)/'definitions'/(h+'.json') if isinstance(h,str) and re.fullmatch('[a-f0-9]{64}',h) else None
            if p is None or not p.is_file() or digest(p)!=h:issues.append({'kind':'MISSING_OR_CHANGED_HISTORICAL_DEFINITION','batch':r['batch_id'],'dossier':k})
    for x in inv['documentary_results']:
        if not x['batch_known']:issues.append({'kind':'ORPHAN_DOCUMENTARY_RESULT','mission':x['mission_id']})
    for k in inv['orphan_dossier_references']:issues.append({'kind':'UNKNOWN_DOSSIER_REFERENCE','dossier':k})
    for k in inv['pending_batches']:issues.append({'kind':'PENDING_BATCH','batch':k})
    for k in inv['pending_documentary']:issues.append({'kind':'PENDING_DOCUMENTARY','mission':k})
    # Operational diagnostics do not qualify scientific content. Deep audit
    # traverses campaign missions; standard audit only lists manifests.
    from . import campaign
    campaign_rows=[]
    for p in sorted((root/'document-campaigns').glob('*/campaign.json')):
        try:
            spec=load(p);cid=p.parent.name
            if campaign.location(root,cid)!=p or spec.get('campaign_id')!=cid or spec.get('publication_authorized') is not False:raise ValueError('Invalid campaign manifest')
            row=campaign.status(root,rs,cid) if deep else {'campaign_id':cid,'batch_id':spec['batch_id'],'state':'NOT_CHECKED','source_count':len(spec['source_ids'])}
            campaign_rows.append(row)
        except (ValueError,OSError,KeyError,TypeError) as e:
            issues.append({'kind':'DOCUMENT_CAMPAIGN_REVIEW_REQUIRED','campaign':p.parent.name,'reason':str(e)})
    from . import branch_pilot
    pilot_rows=[]
    for p in sorted((root/'branch-pilots').glob('*/spec.json')):
        try:
            _,spec=branch_pilot.spec_for(root,p.parent.name)
            row={'pilot_id':spec['pilot_id'],'branch':spec['branch'],'state':'NOT_CHECKED'}
            if deep:
                st=branch_pilot.status(root,spec['pilot_id'],rs);row.update(state=st['next']['state'],counts=st['counts'])
            pilot_rows.append(row)
        except (ValueError,OSError,KeyError,TypeError) as e:
            issues.append({'kind':'BRANCH_PILOT_REVIEW_REQUIRED','pilot':p.parent.name,'reason':str(e)})
    from . import global_pilot, intellectual_review
    global_rows=[];review_rows=[]
    for p in sorted((root/'global-pilots').glob('*/spec.json')):
        try:
            _,spec=global_pilot.spec_for(root,p.parent.name)
            row={'global_id':spec['global_id'],'total_branches':len(spec['branches']),'state':'NOT_CHECKED'}
            if deep:
                st=global_pilot.status(root,spec['global_id']);row.update(first_passes_recorded=st['first_passes_recorded'],state=st['next']['state'])
            global_rows.append(row)
        except (ValueError,OSError,KeyError,TypeError) as e:
            issues.append({'kind':'GLOBAL_PILOT_REVIEW_REQUIRED','pilot':p.parent.name,'reason':str(e)})
    for p in sorted((root/'intellectual-reviews').glob('*/head.json')):
        try:
            k=mesh.cid(p.parent.name);h=load(p)['sha256']
            if not isinstance(h,str) or not re.fullmatch('[a-f0-9]{64}',h):raise ValueError('Invalid review pointer')
            r=load(p.parent/(h+'.json'))
            if codec.sha(codec.dumps(r))!=h or r['dossier_id']!=k:raise ValueError('Review history changed')
            row={'dossier_id':k,'review_sha256':h,'state':'NOT_CHECKED'}
            if deep:
                st=intellectual_review.status(root,k,rs=rs,ds=ds);row.update(state=st['state'],dimension_counts=dict(Counter(x['state'] for x in st['dimensions'])))
                if st['state']=='REVIEW_STALE':issues.append({'kind':'INTELLECTUAL_REVIEW_STALE','dossier':k})
            review_rows.append(row)
        except (ValueError,OSError,KeyError,TypeError) as e:
            issues.append({'kind':'INTELLECTUAL_REVIEW_REVIEW_REQUIRED','dossier':p.parent.name,'reason':str(e)})
    result={'format':'encyk.v10.smartaudit/1' ,'scope':scope,'key':key,'deep':deep,'profile':profile,'integrity':'RECEIPT_FILES_VERIFIED','issue_scope':'GLOBAL_COLLECTION','issues':issues,'document_campaigns':campaign_rows,'branch_pilots':pilot_rows,'global_pilots':global_rows,'intellectual_reviews':review_rows,'resources':{'python':platform.python_version(),'sqlite':sqlite3.sqlite_version,'platform':platform.system(),'disk_free_bytes':shutil.disk_usage(root).free,'library':reference_library.pin(root)},'inventory_counts':inv['counts'],'document_gaps':inv['document_gaps'],'publication_authorized':False,'scientific_validation':'NOT_ESTABLISHED'}
    from .audit_operations import metrics
    result['operational_metrics']=metrics(root,rs,ds)
    if record:
        h=codec.sha(codec.dumps(result));p=root/'audit-history'/(h+'.json')
        if p.exists() and load(p)!=result:raise ValueError('Historical report changed')
        if not p.exists():write(p,result)
        return {**result,'history_path':str(p),'report_sha256':h}
    return result
