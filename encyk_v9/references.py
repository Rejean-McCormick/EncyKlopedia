"""Read-only indexed adapters. No V8 engine dependency."""
import re, json, time, unicodedata, sqlite3, xml.etree.ElementTree as ET
from contextlib import ExitStack,closing
from pathlib import Path
from .store import ro,tx,node,candidate,event,meta,setmeta,source
from .codec import dumps,sha,loads
DEFAULTS={'wiki':r'D:\EncyKlopedia\80_search_indexes\mediatheque-references\wikipedia_en.sqlite','wikidata':r'D:\EncyKlopedia\30_working\wikidata\wikidata.compact.sqlite','xml':r'D:\EncyKlopedia\30_working\wikipedia_en_uncompressed\enwiki-latest-pages-articles-multistream.xml','direct':r'D:\EncyKlopedia\80_search_indexes\mediatheque-references\wikipedia_en_direct_pages_v21.sqlite'}
QID=re.compile(r'Q[1-9][0-9]*\Z')
def fold_label(value):
    return ''.join(x for x in unicodedata.normalize('NFKD',value.casefold()) if not unicodedata.combining(x))

def index_signature(path):
    p=Path(path).resolve(strict=True);s=p.stat()
    return sha(dumps([str(p),s.st_size,s.st_mtime_ns]))

def count_external_people(engine):
    """Explicit measurement, never on a UI poll. Count verified P31=Q5 subjects, not Mesh nodes."""
    path=engine.config['wikidata'];signature=index_signature(path);started=time.perf_counter()
    with closing(ro(path)) as wd:
        info=dict(wd.execute('SELECT key,value FROM meta'))
        if str(info.get('complete')).lower() not in ('1','true'):raise ValueError('Index Wikidata incomplet')
        sql='SELECT count(DISTINCT subject_id) FROM entity_edge WHERE target_id=5 AND property_id=31'
        plan=[str(r[3]) for r in wd.execute('EXPLAIN QUERY PLAN '+sql)]
        if not any('SEARCH entity_edge' in x and 'target_id=' in x for x in plan):raise ValueError('Index inverse requis : comptage non lancé')
        total=wd.execute(sql).fetchone()[0]
    if index_signature(path)!=signature:raise ValueError('Index modifié pendant le comptage')
    from .store import utc
    result={'total':total,'definition':'DISTINCT_SUBJECT_P31_Q5','status':'MEASURED','index_signature':signature,'observed_utc':utc(),'elapsed_seconds':round(time.perf_counter()-started,6),'plan':plan}
    with engine.connection() as c,tx(c):setmeta(c,'external_people_count',dumps(result));event(c,'EXTERNAL_PEOPLE_COUNT',result)
    return result

def external_people_status(engine,c):
    raw=meta(c,'external_people_count')
    if raw:
        result=json.loads(raw)
        try:
            if index_signature(engine.config['wikidata'])==result['index_signature']:return result
        except (OSError,KeyError):pass
        return {'total':None,'status':'STALE_OR_UNAVAILABLE','definition':'DISTINCT_SUBJECT_P31_Q5'}
    return {'total':None,'status':'N/D','definition':'DISTINCT_SUBJECT_P31_Q5'}

class References:
    def __init__(self,config):self.config=config
    def __enter__(self):
        self.stack=ExitStack()
        try:
            self.wiki=self.stack.enter_context(closing(ro(self.config['wiki'])));self.wd=self.stack.enter_context(closing(ro(self.config['wikidata'])));self.direct=self.stack.enter_context(closing(ro(self.config['direct'])));self.xml=self.stack.enter_context(open(self.config['xml'],'rb'))
            self.epoch=dict(self.wd.execute('SELECT key,value FROM meta'))
            if str(self.epoch.get('complete')).lower() not in ('1','true'):raise ValueError('Index Wikidata incomplet')
            self.wiki.execute('SELECT page_id,title,latest_revision,ns,redirect FROM wiki_pages LIMIT 0');self.wiki.execute('SELECT page_id,qid FROM wiki_qid LIMIT 0');self.direct.execute('SELECT page_id,byte_offset,byte_length,namespace,title,revision_id,is_redirect FROM pages LIMIT 0')
            self.identity_epoch=dumps({k:self.epoch.get(k) for k in ('dump_file','completed_at','source_sha1','dump_sha1')});self.signature=sha(dumps({k:[str(Path(v).resolve()),Path(v).stat().st_size,Path(v).stat().st_mtime_ns] for k,v in self.config.items() if k in DEFAULTS}))
            return self
        except BaseException:self.stack.close();raise
    def __exit__(self,*a):self.stack.close()
    def bind(self,c):
        old=meta(c,'source_epoch')
        if old and old!=self.signature:raise ValueError('Epoch source modifié : requalification explicite requise')
        if not old:
            with tx(c):setmeta(c,'source_epoch',self.signature)
    def identity(self,c,qid,label):
        if not isinstance(qid,str) or not QID.fullmatch(qid):raise ValueError('QID invalide')
        i=int(qid[1:]);r=self.wd.execute('SELECT wid,label_fr,label_en,label_mul FROM entity WHERE id=?',(i,)).fetchone()
        if not r or r[0]!=qid:raise ValueError('QID non confirmé')
        person=self.wd.execute('SELECT 1 FROM entity_edge WHERE subject_id=? AND property_id=31 AND target_id=5 LIMIT 1',(i,)).fetchone()
        nid=node(c,'wikidata:'+qid,r[1] or r[2] or r[3] or label or qid,'PERSON' if person else 'ENTITY',self.identity_epoch)
        for language,value in zip(('fr','en','mul'),r[1:]):
            if isinstance(value,str) and value.strip():
                c.execute('INSERT OR IGNORE INTO node_labels VALUES (?,?,?,?,?)',(nid,language,value,fold_label(value),self.identity_epoch))
        return nid
    def by_qid(self,qid):
        return self.wiki.execute('SELECT p.page_id,p.title,p.latest_revision,q.qid FROM wiki_qid q JOIN wiki_pages p ON p.page_id=q.page_id WHERE q.qid=? AND p.ns=0 AND p.redirect=0 ORDER BY p.page_id LIMIT 25',(qid,)).fetchall()
    def read(self,page,revision):
        pid=int(page.split(':',1)[1]);r=self.direct.execute('SELECT * FROM pages WHERE page_id=?',(pid,)).fetchone()
        if not r or int(r['namespace'])!=0 or int(r['is_redirect']) or str(r['revision_id'])!=revision:raise ValueError('Révision XML indisponible')
        n=int(r['byte_length']);off=int(r['byte_offset'])
        if not 0<n<=64*1024*1024 or off<0:raise ValueError('Offset/longueur invalide')
        self.xml.seek(off);raw=self.xml.read(n)
        if len(raw)!=n or not raw.startswith(b'<page>') or not raw.endswith(b'</page>'):raise ValueError('Index/XML divergents')
        root=ET.fromstring(raw);title=root.findtext('title');body=root.findtext('revision/text')
        if root.findtext('id')!=str(pid) or root.findtext('ns')!='0' or root.findtext('revision/id')!=revision or title!=r['title'] or root.find('redirect') is not None or not body or not body.strip():raise ValueError('Page/XML incohérents')
        return title,body
    def materialize(self,c,row):
        known=c.execute('SELECT id,body,hash,title FROM sources WHERE page=? AND revision=?',(row['page'],row['revision'])).fetchone()
        if known:
            if sha(known['body'])!=known['hash'] or (row['source'] and row['source']!=known['id']):raise ValueError('Source immuable altérée')
            with tx(c):c.execute('UPDATE candidates SET source=? WHERE page=? AND revision=?',(known['id'],row['page'],row['revision']))
            return known['id']
        if row['source']:raise ValueError('Source épinglée absente')
        title,body=self.read(row['page'],row['revision'])
        links=list(dict.fromkeys(t.strip().replace(' ','_') for t in re.findall(r'\[\[([^\[\]|#]+)',body) if ':' not in t))[:300]
        with tx(c):
            try:nid=self.identity(c,row['qid'],title) if row['qid'] else node(c,row['page'],title)
            except ValueError:nid=node(c,row['page'],title,'LOCAL','PAGE_REFERENCE_ONLY')
            sid=source(c,row['page'],row['revision'],title,body,nid)
            for t in links:
                matches=self.wiki.execute('SELECT q.qid FROM wiki_pages p JOIN wiki_qid q ON q.page_id=p.page_id WHERE p.title=? AND p.ns=0 AND p.redirect=0 LIMIT 2',(t,)).fetchall()
                if len(matches)==1:
                    try:n=self.identity(c,matches[0][0],t)
                    except ValueError:continue
                    c.execute('INSERT OR IGNORE INTO source_nodes VALUES (?,?)',(sid,n))
            c.execute('UPDATE candidates SET source=? WHERE page=? AND revision=?',(sid,row['page'],row['revision']))
        return sid
    def discover(self,c,branch,budget=800,should_yield=None,progress=None):
        if type(budget) is not int or not 1<=budget<=10000:raise ValueError('Budget invalide')
        if progress:progress('discovery',windows=0,units=0,routes=0)
        self.bind(c);remaining=budget;examined=0;added=0;yielded=False;started=time.perf_counter();familystats={}
        if should_yield and should_yield():return {'branch':branch,'routes_examined':0,'candidate_routes':0,'complete':False,'yielded':True,'remaining_budget':budget,'mesh':{'examined':0,'routes':0}}
        # Independent bounded expansion from actual Mesh identities, not just thematic inbound edges.
        mesh_result=self.expand_mesh(c,branch,min(50,budget),should_yield);remaining-=mesh_result['units'];added+=mesh_result['routes'];yielded=mesh_result['yielded']
        if progress:progress('discovery',windows=0,units=budget-remaining,routes=added)
        # Bounded persistent route windows, direct mapped concepts followed by title and graph routes.
        mappings=c.execute("SELECT concept,qid FROM mappings WHERE branch=? AND status='SINGLE_P3916_CANDIDATE' ORDER BY concept,qid",(branch,)).fetchall()
        aliases=c.execute('SELECT a.concept,a.alias FROM aliases a JOIN facets f ON f.concept=a.concept WHERE f.branch=? ORDER BY a.concept,a.alias',(branch,)).fetchall()
        tasks=[('DIRECT',m['concept'],m['qid'],'') for m in mappings]+[('TITLE',a['concept'],a['alias'],'') for a in aliases]+[('GRAPH',m['concept'],m['qid'],str(p)) for m in mappings for p in (31,279,361)]+[('HUMAN',m['concept'],m['qid'],str(p)) for m in mappings for p in (106,101)]
        # Explicit link discovery from sources already pinned to a selected/processed candidate.
        link_rows=c.execute("SELECT DISTINCT r.concept,s.id FROM candidates a JOIN sources s ON s.id=a.source JOIN routes r ON r.candidate=a.id WHERE a.branch=? AND a.state IN ('SELECTED','ENRICHED','PARTIAL') ORDER BY s.id,r.concept",(branch,)).fetchall()
        tasks += [('LINK',r['concept'],r['id'],'') for r in link_rows]
        # Round-robin route families; completion is persisted per path.
        from collections import deque
        families=[deque(t for t in tasks if t[0]==k) for k in ('DIRECT','TITLE','GRAPH','HUMAN','LINK')]
        interleaved=[]
        while any(families):
            for family in families:
                if family:interleaved.append(family.popleft())
        for origin,concept,anchor,path in interleaved:
            if yielded:break
            if should_yield and should_yield():yielded=True;break
            if remaining<=0 or examined>=100:break
            route=dumps([origin,concept,anchor,path]);cur=c.execute('SELECT cursor,done FROM cursors WHERE branch=? AND route=?',(branch,route)).fetchone()
            if cur and cur['done']:continue
            limit=min(100,remaining);last=cur['cursor'] if cur else '';examined+=1
            if origin=='DIRECT':
                rows=self.wiki.execute('SELECT p.page_id,p.title,p.latest_revision,q.qid FROM wiki_qid q JOIN wiki_pages p ON p.page_id=q.page_id WHERE q.qid=? AND p.ns=0 AND p.redirect=0 AND p.page_id>? ORDER BY p.page_id LIMIT ?',(anchor,int(last or 0),limit)).fetchall();nextcur=str(rows[-1]['page_id']) if rows else last;done=len(rows)<limit;cost=max(1,len(rows))
            elif origin=='TITLE':
                prefix=anchor.replace(' ','_');rows0=self.wiki.execute('SELECT p.page_id,p.title,p.latest_revision,q.qid FROM wiki_pages p LEFT JOIN wiki_qid q ON q.page_id=p.page_id WHERE p.ns=0 AND p.redirect=0 AND p.title>=? AND p.title<? AND p.title>? ORDER BY p.title LIMIT ?',(prefix,prefix+'\uffff',last,limit)).fetchall();rows=[r for r in rows0 if r['title']==prefix or (r['title'].startswith(prefix) and not r['title'][len(prefix)].isalnum())];nextcur=rows0[-1]['title'] if rows0 else last;done=len(rows0)<limit;cost=max(1,len(rows0))
            elif origin=='LINK':
                src=c.execute('SELECT body FROM sources WHERE id=?',(anchor,)).fetchone();titles=list(dict.fromkeys(t.strip().replace(' ','_') for t in re.findall(r'\[\[([^\[\]|#]+)',src[0]) if ':' not in t));start=int(last or 0);window=titles[start:start+limit];rows=[]
                for t in window:rows.extend(self.wiki.execute('SELECT p.page_id,p.title,p.latest_revision,q.qid FROM wiki_pages p LEFT JOIN wiki_qid q ON q.page_id=p.page_id WHERE p.title=? AND p.ns=0 AND p.redirect=0 LIMIT 2',(t,)).fetchall())
                nextcur=str(start+len(window));done=start+len(window)>=len(titles);cost=max(1,len(window))
            else:
                if anchor=='Q5' and path=='31':rows=[];nextcur='';done=True;cost=1
                else:
                    neighbors=self.wd.execute('SELECT DISTINCT subject_id FROM entity_edge WHERE target_id=? AND property_id=? AND subject_id>? ORDER BY subject_id LIMIT ?',(int(anchor[1:]),int(path),int(last or 0),limit)).fetchall();rows=[r for n in neighbors if origin!='HUMAN' or self.wd.execute('SELECT 1 FROM entity_edge WHERE subject_id=? AND property_id=31 AND target_id=5 LIMIT 1',(n[0],)).fetchone() for r in self.by_qid('Q'+str(n[0]))];nextcur=str(neighbors[-1][0]) if neighbors else last;done=len(neighbors)<limit;cost=max(1,len(neighbors))
            with tx(c):
                for r in rows:
                    if r['latest_revision'] is None:continue
                    candidate(c,branch,concept,'enwiki:'+str(r['page_id']),str(r['latest_revision']),r['title'],r['qid'],origin,anchor,path);added+=1
                c.execute('INSERT INTO cursors VALUES (?,?,?,?) ON CONFLICT(branch,route) DO UPDATE SET cursor=excluded.cursor,done=excluded.done',(branch,route,nextcur,int(done)))
            remaining-=cost
            if progress:progress('discovery',windows=examined,units=budget-remaining,routes=added,family=origin)
            stats=familystats.setdefault(origin,{'windows':0,'units':0,'candidate_routes':0});stats['windows']+=1;stats['units']+=cost;stats['candidate_routes']+=len(rows)
        result={'branch':branch,'routes_examined':examined,'candidate_routes':added,'complete':not yielded and examined==0 and mesh_result['complete'] and mesh_result['units']==0,'yielded':yielded,'mesh':mesh_result,'remaining_budget':remaining,'elapsed_seconds':round(time.perf_counter()-started,6),'families':familystats}
        with tx(c):event(c,'DISCOVERY_WINDOW',result)
        return result

    def expand_mesh(self,c,branch,limit,should_yield=None):
        """Durable keyset cursor: person, direction, property, edge, page.

        A prolific person never loses the tail of the contribution list. A budget
        unit is a person inspected, an edge inspected or a page window row (at
        least one for a page lookup). Empty phase transitions are bounded by the
        number of phases per person. No lifetime quota is imposed.
        """
        if type(limit) is not int or not 1<=limit<=10000:raise ValueError('Budget Mesh invalide')
        route='MESH_SEEDED_PERSON';r=c.execute('SELECT cursor,done FROM cursors WHERE branch=? AND route=?',(branch,route)).fetchone()
        revision=[c.execute("SELECT count(*) FROM nodes WHERE kind='PERSON'").fetchone()[0],c.execute('SELECT count(*) FROM claim_facets WHERE branch=?',(branch,)).fetchone()[0]]
        state=loads(r['cursor']) if r else None
        if r and r['done'] and state['revision']==revision:
            return {'examined':0,'routes':0,'cursor':state['last'],'complete':True,'units':0,'yielded':False,'edges':0,'pages':0}
        if not state or r['done']:
            state={'revision':revision,'last':'','person':None,'phase':'IN','prop':0,'edge':0,'target':None,'target_prop':None,'page_after':0}
        maps={}
        for m in c.execute("SELECT concept,qid FROM mappings WHERE branch=? AND status='SINGLE_P3916_CANDIDATE'",(branch,)):maps.setdefault(int(m['qid'][1:]),set()).add(m['concept'])
        cache={};found=[];units=0;examined=0;edges=0;pages=0;done=False;yielded=False
        def concepts_for(external):
            if external in cache:return cache[external]
            pid=int(external.split(':Q')[1]);concepts=set()
            for edge in self.wd.execute('SELECT target_id FROM entity_edge WHERE subject_id=? AND property_id IN (101,106,69,108)',(pid,)):concepts.update(maps.get(edge[0],()))
            for x in c.execute('SELECT DISTINCT f.concept FROM nodes n JOIN claims a ON a.subject=n.id JOIN claim_facets f ON f.claim=a.id WHERE n.external=? AND f.branch=?',(external,branch)):concepts.add(x[0])
            cache[external]=sorted(concepts);return cache[external]
        def finish_person():
            state['last']=state['person'];state.update(person=None,phase='IN',prop=0,edge=0,target=None,target_prop=None,page_after=0)
        while units<limit:
            if state['person'] is None:
                row=c.execute("SELECT external FROM nodes WHERE kind='PERSON' AND external>? AND external LIKE 'wikidata:Q%' ORDER BY external LIMIT 1",(state['last'],)).fetchone()
                if not row:done=True;break
                if should_yield and should_yield():yielded=True;break
                state['person']=row[0];examined+=1;units+=1
                if not concepts_for(row[0]):finish_person();continue
                state.update(target=int(row[0].split(':Q')[1]),target_prop='PERSON',page_after=0)
                continue
            if should_yield and should_yield():yielded=True;break
            concepts=concepts_for(state['person']);qid=state['person'].split(':')[1];pid=int(qid[1:])
            if not concepts:finish_person();continue
            if state['target'] is not None:
                take=min(100,limit-units)
                rows=self.wiki.execute('SELECT p.page_id,p.title,p.latest_revision,q.qid FROM wiki_qid q JOIN wiki_pages p ON p.page_id=q.page_id WHERE q.qid=? AND p.ns=0 AND p.redirect=0 AND p.page_id>? ORDER BY p.page_id LIMIT ?',('Q'+str(state['target']),state['page_after'],take)).fetchall()
                units+=max(1,len(rows));pages+=len(rows)
                for page in rows:
                    if page['latest_revision'] is not None:
                        for concept in concepts:found.append((concept,page,qid,state['target_prop']))
                if len(rows)==take:state['page_after']=rows[-1]['page_id']
                else:state.update(target=None,target_prop=None,page_after=0)
                continue
            if state['phase']=='IN':
                edge=self.wd.execute('SELECT property_id,subject_id FROM entity_edge WHERE target_id=? AND property_id IN (50,57,61,86,170,176,178,184,185,287,710,112) AND (property_id>? OR (property_id=? AND subject_id>?)) ORDER BY property_id,subject_id LIMIT 1',(pid,state['prop'],state['prop'],state['edge'])).fetchone()
                if edge is None:state.update(phase='OUT',prop=0,edge=0);continue
            else:
                edge=self.wd.execute('SELECT property_id,target_id FROM entity_edge WHERE subject_id=? AND property_id IN (69,108,800,937,166,463) AND (property_id>? OR (property_id=? AND target_id>?)) ORDER BY property_id,target_id LIMIT 1',(pid,state['prop'],state['prop'],state['edge'])).fetchone()
                if edge is None:finish_person();continue
            units+=1;edges+=1;state.update(prop=edge[0],edge=edge[1],target=edge[1],target_prop=str(edge[0]),page_after=0)
        with tx(c):
            for concept,page,qid,prop in found:candidate(c,branch,concept,'enwiki:'+str(page['page_id']),str(page['latest_revision']),page['title'],page['qid'],'MESH',qid,prop)
            c.execute('INSERT INTO cursors VALUES (?,?,?,?) ON CONFLICT(branch,route) DO UPDATE SET cursor=excluded.cursor,done=excluded.done',(branch,route,dumps(state),int(done)))
        return {'examined':examined,'routes':len(found),'cursor':state['last'],'complete':done,'units':units,'yielded':yielded,'edges':edges,'pages':pages}

def seed_humans(c,wd_path,qids):
    # Explicit one-time input. No historical tables retained.
    with closing(ro(wd_path)) as wd:
        ref=References({});ref.wd=wd;info=dict(wd.execute('SELECT key,value FROM meta'));ref.identity_epoch=dumps({k:info.get(k) for k in ('dump_file','completed_at','source_sha1','dump_sha1')})
        if str(info.get('complete')).lower() not in ('1','true'):raise ValueError('Index incomplet')
        verified=0;unconfirmed=0
        with tx(c):
            for q in sorted(set(qids)):
                if not QID.fullmatch(q) or not wd.execute('SELECT 1 FROM entity_edge WHERE subject_id=? AND property_id=31 AND target_id=5 LIMIT 1',(int(q[1:]),)).fetchone():unconfirmed+=1;continue
                try:ref.identity(c,q,q);verified+=1
                except ValueError:unconfirmed+=1
            event(c,'HUMAN_SEED',{'verified':verified,'unconfirmed':unconfirmed})
        return {'verified':verified,'unconfirmed':unconfirmed}
