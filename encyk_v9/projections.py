"""Private evidence-preserving exchange, deliberately not canonical admission."""
from pathlib import Path
from .store import meta,ro,utc
from .codec import dumps,loads,sha,pack,key,unpack
PARTNERS=('Kristal','Kristalizer','diK','SemantiK','Arketype','Spek','Konstellation','Koreograph','UCKK')
def export(engine,partner,branch,limit=1000,after=''):
    if partner not in PARTNERS or not 1<=limit<=10000:raise ValueError('Projection invalide')
    with engine.connection(True) as c:
        c.execute('BEGIN')
        if not c.execute('SELECT 1 FROM branches WHERE id=?',(branch,)).fetchone():raise ValueError('Perspective inconnue')
        ids0=[r[0] for r in c.execute('SELECT DISTINCT claim FROM claim_facets WHERE branch=? AND claim>? ORDER BY claim LIMIT ?',(branch,after,limit+1))];ids=ids0[:limit];total=c.execute('SELECT count(DISTINCT claim) FROM claim_facets WHERE branch=?',(branch,)).fetchone()[0];claims=[];nodes={};sources={}
        for cid in ids:
            a=dict(c.execute('SELECT * FROM claims WHERE id=?',(cid,)).fetchone());a['object']=loads(a['object']);a['context']=loads(a['context']);a['status']='DRAFT';a['facets']=[list(r) for r in c.execute('SELECT branch,concept FROM claim_facets WHERE claim=?',(cid,))];a['evidence']=[dict(r) for r in c.execute('SELECT * FROM evidence WHERE claim=?',(cid,))];a['occurrences']=[dict(r) for r in c.execute('SELECT mission,ordinal,evidence FROM occurrences WHERE claim=?',(cid,))]
            for ev in a['evidence']:sources[ev['source']]=dict(c.execute('SELECT id,page,revision,title,hash FROM sources WHERE id=?',(ev['source'],)).fetchone())
            for nid in [a['subject']]+([a['object']['value']] if a['object']['type']=='entity' else []):nodes[nid]=dict(c.execute('SELECT * FROM nodes WHERE id=?',(nid,)).fetchone())
            claims.append(a)
        data={'format':'encyk.v9.private-projection/1','partner_intent':partner,'generation_id':meta(c,'generation'),'scope':branch,'created':utc(),'next_cursor':ids[-1] if len(ids0)>limit else None,'total_candidates':total,'authority':'PRIVATE_DRAFT_ONLY','publication_authorized':False,'canonical_admissions':0,'claims':claims,'nodes':list(nodes.values()),'sources':list(sources.values())}
    files={'projection.json':dumps(data)}
    if partner=='Konstellation':
        native,schema=traceability(data)
        files['konstellation/navigation-projection.json']=dumps(native);files['konstellation/navigation-projection.schema.json']=schema
        files['konstellation/authority.json']=dumps({'authority':'PRIVATE_DRAFT_ONLY','generation_id':data['generation_id'],'scope':branch,'publication_authorized':False,'canonical_admissions':0,'schema_sha256':sha(schema),'note':'Projection dérivée; références internes V9, non identifiants canoniques; projection.json conserve les preuves et la lignée.'})
    files['manifest.json']=dumps({'format':'encyk.v9.private-projection/1','files':{k:sha(v) for k,v in files.items()}});return pack(files)

def traceability(data):
    # Exact pinned navigation-projection/1.0 schema, not an admission or renderer call.
    schema=unpack((Path(__file__).resolve().parent.parent/'references'/'bibliotheque_native.zip').read_bytes())['REFERENCES_NATIVES/Konstellation/contracts/navigation-projection.schema.json']
    nodes={};edges=[];sources={s['id']:s for s in data['sources']}
    for a in data['claims']:
        aid=a['id'];nodes[aid]={'id':aid,'type':'assertion','label':a['statement'],'kind':'assertion','assertionRef':aid,'status':'DRAFT'}
        for ev in a['evidence']:
            sid=ev['source'];s=sources[sid]
            nodes[sid]={'id':sid,'type':'source','label':s['title'],'kind':'source','sourceRef':sid,'status':'REFERENCE_ONLY'}
            edges.append({'id':ev['id'],'source':aid,'target':sid,'kind':'evidential','relationLabel':'preuve localisée','status':'DRAFT','sourceRefs':[sid],'evidenceRef':ev['id']})
    out={'schemaVersion':'1.0','projectionKind':'traceability','recipeId':'traceability','rendererId':'traceability','derived':True,'truncated':data['next_cursor'] is not None,'nextCursor':data['next_cursor'],'totalCandidates':data['total_candidates'],'explanation':{'reason':'Navigation dérivée assertion → source; preuve exacte dans projection.json, sans relation canonique inventée.','relationIds':[]},'nodes':list(nodes.values()),'edges':edges}
    return out,schema
def federation(paths):
    from contextlib import closing
    out=[];authorities=set()
    for p in paths:
        try:
            with closing(ro(p)) as c:
                gen=meta(c,'generation');schema=meta(c,'schema')
                if not gen or not schema or not schema.startswith('encyk.v9.registry/'):raise ValueError('Autorité inconnue')
                conflict=gen in authorities;authorities.add(gen);out.append({'path':str(p),'generation_id':gen,'schema':schema,'status':'CONFLICT' if conflict else 'READ_ONLY'})
        except Exception as e:out.append({'path':str(p),'status':'UNAVAILABLE','reason':str(e)})
    return {'islands':out,'selected_authority':None,'publication_authorized':False,'canonical_admissions':0}
