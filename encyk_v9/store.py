import sqlite3, uuid, re, json
from contextlib import contextmanager,closing
from datetime import datetime,timezone
from pathlib import Path
from . import SCHEMA
from .codec import dumps,sha,key,loads
PRESET=['unesco.mt'+s for s in ['2.75','3.35','7.05','6.35','4.10','5.40','1.05','3.45','6.10','2.30']]
DDL='''
CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE branches(id TEXT PRIMARY KEY,title TEXT NOT NULL);
CREATE TABLE concepts(id TEXT PRIMARY KEY,label_fr TEXT,label_en TEXT,data TEXT NOT NULL);
CREATE TABLE facets(branch TEXT REFERENCES branches(id),concept TEXT REFERENCES concepts(id),PRIMARY KEY(branch,concept));
CREATE TABLE aliases(concept TEXT REFERENCES concepts(id),alias TEXT,PRIMARY KEY(concept,alias));
CREATE TABLE mappings(branch TEXT,concept TEXT,qid TEXT,status TEXT,PRIMARY KEY(branch,concept,qid),FOREIGN KEY(branch,concept) REFERENCES facets(branch,concept));
CREATE TABLE nodes(id TEXT PRIMARY KEY,kind TEXT NOT NULL,label TEXT NOT NULL,external TEXT UNIQUE,authority TEXT NOT NULL);
CREATE TABLE node_labels(node TEXT NOT NULL REFERENCES nodes(id),language TEXT NOT NULL,label TEXT NOT NULL,folded TEXT NOT NULL,authority TEXT NOT NULL,PRIMARY KEY(node,language,label));
CREATE INDEX node_labels_lookup ON node_labels(folded,node);
CREATE TABLE sources(id TEXT PRIMARY KEY,page TEXT NOT NULL,revision TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,hash TEXT NOT NULL,words INTEGER NOT NULL,node TEXT NOT NULL REFERENCES nodes(id),UNIQUE(page,revision));
CREATE TABLE source_nodes(source TEXT REFERENCES sources(id),node TEXT REFERENCES nodes(id),PRIMARY KEY(source,node));
CREATE TABLE candidates(id TEXT PRIMARY KEY,branch TEXT REFERENCES branches(id),page TEXT NOT NULL,revision TEXT NOT NULL,title TEXT NOT NULL,qid TEXT,state TEXT NOT NULL DEFAULT 'PENDING',reason TEXT,source TEXT REFERENCES sources(id),UNIQUE(branch,page,revision));
CREATE INDEX candidate_stock ON candidates(branch,state,id);
CREATE TABLE routes(candidate TEXT REFERENCES candidates(id),concept TEXT REFERENCES concepts(id),origin TEXT,anchor TEXT,path TEXT,PRIMARY KEY(candidate,concept,origin,anchor,path));
CREATE TABLE noise_rules(id TEXT PRIMARY KEY,branch TEXT REFERENCES branches(id),spec TEXT NOT NULL,active INTEGER NOT NULL,created TEXT);
CREATE TABLE noise_simulations(id TEXT PRIMARY KEY,branch TEXT REFERENCES branches(id),spec TEXT NOT NULL,digest TEXT NOT NULL,result TEXT NOT NULL,created TEXT);
CREATE TABLE cursors(branch TEXT,route TEXT,cursor TEXT NOT NULL,done INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(branch,route));
CREATE TABLE lanes(lane INTEGER PRIMARY KEY CHECK(lane BETWEEN 1 AND 10),branch TEXT REFERENCES branches(id),reason TEXT);
CREATE TABLE missions(id TEXT PRIMARY KEY,branch TEXT REFERENCES branches(id),lane INTEGER REFERENCES lanes(lane),kind TEXT NOT NULL,status TEXT NOT NULL,manifest TEXT,pack_hash TEXT,created TEXT NOT NULL,reason TEXT);
CREATE UNIQUE INDEX lane_open ON missions(lane) WHERE status IN ('PREPARING','READY','SENT');
CREATE TABLE items(mission TEXT REFERENCES missions(id),candidate TEXT REFERENCES candidates(id),source TEXT REFERENCES sources(id),PRIMARY KEY(mission,candidate));
CREATE TABLE reservations(page TEXT PRIMARY KEY,mission TEXT REFERENCES missions(id));
CREATE TABLE claims(id TEXT PRIMARY KEY,subject TEXT REFERENCES nodes(id),predicate TEXT,object TEXT,context TEXT,statement TEXT,created TEXT);
CREATE INDEX claim_subject ON claims(subject);
CREATE INDEX claim_object ON claims(json_extract(object,'$.value')) WHERE json_extract(object,'$.type')='entity';
CREATE TABLE claim_facets(claim TEXT REFERENCES claims(id),branch TEXT,concept TEXT,PRIMARY KEY(claim,branch,concept),FOREIGN KEY(branch,concept) REFERENCES facets(branch,concept));
CREATE INDEX facets_branch ON claim_facets(branch,concept,claim);
CREATE TABLE evidence(id TEXT PRIMARY KEY,claim TEXT REFERENCES claims(id),source TEXT REFERENCES sources(id),offset INTEGER,quote TEXT,UNIQUE(claim,source,offset,quote));
CREATE INDEX evidence_claim ON evidence(claim);
CREATE INDEX evidence_source ON evidence(source,claim);
CREATE TABLE occurrences(mission TEXT REFERENCES missions(id),ordinal INTEGER,claim TEXT REFERENCES claims(id),evidence TEXT REFERENCES evidence(id),payload TEXT,PRIMARY KEY(mission,ordinal));
CREATE INDEX occurrences_claim ON occurrences(claim);
CREATE INDEX occurrences_evidence ON occurrences(evidence);
CREATE TABLE coverage(mission TEXT REFERENCES missions(id),source TEXT REFERENCES sources(id),state TEXT,note TEXT,PRIMARY KEY(mission,source));
CREATE TABLE issues(mission TEXT REFERENCES missions(id),ordinal INTEGER,code TEXT,payload TEXT,PRIMARY KEY(mission,ordinal));
CREATE TABLE receipts(mission TEXT PRIMARY KEY REFERENCES missions(id),raw_hash TEXT,logical_hash TEXT,result TEXT);
CREATE TABLE deposits(hash TEXT PRIMARY KEY,status TEXT,received TEXT,mission TEXT,result TEXT);
CREATE TABLE decisions(mission TEXT REFERENCES missions(id),candidate TEXT REFERENCES candidates(id),decision TEXT,reason TEXT,PRIMARY KEY(mission,candidate));
CREATE TABLE operations(id TEXT PRIMARY KEY,kind TEXT NOT NULL,status TEXT NOT NULL,created TEXT NOT NULL,result TEXT);
CREATE TABLE complement_attempts(candidate TEXT PRIMARY KEY REFERENCES candidates(id),zero_gain INTEGER NOT NULL DEFAULT 0,last_source TEXT);
CREATE TABLE return_batches(id TEXT PRIMARY KEY,expected INTEGER NOT NULL,created TEXT,sealed INTEGER NOT NULL DEFAULT 0);
CREATE TABLE return_batch_items(batch TEXT REFERENCES return_batches(id),ordinal INTEGER,hash TEXT REFERENCES deposits(hash),error TEXT,PRIMARY KEY(batch,ordinal));
CREATE TABLE suspended(branch TEXT PRIMARY KEY REFERENCES branches(id),reason TEXT NOT NULL,created TEXT);
CREATE TABLE parked(mission TEXT PRIMARY KEY REFERENCES missions(id),lane INTEGER,created TEXT);
CREATE TABLE route_decisions(mission TEXT REFERENCES missions(id),candidate TEXT REFERENCES candidates(id),route TEXT,decision TEXT,reason TEXT,PRIMARY KEY(mission,candidate,route));
CREATE TABLE issue_resolution(mission TEXT,ordinal INTEGER,status TEXT,note TEXT,claim TEXT,updated TEXT,PRIMARY KEY(mission,ordinal),FOREIGN KEY(mission,ordinal) REFERENCES issues(mission,ordinal));
CREATE TABLE repair_requests(id TEXT PRIMARY KEY,mission TEXT REFERENCES missions(id),spec TEXT,hash TEXT,result TEXT,return_hash TEXT);
CREATE TABLE reviews(id TEXT PRIMARY KEY,scope TEXT,material_hash TEXT,payload TEXT,created TEXT);
CREATE TABLE maturity_history(day TEXT,branch TEXT,method TEXT,report TEXT,PRIMARY KEY(day,branch,method));
CREATE TABLE demos(branch TEXT PRIMARY KEY REFERENCES branches(id),material_hash TEXT,payload TEXT,created TEXT);
CREATE TABLE batches(id TEXT PRIMARY KEY,kind TEXT,created TEXT,result TEXT);
CREATE TABLE temporal(claim TEXT PRIMARY KEY REFERENCES claims(id),start TEXT,end TEXT,precision TEXT,calendar TEXT,uncertainty TEXT,original TEXT);
CREATE TABLE spatial(claim TEXT REFERENCES claims(id),node TEXT REFERENCES nodes(id),role TEXT,PRIMARY KEY(claim,node,role));
CREATE INDEX spatial_node ON spatial(node);
CREATE INDEX temporal_start ON temporal(start);
CREATE INDEX items_candidate ON items(candidate);
CREATE INDEX nodes_kind_external ON nodes(kind,external);
CREATE TABLE events(id INTEGER PRIMARY KEY,utc TEXT,kind TEXT,detail TEXT);
CREATE INDEX events_kind ON events(kind,id);
'''
def utc():return datetime.now(timezone.utc).isoformat()
def ro(p):
    c=sqlite3.connect(Path(p).resolve(strict=True).as_uri()+'?mode=ro',uri=True,timeout=30)
    try:c.row_factory=sqlite3.Row;c.execute('PRAGMA query_only=ON');return c
    except BaseException:c.close();raise

def connect(p,readonly=False):
    if readonly:c=ro(p)
    else:c=sqlite3.connect(Path(p).resolve(strict=True).as_uri()+'?mode=rw',uri=True,timeout=30)
    try:
        c.row_factory=sqlite3.Row
        # Validate generation before any write-oriented pragma.
        if meta(c,'schema')!=SCHEMA:raise ValueError('Registre étranger')
        if not readonly:c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA synchronous=FULL')
        return c
    except BaseException:c.close();raise

def meta(c,k):
    r=c.execute('SELECT value FROM meta WHERE key=?',(k,)).fetchone();return r[0] if r else None
def setmeta(c,k,v):c.execute('INSERT INTO meta VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(k,v))
@contextmanager
def tx(c):
    c.execute('BEGIN IMMEDIATE')
    try:yield;c.commit()
    except BaseException:c.rollback();raise

def event(c,k,d):c.execute('INSERT INTO events(utc,kind,detail) VALUES (?,?,?)',(utc(),k,dumps(d)))

def initialize(path,catalog):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    data=loads(Path(catalog).read_bytes())
    if len(data['branches'])!=88 or len(data['concepts'])!=4500:raise ValueError('Catalogue natif incomplet')
    with p.open('xb'):pass
    with closing(sqlite3.connect(p)) as c:
        c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA journal_mode=WAL');c.executescript(DDL)
        with tx(c):
            for k,v in {'schema':SCHEMA,'generation':str(uuid.uuid4()),'mode':'DEDICATED','active':'0','concentrated':PRESET[0],'catalog_hash':sha(Path(catalog).read_bytes())}.items():setmeta(c,k,v)
            c.executemany('INSERT INTO branches VALUES (?,?)',[(x['branch_id'],x['title']) for x in data['branches']]);c.executemany('INSERT INTO concepts VALUES (?,?,?,?)',[(x['concept_id'],x['label_fr'],x['label_en'],dumps(x)) for x in data['concepts']]);c.executemany('INSERT INTO facets VALUES (?,?)',[(x['branch_id'],x['concept_id']) for x in data['memberships']]);c.executemany('INSERT OR IGNORE INTO aliases VALUES (?,?)',[(x['concept_id'],x['alias']) for x in data['aliases']]);c.executemany('INSERT OR IGNORE INTO mappings VALUES (?,?,?,?)',[(x['branch_id'],x['concept_id'],x['qid'],x['status']) for x in data['mappings']]);c.executemany('INSERT INTO lanes VALUES (?,?,?)',[(i,b,'PAUSE') for i,b in enumerate(PRESET,1)])
            event(c,'INITIALIZED',{'generation':meta(c,'generation')})
    return str(p)

def node(c,external,label,kind='ENTITY',authority='REFERENCE_ONLY'):
    r=c.execute('SELECT id,kind FROM nodes WHERE external=?',(external,)).fetchone()
    if r:
        if kind=='PERSON' and r['kind']!='PERSON':c.execute("UPDATE nodes SET kind='PERSON',authority=? WHERE id=?",(authority,r['id']))
        return r['id']
    nid='node:'+str(uuid.uuid4());c.execute('INSERT INTO nodes VALUES (?,?,?,?,?)',(nid,kind,label,external,authority));return nid

def source(c,page,revision,title,body,nid):
    sid=key('source',[page,revision]);h=sha(body);r=c.execute('SELECT hash FROM sources WHERE id=?',(sid,)).fetchone()
    if r and r[0]!=h:raise ValueError('Révision immuable divergente')
    c.execute('INSERT OR IGNORE INTO sources VALUES (?,?,?,?,?,?,?,?)',(sid,page,revision,title,body,h,len(re.findall(r'\S+',body)),nid));c.execute('INSERT OR IGNORE INTO source_nodes VALUES (?,?)',(sid,nid));return sid

def candidate(c,branch,concept,page,revision,title,qid,origin,anchor='',path=''):
    if not c.execute('SELECT 1 FROM facets WHERE branch=? AND concept=?',(branch,concept)).fetchone():raise ValueError('Concept hors perspective')
    cid=key('candidate',[branch,page,revision]);c.execute('INSERT OR IGNORE INTO candidates(id,branch,page,revision,title,qid) VALUES (?,?,?,?,?,?)',(cid,branch,page,revision,title,qid));c.execute('INSERT OR IGNORE INTO routes VALUES (?,?,?,?,?)',(cid,concept,origin,anchor,path));return cid

def counts(c):return {t:c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ['branches','concepts','nodes','sources','candidates','claims','evidence','occurrences','missions','reservations','issues','receipts']}
