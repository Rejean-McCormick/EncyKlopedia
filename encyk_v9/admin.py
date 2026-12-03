"""Read-only audit and consistent native SQLite backup."""
import re,csv,io,sqlite3,time
from pathlib import Path
from contextlib import closing
from .store import connect,meta,counts,utc
from .codec import dumps,pack,sha,atomic,loads
from . import VERSION
from .references import fold_label,external_people_status
from .audit_metrics import diagnostics

def audit(engine,deep=False,branch=None):
    started=time.perf_counter()
    with engine.connection(True) as c:
        c.execute('BEGIN')
        if branch is not None and not c.execute('SELECT 1 FROM branches WHERE id=?',(branch,)).fetchone():raise ValueError('Perspective inconnue')
        info={'format':'encyk.v9.audit/1','generation_id':meta(c,'generation'),'version':VERSION,'utc':utc(),'depth':'deep' if deep else 'standard','counts':counts(c),'integrity':[r[0] for r in c.execute('PRAGMA integrity_check' if deep else 'PRAGMA quick_check')],'foreign_keys':[list(r) for r in c.execute('PRAGMA foreign_key_check')],'anomalies':[],'branches':[],'scope':branch or 'ALL_88','sql_snapshot_utc':utc(),'external_observation_utc':None}
        for r in c.execute('''SELECT r.page,r.mission FROM reservations r LEFT JOIN missions m ON m.id=r.mission WHERE m.id IS NULL OR m.status NOT IN ('PREPARING','READY','SENT')'''):info['anomalies'].append({'reservation':dict(r)})
        for r in c.execute("SELECT m.id mission,a.page FROM missions m JOIN items i ON i.mission=m.id JOIN candidates a ON a.id=i.candidate LEFT JOIN reservations r ON r.page=a.page AND r.mission=m.id WHERE m.status IN ('PREPARING','READY','SENT') AND r.page IS NULL"):
            info['anomalies'].append({'code':'RESERVATION_MISSING',**dict(r)})
        for r in c.execute("SELECT id,pack_hash FROM missions WHERE status IN ('READY','SENT')"):
            p=engine.path(r['id'])
            if not p.exists() or (deep and sha(p.read_bytes())!=r['pack_hash']):info['anomalies'].append({'mission':r['id'],'code':'PACK_MISSING_OR_ALTERED'})
        for r in c.execute('SELECT id,title FROM branches WHERE (? IS NULL OR id=?) ORDER BY title',(branch,branch)):
            b=r['id'];n=c.execute('SELECT count(*) FROM facets WHERE branch=?',(b,)).fetchone()[0];ncovered=c.execute('SELECT count(DISTINCT concept) FROM claim_facets WHERE branch=?',(b,)).fetchone()[0];claims=c.execute('SELECT count(DISTINCT claim) FROM claim_facets WHERE branch=?',(b,)).fetchone()[0]
            info['branches'].append({'id':b,'title':r['title'],'concepts':n,'covered':ncovered,'claims':claims,'stock':dict(c.execute('SELECT state,count(*) FROM candidates WHERE branch=? GROUP BY state',(b,)))})
        info['source_epoch']=meta(c,'source_epoch');info['publication_authorized']=False;info['write_guard']={k:v for k,v in engine.guard.status().items() if k in ('locked','utc')};info['scope_notes']={'branches_and_concepts':'FILTERED','registry_and_operational_counts':'GLOBAL','external_files':'OBSERVED_OUTSIDE_SQL_SNAPSHOT'}
        info['production']={'active':meta(c,'active')=='1','mode':meta(c,'mode'),'concentrated':meta(c,'concentrated'),'lanes':[{'lane':r['lane'],'branch':r['branch'],'reason':r['reason'] if r['reason'] in (None,'PAUSE','DISCOVERY_EXHAUSTED','DISCOVERY_PAUSED','NO_STOCK_IN_WINDOW') else 'DETAIL_LOCAL_ONLY'} for r in c.execute('SELECT * FROM lanes ORDER BY lane')],'missions_by_state':dict(c.execute('SELECT status,count(*) FROM missions GROUP BY status')),'deposits_by_state':dict(c.execute('SELECT status,count(*) FROM deposits GROUP BY status')),'operations_by_state':dict(c.execute('SELECT status,count(*) FROM operations GROUP BY status')),'parked':c.execute('SELECT count(*) FROM parked').fetchone()[0]}
        info['semantic']={'object_types':dict(c.execute("SELECT json_extract(object,'$.type'),count(*) FROM claims GROUP BY 1")),'predicates':c.execute('SELECT count(DISTINCT predicate) FROM claims').fetchone()[0],'multibranch_claims':c.execute('SELECT count(*) FROM (SELECT claim FROM claim_facets GROUP BY claim HAVING count(DISTINCT branch)>1)').fetchone()[0],'coverage':dict(c.execute('SELECT state,count(*) FROM coverage GROUP BY state')),'issues':dict(c.execute('SELECT code,count(*) FROM issues GROUP BY code'))}
        external_people=external_people_status(engine,c)
        info['human_mesh']={'people':c.execute("SELECT count(*) FROM nodes WHERE kind='PERSON'").fetchone()[0],'people_with_claims':c.execute("SELECT count(*) FROM nodes n WHERE kind='PERSON' AND (EXISTS(SELECT 1 FROM claims a WHERE a.subject=n.id) OR EXISTS(SELECT 1 FROM claims a WHERE json_extract(a.object,'$.type')='entity' AND json_extract(a.object,'$.value')=n.id))").fetchone()[0],'temporal':dict(c.execute('SELECT precision,count(*) FROM temporal GROUP BY precision')),'spatial_claims':c.execute('SELECT count(DISTINCT claim) FROM spatial').fetchone()[0],'external_total':external_people['total'],'external_observation':external_people}
        info['noise']={'rules_by_state':dict(c.execute('SELECT active,count(*) FROM noise_rules GROUP BY active')),'candidate_states':dict(c.execute('SELECT state,count(*) FROM candidates GROUP BY state')),'sel':dict(c.execute('SELECT decision,count(*) FROM route_decisions GROUP BY decision')),'simulations':c.execute('SELECT count(*) FROM noise_simulations').fetchone()[0]}
        info['performance']={'timings':'N/D','database_bytes':engine.db.stat().st_size,'plans':{'stock':[list(r) for r in c.execute("EXPLAIN QUERY PLAN SELECT id FROM candidates WHERE branch=? AND state='PENDING' ORDER BY id LIMIT 300",('unesco.mt1.05',))]}}
        info['environment']={'schema':meta(c,'schema'),'catalog_hash':meta(c,'catalog_hash'),'library_hash':meta(c,'library_hash'),'sqlite':sqlite3.sqlite_version,'references':{k:{'present':Path(v).is_file()} for k,v in engine.config.items() if k in ('wiki','wikidata','direct','xml')}}
        info['external_observation_utc']=utc()
        if deep:
            for row in c.execute('SELECT id,body,hash FROM sources'):
                if sha(row['body'])!=row['hash']:info['anomalies'].append({'code':'SOURCE_HASH','source':row['id']})
            for row in c.execute('SELECT e.id FROM evidence e JOIN sources s ON s.id=e.source WHERE e.offset<0 OR substr(s.body,e.offset+1,length(e.quote))!=e.quote'):
                info['anomalies'].append({'code':'EVIDENCE_LOCATOR','evidence':row[0]})
            for row in c.execute("SELECT mission,raw_hash FROM receipts UNION SELECT mission,hash FROM deposits WHERE status='RECEIVED'"):
                path=engine.root/'staging'/(row['raw_hash']+'.zip')
                if not path.is_file():info['anomalies'].append({'code':'RETURN_NOT_STAGED','mission':row['mission']})
                elif sha(path.read_bytes())!=row['raw_hash']:info['anomalies'].append({'code':'RETURN_HASH','mission':row['mission']})
        info.update(audit_details(c,branch))
        info.update(diagnostics(engine,c,deep,branch))
        for b in info['branches']:b['admissibility']=info['stock_admissibility']['branches'][b['id']]
        if info['reference_observation']['library']['status'] in ('HASH_MISMATCH','UNAVAILABLE'):info['anomalies'].append({'code':'LIBRARY_MISSING_OR_ALTERED'})
        info['profile_status']={'status':'PARTIAL' if any(x['status']!='PRESENT' for k,x in info['reference_observation']['references'].items() if k in ('wiki','wikidata','direct','xml')) else 'OBSERVED_WITH_LIMITS','limits':{'section_sample':10,'deep_checks':'EXECUTED' if deep else 'N/D','external_wikidata_reader':'NOT_EXECUTED','memory':info['resource_observation']['memory_status'],'human_actions':'N/D','scientific_validation':'N/D','scope_notes':info['scope_notes']}}
        info['section_sample']=section_sample(engine,c,branch) if deep else {'status':'N/D','reason':'DEEP_AUDIT_ONLY','missions':[],'limit':10}
        info['performance']['timings']={'status':'OBSERVED' if any(o['elapsed_seconds'] is not None for o in info['operations']) else 'N/D','observed_operations':sum(o['elapsed_seconds'] is not None for o in info['operations']),'scope':'RECENT_1000_OPERATIONS_GLOBAL'}
        info['concepts']=[dict(r) for r in c.execute("SELECT f.branch,f.concept,c.label_fr,count(cf.claim) claims FROM facets f JOIN concepts c ON c.id=f.concept LEFT JOIN claim_facets cf ON cf.branch=f.branch AND cf.concept=f.concept WHERE (? IS NULL OR f.branch=?) GROUP BY f.branch,f.concept ORDER BY f.branch,f.concept",(branch,branch))]
    info['external_observation_utc']=utc()
    info['performance']['audit_elapsed_seconds']=round(time.perf_counter()-started,6)
    return info

def section_sample(engine,c,branch):
    # Only aggregated observations, never quote strings, raw corpora or private notes.
    from .quality import rendimento
    out=[]
    for r in c.execute("SELECT id,branch FROM missions WHERE kind='ENR' AND status IN ('IMPORTED','IMPORTED_WITH_RESERVES') AND (? IS NULL OR branch=?) ORDER BY created DESC,id LIMIT 10",(branch,branch)).fetchall():
        try:
            a=rendimento(engine,r['id'],connection=c);out.append({'mission':r['id'],'branch':r['branch'],'status':'OBSERVED','words':a['source_words'],'claims':a['distinct_claims'],'sources':len(a['sources']),**{k:sum(s[k] for s in a['sources']) for k in ('sections','sections_cited','sections_previously_cited','sections_cited_either','uncited_large_sections')}})
        except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError):out.append({'mission':r['id'],'branch':r['branch'],'status':'UNAVAILABLE','reason':'PACK_OR_SOURCE_NOT_RESOLVABLE'})
    return {'status':'OBSERVED' if any(x['status']=='OBSERVED' for x in out) else 'N/D','missions':out,'limit':10,'scope':'RECENT_IMPORTED_ENR','interpretation':'Observed citation locations, not proof of exhaustive reading'}

def audit_details(c,branch):
    params=(branch,branch)
    op=[]
    for row in c.execute('SELECT id,kind,status,created,result FROM operations ORDER BY created DESC LIMIT 1000'):
        d={k:row[k] for k in ('id','kind','status','created')};timing=loads(row['result']).get('timing',{}) if row['result'] else {}
        d.update({k:timing.get(k) for k in ('started_utc','finished_utc','elapsed_seconds')});op.append(d)
    # Unmeasured / interrupted operations retain null timing fields.
    cursors=[dict(r) for r in c.execute('SELECT branch,route,cursor,done FROM cursors WHERE (? IS NULL OR branch=?) ORDER BY branch,route LIMIT 20000',params)]
    windows=[]
    for row in c.execute("SELECT utc,detail FROM events WHERE kind='DISCOVERY_WINDOW' AND (? IS NULL OR json_extract(detail,'$.branch')=?) ORDER BY id DESC LIMIT 200",params):
        d=loads(row['detail']);mesh=d.get('mesh',{});windows.append({'utc':row['utc'],**{k:d.get(k) for k in ('branch','routes_examined','candidate_routes','complete','yielded','remaining_budget','elapsed_seconds','families')},'mesh':{k:mesh.get(k) for k in ('examined','routes','complete','units','yielded','edges','pages')}})
    # Source title/alias may occur in a route but not raw corpus or credentials.
    returns=[]
    # Include independent uploads, not only grouped ones. One row per ordinal,
    # or one row per independent file. Scope unknown is not silently attributed.
    for row in c.execute('''SELECT i.batch,i.ordinal,substr(d.hash,1,16) hash,d.mission,d.status,d.received,d.result
      FROM deposits d LEFT JOIN return_batch_items i ON i.hash=d.hash LEFT JOIN missions m ON m.id=d.mission
      WHERE (? IS NULL OR m.branch=?) ORDER BY d.received DESC,d.hash,i.batch,i.ordinal LIMIT 2000''',params):
        d=dict(row);v=loads(d.pop('result') or '{}').get('processing',{});d.update({k:v.get(k) for k in ('started_utc','finished_utc','elapsed_seconds','wait_seconds')});returns.append(d)
    exceptions=[dict(r) for r in c.execute("SELECT m.branch,i.mission,i.ordinal,i.code,coalesce(r.status,'OPEN') status FROM issues i JOIN missions m ON m.id=i.mission LEFT JOIN issue_resolution r ON r.mission=i.mission AND r.ordinal=i.ordinal WHERE (? IS NULL OR m.branch=?) ORDER BY i.mission,i.ordinal LIMIT 5000",params)]
    history=[]
    for row in c.execute('SELECT day,branch,method,report FROM maturity_history WHERE (? IS NULL OR branch=?) ORDER BY day DESC,branch LIMIT 1000',params):
        for axis,value in loads(row['report'])['axes'].items():history.append({'day':row['day'],'branch':row['branch'],'method':row['method'],'axis':axis,**{k:value.get(k) for k in ('numerator','denominator','value','status')}})
    from .quality import material_hash
    demos=[]
    for r in c.execute('SELECT branch,material_hash,payload,created FROM demos WHERE (? IS NULL OR branch=?)',params):
        d=loads(r['payload']);demos.append({'branch':r['branch'],'created':r['created'],'criteria':d['criteria'],'status':'OBSOLETE' if material_hash(c,r['branch'])!=r['material_hash'] else 'REVIEWED' if all(d['criteria'].values()) else 'INCOMPLETE'})
    targets=[]
    for r in c.execute("SELECT key,value FROM meta WHERE key LIKE 'objective:%'"):
        b=r['key'].split(':',1)[1]
        if branch is None or b==branch:
            d=loads(r['value']);targets.append({'branch':b,'claims_target':d.get('claims_target'),'covered_target':d.get('covered_target'),'automatic_stop':False})
    reuse={'sources_in_multiple_perspectives':c.execute('SELECT count(*) FROM (SELECT source FROM candidates WHERE source IS NOT NULL GROUP BY source HAVING count(DISTINCT branch)>1)').fetchone()[0],'explicit_refaceting':c.execute("SELECT count(*) FROM events WHERE kind='REUSE_FACET'").fetchone()[0],'complement_zero_gain':c.execute('SELECT count(*) FROM complement_attempts WHERE zero_gain>0').fetchone()[0]}
    return {'operations':op,'discovery':{'cursors':cursors,'scope':branch or 'ALL_88','budget_per_operation':800,'timings':'OBSERVED' if windows else 'N/D','recent_windows':windows,'windows_limit':200},'returns':returns,'exceptions':exceptions,'quality_history':history,'demo':demos,'targets':targets,'reuse':reuse,'detail_limits':{'cursors':20000,'operations':1000,'returns':2000,'exceptions':5000,'history_records':1000,'reuse_scope':'GLOBAL'},'privacy':'No raw corpus, issue payload, review notes or paths in default detailed tables'}

def audit_zip(engine,deep=False,branch=None):
    a=audit(engine,deep,branch);f=io.StringIO();w=csv.writer(f);w.writerow(['branch','title','concepts','covered','claims','stock','admissible_pending','admissible_selected','excluded_reserved','excluded_state','sources'])
    for b in a['branches']:w.writerow([b['id'],safe_csv(b['title']),b['concepts'],b['covered'],b['claims'],dumps(b['stock']),*[b['admissibility'][k] for k in ('admissible_pending','admissible_selected','excluded_reserved','excluded_state','sources')]])
    import html
    lines=['<!doctype html><meta charset=utf-8><title>SmartAudit V9</title><h1>SmartAudit V9</h1><table><tr><th>Perspective</th><th>Couverture</th><th>Assertions</th></tr>']
    lines += [f'<tr><td>{html.escape(b["title"])}</td><td>{b["covered"]}/{b["concepts"]}</td><td>{b["claims"]}</td></tr>' for b in a['branches']]
    files={'audit.json':dumps(a),'branches.csv':f.getvalue(),'report.html':''.join(lines)+'</table><pre>'+html.escape(dumps(a['anomalies']))+'</pre>'}
    for name in ('production','semantic','human_mesh','noise','performance','environment','discovery','demo','targets','reuse','section_sample','stock_admissibility','acquisition_metrics','resource_observation','reference_observation','profile_status'):files[name+'.json']=dumps(a[name])
    files['references.json']=dumps({**a['environment'],**a['reference_observation']});files['registry.json']=dumps({k:a[k] for k in ('counts','integrity','foreign_keys','anomalies','write_guard','depth')});files['health.json']=dumps({k:a[k] for k in ('integrity','foreign_keys','anomalies','write_guard','depth')})
    for name,fields in {'operations':['id','kind','status','created','started_utc','finished_utc','elapsed_seconds'],'returns':['batch','ordinal','hash','mission','status','received','started_utc','finished_utc','elapsed_seconds','wait_seconds'],'exceptions':['branch','mission','ordinal','code','status'],'quality_history':['day','branch','method','axis','numerator','denominator','value','status']}.items():
        buf=io.StringIO();writer=csv.DictWriter(buf,fieldnames=fields);writer.writeheader()
        for row in a[name]:writer.writerow({k:safe_csv(v) if isinstance(v,str) else v for k,v in row.items()})
        files[name+'.csv']=buf.getvalue()
    f2=io.StringIO();w2=csv.writer(f2);w2.writerow(['branch','concept','label','claims'])
    for r in a['concepts']:w2.writerow([r['branch'],r['concept'],safe_csv(r['label_fr']),r['claims']])
    files['concepts.csv']=f2.getvalue();files['summary.md']='# SmartAudit V9\n\nPérimètre : '+a['scope']+'\n\nAnomalies : '+str(len(a['anomalies']))+'\n\nLes mesures sont documentaires ; elles ne constituent pas une validation scientifique.\n'
    files['manifest.json']=dumps({'format':'encyk.v9.audit/1','generation_id':a['generation_id'],'scope':a['scope'],'depth':a['depth'],'utc':a['utc'],'version':a['version'],'schema':a['environment']['schema'],'sql_snapshot_utc':a['sql_snapshot_utc'],'external_observation_utc':a['external_observation_utc'],'profile_status':a['profile_status'],'files':{k:sha(v) for k,v in files.items()}});return pack(files)
def safe_csv(s):return "'"+s if str(s).lstrip().startswith(('=','+','-','@','\t','\r')) else s

def backup(engine,dest):
    p=Path(dest);p.mkdir(parents=True,exist_ok=False);db=p/'mesh.sqlite'
    with engine.connection(True) as src,closing(sqlite3.connect(db)) as dst:
        src.backup(dst)
        if dst.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Backup invalide')
        if dst.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Backup incohérent')
    import shutil,hashlib
    def digest(path):
        with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
    files={'mesh.sqlite':digest(db)}
    for folder in ('packs','staging','repairs','library','exports'):
        for src in (engine.root/folder).glob('*.zip'):
            target=p/folder/src.name;target.parent.mkdir(exist_ok=True);shutil.copy2(src,target);files[target.relative_to(p).as_posix()]=digest(target)
            if digest(src)!=files[target.relative_to(p).as_posix()]:raise ValueError('Artefact modifié pendant backup')
    atomic(p/'manifest.json',dumps({'format':'encyk.v9.backup/1','scope':'REGISTRY_AND_ZIP_ARTIFACTS','created':utc(),'files':files}).encode('utf8'));return str(p)

def explorer(engine,q='',branch=None,limit=100,after=None,kind=None):
    if type(limit) is not int or not 1<=limit<=500 or not isinstance(q,str) or len(q)>500:raise ValueError('Pagination ou recherche invalide')
    if kind not in (None,'PERSON','ENTITY','LOCAL'):raise ValueError('Type inconnu')
    with engine.connection(True) as c:
        c.execute('BEGIN')
        if branch:
            if not c.execute('SELECT 1 FROM branches WHERE id=?',(branch,)).fetchone():raise ValueError('Perspective inconnue')
            return {'branch':branch,'concepts':[dict(r) for r in c.execute('''SELECT c.id,c.label_fr,c.label_en,(SELECT count(*) FROM claim_facets cf WHERE cf.branch=f.branch AND cf.concept=f.concept) claims FROM facets f JOIN concepts c ON c.id=f.concept WHERE f.branch=? ORDER BY c.label_fr,c.id''',(branch,))]}
        # Literal text search, not a caller-controlled wildcard. Cursor ordered by stable opaque ID.
        esc=q.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')
        external='wikidata:'+q if re.fullmatch(r'Q[1-9][0-9]*',q) else q
        query="SELECT id,label,kind,external FROM nodes WHERE (label LIKE ? ESCAPE '\\' OR external=? OR id=? OR id IN (SELECT node FROM node_labels WHERE folded LIKE ? ESCAPE '\\')) AND (? IS NULL OR kind=?) AND id>? ORDER BY id LIMIT ?"
        folded=fold_label(q).replace('\\','\\\\').replace('%','\\%').replace('_','\\_')
        rows=[dict(r) for r in c.execute(query,('%'+esc+'%',external,q,'%'+folded+'%',kind,kind,after or '',limit+1))]
        for r in rows[:limit]:r['reference_labels']=[dict(x) for x in c.execute('SELECT language,label FROM node_labels WHERE node=? ORDER BY language,label',(r['id'],))]
        external_count=external_people_status(engine,c)
        return {'nodes':rows[:limit],'next_cursor':rows[limit-1]['id'] if len(rows)>limit else None,'mesh_people':c.execute("SELECT count(*) FROM nodes WHERE kind='PERSON'").fetchone()[0],'external_index_total':external_count['total'],'external_index_total_status':external_count['status']}

def person(engine,nid,limit=100,after=''):
    if type(limit) is not int or not 1<=limit<=500:raise ValueError('Pagination')
    with engine.connection(True) as c:
        c.execute('BEGIN');n=c.execute('SELECT * FROM nodes WHERE id=?',(nid,)).fetchone()
        if not n:raise ValueError('Identité inconnue')
        rows=c.execute("SELECT * FROM (SELECT * FROM claims WHERE subject=? AND id>? UNION SELECT * FROM claims WHERE json_extract(object,'$.type')='entity' AND json_extract(object,'$.value')=? AND id>?) ORDER BY id LIMIT ?",(nid,after,nid,after,limit+1)).fetchall();claims=[]
        for r in rows[:limit]:
            d=dict(r);d['object']=__import__('json').loads(d['object']);d['context']=__import__('json').loads(d['context']);d['direction']='OUTGOING' if r['subject']==nid else 'INCOMING';d['evidence']=[dict(x) for x in c.execute('SELECT e.*,s.title,s.page,s.revision FROM evidence e JOIN sources s ON s.id=e.source WHERE claim=? ORDER BY e.id LIMIT 20',(r['id'],))];d['evidence_count']=c.execute('SELECT count(*) FROM evidence WHERE claim=?',(r['id'],)).fetchone()[0];d['facets']=[list(x) for x in c.execute('SELECT branch,concept FROM claim_facets WHERE claim=? ORDER BY branch,concept',(r['id'],))];claims.append(d)
        return {'node':dict(n),'claims':claims,'next_cursor':claims[-1]['id'] if len(rows)>limit else None,'authority':'PRIVATE_DRAFT_ONLY'}

def proof(engine,eid):
    with engine.connection(True) as c:
        row=c.execute('SELECT e.*,s.title,s.page,s.revision,s.hash,s.body FROM evidence e JOIN sources s ON s.id=e.source WHERE e.id=?',(eid,)).fetchone()
        if not row:raise ValueError('Preuve inconnue')
        r=dict(row);body=r.pop('body');off=r['offset'];r['verified']=sha(body)==r['hash'] and off>=0 and body[off:off+len(r['quote'])]==r['quote'];r['excerpt']=body[max(0,off-250):off+len(r['quote'])+250];r['excerpt_start']=max(0,off-250);return r

def verify_backup(dest):
    from .codec import loads
    import hashlib
    p=Path(dest).resolve();m=loads((p/'manifest.json').read_bytes())
    if m.get('format')!='encyk.v9.backup/1' or 'mesh.sqlite' not in m['files']:raise ValueError('Manifeste sauvegarde invalide')
    for name,h in m['files'].items():
        f=(p/name).resolve()
        if not f.is_relative_to(p) or not f.is_file():raise ValueError('Artefact absent ou hors sauvegarde')
        with f.open('rb') as fd:
            if hashlib.file_digest(fd,'sha256').hexdigest()!=h:raise ValueError('Empreinte sauvegarde altérée: '+name)
    from .store import connect
    with closing(connect(p/'mesh.sqlite',True)) as c:
        if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or c.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Sauvegarde SQLite incohérente')
        generation=meta(c,'generation')
        for jid,h in c.execute("SELECT id,pack_hash FROM missions WHERE status IN ('READY','SENT')"):
            if m['files'].get('packs/'+jid+'.zip')!=h:raise ValueError('Pack sauvegardé absent ou altéré')
        for h, in c.execute("SELECT raw_hash FROM receipts UNION SELECT hash FROM deposits WHERE status='RECEIVED'"):
            if m['files'].get('staging/'+h+'.zip')!=h:raise ValueError('Retour sauvegardé absent ou altéré')
    return {'status':'VERIFIED','generation_id':generation,'files':len(m['files'])}
