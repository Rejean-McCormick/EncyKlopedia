"""Reuse V9's bounded ENR transport and exact citation validator; V10 has
its own private batches, never writes the V9 mission registry.
"""
from pathlib import Path
import re, json, uuid, shutil, sys
from contextlib import closing
from encyk_v9 import codec,sdk,validation
from .production import digest,load,write,safe,run_cmd,QID,assert_native

def export(root,rs,c,sa,batch_id,offset,limit,selection=None,*,mission_id=None,campaign_sha256=None):
    r=next((r for r in rs if r['batch_id']==batch_id),None)
    if not r or not 1<=limit<=60 or offset<0:raise ValueError('Invalid batch or ENR window')
    batch=root/'batches'/batch_id;d=load(batch/'documentary-sources.json');pages={}
    for row in d['documents']:
        key=str(row['page_id'])+'-'+row['revision_id'];e=pages.setdefault(key,{'row':row,'qids':set()});e['qids'].add(row['qid'])
    # Preserve the order in the pinned manifest. One bounded source window per mission.
    if selection:
        from .document_selection import selected
        allowed=selected(root,rs,selection,batch_id)
        pages={k:v for k,v in pages.items() if 'wiki-en:'+str(v['row']['page_id'])+':'+str(v['row']['revision_id']) in allowed}
    picked=list(pages.values())[offset:offset+limit]
    if not picked:raise ValueError('No documentary source in window')
    files={};scope=[];properties={};words=0
    from encyk_v9.references import index_signature
    human_index_epoch=index_signature(c['index'])
    with closing(sa.ro(c['wiki'])) as wiki,closing(sa.db.connect(c['index'])) as wd:
        for t in r['topic_slugs']:
            g=load(batch/'candidate/topics'/t/'graph.json')
            for kp in g['properties']:
                pid=kp[1:];pr=wd.execute('SELECT wid,label_en,label_fr FROM entity WHERE id=?',(1_000_000_000+int(pid[1:]),)).fetchone()
                if pr and pr['wid']==pid:properties[pid]={'en':pr['label_en'],'fr':pr['label_fr']}
        for item in picked:
            row=item['row'];raw=safe(batch,row['file']).read_bytes()
            if codec.sha(raw)!=row['body_sha256']:raise ValueError('Source hash mismatch')
            body=raw.decode('utf8');n=len(body.split())
            if scope and (words>=70000 or words+n>80500):break
            if len(raw)>100*1024*1024:raise ValueError('Source exceeds ENR transport limit')
            words+=n
            # V9 link discovery rule: exact page/QID index, not similarity of labels.
            qids=set(item['qids']);titles=list(dict.fromkeys(t.strip().replace(' ','_') for t in re.findall(r'\[\[([^\[\]|#]+)',body) if ':' not in t))[:300]
            for t in titles:
                matches=wiki.execute('SELECT DISTINCT q.qid FROM wiki_pages p JOIN wiki_qid q ON q.page_id=p.page_id WHERE p.title=? AND p.ns=0 AND p.redirect=0 LIMIT 2',(t,)).fetchall()
                if len(matches)==1 and QID.fullmatch(matches[0][0]):qids.add(matches[0][0])
            nodes=[]
            for q in sorted(qids):
                v=wd.execute('SELECT wid,label_en,label_fr FROM entity WHERE id=?',(int(q[1:]),)).fetchone()
                if v and v['wid']==q:nodes.append({'id':q,'label':v['label_en'] or v['label_fr'] or q})
            sid='wiki-en:'+str(row['page_id'])+':'+row['revision_id'];path='corpus/'+str(row['page_id'])+'-'+row['revision_id']+'.txt';files[path]=raw
            scope.append({'source_id':sid,'file':path,'sha256':row['body_sha256'],'nodes':nodes,'title':row['title'],'url':row['url'],'batch_document':row['file'],'language':'en'})
        from .mission_support import human_context
        human=human_context(wd,rs,scope)
        human['index_signature']=human_index_epoch
    if index_signature(c['index'])!=human_index_epoch:raise ValueError('Index changed during ENR preparation')
    if not properties or not scope:raise ValueError('No attested property or source for mission')
    mid=mission_id or 'ENR-'+uuid.uuid4().hex
    if not re.fullmatch(r'ENR-[0-9a-f]{32}',mid):raise ValueError('Invalid mission ID')
    files['properties.json']=codec.dumps(properties)
    from .document_quality import prior_context
    context=prior_context(root,batch_id,scope,rs=rs)
    if context['sources']:files['prior_claims.json']=codec.dumps(context)
    definitions={p.stem:load(p) for p in sorted((batch/'mesh-definitions').glob('*.json'))}
    if definitions:files['mesh-definitions.json']=codec.dumps(definitions)
    if selection:
        # SEL context is a review aid only; it cannot extend ENR nodes or source scope.
        sm,sfiles=sdk.read_pack(root/'selections'/selection/'mission.zip')
        if sm.get('mission_id')!=selection or sm.get('batch_receipt_sha256')!=digest(batch/'receipt.json'):raise ValueError('Selection context mismatch')
        ids={x['source_id'] for x in scope}
        if 'discovery-context.json' in sfiles:
            ctx=codec.loads(sfiles['discovery-context.json']);ctx['matched']={k:v for k,v in ctx['matched'].items() if k in ids}
            files['discovery-context.json']=codec.dumps(ctx)
        if 'intellectual-context.json' in sfiles:
            ctx=codec.loads(sfiles['intellectual-context.json']);ctx['sources']=[x for x in ctx['sources'] if x['source_id'] in ids]
            files['intellectual-context.json']=codec.dumps(ctx)
        if 'followup.json' in sfiles:
            ctx=codec.loads(sfiles['followup.json']);files['followup.json']=codec.dumps({k:v for k,v in ctx.items() if k in ids})
    files['LIRE_MOI.md']='''# Mission documentaire V10 (privée)
Consulter intellectual-context.json lorsqu’il est fourni : approfondir les dimensions explicitement signalées, sans inventer de preuve ni limiter les découvertes pertinentes. Consulter discovery-context.json et followup.json lorsqu’ils sont fournis : pistes de découverte non attestées et réserves à traiter; ils ne modifient ni le corpus, ni les identités autorisées. Consulter prior_claims.json lorsqu'il est fourni : ce sont des candidats déjà extraits, pas des vérités qualifiées. Éviter les répétitions inutiles et rechercher les compléments. Consulter mesh-definitions.json lorsqu'il est fourni : respecter les périmètres et dimensions propres aux dossiers sans limiter arbitrairement les découvertes. Lire les textes exacts. Extraire des faits pertinents et précis, sans inventer d'identité ni de preuve. Utiliser le format ENR V9 (SDK natif). Les identités sujet/objet entity doivent être des QID autorisés pour la source; les prédicats doivent être des PID de properties.json utilisés dans leur sens exact. Si une connaissance nécessite un autre prédicat, une identité incertaine ou des qualifications non représentables, la décrire dans les propositions avec son contexte et signaler la réserve, ne pas la simplifier. Utiliser une citation exacte de 5–500 caractères, offset Unicode zéro-based dans le texte. Pour chaque fait: source_id, subject_id, predicate, object {type,value}, statement, context, facets (une paire de manifest.facets), quote, start_offset. Bilan par source dans coverage. Retourner return.json avec format encyk.v9.return/1, generation_id, mission_id, manifest_sha256, kind ENR, canonical_admissions 0, publication_authorized false, facts, coverage. Aucun fait ne sera automatiquement admis ni publié. La projection v11 actuelle est conservatrice: seuls entity, texte et booléen sans contexte additionnel sont intégrables; le reste est conservé en réserve. Les affirmations sont des candidats documentaires, non une qualification intellectuelle.
'''
    from .mission_support import add_sdk
    add_sdk(files)
    files['human_mesh.json']=codec.dumps(human)
    files['LIRE_MOI.md']+='\nConsulter human_mesh.json comme contexte de référence uniquement, jamais comme preuve ni extension des identités autorisées. SDK autonome après extraction : python -m encyk_v9.sdk build mission.zip --data data.json (inspect, validate, read, locate également disponibles).\n'
    m={'format':'encyk.v9.pack/1','kind':'ENR','generation_id':'v10-private-'+digest(batch/'receipt.json')[:32],'mission_id':mid,'producer':'EncyKlopedia V10','batch_id':batch_id,'batch_receipt_sha256':digest(batch/'receipt.json'),'facets':[[r['phase'],batch_id]],'source_scope':scope,'files':{k:codec.sha(v) for k,v in files.items()},'document_offset':offset,'next_offset':offset+len(scope),'source_words':words,'publication_authorized':False}
    if selection:m['selection_mission_id']=selection
    from .reference_library import pin
    m['reference_library']=pin(root)
    if campaign_sha256:m['campaign_sha256']=campaign_sha256
    m['manifest_sha256']=codec.sha(codec.dumps(m));files['manifest.json']=codec.dumps(m)
    raw=codec.pack(files);codec.unpack(raw);dest=root/'missions'/mid;dest.mkdir(parents=True,exist_ok=True)
    if (dest/'mission.zip').exists():raise ValueError('ENR mission already exists')
    codec.atomic(dest/'mission.zip',raw);sdk.read_pack(dest/'mission.zip');print('MISSION:',dest/'mission.zip',flush=True);return dest/'mission.zip'

def ingest(root,rs,c,sa,kt,mission,returned):
    m,files=sdk.read_pack(mission);mid=m.get('mission_id','')
    if not re.fullmatch(r'ENR-[0-9a-f]{32}',mid) or Path(mission).resolve()!=(root/'missions'/mid/'mission.zip').resolve():raise ValueError('Use original collection mission ZIP')
    batch=root/'batches'/m['batch_id']
    if not any(r['batch_id']==m['batch_id'] for r in rs) or digest(batch/'receipt.json')!=m['batch_receipt_sha256']:raise ValueError('Source batch changed')
    if Path(returned).stat().st_size>128*1024*1024:raise ValueError('Return exceeds native transport limit')
    raw=Path(returned).read_bytes()
    if Path(returned).suffix.lower()=='.zip':
        bundle=codec.unpack(raw)
        if set(bundle)!={'return.json'}:raise ValueError('Native ENR return.json only expected')
        data=codec.loads(bundle['return.json'])
    else:data=codec.loads(raw)
    if data.get('format')!='encyk.v9.return/1' or any(data.get(k)!=m[k] for k in ('mission_id','generation_id','manifest_sha256','kind')) or type(data.get('canonical_admissions')) is not int or data['canonical_admissions']!=0 or data.get('publication_authorized') is not False:raise ValueError('ENR envelope mismatch')
    if not isinstance(data.get('facts'),list) or not isinstance(data.get('coverage'),dict):raise ValueError('Missing facts/coverage')
    dest=root/'documentary-candidates'/mid;pending=root/'documentary-pending'/mid;pending.mkdir(parents=True,exist_ok=True)
    ret=pending/'return.json';logical=codec.sha(codec.dumps(data))
    if dest.exists():
        old=load(dest/'receipt.json')
        if old['return_logical_sha256']!=logical:raise ValueError('Conflicting return for completed mission')
        for name,h in old['files'].items():
            if digest(safe(dest,name))!=h:raise ValueError('Completed documentary candidate changed')
        print('Documentary result already built:',dest);return old
    if ret.exists() and codec.sha(codec.dumps(load(ret)))!=logical:raise ValueError('Conflicting pending return; use separate mission')
    if not ret.exists():write(ret,data)
    docs={};sources={};facetset={tuple(x) for x in m['facets']}
    for s in m['source_scope']:
        path=safe(batch,s['batch_document']);nodes={n['id'] for n in s['nodes']}
        if digest(path)!=s['sha256'] or codec.sha(files[s['file']])!=s['sha256']:raise ValueError('Pinned source changed')
        docs[s['source_id']]={'path':path,'qids':nodes,'sha256':s['sha256'],'url':s['url'],'language':s['language']};sources[s['source_id']]={'body':files[s['file']].decode('utf8'),'nodes':nodes}
    approved=[];issues=[]
    for i,f in enumerate(data['facts']):
        try:
            values=validation.fact(f,sources,facetset)
            # Native V9 may repair a unique exact offset; record it explicitly.
            if values[-1]:approved.append({**f,'start_offset':values[-2],'original_start_offset':f.get('start_offset')})
            else:approved.append(f)
        except (ValueError,TypeError,KeyError,OverflowError) as e:issues.append({'ordinal':i,'reason':str(e),'proposal':f})
    accepted={f['source_id'] for f in approved};bad=set()
    for issue in issues:
        f=issue['proposal'];sid=f.get('source_id') if isinstance(f,dict) else None
        if isinstance(sid,str) and sid in sources:bad.add(sid)
        else:bad.update(sources)
    coverage={}
    for sid in sorted(set(data['coverage'])-set(sources)):
        issues.append({'reason':'Coverage outside mission scope','proposal':{'source_id':sid}});bad.update(sources)
    for sid in sources:
        obj=data['coverage'].get(sid,{});state=obj.get('state') if isinstance(obj,dict) else None
        if state not in ('processed','incomplete','no_relevant_claim','blocked'):state='not_declared'
        if (state=='processed' and sid not in accepted) or (state=='no_relevant_claim' and sid in accepted):
            issues.append({'reason':'Contradictory coverage declaration','proposal':{'source_id':sid}});state='incomplete'
        if sid in bad:state='incomplete'
        coverage[sid]={'state':state,'note':str(obj.get('note','')) if isinstance(obj,dict) else ''}
    write(pending/'coverage.json',coverage);write(pending/'enr-issues.json',issues)
    from kristalizer import documentary as kd
    candidate=pending/'candidate'
    if candidate.exists():candidate.rename(pending/('previous-'+uuid.uuid4().hex))
    report=kd.project(candidate,'enr-'+mid[4:],'Documentary acquisition '+m['batch_id'],docs,approved,set(codec.loads(files['properties.json'])),c['arketype'],c['kit'],c['framework'])
    cases=[{'id':mid,**{k:'candidate/'+k+'.json' for k in ('registry','graph','crosswalk','catalog')},'locales':['fr','en']}];write(pending/'native-cases.json',cases)
    nr=pending/'native-report.json'
    if nr.exists():nr.rename(pending/('native-report-'+uuid.uuid4().hex+'.json'))
    run_cmd([sys.executable,'-B',Path(c['framework'])/'tools/v11/qualify_batch_local.py',pending/'native-cases.json','--output',nr])
    assert_native(nr,{mid})
    receipt={'mission_id':mid,'batch_id':m['batch_id'],'return_logical_sha256':logical,'assertions':report['assertions'],'coverage_status':'DECLARED_NOT_QUALIFIED','deferred':report['deferred']+len(issues),'native_checks':'PASS','publication_authorized':False,'independent_qualification':'NOT_ESTABLISHED','files':{p.relative_to(pending).as_posix():digest(p) for p in pending.rglob('*') if p.is_file() and p.name!='receipt.json' and not any(x.startswith('previous-') for x in p.relative_to(pending).parts)}}
    write(pending/'receipt.json',receipt);dest.parent.mkdir(exist_ok=True);pending.rename(dest);print('DOCUMENTARY CANDIDATE:',dest);return receipt
