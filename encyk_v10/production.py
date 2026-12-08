"""Three-phase, local, private production. Completed batches are immutable;
resume by the same batch ID. No V9 registry mutation or canonical admission.
"""
from __future__ import annotations
import argparse, collections, hashlib, json, os, re, subprocess, sys, uuid
from contextlib import closing, contextmanager
from pathlib import Path
PHASES=('FOUNDATION','MESH','MASSIVE')
HUMAN_PROPS=['P31','P106','P101','P800','P69','P108','P463','P184','P185','P1344','P19','P20','P27','P569','P570']
MESH_PROPS=set(HUMAN_PROPS)-{'P31','P569','P570'}|{'P50','P170','P737','P1412','P135','P136','P361','P527','P921','P22','P25','P26','P40','P3373','P39','P1365','P1366','P1416','P102','P166','P937','P551','P119','P607','P54','P57','P161','P175'}
QID=re.compile(r'Q[1-9][0-9]*\Z')
BATCH=re.compile(r'[a-z0-9][a-z0-9-]{0,30}\Z')
class FoundationExhausted(ValueError):pass
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def digest(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,v):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+'.'+uuid.uuid4().hex+'.tmp')
    with tmp.open('w',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)
def safe(root,rel):
    p=(root/rel).resolve()
    if not p.is_relative_to(root.resolve()):raise ValueError('Unsafe batch path')
    return p
@contextmanager
def lock(root):
    # Capitalize the V9 cross-platform OS lock; refuse unresolved legacy locks.
    from encyk_v9.lock import writer_lock
    p=root/'writer.lock'
    try:
        if p.exists() and p.read_bytes() not in (b'',b'0'):
            raise RuntimeError('Legacy writer.lock present: confirm the old process is stopped before moving it aside')
    except OSError as e:
        raise RuntimeError('Writer lock inaccessible or active') from e
    with writer_lock(root/'collection.json'):yield
def run_cmd(cmd):
    print('Executing:',*map(str,cmd),flush=True);subprocess.run(list(map(str,cmd)),check=True)
def assert_native(report,expected):
    rows=load(report)['cases']
    if not expected or len(rows)!=len(expected) or any(x.get('status')!='PASS_NATIVE_CHECK' for x in rows):raise ValueError('Native check not passed or incomplete')
    # dev.1 only relied on status; check case identity when the report exposes it.
    if any('id' in x for x in rows) and {x.get('id') for x in rows}!=expected:raise ValueError('Native report case mismatch')

def config(p):
    c=load(p)
    for k in ('skope','kristalizer','arketype','kit','framework','index','dump','wiki','direct','xml'):
        if not isinstance(c.get(k),str) or not Path(c[k]).exists():raise ValueError('Missing configured resource: '+k+' '+str(c.get(k)))
    if c.get('legacy_db') and not Path(c['legacy_db']).is_file():raise ValueError('Missing optional legacy_db')
    if Path(c['skope']).resolve() not in map(Path,sys.path):sys.path.insert(0,str(Path(c['skope']).resolve()))
    if Path(c['kristalizer']).resolve() not in map(Path,sys.path):sys.path.insert(0,str(Path(c['kristalizer']).resolve()))
    from skope import source_access as sa
    from kristalizer import wikidata_topics as kt
    if Path(sa.__file__).resolve()!=Path(c['skope']).resolve()/'skope/source_access.py' or Path(kt.__file__).resolve()!=Path(c['kristalizer']).resolve()/'kristalizer/wikidata_topics.py':raise ValueError('Unexpected component import')
    return c,sa,kt

def receipts(root):
    result=[]
    for p in sorted((root/'batches').glob('*/receipt.json')):
        r=load(p)
        if r.get('format')!='encyk.v10.private-batch/1' or r.get('batch_id')!=p.parent.name or r.get('phase') not in PHASES or r.get('publication_authorized') is not False:raise ValueError('Invalid receipt '+str(p))
        for name,h in r['files'].items():
            if digest(safe(p.parent,name))!=h:raise ValueError('Completed batch modified: '+str(p.parent/name))
        result.append(r)
    return result

def summarize(root,rs):
    result={'format':'encyk.v10.private-collection/1','publication_authorized':False,'independent_qualification':'NOT_ESTABLISHED','batches':[{'batch_id':r['batch_id'],'phase':r['phase'],'receipt':f"batches/{r['batch_id']}/receipt.json",'subjects':len(r['qids']),'assertions':r['assertions'],'deferred':r['deferred'],'documents':r['documents'],'document_gaps':r['document_gaps']} for r in rs], 'unique_source_entities':len({q for r in rs for q in r['qids']}),'phases_completed':sorted({r['phase'] for r in rs},key=PHASES.index),'phase_status_semantics':'AT_LEAST_ONE_COMPLETED_BATCH_NOT_FULL_COVERAGE','dossiers_with_private_batches':len({k for r in rs for k in r.get('dossier_definitions',{})})}
    write(root/'collection.json',result);return result

def topic(slug,title,seeds,props=None):
    t={'slug':slug,'title':title,'source_strategy':'wikidata','archetype_id':'ARK-01','archetype_selection_status':'DECLARED_CANDIDATE','seeds':seeds,'max_entities':len(seeds),'routes':[]}
    if props:t['properties']=props
    return t

def cached(p,kt):
    # Explicit prior actual campaign; use only its byte-verified full records.
    p=Path(p).resolve(strict=True);r=load(p/'CAMPAIGN_REPORT.json')
    if r.get('format')!='kristalizer.wikidata-campaign/1.0' or r.get('missing_qids') or r.get('selected_unique_qids')!=r.get('retrieved_unique_qids') or any(t.get('build_status')!='BUILT_PRIVATE' for t in r['topics']):raise ValueError('Prior campaign incomplete')
    for name,h in r['files'].items():
        if digest(safe(p,name))!=h:raise ValueError('Prior campaign hash mismatch '+name)
    raw=p/'raw-entities.jsonl';qids=[]
    for line in raw.open('rb'):
        x=json.loads(line);q=x.get('id')
        if not QID.fullmatch(q or '') or x.get('type')!='item' or not isinstance(x.get('claims'),dict):raise ValueError('Invalid cached source')
        qids.append(q)
    if len(qids)!=len(set(qids)) or len(qids)!=r['retrieved_unique_qids']:raise ValueError('Prior campaign QID accounting mismatch')
    return r,raw,qids

def selection(a,c,sa,kt,root,rs):
    seen={q for r in rs for q in r['qids']};slug=a.batch_id
    if a.reuse_campaign:
        prior,raw,qs=cached(a.reuse_campaign,kt)
        if a.phase not in ('FOUNDATION','MASSIVE'):raise ValueError('Reuse is for prior FOUNDATION or thematic campaigns')
        if len(qs)>100000:raise ValueError('Reuse campaign too large for one batch')
        if a.phase=='FOUNDATION':
            with closing(sa.db.connect(c['index'])) as wd:
                if any(not wd.execute('SELECT 1 FROM entity_edge WHERE subject_id=? AND property_id=31 AND target_id=5 AND best_rank>0 LIMIT 1',(int(q[1:]),)).fetchone() for q in qs):raise ValueError('Reused FOUNDATION includes non-human identities')
        # Preserve namespace and original topic membership. Reuse the raw cache,
        # not a new identity mapping or a first-topic-wins deduplication.
        previous_slugs={t for r in rs for t in r.get('topic_slugs',[])}
        ts=[];selected=load(Path(a.reuse_campaign)/'selection.json')
        for old in prior['topics']:
            t=old['topic'];ids=selected[t['slug']]['selected_qids']
            if t['slug'] in previous_slugs:raise ValueError('Topic namespace already present: '+t['slug'])
            ts.append({**t,'seeds':ids,'max_entities':len(ids),'routes':[]})
        return ts, str(raw),{'previous_report_sha256':digest(Path(a.reuse_campaign)/'CAMPAIGN_REPORT.json'),'previous_raw_sha256':digest(raw),'previous_source_snapshot':prior['source_snapshot']}
    if a.phase=='FOUNDATION':
        seen={q for r in rs if r['phase']=='FOUNDATION' for q in r['qids']}
        ids=[]
        with closing(sa.db.connect(c['index'])) as wd:
            if c.get('legacy_db'):
                with closing(sa.ro(c['legacy_db'])) as legacy:
                    for r in legacy.execute("SELECT DISTINCT subject_key FROM candidates WHERE state='HUMAN_ROUTED' AND subject_key LIKE 'wd:Q%' ORDER BY subject_key"):
                        q=r[0][3:]
                        if q in seen or not QID.fullmatch(q):continue
                        if wd.execute('SELECT 1 FROM entity_edge WHERE subject_id=? AND property_id=31 AND target_id=5 AND best_rank>0 LIMIT 1',(int(q[1:]),)).fetchone():ids.append(q)
                        if len(ids)>=a.limit:break
            from .foundation import fill
            a._foundation_scan=fill(wd,root,rs,c['index'],seen,ids,a.limit,require_keyset=getattr(a,'_require_indexed_foundation',False))
        ts=[topic('foundation-'+slug,'Human Mesh — FOUNDATION '+slug,ids,HUMAN_PROPS)] if ids else []
    elif a.phase=='MESH':
        # Actual claims from earlier human batches; graph neighbours are candidates for source acquisition, not inferred facts.
        counts=collections.Counter()
        for r in rs:
            if r['phase'] not in ('FOUNDATION','MESH'):continue
            for line in safe(root/'batches'/r['batch_id'],'candidate/raw-entities.jsonl').open('rb'):
                obj=json.loads(line)
                for pid,ss in obj.get('claims',{}).items():
                    if pid not in MESH_PROPS:continue
                    for st in ss:
                        if st.get('rank') not in ('normal','preferred'):continue
                        sn=st.get('mainsnak',{});v=sn.get('datavalue',{}).get('value',{})
                        if sn.get('datatype')=='wikibase-item' and sn.get('snaktype')=='value' and isinstance(v,dict) and QID.fullmatch(v.get('id','')) and v['id'] not in seen:counts[v['id']]+=1
        ids=sorted(counts,key=lambda q:(-counts[q],int(q[1:])))[:a.limit]
        ts=[topic('mesh-'+slug,'Human Mesh — neighbourhood '+slug,ids)] if ids else []
    else:
        # Reuse the existing thematic plan contract and the native selector, then freeze the exact QIDs.
        pp=a.plan
        if not pp:raise ValueError('MASSIVE requires explicit --plan or --dossier')
        plan,_,_=kt.read_plan(pp,c['arketype']);ts=[]
        remaining=a.limit;used_by_topic=collections.defaultdict(set)
        # Definition revisions may require re-projecting previously acquired source records.
        source_topics={t['slug']:t for t in load(pp)['topics']}
        for r in rs:
            for k,ids in r.get('logical_topic_qids',{}).items():
                evidence=source_topics.get(k,{}).get('source_evidence',{})
                dossier=evidence.get('encyk_dossier_id')
                if dossier and r.get('dossier_definitions',{}).get(dossier)!=evidence.get('encyk_definition_sha256'):continue
                used_by_topic[k].update(ids)
        slugs=[t['slug'] for t in plan['topics']]
        if len(slugs)!=len(set(slugs)):raise ValueError('Duplicate logical topic slug')
        with sa.WikidataGraph(c['index']) as g:
            for i,t in enumerate(plan['topics']):
                if remaining<=0:break
                qs,route_proofs,limits=kt.discover(t,g)
                if source_topics[t['slug']].get('source_evidence',{}).get('encyk_refill_campaign'):
                    approved=source_topics[t['slug']]['seeds']
                    if set(qs)!=set(approved):raise ValueError('Partner selector differs from explicitly approved refill seeds')
                ids=list(dict.fromkeys(q for q in qs if q not in used_by_topic[t['slug']]))[:max(1,remaining//max(1,len(plan['topics'])-i))];remaining-=len(ids)
                if ids:ts.append({**t,'slug':f'massive-{slug}-{i+1}','seeds':ids,'max_entities':len(ids),'routes':[],'source_evidence':{**source_topics[t['slug']].get('source_evidence',{}),**t.get('source_evidence',{}),'logical_topic_slug':t['slug'],'original_routes':t.get('routes',[]),'discovery_routes':[r for r in route_proofs if r['qid'] in set(ids)],'limits':limits,'source_plan_sha256':digest(pp)}})
    return ts,c['dump'],None

def acquire_docs(sa,c,qids,work,prior_documents=None):
    """Document revisions are retained separately from Wikidata statements."""
    folder=work/'documents';folder.mkdir(exist_ok=True);rows=[];gaps=[];known={};prior_documents=prior_documents or {}
    with sa.WikipediaReader(c['wiki'],c['direct'],c['xml']) as reader:
        inputs=reader.before
        for i,q in enumerate(qids,1):
            routes=reader.routes(q)
            if not routes:gaps.append({'qid':q,'reason':'NO_INDEXED_PAGE'});continue
            for route in routes:
                key=str(route['page_id'])+'-'+str(route['latest_revision'])
                try:
                    if key not in known:
                        path=folder/(key+'.txt');prior=prior_documents.get((str(route['page_id']),str(route['latest_revision'])))
                        if prior:
                            from encyk_v9.codec import atomic
                            old,oldpath,origin=prior;data=oldpath.read_bytes()
                            if hashlib.sha256(data).hexdigest()!=old['body_sha256']:raise ValueError('Prior documentary bytes changed')
                            atomic(path,data);doc={k:v for k,v in old.items() if k not in ('qid','file','reused_from_batch')};doc['reused_from_batch']=origin
                        else:
                            from encyk_v9.codec import atomic
                            doc=reader.read(route);data=doc.pop('body').encode('utf8');atomic(path,data)
                        known[key]={**doc,'file':str(path.relative_to(work).as_posix())}
                    rows.append({'qid':q,**known[key]})
                except (ValueError,OSError,sa.ET.ParseError) as e:gaps.append({'qid':q,'route':route,'reason':str(e)})
            if i%200==0:print('Wikipedia routes',i,'/',len(qids),flush=True)
    write(work/'documentary-sources.json',{'format':'encyk.v10.documentary-sources/1','source_inputs':inputs,'documents':rows,'gaps':gaps,'claim_extraction':'NOT_EXECUTED','publication_authorized':False})
    return len(known),len(gaps)

def batch(a,c,sa,kt,root,rs):
    if not BATCH.fullmatch(a.batch_id):raise ValueError('Invalid batch ID')
    if not 1<=a.limit<=100000:raise ValueError('Invalid batch size')
    done=next((r for r in rs if r['batch_id']==a.batch_id),None)
    if done:
        prior=load(root/'batches'/a.batch_id/'selection.json')['pin']
        if any(prior[k]!=getattr(a,k) for k in ('phase','limit','reuse_campaign','plan')) or ('input_plan_sha256' in prior and a.plan and prior['input_plan_sha256']!=digest(a.plan)):raise ValueError('Batch ID already committed with different parameters; choose new ID')
        print('Verified completed batch; reused:',a.batch_id);return done
    if a.phase=='MESH' and not any(r['phase']=='FOUNDATION' for r in rs):raise ValueError('No completed FOUNDATION batch')
    if a.phase!='MASSIVE' and a.plan:raise ValueError('--plan is MASSIVE only')
    if a.plan and a.reuse_campaign:raise ValueError('Choose plan or reused campaign')
    if a.phase=='MASSIVE' and not (a.plan or a.reuse_campaign):raise ValueError('Explicit plan, dossier or reuse campaign required')
    target=root/'batches'/a.batch_id;pending=root/'pending'/a.batch_id;pending.mkdir(parents=True,exist_ok=True)
    saved=pending/'selection.json';plan=pending/'plan.json'
    pin={'phase':a.phase,'limit':a.limit,'reuse_campaign':a.reuse_campaign,'plan':a.plan,'input_plan_sha256':digest(a.plan) if a.plan else None,'config':c,'producer_pins':{str(p):digest(p) for p in (Path(c['skope'])/'skope/source_access.py',Path(c['kristalizer'])/'kristalizer/wikidata_topics.py',Path(c['kit'])/'VERSION',Path(c['kit'])/'contracts/v11-framework-pin.json',Path(c['framework'])/'VERSION')},'source_inputs':[sa.stamp(c[k]) for k in ('index','dump','wiki','direct','xml')+ (('legacy_db',) if c.get('legacy_db') else ())]}
    if saved.exists():
        sel=load(saved)
        if sel['pin']!=pin or digest(plan)!=sel['plan_sha256']:raise ValueError('Resume inputs changed; choose another batch ID')
        if a.phase!='MASSIVE' and not a.reuse_campaign and set(sel['qids'])&{q for r in rs if a.phase=='MESH' or r['phase']=='FOUNDATION' for q in r['qids']}:raise ValueError('Pending selection overlaps committed batch')
    else:
        ts,source,provenance=selection(a,c,sa,kt,root,rs)
        if not ts:
            scan=getattr(a,'_foundation_scan',{})
            if a.phase=='FOUNDATION' and scan.get('mode')=='INDEXED_KEYSET' and scan.get('exhausted_observed'):raise FoundationExhausted('No new candidates within indexed FOUNDATION routes')
            raise ValueError('No new candidates within selected routes; change scope/budget')
        write(plan,{'format':'kristalizer.wikidata-topics/1.0','locales':['fr','en'],'topics':ts});sel={'pin':pin,'source':source,'source_provenance':provenance,'qids':sorted({q for t in ts for q in t['seeds']}),'plan_sha256':digest(plan)}
        if a.phase=='FOUNDATION' and not a.reuse_campaign and getattr(a,'_foundation_scan',None):sel['foundation_scan']=a._foundation_scan
        write(saved,sel)
        if a.reuse_campaign:
            import shutil
            for name in ('CAMPAIGN_REPORT.json','source-record-index.json','selection.json'):
                shutil.copy2(Path(a.reuse_campaign)/name,pending/('previous-'+name))
    if getattr(a,'dossier',None):
        from . import mesh
        for key in a.dossier:
            d,h=mesh.definition(root,key)
            source=root/'mesh/dossiers'/key/'definitions'/(h+'.json')
            dest=pending/'mesh-definitions'/(key+'.json')
            if dest.exists() and digest(dest)!=h:raise ValueError('Pinned dossier evidence changed')
            if not dest.exists():
                import shutil
                dest.parent.mkdir(exist_ok=True);shutil.copy2(source,dest)
            if digest(dest)!=h:raise ValueError('Dossier evidence copy mismatch')
    if {t['slug'] for t in load(plan)['topics']}&{t for r in rs for t in r.get('topic_slugs',[])}:raise ValueError('Topic namespace already committed')
    # Reuse a completed candidate step; if failed keep the attempt and start a fresh isolated one.
    candidate=pending/'candidate';cp=candidate/'CAMPAIGN_REPORT.json'
    if cp.exists():
        r=load(cp);valid=not r.get('missing_qids') and r.get('retrieved_unique_qids')==len(sel['qids']) and all(t.get('build_status')=='BUILT_PRIVATE' for t in r['topics'])
        if valid:
            for name,h in r['files'].items():
                if digest(safe(candidate,name))!=h:raise ValueError('Candidate evidence modified')
        else:os.replace(candidate,pending/('failed-candidate-'+uuid.uuid4().hex))
    elif candidate.exists():os.replace(candidate,pending/('interrupted-candidate-'+uuid.uuid4().hex))
    if not candidate.exists():
        if sel['source_provenance'] and digest(sel['source'])!=sel['source_provenance']['previous_raw_sha256']:raise ValueError('Prior raw cache changed')
        from .source_reuse import prepare_raw
        source=sel['source']
        if not sel['source_provenance']:
            reused=prepare_raw(root,rs,pin,sel['qids'],pending)
            if reused is not None:source=reused
        run_cmd([sys.executable,'-B',Path(c['kristalizer'])/'kristalizer.py','wikidata-topics','--plan',plan,'--output',candidate,'--skope',c['skope'],'--arketype',c['arketype'],'--index',c['index'],'--entities',source,'--kit',c['kit'],'--framework',c['framework'],'--build-private'])
    r=load(cp)
    if r.get('missing_qids') or r.get('retrieved_unique_qids')!=len(sel['qids']) or any(t.get('build_status')!='BUILT_PRIVATE' for t in r['topics']):raise ValueError('Candidate step incomplete')
    cases=[]
    for t in r['topics']:
        s=t['topic']['slug'];td=candidate/'topics'/s
        for name,h in t['files'].items():
            if digest(safe(td,name))!=h:raise ValueError('Topic evidence modified '+s+'/'+name)
        cases.append({'id':s,**{k:f'candidate/topics/{s}/{k}.json' for k in ('registry','graph','crosswalk','catalog')},'locales':['fr','en']})
    # Re-run inexpensive native checks after a resumed build; retain previous report.
    write(pending/'native-cases.json',cases);nr=pending/'native-report.json'
    if nr.exists():os.replace(nr,pending/('native-report-'+uuid.uuid4().hex+'.json'))
    run_cmd([sys.executable,'-B',Path(c['framework'])/'tools/v11/qualify_batch_local.py',pending/'native-cases.json','--output',nr])
    assert_native(nr,{x['id'] for x in cases})
    from .source_reuse import documents
    docs,gaps=acquire_docs(sa,c,sel['qids'],pending,documents(root,rs,pin))
    # A documented missing page does not invalidate a Wikidata candidate.
    if a.plan and digest(a.plan)!=pin['input_plan_sha256']:raise ValueError('Input plan changed during batch')
    if pin['source_inputs']!=[sa.stamp(c[k]) for k in ('index','dump','wiki','direct','xml')+ (('legacy_db',) if c.get('legacy_db') else ())]:raise ValueError('Source generation changed during batch')
    # Include exact artifact hashes, including documentary texts and native files, without promoting private builds.
    files={str(p.relative_to(pending).as_posix()):digest(p) for p in pending.rglob('*') if p.is_file() and not any(x.startswith(('failed-candidate-','interrupted-candidate-')) for x in p.relative_to(pending).parts) and p.name!='receipt.json'}
    receipt={'format':'encyk.v10.private-batch/1','batch_id':a.batch_id,'phase':a.phase,'qids':sel['qids'],'topic_slugs':[t['topic']['slug'] for t in r['topics']],'logical_topic_qids':{t.get('source_evidence',{}).get('logical_topic_slug',t['slug']):t['seeds'] for t in load(plan)['topics']},'dossier_definitions':{t['source_evidence']['encyk_dossier_id']:t['source_evidence']['encyk_definition_sha256'] for t in load(plan)['topics'] if getattr(a,'dossier',None) and 'encyk_dossier_id' in t.get('source_evidence',{})},'assertions':sum(t['assertions'] for t in r['topics']),'deferred':sum(t['deferred'] for t in r['topics']),'documents':docs,'document_gaps':gaps,'documentary_claim_extraction':'NOT_EXECUTED','native_checks':'PASS','independent_qualification':'NOT_ESTABLISHED','publication_authorized':False,'canonical_admission':False,'files':files}
    write(pending/'receipt.json',receipt);target.parent.mkdir(exist_ok=True);os.replace(pending,target);return receipt

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--collection',required=True);sub=p.add_subparsers(dest='cmd',required=True);sub.add_parser('status');r=sub.add_parser('run');r.add_argument('--config',required=True);r.add_argument('--phase',choices=PHASES,required=True);r.add_argument('--batch-id',required=True);r.add_argument('--limit',type=int,default=600);r.add_argument('--plan');r.add_argument('--dossier',action='append');r.add_argument('--reuse-campaign');m=sub.add_parser('mission');m.add_argument('--config',required=True);m.add_argument('--batch-id',required=True);m.add_argument('--offset',type=int,default=0);m.add_argument('--limit',type=int,default=60);i=sub.add_parser('import-enr');i.add_argument('--config',required=True);i.add_argument('--mission',required=True);i.add_argument('--return-file',required=True);sub.add_parser('mesh-init');sub.add_parser('mesh-status');show=sub.add_parser('mesh-show');show.add_argument('concept');draft=sub.add_parser('mesh-draft');draft.add_argument('concept');draft.add_argument('--output');df=sub.add_parser('mesh-define');df.add_argument('concept');df.add_argument('--file',required=True);mw=sub.add_parser('mesh-work');mw.add_argument('--branch',required=True);mw.add_argument('--limit',type=int,default=30);mw.add_argument('--output',required=True);mi=sub.add_parser('mesh-import');mi.add_argument('--file',required=True)
    r.add_argument('--refill-campaign');r.add_argument('--refill-qid',action='append');
    m.add_argument('--selection',help='Reviewed local SEL mission ID')
    mw.add_argument('--stage',choices=('new','resolve'),default='new');mw.add_argument('--discovery-campaign',help='Optional pinned discovery context')
    mi.add_argument('--work-packet',help='Reject returns based on a superseded definition')
    inv=sub.add_parser('inventory');inv.add_argument('--output');inv.add_argument('--format',choices=('json','csv','html'),default='json')
    q=sub.add_parser('branch-queue');q.add_argument('--branch',required=True);q.add_argument('--limit',type=int,default=100);q.add_argument('--output');q.add_argument('--include-acquired',action='store_true')
    ss=sub.add_parser('select-documents');ss.add_argument('--batch-id',required=True);ss.add_argument('--offset',type=int,default=0);ss.add_argument('--limit',type=int,default=300);ss.add_argument('--index');ss.add_argument('--noise-rules')
    si=sub.add_parser('import-sel');si.add_argument('--mission',required=True);si.add_argument('--return-file',required=True)
    nb=sub.add_parser('mesh-neighbours');nb.add_argument('--index',required=True);nb.add_argument('--anchor',required=True);nb.add_argument('--direction',choices=('in','out'),default='in');nb.add_argument('--limit',type=int,default=100);nb.add_argument('--cursor');nb.add_argument('--output')
    rp=sub.add_parser('repair-enr');rp.add_argument('--mission-id',required=True);rp.add_argument('--ordinal',action='append',type=int,required=True)
    ri=sub.add_parser('import-repair');ri.add_argument('--config',required=True);ri.add_argument('--mission',required=True);ri.add_argument('--return-file',required=True)
    rq=sub.add_parser('run-queue');rq.add_argument('--config',required=True);rq.add_argument('--queue',required=True);rq.add_argument('--campaign-id',required=True);rq.add_argument('--limit',type=int,default=600);rq.add_argument('--take',type=int,default=10)
    qa=sub.add_parser('audit-enr');qa.add_argument('--mission-id',required=True);qa.add_argument('--output')
    no=sub.add_parser('noise-preview');no.add_argument('--batch-id',required=True);no.add_argument('--index',required=True);no.add_argument('--rules',required=True);no.add_argument('--output')
    for cmd in ('noise-calibrate','noise-activate','noise-deactivate','noise-status'):
        n=sub.add_parser(cmd);n.add_argument('--batch-id',required=True);n.add_argument('--output')
        if cmd=='noise-calibrate':n.add_argument('--index',required=True);n.add_argument('--rules',required=True)
        if cmd=='noise-activate':n.add_argument('--calibration',required=True)
        if cmd in ('noise-activate','noise-deactivate'):n.add_argument('--reason',required=True)
    rf=sub.add_parser('refill-review');rf.add_argument('--campaign-id',required=True);rf.add_argument('--output')
    lc=sub.add_parser('library-compile');lc.add_argument('--inputs');lc.add_argument('--v9-bundle');lc.add_argument('--bundle');lc.add_argument('--preserve',action='store_true');lc.add_argument('--config')
    ls=sub.add_parser('library-search');ls.add_argument('query');ls.add_argument('--limit',type=int,default=30);ls.add_argument('--sha256')
    le=sub.add_parser('library-export');le.add_argument('--path',action='append',required=True);le.add_argument('--output',required=True);le.add_argument('--sha256')
    for cmd in ('maturity','smartaudit'):
        au=sub.add_parser(cmd);au.add_argument('--scope',choices=('all','domain','branch','dossier'),default='all');au.add_argument('--key');au.add_argument('--deep',action='store_true');au.add_argument('--output');au.add_argument('--record',action='store_true')
    ap=sub.add_parser('smartaudit-export');ap.add_argument('--output',required=True);ap.add_argument('--deep',action='store_true')
    cc=sub.add_parser('campaign-create');cc.add_argument('--campaign-id',required=True);cc.add_argument('--batch-id',required=True);cc.add_argument('--sel-limit',type=int,default=300);cc.add_argument('--enr-limit',type=int,default=60);cc.add_argument('--noise-index');cc.add_argument('--noise-rules');cc.add_argument('--discovery-campaign');cc.add_argument('--dossier');cc.add_argument('--link-wiki');cc.add_argument('--link-config');cc.add_argument('--followup');cc.add_argument('--override-reason');cc.add_argument('--apply-noise',action='store_true');cc.add_argument('--recover-noise-from')
    for cmd in ('campaign-status','campaign-next'):
        cc=sub.add_parser(cmd);cc.add_argument('--campaign-id',required=True)
        if cmd=='campaign-next':cc.add_argument('--config')
    cc=sub.add_parser('campaign-context');cc.add_argument('--campaign-id',required=True);cc.add_argument('--output',required=True)
    cr=sub.add_parser('review-enr');cr.add_argument('--mission-id',required=True)
    cr=sub.add_parser('import-review');cr.add_argument('--mission',required=True);cr.add_argument('--return-file',required=True)
    cr=sub.add_parser('review-status');cr.add_argument('--mission-id',required=True)
    de=sub.add_parser('dossier-evidence');de.add_argument('--dossier',required=True);de.add_argument('--include-history',action='store_true');de.add_argument('--output',required=True)
    dd=sub.add_parser('dossier-discover');dd.add_argument('--dossier',required=True);dd.add_argument('--wiki');dd.add_argument('--index');dd.add_argument('--config');dd.add_argument('--limit',type=int,default=100);dd.add_argument('--cursor');dd.add_argument('--output',required=True)
    dp=sub.add_parser('dossier-progress');dp.add_argument('--dossier',required=True);dp.add_argument('--output',required=True)
    bc=sub.add_parser('discovery-create');bc.add_argument('--campaign-id',required=True);bc.add_argument('--branch',required=True);bc.add_argument('--config');bc.add_argument('--wiki');bc.add_argument('--index');bc.add_argument('--limit',type=int,default=100)
    bc=sub.add_parser('discovery-next');bc.add_argument('--campaign-id',required=True);bc.add_argument('--take',type=int,default=1)
    bc=sub.add_parser('discovery-status');bc.add_argument('--campaign-id',required=True);bc.add_argument('--deep',action='store_true')
    bc=sub.add_parser('discovery-report');bc.add_argument('--campaign-id',required=True);bc.add_argument('--dossier',required=True);bc.add_argument('--limit',type=int,default=100);bc.add_argument('--output',required=True)
    lk=sub.add_parser('link-discover');lk.add_argument('--batch-id',required=True);lk.add_argument('--page',required=True);lk.add_argument('--revision',required=True);lk.add_argument('--wiki');lk.add_argument('--config');lk.add_argument('--limit',type=int,default=100);lk.add_argument('--cursor');lk.add_argument('--output',required=True)
    ch=sub.add_parser('consolidation-handoff');ch.add_argument('--dossier',required=True);ch.add_argument('--include-history',action='store_true');ch.add_argument('--output',required=True)
    dr=sub.add_parser('definition-readiness');dr.add_argument('--branch');dr.add_argument('--dossier');dr.add_argument('--output',required=True)
    cp=sub.add_parser('consolidation-package');cp.add_argument('--dossier',required=True);cp.add_argument('--include-history',action='store_true');cp.add_argument('--output',required=True);cp.add_argument('--max-bytes',type=int,default=1024**3)
    cv=sub.add_parser('verify-package');cv.add_argument('--file',required=True);cv.add_argument('--max-bytes',type=int,default=1024**3)
    pilot=sub.add_parser('pilot-create');pilot.add_argument('--pilot-id',required=True);pilot.add_argument('--branch',required=True);pilot.add_argument('--definition-limit',type=int,default=20);pilot.add_argument('--entity-limit',type=int,default=600);pilot.add_argument('--sel-limit',type=int,default=300);pilot.add_argument('--enr-limit',type=int,default=60)
    for cmd in ('pilot-status','pilot-next','pilot-import','pilot-defer','pilot-resume','pilot-cancel-packet'):
        pilot=sub.add_parser(cmd);pilot.add_argument('--pilot-id',required=True)
        if cmd=='pilot-next':pilot.add_argument('--config');pilot.add_argument('--discovery-campaign')
        if cmd in ('pilot-next','pilot-status'):pilot.add_argument('--output')
        if cmd=='pilot-import':pilot.add_argument('--file',required=True)
        if cmd in ('pilot-defer','pilot-resume'):pilot.add_argument('--dossier',required=True)
        if cmd in ('pilot-defer','pilot-resume','pilot-cancel-packet'):pilot.add_argument('--reason',required=True)
    for cmd in ('global-create','global-status','global-next','global-import'):
        g=sub.add_parser(cmd);g.add_argument('--global-id',required=True)
        if cmd=='global-create':g.add_argument('--branch',action='append')
        if cmd=='global-next':g.add_argument('--config')
        if cmd=='global-import':g.add_argument('--pilot-id',required=True);g.add_argument('--packet-sha256',required=True);g.add_argument('--file',required=True)
        else:g.add_argument('--output')
    for cmd in ('intellectual-work','intellectual-status','intellectual-import'):
        g=sub.add_parser(cmd);g.add_argument('--dossier',required=True)
        if cmd=='intellectual-import':g.add_argument('--file',required=True)
        else:g.add_argument('--output',required=True)
    g=sub.add_parser('intellectual-followup');g.add_argument('--dossier',required=True);g.add_argument('--output',required=True)
    g=sub.add_parser('intellectual-campaign');g.add_argument('--dossier',required=True);g.add_argument('--campaign-id',required=True);g.add_argument('--batch-id',required=True);g.add_argument('--source',action='append',required=True);g.add_argument('--dimension',action='append',type=int,required=True);g.add_argument('--sel-limit',type=int,default=300);g.add_argument('--enr-limit',type=int,default=60)
    tr=sub.add_parser('import-returns');tr.add_argument('--file',action='append',required=True);tr.add_argument('--config');tr.add_argument('--output');tr.add_argument('--refill-posts',action='store_true')
    pp=sub.add_parser('posts-configure');pp.add_argument('--mode',required=True);pp.add_argument('--concentrated');pp.add_argument('--distributed',nargs=10)
    pp=sub.add_parser('posts-enroll');pp.add_argument('--campaign-id',required=True);pp.add_argument('--scope',required=True)
    pp=sub.add_parser('posts-enroll-batches');pp.add_argument('--scope',required=True);pp.add_argument('--sel-limit',type=int,default=300);pp.add_argument('--enr-limit',type=int,default=60);pp.add_argument('--apply-active-noise',action='store_true')
    for cmd in ('posts-suspend','posts-resume-scope'):
        pp=sub.add_parser(cmd);pp.add_argument('--scope',required=True)
    pp=sub.add_parser('posts-sent');pp.add_argument('--number',type=int,required=True);pp.add_argument('--mission-id',required=True)
    for cmd in ('posts-start','posts-refill','posts-pause','posts-status'):
        pp=sub.add_parser(cmd)
        if cmd in ('posts-start','posts-refill'):pp.add_argument('--config')

    tr=sub.add_parser('library-input-pack');tr.add_argument('--directory',required=True);tr.add_argument('--output',required=True)
    g=sub.add_parser('terrain-check');g.add_argument('--config');g.add_argument('--output')
    st=sub.add_parser('station');st.add_argument('--port',type=int,default=8765);st.add_argument('--config')
    stock=sub.add_parser('semantic-stock');stock.add_argument('--output')
    progress=sub.add_parser('industrial-progress');progress.add_argument('--output')
    wl=sub.add_parser('enr-workload');wl.add_argument('--mission-id',action='append',required=True);wl.add_argument('--output');wl.add_argument('--historical-article-cap',type=int)
    tick=sub.add_parser('production-tick');tick.add_argument('--config',required=True);tick.add_argument('--inbox');tick.add_argument('--acquire-batch');tick.add_argument('--auto-foundation',action='store_true');tick.add_argument('--entity-limit',type=int,default=1000);tick.add_argument('--sel-limit',type=int,default=300);tick.add_argument('--enr-limit',type=int,default=60);tick.add_argument('--output');tick.add_argument('--scan-renamed',action='store_true');tick.add_argument('--apply-active-noise',action='store_true')
    feed=sub.add_parser('foundation-feed-status');feed.add_argument('--config',required=True)
    fa=sub.add_parser('foundation-acquire');fa.add_argument('--config',required=True);fa.add_argument('--entity-limit',type=int,default=1000);fa.add_argument('--batch-count',type=int,default=1);fa.add_argument('--output')
    for name in ('human-global-profile','human-global-status','human-global-acquire'):
        hg=sub.add_parser(name);hg.add_argument('--config',required=True);hg.add_argument('--incoming',type=int,default=5);hg.add_argument('--outgoing',type=int,default=10);hg.add_argument('--output')
        if name=='human-global-profile':
            hg.add_argument('--max-windows',type=int);hg.add_argument('--window',type=int,default=512);hg.add_argument('--sql-seconds',type=int,default=120);hg.add_argument('--min-free-gib',type=int,default=20)
        if name=='human-global-acquire':
            hg.add_argument('--shard-size',type=int,default=1000);hg.add_argument('--max-shards',type=int);hg.add_argument('--min-free-gib',type=int,default=100)
    for name in ('human-global-audit','human-global-project'):
        hp=sub.add_parser(name);hp.add_argument('--config',required=True);hp.add_argument('--max-shards',type=int);hp.add_argument('--min-free-gib',type=int,default=100);hp.add_argument('--output')
    hp=sub.add_parser('human-global-project-compact');hp.add_argument('--config',required=True);hp.add_argument('--max-shards',type=int);hp.add_argument('--min-free-gib',type=int,default=100);hp.add_argument('--level',type=int,choices=range(1,10),default=3);hp.add_argument('--output')
    hp=sub.add_parser('human-global-compact-restore');hp.add_argument('--part',type=int,required=True);hp.add_argument('--destination',required=True);hp.add_argument('--min-free-gib',type=int,default=100);hp.add_argument('--output')
    rp=sub.add_parser('reproject-enr');rp.add_argument('--config',required=True);rp.add_argument('--mission-id',action='append',required=True);rp.add_argument('--output')
    probe=sub.add_parser('projection-probe');probe.add_argument('--config',required=True);probe.add_argument('--output',required=True)
    ci=sub.add_parser('corpus-accounting');ci.add_argument('--config',required=True);ci.add_argument('--output');ci.add_argument('--include-human-count',action='store_true');ci.add_argument('--measure-missing',action='store_true',help='Explicit optional bounded SQL counts');ci.add_argument('--sql-seconds',type=int,default=10);ci.add_argument('--cache-dir',help='Local directory for measured source statistics (default: collection/source-statistics)');ci.add_argument('--metadata-only',action='store_true',help='Source metadata only; no collection scan or writer lock')
    rw=sub.add_parser('residual-window');rw.add_argument('--config',required=True);rw.add_argument('--limit',type=int,default=300);rw.add_argument('--after',type=int,default=0);rw.add_argument('--index-signature');rw.add_argument('--output')
    ca=sub.add_parser('cycle-audit');ca.add_argument('--mission-id',action='append',required=True);ca.add_argument('--output',required=True)
    ns=sub.add_parser('noise-sample');ns.add_argument('--batch-id',action='append',required=True);ns.add_argument('--index',required=True);ns.add_argument('--output',required=True);ns.add_argument('--limit',type=int,default=100)
    a=p.parse_args(argv)
    try:
        root=Path(a.collection).resolve()
        if a.cmd=='terrain-check':
            from .terrain import report
            result=report(root,a.config)
            if a.output:
                if Path(a.output).exists():raise ValueError('Output exists')
                write(a.output,result)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 2 if result['blockers'] else 0
        from .terrain import guard
        # Protect local data before any mkdir, partner import or worker startup.
        guard(root, getattr(a,'config',None))
        if getattr(a,'link_config',None):guard(root,a.link_config)
        if a.cmd in ('noise-calibrate','noise-activate','noise-deactivate','noise-status','refill-review'):
            from . import noise_lifecycle as nl, refill
            if not root.is_dir():raise ValueError('Collection absent')
            if a.output and Path(a.output).exists():raise ValueError('Output exists')
            with lock(root):
                rs=receipts(root)
                if a.cmd=='refill-review':result=refill.candidates(root,rs,a.campaign_id)
                elif not any(r['batch_id']==a.batch_id for r in rs):raise ValueError('Unknown batch')
                elif a.cmd=='noise-calibrate':result=nl.calibration(root,rs,a.batch_id,a.index,a.rules)
                elif a.cmd=='noise-activate':result=nl.activate(root,rs,a.batch_id,a.calibration,a.reason)
                elif a.cmd=='noise-deactivate':result=nl.deactivate(root,a.batch_id,a.reason)
                else:result=nl.status(root,a.batch_id)
                if a.output:write(a.output,result)
                print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd=='noise-sample':
            from .noise_industrial import export
            if not root.is_dir():raise ValueError('Collection absent')
            with lock(root):result=export(root,receipts(root),a.batch_id,a.index,a.output,a.limit)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd=='foundation-feed-status':
            from .foundation_feed import status
            if not root.is_dir():raise ValueError('Collection absent')
            print(json.dumps(status(root,a.config),ensure_ascii=False,indent=2));return 0
        if a.cmd in ('human-global-profile','human-global-status','human-global-acquire'):
            from . import human_global as hg
            if not root.is_dir():raise ValueError('Collection absent')
            if a.output and Path(a.output).exists():raise ValueError('Output exists')
            kw={'incoming':a.incoming,'outgoing':a.outgoing}
            if a.cmd=='human-global-profile':result=hg.profile(root,a.config,**kw,max_windows=a.max_windows,window=a.window,sql_seconds=a.sql_seconds,min_free_gib=a.min_free_gib)
            elif a.cmd=='human-global-acquire':result=hg.acquire(root,a.config,**kw,shard_size=a.shard_size,max_shards=a.max_shards,min_free_gib=a.min_free_gib)
            else:result=hg.status(root,a.config,**kw)
            if a.output:write(a.output,result)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd in ('human-global-audit','human-global-project'):
            from .human_materialize import run
            if a.output and Path(a.output).exists():raise ValueError('Output exists')
            result=run(root,a.config,project=a.cmd=='human-global-project',max_shards=a.max_shards,min_free_gib=a.min_free_gib)
            if a.output:write(a.output,result)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd in ('human-global-project-compact','human-global-compact-restore'):
            from . import human_compact_campaign as hc
            if a.output and Path(a.output).exists():raise ValueError('Output exists')
            if a.cmd=='human-global-project-compact':result=hc.run(root,a.config,max_shards=a.max_shards,min_free_gib=a.min_free_gib,level=a.level)
            else:result=hc.restore(root,a.part,a.destination,min_free_gib=a.min_free_gib)
            if a.output:write(a.output,result)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd=='foundation-acquire':
            from .foundation_feed import acquire
            if not root.is_dir():raise ValueError('Collection absent')
            if a.output and Path(a.output).exists():raise ValueError('Output exists')
            result=acquire(root,a.config,entity_limit=a.entity_limit,batch_count=a.batch_count)
            if a.output:write(a.output,result)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd=='production-tick':
            from .industrial_tick import tick
            if not root.is_dir():raise ValueError('Collection absent')
            if a.output and Path(a.output).exists():raise ValueError('Output exists')
            result=tick(root,a.config,directory=a.inbox,acquire_batch=a.acquire_batch,auto_foundation=a.auto_foundation,entity_limit=a.entity_limit,sel_limit=a.sel_limit,enr_limit=a.enr_limit,scan_renamed=a.scan_renamed,apply_active_noise=a.apply_active_noise)
            if a.output:write(a.output,result)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 2 if result.get('inbox',{}).get('failed') or result.get('inbox',{}).get('conflicting_missions') or result.get('inbox',{}).get('invalid_files') else 0
        if a.cmd=='projection-probe':
            from .reprojection import export_probe
            print(json.dumps(export_probe(load(a.config),a.output),ensure_ascii=False,indent=2));return 0
        if a.cmd=='reproject-enr':
            from .reprojection import replay
            if not root.is_dir():raise ValueError('Collection absent')
            if a.output and Path(a.output).exists():raise ValueError('Output exists')
            if len(set(a.mission_id))!=len(a.mission_id):raise ValueError('Duplicate replay mission')
            c,sa,kt=config(a.config)
            with lock(root):result={'versions':[replay(root,c,mid) for mid in a.mission_id],'publication_authorized':False}
            if a.output:write(a.output,result)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd=='cycle-audit':
            from .audit_operations import cycle_export
            if not root.is_dir():raise ValueError('Collection absent')
            with lock(root):result=cycle_export(root,a.mission_id,a.output)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd=='residual-window':
            from .corpus_accounting import residual_window
            if not root.is_dir():raise ValueError('Collection absent')
            if a.output and Path(a.output).exists():raise ValueError('Output exists')
            with lock(root):result=residual_window(root,load(a.config)['wiki'],a.limit,a.after,a.index_signature)
            if a.output:write(a.output,result)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd=='corpus-accounting':
            from .corpus_accounting import inventory,foundation_count
            if not root.is_dir():raise ValueError('Collection absent')
            if a.output and Path(a.output).exists():raise ValueError('Output exists')
            from .corpus_statistics import statistics
            cfg=load(a.config);cache=Path(a.cache_dir) if a.cache_dir else root/'source-statistics'
            guard(cache,a.config)
            # Optional global measurements never hold the production writer lock.
            stats=statistics(cfg['wiki'],'wiki',cache_root=cache,measure_missing=a.measure_missing,seconds=a.sql_seconds)
            human=foundation_count(cfg['index'],cache_root=cache,measure_missing=a.measure_missing,seconds=a.sql_seconds) if a.include_human_count else None
            if a.metadata_only:
                result={'format':'encyk.v10.source-inventory/1','wiki':stats,'direct':statistics(cfg['direct'],'direct') if cfg.get('direct') else None,'publication_authorized':False}
            else:
                print('Accounting: acquired and returned revisions (local collection)',file=sys.stderr,flush=True)
                with lock(root):
                    result=inventory(root,receipts(root),cfg['wiki'],source_statistics=stats)
            if human is not None:result['foundation']=human
            if a.output:write(a.output,result)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd=='enr-workload':
            from .workload import mission_report
            if not root.is_dir():raise ValueError('Collection absent')
            if a.output and Path(a.output).exists():raise ValueError('Output exists')
            with lock(root):result=mission_report(root,a.mission_id,historical_article_cap=a.historical_article_cap)
            if a.output:write(a.output,result)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd=='industrial-progress':
            from .progress import report
            if not root.is_dir():raise ValueError('Collection absent')
            if a.output and Path(a.output).exists():raise ValueError('Output exists')
            with lock(root):result=report(root)
            if a.output:write(a.output,result)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd=='semantic-stock':
            from .semantic_stock import report
            if not root.is_dir():raise ValueError('Collection absent')
            if a.output and Path(a.output).exists():raise ValueError('Output exists')
            with lock(root):result=report(root)
            if a.output:write(a.output,result)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd=='smartaudit-export':
            from . import maturation, audit_operations
            if not root.is_dir():raise ValueError('Collection absent')
            with lock(root):
                if Path(a.output).exists():raise ValueError('Output exists')
                result=audit_operations.export(root,a.output,maturation.audit(root,deep=a.deep))
                print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd.startswith('posts-'):
            from . import posts
            if not root.is_dir():raise ValueError('Collection absent')
            with lock(root):
                rs=receipts(root);action=a.cmd
                if action=='posts-configure':posts.configure(root,a.mode,a.concentrated,a.distributed)
                elif action=='posts-enroll':posts.enroll(root,rs,a.campaign_id,a.scope)
                elif action=='posts-enroll-batches':print(json.dumps(posts.enroll_batches(root,rs,a.scope,a.sel_limit,a.enr_limit,apply_active_noise=a.apply_active_noise),ensure_ascii=False))
                elif action in ('posts-suspend','posts-resume-scope'):posts.suspend(root,a.scope,action=='posts-suspend')
                elif action=='posts-sent':posts.mark_sent(root,rs,a.number,a.mission_id)
                elif action in ('posts-start','posts-pause'):
                    st=posts.state(root);st['active']=action=='posts-start';posts.save(root,st)
                if action in ('posts-start','posts-refill'):
                    print(json.dumps(posts.fill(root,rs,(lambda:config(a.config)[:2]) if a.config else None),ensure_ascii=False))
                result=posts.report(root,rs)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd=='import-returns':
            from .transfer import import_many
            if not root.is_dir():raise ValueError('Collection absent')
            if a.output and Path(a.output).exists():raise ValueError('Output exists')
            result=import_many(root,a.file,a.config)
            if a.refill_posts and not result['failed']:
                from . import posts
                try:
                    with lock(root):
                        result['renewal']=posts.fill(root,receipts(root),(lambda:config(a.config)[:2]) if a.config else None)
                except (OSError,ValueError,RuntimeError,KeyError,TypeError) as exc:
                    result['renewal_error']=str(exc)
            if a.output:write(a.output,result)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 2 if result['failed'] or result.get('renewal_error') else 0
        if a.cmd=='library-input-pack':
            from .reference_library import prepare_inputs
            print(json.dumps(prepare_inputs(a.directory,a.output),ensure_ascii=False,indent=2));return 0
        if a.cmd=='station':
            from .station import serve
            return serve(root,a.port,a.config)
        if a.cmd=='verify-package':
            from .consolidation_package import verify
            print(json.dumps(verify(a.file,a.max_bytes),ensure_ascii=False,indent=2));return 0
        if a.cmd in ('definition-readiness','consolidation-package'):
            if not root.is_dir():raise ValueError('Collection absent')
            if Path(a.output).exists():raise ValueError('Output exists')
            with lock(root):
                if a.cmd=='definition-readiness':
                    from .definition_readiness import report
                    result=report(root,a.branch,a.dossier);write(a.output,result);result={'output':a.output,'counts':result['counts']}
                else:
                    from .consolidation_package import export
                    result=export(root,a.dossier,a.output,a.include_history,a.max_bytes)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd.startswith('global-') or a.cmd.startswith('intellectual-'):
            from . import global_pilot as gp, intellectual_review as ir
            if not root.is_dir():raise ValueError('Collection absent; initialize MESH first')
            with lock(root):
                output=getattr(a,'output',None)
                if output and Path(output).exists():raise ValueError('Output exists')
                if a.cmd=='global-create':result=gp.create(root,a.global_id,a.branch)
                elif a.cmd=='global-status':result=gp.status(root,a.global_id)
                elif a.cmd=='global-next':result=gp.advance(root,a.global_id,a.config)
                elif a.cmd=='global-import':result=gp.import_packet(root,a.global_id,a.pilot_id,a.packet_sha256,a.file)
                elif a.cmd=='intellectual-work':result=ir.packet(root,a.dossier)
                elif a.cmd=='intellectual-status':result=ir.status(root,a.dossier)
                elif a.cmd in ('intellectual-followup','intellectual-campaign'):
                    from . import intellectual_followup as follow, campaign
                    rs=receipts(root)
                    if a.cmd=='intellectual-followup':result=follow.plan(root,rs,a.dossier)
                    else:
                        ctx=follow.context(root,rs,a.dossier,a.batch_id,a.source,a.dimension)
                        result=campaign.create(root,rs,a.campaign_id,a.batch_id,a.sel_limit,a.enr_limit,intellectual_context=ctx)
                else:result=ir.store(root,a.dossier,a.file)
                if output:
                    write(output,result.get('work_packet',result));result={k:v for k,v in result.items() if k not in ('work_packet','evidence','dimensions')};result['output']=output
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd.startswith('pilot-'):
            from . import branch_pilot as pilot
            if not root.is_dir():raise ValueError('Collection absent; initialize MESH first')
            with lock(root):
                output=getattr(a,'output',None)
                if output and Path(output).exists():raise ValueError('Output exists')
                if a.cmd=='pilot-create':result=pilot.create(root,a.pilot_id,a.branch,a.definition_limit,a.entity_limit,a.sel_limit,a.enr_limit)
                elif a.cmd=='pilot-status':result=pilot.status(root,a.pilot_id)
                elif a.cmd=='pilot-next':result=pilot.advance(root,a.pilot_id,a.config,a.discovery_campaign)
                elif a.cmd=='pilot-import':result=pilot.import_packet(root,a.pilot_id,a.file)
                elif a.cmd=='pilot-cancel-packet':result=pilot.cancel_packet(root,a.pilot_id,a.reason)
                else:result=pilot.set_deferred(root,a.pilot_id,a.dossier,a.reason,a.cmd=='pilot-defer')
                if output:
                    write(output,result.get('work_packet',result));result={k:v for k,v in result.items() if k!='work_packet'};result['output']=output
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd in ('discovery-create','discovery-next','discovery-status','discovery-report','link-discover','consolidation-handoff'):
            from . import branch_discovery,link_discovery,consolidation_handoff
            if not root.is_dir():raise ValueError('Collection absent')
            with lock(root):
                if a.cmd=='discovery-create':
                    cfg=load(a.config) if a.config else {};wiki=a.wiki or cfg.get('wiki');index=a.index or cfg.get('index')
                    if not wiki or not index:raise ValueError('Provide local indexes or --config')
                    result=branch_discovery.create(root,a.campaign_id,a.branch,wiki,index,a.limit)
                elif a.cmd=='discovery-next':result=branch_discovery.advance(root,a.campaign_id,a.take)
                elif a.cmd=='discovery-status':result=branch_discovery.status(root,a.campaign_id,a.deep)
                else:
                    if Path(a.output).exists():raise ValueError('Output exists')
                    if a.cmd=='link-discover':
                        cfg=load(a.config) if a.config else {};wiki=a.wiki or cfg.get('wiki')
                        if not wiki:raise ValueError('Provide wiki index or --config')
                        cur=load(a.cursor) if a.cursor else None
                        result=link_discovery.window(root,receipts(root),a.batch_id,a.page,a.revision,wiki,a.limit,cur.get('cursor',cur) if cur else None)
                    elif a.cmd=='discovery-report':result=branch_discovery.dossier_report(root,a.campaign_id,a.dossier,a.limit)
                    else:result=consolidation_handoff.prepare(root,a.dossier,a.include_history)
                    write(a.output,result);result={'output':a.output,'complete':result.get('complete'),'candidates':len(result.get('candidates',[]))}
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd in ('dossier-discover','dossier-progress'):
            if not root.is_dir():raise ValueError('Collection absent')
            with lock(root):
                if Path(a.output).exists():raise ValueError('Output exists')
                if a.cmd=='dossier-progress':
                    from .dossier_progress import report
                    result=report(root,a.dossier)
                else:
                    from .discovery import window
                    cfg=load(a.config) if a.config else {}
                    wiki=a.wiki or cfg.get('wiki');index=a.index or cfg.get('index')
                    if not wiki or not index:raise ValueError('Provide the two local indexes or --config')
                    cur=load(a.cursor) if a.cursor else None
                    result=window(root,a.dossier,wiki,index,a.limit,cur.get('cursor',cur) if cur else None)
                write(a.output,result)
            print(json.dumps({'output':a.output,'state':result.get('complete'),'actions':result.get('recommended_actions'),'candidates':len(result.get('candidates',[]))},ensure_ascii=False,indent=2));return 0
        if a.cmd=='dossier-evidence':
            from .dossier_evidence import build
            if not root.is_dir():raise ValueError('Collection absent')
            with lock(root):
                if Path(a.output).exists():raise ValueError('Output exists')
                result=build(root,a.dossier,a.include_history);write(a.output,result)
            print(json.dumps({'output':a.output,'counts':result['counts']},ensure_ascii=False,indent=2));return 0
        if a.cmd.startswith('campaign-') or a.cmd in ('review-enr','import-review','review-status'):
            from . import campaign,counter_review
            if not root.is_dir():raise ValueError('Collection absent')
            with lock(root):
                rs=receipts(root)
                if a.cmd=='campaign-create':
                    if a.link_wiki and a.link_config:raise ValueError('Choose either link wiki or local config')
                    wiki=a.link_wiki or (load(a.link_config).get('wiki') if a.link_config else None)
                    if a.link_config and not wiki:raise ValueError('Missing wiki index in local config')
                    result=campaign.create(root,rs,a.campaign_id,a.batch_id,a.sel_limit,a.enr_limit,a.noise_index,a.noise_rules,discovery_campaign=a.discovery_campaign,dossier=a.dossier,link_wiki=wiki,followup=a.followup,override_reason=a.override_reason,apply_noise=a.apply_noise,recover_noise_from=a.recover_noise_from)
                elif a.cmd=='campaign-status':result=campaign.status(root,rs,a.campaign_id)
                elif a.cmd=='campaign-context':
                    if Path(a.output).exists():raise ValueError('Output exists')
                    result=campaign.context_report(root,rs,a.campaign_id);write(a.output,result);result={'output':a.output,'has_discovery_context':result['discovery_context'] is not None}
                elif a.cmd=='campaign-next':
                    c=sa=None
                    # No external dependency imports for SEL, idle or completed states.
                    if a.config and campaign.status(root,rs,a.campaign_id)['state']=='PREPARE_ENR':
                        c,sa,kt=config(a.config)
                        for k in ('skope','kristalizer','arketype','kit','framework','index','dump','wiki','direct','xml','legacy_db'):
                            if not c.get(k):continue
                            x=Path(c[k]).resolve()
                            if root==x or root.is_relative_to(x) or x.is_relative_to(root):raise ValueError('Collection overlaps configured resource: '+k)
                    result=campaign.advance(root,rs,a.campaign_id,c,sa)
                elif a.cmd=='review-enr':result=counter_review.export(root,a.mission_id)
                elif a.cmd=='import-review':result=counter_review.ingest(root,a.mission,a.return_file)
                else:result=counter_review.status(root,a.mission_id)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd.startswith('library-') or a.cmd in ('maturity','smartaudit'):
            from . import reference_library as lib, maturation
            if a.cmd=='library-compile':root.mkdir(parents=True,exist_ok=True)
            if not root.is_dir():raise ValueError('Collection absent')
            with lock(root):
                if a.cmd=='library-compile':
                    if a.bundle and (a.inputs or a.v9_bundle or a.preserve or a.config):raise ValueError('Use one reference bundle or explicit CLI inputs')
                    result=lib.compile_bundle(root,a.bundle) if a.bundle else lib.compile(root,a.inputs,a.v9_bundle,preserve=a.preserve,partner_config=a.config)
                elif a.cmd=='library-search':result=lib.search(root,a.query,a.limit,a.sha256)
                elif a.cmd=='library-export':result=lib.export(root,a.path,a.output,a.sha256)
                else:
                    if a.output and Path(a.output).exists():raise ValueError('Output exists')
                    if a.cmd=='maturity' and a.record:raise ValueError('Use smartaudit --record for history')
                    result=maturation.audit(root,a.scope,a.key,a.deep,a.record) if a.cmd=='smartaudit' else maturation.maturity(root,a.scope,a.key,a.deep)
                    if a.output:write(Path(a.output),result)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd=='status':
            if not root.is_dir():raise ValueError('Collection absent')
            rs=receipts(root);print(json.dumps({'batches':[{k:v for k,v in r.items() if k not in ('files','qids')} for r in rs],'unique_source_entities':len({q for r in rs for q in r['qids']}),'publication_authorized':False},ensure_ascii=False,indent=2));return 0
        if a.cmd=='mesh-neighbours':
            from .neighbours import window
            cursor=load(a.cursor) if a.cursor else None
            result=window(a.index,a.anchor,a.direction,a.limit,cursor.get('cursor',cursor) if cursor else None)
            if a.output:
                if Path(a.output).exists():raise ValueError('Output exists')
                write(a.output,result)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd in ('inventory','branch-queue','select-documents','import-sel','repair-enr','audit-enr','noise-preview'):
            from . import operations, document_selection
            if not root.is_dir():raise ValueError('Collection absent')
            with lock(root):
                if a.cmd=='inventory':
                    result=operations.report(root,a.output,a.format) if a.output else operations.inventory(root)
                elif a.cmd=='branch-queue':
                    result=operations.branch_queue(root,a.branch,a.limit,include_acquired=a.include_acquired)
                    if a.output:
                        if Path(a.output).exists():raise ValueError('Queue output exists')
                        write(a.output,result)
                elif a.cmd=='select-documents':result=document_selection.export(root,receipts(root),a.batch_id,a.offset,a.limit,a.index,a.noise_rules)
                elif a.cmd in ('audit-enr','noise-preview'):
                    if a.cmd=='audit-enr':
                        from .document_quality import audit
                        result=audit(root,a.mission_id)
                    else:
                        from .screening import preview
                        result=preview(root,receipts(root),a.batch_id,a.index,a.rules)
                    if a.output:
                        if Path(a.output).exists():raise ValueError('Output exists')
                        write(a.output,result)
                elif a.cmd=='repair-enr':
                    from .repair import export
                    result=export(root,a.mission_id,a.ordinal)
                else:result=document_selection.ingest(root,receipts(root),a.mission,a.return_file)
                print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        if a.cmd.startswith('mesh-'):
            from . import mesh
            root.mkdir(parents=True,exist_ok=True)
            with lock(root):
                if a.cmd=='mesh-init':result=mesh.init(root)
                elif a.cmd=='mesh-status':
                    result=mesh.status(root)
                    linked=collections.defaultdict(list)
                    for rec in receipts(root):
                        for key,h in rec.get('dossier_definitions',{}).items():linked[key].append({'batch_id':rec['batch_id'],'definition_sha256':h})
                    result['dossiers_with_private_batches']=len(linked);result['private_batches_by_dossier']=dict(linked)
                elif a.cmd=='mesh-show':
                    result=mesh.reference(root,a.concept)
                    if (root/'mesh/dossiers'/a.concept/'head.json').exists():result['definition']=mesh.definition(root,a.concept)[0]
                elif a.cmd=='mesh-draft':
                    result=mesh.draft(root,a.concept)
                    if a.output:
                        output=Path(a.output)
                        if output.exists():raise ValueError('Draft output already exists')
                        write(output,result)
                elif a.cmd=='mesh-work':
                    result=mesh.work(root,a.branch,a.limit,a.stage,a.discovery_campaign)
                    output=Path(a.output)
                    if output.exists():raise ValueError('Work output already exists')
                    write(output,result)
                    result={'items':len(result['items']),'output':str(output)}
                elif a.cmd=='mesh-import':result=mesh.import_definitions(root,a.file,a.work_packet)
                else:result=mesh.save_definition(root,a.concept,a.file)
                print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        c,sa,kt=config(a.config)
        for k in ('skope','kristalizer','arketype','kit','framework','index','dump','wiki','direct','xml'):
            x=Path(c[k]).resolve()
            if root==x or root.is_relative_to(x) or x.is_relative_to(root):raise ValueError('Collection overlaps configured resource: '+k)
        if c.get('legacy_db'):
            x=Path(c['legacy_db']).resolve()
            if root==x or root.is_relative_to(x) or x.is_relative_to(root):raise ValueError('Collection overlaps legacy_db')
        root.mkdir(parents=True,exist_ok=True)
        with lock(root):
            rs=receipts(root)
            if a.cmd=='run-queue':
                from .operations import execute_queue
                print(json.dumps(execute_queue(root,rs,c,sa,kt,a.queue,a.campaign_id,a.limit,a.take),ensure_ascii=False,indent=2));return 0
            if a.cmd=='run' and (a.refill_campaign or a.refill_qid):
                if a.phase!='MASSIVE' or a.dossier or a.plan or a.reuse_campaign or not a.refill_campaign or not a.refill_qid:raise ValueError('Explicit refill is MASSIVE only and exclusive')
                if not BATCH.fullmatch(a.batch_id):raise ValueError('Invalid batch ID')
                from . import refill, mesh
                saved=next((x for x in (root/'batches'/a.batch_id/'selection.json',root/'pending'/a.batch_id/'selection.json') if x.is_file()),None)
                if saved:
                    pin=load(saved)['pin'];path=Path(pin['plan'] or '')
                    if not path.resolve().is_relative_to((root/'mesh/plans').resolve()) or digest(path)!=pin['input_plan_sha256']:raise ValueError('Invalid frozen refill plan')
                    planned=load(path);t=planned['topics'][0];e=t['source_evidence'];key=e['encyk_dossier_id']
                    if len(planned['topics'])!=1 or e.get('encyk_refill_campaign')!=a.refill_campaign or t['seeds']!=a.refill_qid or mesh.definition(root,key)[1]!=e['encyk_definition_sha256']:raise ValueError('Refill resume inputs changed')
                else:
                    planned,key=refill.plan(root,rs,a.refill_campaign,a.refill_qid)
                    if a.limit<len(a.refill_qid):raise ValueError('Refill limit smaller than approved selection')
                    keyhash=hashlib.sha256(json.dumps(planned,sort_keys=True).encode()).hexdigest();path=root/'mesh/plans'/(keyhash+'.json')
                    if path.exists() and load(path)!=planned:raise ValueError('Frozen refill plan modified')
                    if not path.exists():write(path,planned)
                a.plan=str(path);a.dossier=[key]
            elif a.cmd=='run' and a.dossier:
                if a.phase!='MASSIVE' or a.plan or a.reuse_campaign:raise ValueError('--dossier is exclusive and MASSIVE only')
                if not BATCH.fullmatch(a.batch_id):raise ValueError('Invalid batch ID')
                from . import mesh
                planned,pins=mesh.plan(root,a.dossier)
                # Content-addressed input: resumed batch cannot silently change definition.
                key=hashlib.sha256(json.dumps(planned,sort_keys=True).encode()).hexdigest()
                path=root/'mesh/plans'/(key+'.json')
                if path.exists() and load(path)!=planned:raise ValueError('Frozen plan modified')
                if not path.exists():write(path,planned)
                a.plan=str(path)
            if a.cmd=='mission':
                from .documentary import export
                export(root,rs,c,sa,a.batch_id,a.offset,a.limit,a.selection);return 0
            if a.cmd=='import-repair':
                from .repair import prepare_return
                from .documentary import ingest
                mission,returned=prepare_return(root,a.mission,a.return_file)
                print(json.dumps(ingest(root,rs,c,sa,kt,mission,returned),ensure_ascii=False,indent=2));return 0
            if a.cmd=='import-enr':
                from .documentary import ingest
                print(json.dumps(ingest(root,rs,c,sa,kt,a.mission,a.return_file),ensure_ascii=False,indent=2));return 0
            rec=batch(a,c,sa,kt,root,rs);rs=receipts(root);print(json.dumps(summarize(root,rs),ensure_ascii=False,indent=2));return 0
    except Exception as e:print('V10 ERROR:',type(e).__name__,str(e),file=sys.stderr);return 2
