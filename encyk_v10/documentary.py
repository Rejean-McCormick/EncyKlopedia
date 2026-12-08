"""Reuse V9's bounded ENR transport and exact citation validator; V10 has
its own private batches, never writes the V9 mission registry.
"""
from pathlib import Path
import re, json, uuid, shutil, sys
from contextlib import closing
from encyk_v9 import codec,sdk,validation
from .production import digest,load,write,safe,run_cmd,QID,assert_native,HUMAN_PROPS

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
    files={};scope=[];properties={};words=0;corpus_bytes=0;prepared=[];local_facts=[];compact_primary={}
    from .preparation import Resolver,prepare_source,VERSION as PREPARATION_VERSION
    from .workload import fits_next, TARGET_WORDS, UPPER_WORDS, CORPUS_BYTE_CAP, WINDOW_POLICY
    from encyk_v9.references import index_signature
    human_index_epoch=index_signature(c['index']);wiki_index_epoch=index_signature(c['wiki'])
    with closing(sa.ro(c['wiki'])) as wiki,closing(sa.db.connect(c['index'])) as wd:
        resolver=Resolver(wiki,wd)
        for t in r['topic_slugs']:
            g=load(batch/'candidate/topics'/t/'graph.json')
            for kp in g['properties']:
                pid=kp[1:];pr=wd.execute('SELECT wid,label_en,label_fr FROM entity WHERE id=?',(1_000_000_000+int(pid[1:]),)).fetchone()
                if pr and pr['wid']==pid:properties[pid]={'en':pr['label_en'],'fr':pr['label_fr']}
        # Existing property IDs plus independently attested structural vocabulary.
        # A label in Wikidata is not a promise of native projection support.
        from .semantic_stock import ARTERIES
        for pid in sorted(ARTERIES | set(HUMAN_PROPS) | {'P17','P276','P585','P580','P582','P571','P577','P112','P150','P131','P159','P17','P18','P373','P625'}):
            pr=wd.execute('SELECT wid,label_en,label_fr FROM entity WHERE id=?',(1_000_000_000+int(pid[1:]),)).fetchone()
            if pr and pr['wid']==pid:properties.setdefault(pid,{'en':pr['label_en'],'fr':pr['label_fr']})
        for item in picked:
            row=item['row'];raw=safe(batch,row['file']).read_bytes()
            if codec.sha(raw)!=row['body_sha256']:raise ValueError('Source hash mismatch')
            body=raw.decode('utf8');n=len(body.split())
            if not fits_next(len(scope),words,corpus_bytes,n,len(raw)):break
            words+=n;corpus_bytes+=len(raw)
            nodes,primary,resolution=resolver.source(body,row['page_id'],row['revision_id'],item['qids'])
            sid='wiki-en:'+str(row['page_id'])+':'+row['revision_id'];path='corpus/'+str(row['page_id'])+'-'+row['revision_id']+'.txt';files[path]=raw
            scope.append({'source_id':sid,'file':path,'sha256':row['body_sha256'],'nodes':nodes,'title':row['title'],'url':row['url'],'batch_document':row['file'],'language':'en'})
            compact_primary[sid]=primary
            desc,facts=prepare_source(scope[-1],body,primary if r['phase']=='FOUNDATION' else None,set(properties),[[r['phase'],batch_id]],resolution)
            # Preserve the exact page subject for navigation in every phase.
            # primary_qid remains restricted to the existing local-fact policy.
            desc['navigation_primary_qid']=primary if primary!='Q5' else None
            prepared.append(desc);local_facts.extend(facts)
        from .mission_support import human_context
        human=human_context(wd,rs,scope,root=root,index_epoch=human_index_epoch)
        human['index_signature']=human_index_epoch
    if index_signature(c['index'])!=human_index_epoch or index_signature(c['wiki'])!=wiki_index_epoch:raise ValueError('Index changed during ENR preparation')
    if not properties or not scope:raise ValueError('No attested property or source for mission')
    mid=mission_id or 'ENR-'+uuid.uuid4().hex
    if not re.fullmatch(r'ENR-[0-9a-f]{32}',mid):raise ValueError('Invalid mission ID')
    files['properties.json']=codec.dumps(properties)
    files['preparation.json']=codec.dumps({'format':PREPARATION_VERSION,'authority':'DERIVED_NAVIGATION_NOT_EVIDENCE','sources':prepared})
    files['local-facts.json']=codec.dumps({'format':'encyk.v10.local-facts/1','facts':local_facts})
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
    from encyk_v9 import enr_contract
    from .mission_support import add_sdk
    add_sdk(files)
    files['encyk_v9/enr_contract.py']=Path(enr_contract.__file__).read_bytes()
    from encyk_v9 import reading_view
    files['encyk_v9/reading_view.py']=Path(reading_view.__file__).read_bytes()
    from .semantic_stock import snapshot
    human['documentary_arteries']=snapshot(root,scope)
    labels={n['id']:n['label'] for s in scope for n in s['nodes']}
    extra=sorted({r[k] for group in (human.get('sources',{}),human['documentary_arteries']['sources']) for src in group.values() for r in src['relations'] for k in ('subject','object') if r[k] not in labels})
    with closing(sa.db.connect(c['index'])) as wd:
        for q in extra[:2000]:
            v=wd.execute('SELECT wid,label_en,label_fr FROM entity WHERE id=?',(int(q[1:]),)).fetchone()
            if v and v['wid']==q:labels[q]=v['label_en'] or v['label_fr'] or q
    if index_signature(c['index'])!=human_index_epoch:raise ValueError('Index changed during mesh preparation')
    human['labels']=labels;human['extra_labels_truncated']=len(extra)>2000
    from . import human_compact_context as compact_context
    if compact_context.enabled():
        human['compact_context']=compact_context.enr(root,scope,human_index_epoch,primary_by_source=compact_primary)
        compact_ids=sorted({r[k] for group in human['compact_context']['groups'].values() for r in group['relations'] for k in ('subject','object')} - set(labels))
        with closing(sa.db.connect(c['index'])) as wd:
            for q in compact_ids:
                v=wd.execute('SELECT wid,label_en,label_fr FROM entity WHERE id=?',(int(q[1:]),)).fetchone()
                if v and v['wid']==q:labels[q]=v['label_en'] or v['label_fr'] or q
        if index_signature(c['index'])!=human_index_epoch:raise ValueError('Index changed during compact context preparation')
    files['human_mesh.json']=codec.dumps(human)
    files['data.template.json']=codec.dumps(enr_contract.template(scope))
    files['LIRE_MOI.md']='''# ENR — Découvrir les connaissances

Parcours tous les articles par sections. Pour la première lecture, utilise la vue préparée du SDK (voir FORMAT_RETOUR.md) : les références et commentaires sont séparés, jamais supprimés. Consulte les annexes pertinentes; toute partie non traitée reste déclarée. Recherche les relations, événements, évolutions et contextes significatifs, au-delà du résumé. Extrais sans arbitrer les contradictions ni consulter le Web. Aucun quota.

Consulte preparation.json (sections, champs, liens QID résolus), human_mesh.json (artères) et properties.json (cadre). local-facts.json contient des faits explicites précompilés : ne les ressaisis pas, elles sont ajoutées mécaniquement. Préserve toute variante attestée. Le corpus original seul fait preuve; cite-le exactement. Distingue faits et propositions, sans simplifier les qualifications.

Remplis data.template.json selon FORMAT_RETOUR.md; le SDK traite les champs mécaniques. Déclare honnêtement les portions non traitées. Construis et valide le ZIP; transmets le fichier de retour.
'''
    if 'compact_context' in human:
        files['LIRE_MOI.md'] += '\nLe contexte compact est une aide de navigation partielle, jamais une preuve du corpus. Il ne change ni les QID autorises ni les faits a extraire; ne pas ignorer un fait du texte parce qu il existe dans cet index. Les qualifications et references completes ne sont pas reproduites.\n'
    files['FORMAT_RETOUR.md']='''# ENR — aide technique (à consulter au moment de construire le retour)

1. `manifest.json` : source_scope fournit les source_id, fichiers et QID permis par source; `properties.json` fournit les PID. Respecter leur sens exact. Le corpus est la seule preuve. Les aides éventuellement présentes (intellectual-context, mesh-definitions, discovery-context, followup, human_mesh) orientent la recherche sans étendre les identités autorisées. Les artères documentaires sont des candidats antérieurs, non des vérités qualifiées. Un PID attesté dans Wikidata ne garantit pas sa projection native.
2. Copier data.template.json vers data.json. Dans `facts`, chaque objet contient source_id, subject_id, predicate, object {type,value}, statement, context, quote. Types object : entity, text, boolean, number, date (YYYY, YYYY-MM ou YYYY-MM-DD). Context : {} uniquement si aucune qualification n'est requise. Si le sens est exact et les PID disponibles, exprimer les qualifications sous `context: {"qualifiers":[{"predicate":"P580","object":{"type":"date","value":"1990-01-01"}},{"predicate":"P582","object":{"type":"date","value":"1991-12-31"}}]}` (exemple de forme, jamais des données à recopier). Employer les PID selon leur sens, uniquement lorsque la citation les atteste. Les valeurs qualifiantes utilisent les mêmes types et identités autorisées que l'objet principal. Une date complète utilise YYYY-MM-DD, une année reste YYYY; ne jamais compléter une date, supprimer une unité, une incertitude ou un contexte pour réussir la projection. Un entier s'exprime avec type number et une valeur JSON entière. Si un contexte ne peut pas être exprimé exactement par les qualifiers, le garder intégralement dans context (time, places ou autres champs descriptifs), ou dans proposals si l'identité/le PID ne sont pas disponibles. Le projecteur peut différer ces cas sans perte. Citation exacte de 5–500 caractères. Le SDK calcule start_offset si la citation est unique; sinon préciser l'offset Unicode zéro-based. Il fournit facets depuis le manifeste si omis (une seule paire). Une identité, relation ou qualification non représentable reste dans proposals (source_id, statement, quote, contexte, réserve et offset si connu); aucune proposition n'est une assertion native.
Lecture préparée : `python -m encyk_v9.sdk read-prepared CHEMIN_DU_ZIP --source SOURCE_ID` fournit la vue principale, sans altérer le corpus. Chaque marqueur ⟦ENR-n⟧ renvoie à une référence ou un commentaire original. `python -m encyk_v9.sdk read-annex CHEMIN_DU_ZIP --source SOURCE_ID --annex-id n` fournit le texte exact et ses positions (omettre --annex-id pour toutes les annexes). Ne considérer aucune annexe comme dépourvue de connaissance par défaut. `python -m encyk_v9.sdk locate-prepared CHEMIN_DU_ZIP --source SOURCE_ID --quote CITATION` fournit le quote et start_offset originaux pour un extrait inchangé et unique (option --start pour l'offset dans la vue). Si une citation traverse un marqueur, lire le corpus original, jamais joindre artificiellement deux fragments. Les annexes gardent toute leur valeur documentaire. Une vue n'est pas une preuve ni une garantie de couverture.
Lecture ciblée facultative : `python -m encyk_v9.sdk read-span CHEMIN_DU_ZIP --source SOURCE_ID --start DEBUT --end FIN` lit exactement un intervalle Unicode de preparation.json, sans modifier le document. Les sections sont un repérage, pas une déclaration de couverture. Les faits locaux épinglés dans local-facts.json sont ajoutés automatiquement, sans supprimer les faits IA. Ne modifie pas ces fichiers; les citations et offsets restent ceux du corpus original.
3. `coverage` : objet indexé par source_id, déjà préparé. Remplacer chaque state null par processed (traité avec faits), incomplete (partiel), no_relevant_claim (aucun fait pertinent), ou blocked (obstacle); note explique la couverture et les réserves. Ne pas déclarer processed par simple présence d'un fait. Pas de quota. La couverture reste déclarative, jamais qualifiée automatiquement.
4. Après extraction du SDK, exécuter `python -m encyk_v9.sdk build CHEMIN_DU_ZIP --data data.json` puis `python -m encyk_v9.sdk validate CHEMIN_DU_ZIP --data IDENTIFIANT_RETURN.zip` avec les chemins réels. Le SDK fournit l'enveloppe, le nom et les contrôles de forme. Corriger les erreurs indiquées, ne jamais inventer une preuve. Livrer le ZIP validé. Le logiciel décide de la projection native; les candidats et réserves sont privés, sans admission ni publication.
'''
    m={'format':'encyk.v9.pack/1','kind':'ENR','generation_id':'v10-private-'+digest(batch/'receipt.json')[:32],'mission_id':mid,'producer':'EncyKlopedia V10','enr_input_contract':enr_contract.VERSION,'batch_id':batch_id,'batch_receipt_sha256':digest(batch/'receipt.json'),'facets':[[r['phase'],batch_id]],'source_scope':scope,'files':{k:codec.sha(v) for k,v in files.items()},'document_offset':offset,'next_offset':offset+len(scope),'source_words':words,'source_utf8_bytes':sum(len(files[s['file']]) for s in scope),'source_word_budget':{'target':TARGET_WORDS,'upper':UPPER_WORDS,'article_cap':limit,'oversized_single_source':len(scope)==1 and words>UPPER_WORDS,'policy':WINDOW_POLICY,'corpus_byte_cap':CORPUS_BYTE_CAP},'human_mesh_snapshot_sha256':codec.sha(files['human_mesh.json']),'human_mesh_generation_sha256':human['documentary_arteries']['generation_sha256'],'publication_authorized':False}
    from .workload import profile
    m['preparation']={'format':PREPARATION_VERSION,'sources':len(prepared),'local_facts':len(local_facts),'original_corpus_preserved':True,'wiki_index_signature':wiki_index_epoch}
    m['reading_view']={'format':reading_view.VERSION,'original_corpus_preserved':True,'mode':'SDK_ON_DEMAND','metrics':[{'source_id':s['source_id'],**reading_view.metrics(reading_view.reading(files[s['file']].decode('utf8')))} for s in scope]}
    m['workload']=profile(files,scope)
    if selection:m['selection_mission_id']=selection
    from .reference_library import pin
    m['reference_library']=pin(root)
    if campaign_sha256:m['campaign_sha256']=campaign_sha256
    from .posts import assert_available
    assert_available(root,rs,m)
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
    from encyk_v9 import enr_contract
    new_contract=enr_contract.enabled(m)
    if new_contract:
        data=enr_contract.normalize(m,data)
        data=enr_contract.merge_local_facts(m,files,data)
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
    if 'preparation' in m and not (pending/'input-return.bin').exists():codec.atomic(pending/'input-return.bin',raw)
    docs={};sources={};facetset={tuple(x) for x in m['facets']}
    for s in m['source_scope']:
        path=safe(batch,s['batch_document']);nodes={n['id'] for n in s['nodes']}
        if digest(path)!=s['sha256'] or codec.sha(files[s['file']])!=s['sha256']:raise ValueError('Pinned source changed')
        docs[s['source_id']]={'path':path,'qids':nodes,'sha256':s['sha256'],'url':s['url'],'language':s['language']};sources[s['source_id']]={'body':files[s['file']].decode('utf8'),'nodes':nodes}
    approved=[];issues=[]
    properties=set(codec.loads(files['properties.json']))
    for i,f in enumerate(data['facts']):
        try:
            values=enr_contract.validate_fact(f,sources,facetset,properties,manifest=m) if new_contract else validation.fact(f,sources,facetset)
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
    if 'preparation' in m:receipt['local_precompiled_facts']=m['preparation']['local_facts']
    write(pending/'receipt.json',receipt);dest.parent.mkdir(exist_ok=True);pending.rename(dest);print('DOCUMENTARY CANDIDATE:',dest);return receipt
