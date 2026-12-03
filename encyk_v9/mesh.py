"""Human-first reference expansion and evidence-backed navigation."""
from .codec import loads,sha,dumps
from .store import meta

def mission_context(c,scope):
    result={}
    for s in scope:
        people=[n for n in s['nodes'] if n['kind']=='PERSON'][:200];neighbors=[]
        for n in people:
            for r in c.execute("SELECT id,subject,predicate,object,context,statement FROM claims WHERE subject=? UNION SELECT id,subject,predicate,object,context,statement FROM claims WHERE json_extract(object,'$.type')='entity' AND json_extract(object,'$.value')=? LIMIT 24",(n['id'],n['id'])):
                d=dict(r);d['object']=loads(d['object']);d['context']=loads(d['context']);d['evidence']=[dict(x) for x in c.execute('SELECT source,offset,quote FROM evidence WHERE claim=? LIMIT 3',(r['id'],))];neighbors.append(d)
            if len(neighbors)>=200:break
        result[s['source_id']]={'state':'OBSERVED' if people else 'ABSENT','people':people,'prior_claims':neighbors[:200]}
    return {'authority':'REFERENCE_ONLY_NOT_SOURCE_EVIDENCE','sources':result}

def timeline(engine,node_id):
    with engine.connection(True) as c:
        return [dict(r) for r in c.execute("SELECT t.*,c.subject,c.predicate,c.statement FROM temporal t JOIN claims c ON c.id=t.claim WHERE c.subject=? OR (json_extract(c.object,'$.type')='entity' AND json_extract(c.object,'$.value')=?) ORDER BY t.start,t.claim",(node_id,node_id))]

def geography(engine,node_id):
    with engine.connection(True) as c:
        return [dict(r) for r in c.execute("SELECT s.*,n.label,c.statement FROM spatial s JOIN nodes n ON n.id=s.node JOIN claims c ON c.id=s.claim WHERE c.subject=? OR (json_extract(c.object,'$.type')='entity' AND json_extract(c.object,'$.value')=?) ORDER BY n.label,s.claim",(node_id,node_id))]

def full_reference(engine,qid):
    # Optional isolated interpreter uses the installed trusted random-access index.
    from .references import QID
    from pathlib import Path
    import subprocess,tempfile,gzip,hashlib,os
    if not QID.fullmatch(qid):raise ValueError('QID invalide')
    cfg=engine.config;dump=cfg.get('wikidata_dump',r'D:\EncyKlopedia\10_sources\wikidata\dumps\current\wikidata-20260922-all.json.bz2');idx=cfg.get('wikidata_locator',r'D:\EncyKlopedia\30_working\wikidata-fast\sha1-c5bfd59f16c6cdf906ead1190d99729108e961be\qid-locator.bin')
    interpreter=cfg.get('reader_python',['py','-3.13'] if os.name=='nt' else [])
    if not interpreter or not Path(dump).is_file() or not Path(idx).is_file():return {'qid':qid,'state':'UNAVAILABLE','reason':'Lecteur ou ressources brutes absents','complete':False}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);req=p/'request.json';out=p/'entity.jsonl.gz';req.write_text(dumps({'qids':[qid]}),encoding='utf8')
            subprocess.run([*interpreter,str(Path(__file__).parent/'reader'/'wikidata_reader_worker.py'),'--dump',dump,'--index',idx,'--request',str(req),'--out',str(out)],check=True,capture_output=True,timeout=90)
            m=loads(out.with_suffix(out.suffix+'.reader.json').read_bytes())
            if m.get('format')!='kristal.wikidata-indexed-reader/1.0' or m.get('requested')!=1 or m.get('source_modified') is not False or m.get('scan_entire_dump') is not False or Path(m['source_dump']).resolve()!=Path(dump).resolve() or Path(m['index_locator']).resolve()!=Path(idx).resolve() or sha(out.read_bytes())!=m['sha256']:raise ValueError('Manifeste notice invalide')
            with gzip.open(out,'rb') as f:raw=f.read(25_000_001)
            if len(raw)>25_000_000:raise ValueError('Notice hors limite')
            if not raw or m.get('found')!=1 or m.get('rejected') or m.get('unlocated_qids'):return {'qid':qid,'state':'UNAVAILABLE','reason':'Notice non localisée ou non vérifiée','complete':False}
            obj=loads(raw)
            if obj.get('id')!=qid:raise ValueError('Identité notice divergente')
            return {'qid':qid,'state':'OBSERVED','complete':True,'authority':'REFERENCE_ONLY','record':obj,'provenance':m}
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as e:return {'qid':qid,'state':'UNAVAILABLE','reason':str(e),'complete':False}
