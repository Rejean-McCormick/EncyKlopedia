"""EncyKlopedia editorial dossier registry, not a native Kristal schema.
The pinned UNESCO catalogue is authoritative for documentary references only.
"""
from __future__ import annotations
import collections, json, re, shutil, uuid
from pathlib import Path
from .production import digest, load, write, QID

BASE=Path(__file__).resolve().parents[1]
CONCEPT=re.compile(r'concept[0-9]+\Z')

def cid(value):
    if not isinstance(value,str) or not CONCEPT.fullmatch(value):
        raise ValueError('Invalid UNESCO concept ID')
    return value

def init(root, catalogue=None, sciences=None):
    catalogue=Path(catalogue or BASE/'references/catalogue.json')
    sciences=Path(sciences or BASE/'encyk_v10/sciences-extension.json')
    hashes={'catalogue_sha256':digest(catalogue),'sciences_sha256':digest(sciences)}
    target=root/'mesh'
    if target.exists():
        m=load(target/'manifest.json')
        if any(m[k]!=v for k,v in hashes.items()):raise ValueError('MESH reference changed; explicit migration required')
        for k,h in m['dossiers'].items():
            if digest(target/'dossiers'/cid(k)/'reference.json')!=h:raise ValueError('MESH reference modified: '+k)
        return status(root)
    cat=load(catalogue); branches={b['branch_id']:b for b in cat['branches']}; concepts={cid(c['concept_id']):c for c in cat['concepts']}
    if len(branches)!=88 or len(concepts)!=4500 or len(cat['concepts'])!=4500:raise ValueError('Unexpected UNESCO baseline')
    groups=collections.defaultdict(set);aliases=collections.defaultdict(list);maps=collections.defaultdict(list);prior=collections.defaultdict(list)
    for row in cat['memberships']:
        if row['branch_id'] not in branches or row['concept_id'] not in concepts:raise ValueError('Invalid membership')
        groups[row['concept_id']].add(row['branch_id'])
    for row in cat['aliases']:
        if row['concept_id'] not in concepts:raise ValueError('Invalid alias')
        aliases[row['concept_id']].append(row)
    for row in cat['mappings']:
        if row['concept_id'] not in concepts or not QID.fullmatch(row['qid']):raise ValueError('Invalid mapping')
        maps[row['concept_id']].append(row)
    for t in load(sciences)['topics']:
        for e in t.get('seed_evidence',[]):
            if e.get('concept') in concepts:prior[e['concept']].append({'topic_slug':t['slug'],'seed_evidence':e,'archetype_id':t['archetype_id'],'status':'HISTORICAL_CANDIDATE_NOT_ASSIGNED'})
    pending=root/('.mesh-init-'+uuid.uuid4().hex);pending.mkdir(parents=True)
    try:
        manifest={'format':'encyk.v10.mesh-registry/1','publication_authorized':False,**hashes,'branches':branches,'dossiers':{}}
        for k,c in sorted(concepts.items()):
            if not groups[k]:raise ValueError('No branch: '+k)
            rel={field:json.loads(c[field+'_json']) for field in ('broader','related')}
            d={'format':'encyk.v10.mesh-reference/1','dossier_id':k,'documentary_reference':{a:b for a,b in c.items() if not a.endswith('_json')},'branches':sorted(groups[k]),'aliases':aliases[k],'mapping_candidates':maps[k],'documentary_relations':rel,'historical_plan_references':prior[k],'state':'REFERENCED','native_identity':None,'archetype_id':None}
            p=pending/'dossiers'/k/'reference.json';write(p,d);manifest['dossiers'][k]=digest(p)
        write(pending/'manifest.json',manifest);pending.rename(target)
    except BaseException:
        shutil.rmtree(pending,ignore_errors=True);raise
    return status(root)

def reference(root,key,manifest=None):
    key=cid(key);m=manifest if manifest is not None else load(root/'mesh/manifest.json');p=root/'mesh/dossiers'/key/'reference.json'
    if digest(p)!=m['dossiers'][key]:raise ValueError('MESH reference changed')
    return load(p)

def definition(root,key,manifest=None):
    reference(root,key,manifest);folder=root/'mesh/dossiers'/key;head=load(folder/'head.json')
    if not re.fullmatch('[0-9a-f]{64}',head['sha256']):raise ValueError('Invalid definition hash')
    p=folder/'definitions'/(head['sha256']+'.json')
    if digest(p)!=head['sha256']:raise ValueError('Definition hash mismatch')
    d=load(p)
    if d['dossier_id']!=key or d['reference_sha256']!=digest(folder/'reference.json'):raise ValueError('Definition dossier/reference mismatch')
    return d,head['sha256']

def validate_definition(root,key,d):
    reference(root,key);d=dict(d);folder=root/'mesh/dossiers'/key
    if d.get('dossier_id')!=key:raise ValueError('Definition dossier mismatch')
    for k in ('intent','nature','scope'):
        if not isinstance(d.get(k),str) or not d[k].strip():raise ValueError('Missing definition field: '+k)
    if not isinstance(d.get('dimensions'),list) or not d['dimensions'] or any(not isinstance(x,str) or not x.strip() for x in d['dimensions']):raise ValueError('Missing intellectual dimensions')
    t=d.get('topic',{});seeds=t.get('seeds',[]);review=d.get('review_status')
    if t.get('slug')!='unesco-'+key or t.get('source_strategy')!='wikidata':raise ValueError('Invalid topic slug or strategy')
    if not isinstance(seeds,list) or any(not isinstance(q,str) or not QID.fullmatch(q) for q in seeds) or len(seeds)!=len(set(seeds)):raise ValueError('Invalid QID seeds')
    if not isinstance(d.get('seed_evidence'),dict) or any(not isinstance(d['seed_evidence'].get(q),str) or not d['seed_evidence'][q].strip() for q in seeds):raise ValueError('Document evidence for each seed')
    if review not in ('REVIEWED_SCOPE_ONLY','REVIEWED_FOR_PRIVATE_ACQUISITION'):raise ValueError('Explicit review status required')
    if review=='REVIEWED_FOR_PRIVATE_ACQUISITION':
        for k in ('archetype_justification','archetype_reference'):
            if not isinstance(d.get(k),str) or not d[k].strip():raise ValueError('Missing definition field: '+k)
        if not isinstance(t.get('archetype_id'),str) or not re.fullmatch(r'ARK-[0-9]+',t['archetype_id']) or not seeds:raise ValueError('Arketype and evidenced seeds required for acquisition')
        if type(t.get('max_entities')) is not int or not len(seeds)<=t['max_entities']<=100000:raise ValueError('Invalid acquisition budget')
    else:
        if not isinstance(d.get('acquisition_reserve'),str) or not d['acquisition_reserve'].strip():raise ValueError('Explain the unresolved acquisition prerequisites')
    if not isinstance(t.get('title'),str) or not t['title'].strip():raise ValueError('Missing topic title')
    if d.get('archetype_evidence') is not None:
        from . import definition_readiness, reference_library
        pin=d['archetype_evidence']
        if not isinstance(pin,dict) or not isinstance(pin.get('library_sha256'),str):raise ValueError('Invalid Arketype evidence pin')
        _,fs,lm=reference_library.current(root,pin['library_sha256'])
        if definition_readiness.inspect(d,(fs,lm))!='EXACT_REFERENCE_CITATION_VERIFIED':raise ValueError('Arketype citation could not be verified')
    d['format']='encyk.v10.mesh-definition/1';d['reference_sha256']=digest(folder/'reference.json');d['publication_authorized']=False
    return d

def store_definition(root,key,d):
    folder=root/'mesh/dossiers'/key
    tmp=folder/('definition-'+uuid.uuid4().hex+'.tmp');write(tmp,d);h=digest(tmp);dest=folder/'definitions'/(h+'.json');dest.parent.mkdir(exist_ok=True)
    if dest.exists():
        if digest(dest)!=h:raise ValueError('Historical definition changed')
        tmp.unlink()
    else:tmp.rename(dest)
    write(folder/'head.json',{'sha256':h});return {'dossier_id':key,'definition_sha256':h,'status':'SCOPE_DEFINED_ACQUISITION_BLOCKED' if d['review_status']=='REVIEWED_SCOPE_ONLY' else 'DEFINED_NOT_NATIVE_QUALIFIED'}

def save_definition(root,key,source):
    return store_definition(root,key,validate_definition(root,key,load(source)))

def plan(root,keys):
    topics=[];pins={}
    for key in dict.fromkeys(keys):
        d,h=definition(root,key)
        if d['review_status']!='REVIEWED_FOR_PRIVATE_ACQUISITION':raise ValueError('Dossier not ready for Wikidata acquisition: '+key)
        pins[key]=h;t=dict(d['topic']);t['source_evidence']={**t.get('source_evidence',{}),'encyk_dossier_id':key,'encyk_definition_sha256':h};topics.append(t)
    if not topics:raise ValueError('No dossiers selected')
    return {'format':'kristalizer.wikidata-topics/1.0','locales':['fr','en'],'topics':topics},pins

def status(root):
    m=load(root/'mesh/manifest.json');counts=collections.Counter();bybranch=collections.Counter();defined=[]
    for k in m['dossiers']:
        r=reference(root,k,m);counts['referenced']+=1;counts['with_mapping_candidates' if r['mapping_candidates'] else 'without_mapping_candidates']+=1
        bybranch.update(r['branches'])
        if (root/'mesh/dossiers'/k/'head.json').exists():
            d,_=definition(root,k,m);defined.append(k);counts['ready_for_acquisition' if d['review_status']=='REVIEWED_FOR_PRIVATE_ACQUISITION' else 'scope_only']+=1
    for k in ('with_mapping_candidates','without_mapping_candidates','ready_for_acquisition','scope_only'):counts.setdefault(k,0)
    return {'domains':len({k.split('.')[1][2:] for k in m['branches']}),'branches':len(m['branches']),**counts,'defined':len(defined),'defined_ids':defined,'branch_counts':dict(bybranch),'publication_authorized':False}


def draft(root,key,manifest=None):
    r=reference(root,key,manifest);ref=r['documentary_reference'];qs=sorted({m['qid'] for m in r['mapping_candidates']},key=lambda q:int(q[1:]))
    return {'dossier_id':key,'review_status':'DRAFT','intent':'','nature':'','scope':'','dimensions':[],'archetype_reference':'','archetype_justification':'','seed_evidence':{},'candidate_qids_not_approved':qs,'historical_plan_references':r['historical_plan_references'],'topic':{'slug':'unesco-'+key,'title':ref['label_en'] or ref['label_fr'],'source_strategy':'wikidata','archetype_id':None,'seeds':[],'routes':[],'max_entities':None},'publication_authorized':False}


def work(root,branch,limit=30,stage='new',discovery_campaign=None,*,eligible=None):
    if type(limit) is not int or not 1<=limit<=100 or stage not in ('new','resolve'):raise ValueError('Invalid work limit or stage')
    m=load(root/'mesh/manifest.json')
    if branch not in m['branches']:raise ValueError('Unknown branch')
    rows=[]
    for k in m['dossiers']:
        if eligible is not None and k not in eligible:continue
        r=reference(root,k,m)
        if branch not in r['branches']:continue
        present=(root/'mesh/dossiers'/k/'head.json').exists()
        if stage=='new' and not present:rows.append({'reference':r,'definition':draft(root,k,m),'base_definition_sha256':None})
        elif stage=='resolve' and present:
            d,h=definition(root,k,m)
            if d['review_status']=='REVIEWED_SCOPE_ONLY':rows.append({'reference':r,'definition':d,'base_definition_sha256':h})
        if rows:
            if len(rows)>=limit:break
    # Give the reviewer actual neighboring documentary labels, without
    # interpreting UNESCO broader/related links as native semantic relations.
    for row in rows:
        rel=row['reference']['documentary_relations'];context={}
        for kind,keys in rel.items():
            context[kind]=[{'concept_id':k,'labels':{lang:neighbor['documentary_reference'].get('label_'+lang) for lang in ('fr','en')},'branches':neighbor['branches']} for k in keys[:30] if k in m['dossiers'] for neighbor in [reference(root,k,m)]]
        row['documentary_context']=context
        row['context_limits']={'max_per_relation':30,'authority':'UNESCO_DOCUMENTARY_RELATIONS_NOT_NATIVE_ASSERTIONS'}
        if discovery_campaign:
            from .branch_discovery import dossier_report
            report=dossier_report(root,discovery_campaign,row['definition']['dossier_id'],30)
            if report['stale']:raise ValueError('Stale discovery context for definition')
            row['discovery_context']=report
    science_path=BASE/'encyk_v10/sciences-extension.json'
    if digest(science_path)!=m['sciences_sha256']:raise ValueError('Historical science plan changed')
    slugs={x['topic_slug'] for row in rows for x in row['reference']['historical_plan_references']}
    historical=[t for t in load(science_path)['topics'] if t['slug'] in slugs]
    from .reference_library import pin
    packet={'reference_library':pin(root),'historical_science_topics':historical,'format':'encyk.v10.mesh-work/1','branch':m['branches'][branch],'catalogue_sha256':m['catalogue_sha256'],'items':rows,'stage':stage,'instructions':'Review scope, intellectual nature, dimensions, actual Arketype catalogue and seed evidence. Return a JSON array. Use REVIEWED_SCOPE_ONLY and acquisition_reserve for unresolved acquisition prerequisites; never invent IDs. When citing an actual pinned Arketype reference, optionally include archetype_evidence with library_sha256, path, sha256 and exact quote containing the selected ARK ID. This is a documentary check, not model validation. No native qualification or publication.'}
    from . import human_compact_context as compact_context
    if compact_context.enabled():
        packet['human_compact_context']=compact_context.mesh(root,rows)
        packet['instructions']+=' Human compact context is partial navigation only, not seed evidence or native identity approval. Do not promote mapping candidates automatically.'
    return packet


def import_definitions(root,source,work_packet=None):
    rows=load(source)
    # Optional strict optimistic concurrency for AI returns. Legacy explicit
    # import remains supported, but the caller can require a pinned work packet.
    bases=None
    if work_packet is not None:
        packet=load(work_packet);m=load(root/'mesh/manifest.json')
        if packet.get('format')!='encyk.v10.mesh-work/1' or packet.get('catalogue_sha256')!=m['catalogue_sha256']:
            raise ValueError('Work packet belongs to another catalogue')
        bases={}
        for item in packet['items']:
            k=cid(item['definition']['dossier_id'])
            if k in bases or item['reference']!=reference(root,k,m):raise ValueError('Invalid work packet reference')
            bases[k]=item.get('base_definition_sha256')

    if not isinstance(rows,list) or not 1<=len(rows)<=100:raise ValueError('Expected a list of 1..100 definitions')
    checked=[];seen=set()
    # All content checked before first write; each individual revision is idempotent.
    for d in rows:
        if not isinstance(d,dict):raise ValueError('Invalid definition')
        k=cid(d.get('dossier_id'))
        if k in seen:raise ValueError('Duplicate dossier in import')
        seen.add(k);validated=validate_definition(root,k,d)
        if bases is not None:
            if k not in bases:raise ValueError('Dossier not in work packet: '+k)
            head=root/'mesh/dossiers'/k/'head.json'
            current,h=definition(root,k) if head.exists() else (None,None)
            if h!=bases[k] and current!=validated:raise ValueError('Stale definition return: '+k)
        checked.append((k,validated))
    return {'results':[store_definition(root,k,d) for k,d in checked],'publication_authorized':False}
