"""Bounded ENR input adapter; original sources remain the only evidence.
No new identity, no semantic interpretation, no general MediaWiki parser.
"""
import re
from datetime import date
from encyk_v9 import enr_contract
from .production import QID

VERSION='encyk.v10.preparation/1'
TITLE_CAP=2000
MISSION_TITLE_CAP=12000
LINK=re.compile(r'\[\[([^\[\]|#\n]+)')
HEAD=re.compile(r'(?m)^(={2,6})[ \t]*(.+?)[ \t]*\1[ \t]*$')
# Only outer human-biography templates. Others are retained verbatim, never inferred.
BOXES={'person','artist','writer','scientist','officeholder','politician','musical artist','actor','sportsperson','football biography','military person','royalty','philosopher','criminal','academic','comedian','basketball biography'}
DATE_FIELDS={'birth_date':'P569','death_date':'P570'}
# Only exact single-link fields with a direct Wikidata predicate. Lists, prose,
# uncertain targets, qualifiers and embedded templates remain documentary work.
LINK_FIELDS={'birth_place':'P19','death_place':'P20','resting_place':'P119','father':'P22','mother':'P25','spouse':'P26','alma_mater':'P69','employer':'P108'}
DATE_TEMPLATES={'birth date':(3,), 'birth date and age':(3,), 'death date':(3,), 'death date and age':(3,6)}


def link_titles(body):
    return list(dict.fromkeys(t.strip().replace(' ','_') for t in LINK.findall(body) if ':' not in t and t.strip()))


class Resolver:
    """Only index-backed exact title/page queries; no fuzzy identity inference."""
    def __init__(self,wiki,wd):
        self.wiki=wiki; self.wd=wd; self.titles={};self.nodes={};self.used=0
        tables={r[0] for r in wiki.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('wiki_pages','wiki_qid')")}
        self.available=tables=={'wiki_pages','wiki_qid'}
        self.title_sql='SELECT DISTINCT q.qid FROM wiki_pages p JOIN wiki_qid q ON q.page_id=p.page_id WHERE p.ns=0 AND p.title=? AND p.redirect=0 LIMIT 2'
        self.page_sql='SELECT DISTINCT q.qid FROM wiki_pages p JOIN wiki_qid q ON p.page_id=q.page_id WHERE p.page_id=? AND p.latest_revision=? AND p.ns=0 AND p.redirect=0 LIMIT 2'
        if self.available:
            plan=[str(r[3]) for r in wiki.execute('EXPLAIN QUERY PLAN '+self.title_sql,('test',))]
            self.available=any('SEARCH p ' in x and 'title=?' in x for x in plan) and any('SEARCH q ' in x for x in plan)
            page_plan=[str(r[3]) for r in wiki.execute('EXPLAIN QUERY PLAN '+self.page_sql,(0,'0'))] if 'latest_revision' in {r[1] for r in wiki.execute('PRAGMA table_info(wiki_pages)')} else []
            self.page_available=any('SEARCH p ' in x for x in page_plan) and any('SEARCH q ' in x for x in page_plan)
        else:self.page_available=False
    @staticmethod
    def unique(rows):
        return rows[0][0] if len(rows)==1 and isinstance(rows[0][0],str) and QID.fullmatch(rows[0][0]) else None
    def source(self,body,page_id,revision,anchors):
        titles=link_titles(body);qids=set(anchors);attempted=0;links={}
        for t in titles[:TITLE_CAP]:
            if not self.available:break
            if t not in self.titles:
                if self.used>=MISSION_TITLE_CAP:continue
                self.titles[t]=self.unique(self.wiki.execute(self.title_sql,(t,)).fetchall());self.used+=1
            attempted+=1
            if self.titles[t]:qids.add(self.titles[t]);links[t]=self.titles[t]
        primary=self.unique(self.wiki.execute(self.page_sql,(page_id,revision)).fetchall()) if self.page_available else None
        # The page mapping must agree with the acquisition's own QID; no invention.
        primary=primary if primary in anchors else None
        nodes=[]
        for q in sorted(qids):
            if q not in self.nodes:
                v=self.wd.execute('SELECT wid,label_en,label_fr FROM entity WHERE id=?',(int(q[1:]),)).fetchone()
                self.nodes[q]={'id':q,'label':v['label_en'] or v['label_fr'] or q} if v and v['wid']==q else None
            if self.nodes[q]:nodes.append(self.nodes[q])
        valid={n['id'] for n in nodes}
        if primary not in valid:primary=None
        links={k:v for k,v in links.items() if v in valid}
        return nodes,primary,{'titles':len(titles),'attempted':attempted,'resolved_title_occurrences':len(links),'unattempted':len(titles)-attempted,'indexed_route':self.available,'resolved_links':links}


def infobox(body):
    """Read one outer lead template; reject ambiguous/malformed markup.
    This is deliberately not an expansive template parser or renderer.
    """
    lead=body[:min(len(body),HEAD.search(body).start() if HEAD.search(body) else len(body),200000)]
    # Skip comments, nowiki and ref blocks when locating/splitting, retaining offsets.
    # Reject an unclosed opaque element instead of guessing.
    if '{{{' in lead or re.search(r'<(?:includeonly|noinclude|onlyinclude|gallery|syntaxhighlight|math|pre)\b',lead,re.I):return None
    opaque=re.compile(r'<!--.*?-->|<nowiki\b[^>]*>.*?</nowiki\s*>|<nowiki\s*/>|<ref\b[^>]*?/>|<ref\b[^>]*>.*?</ref\s*>',re.S|re.I)
    if re.search(r'<!--|<(?:nowiki|ref)\b',opaque.sub('',lead),re.I):return None
    token=re.compile(r'<!--.*?-->|<nowiki\b[^>]*>.*?</nowiki\s*>|<ref\b[^>]*?/>|<ref\b[^>]*>.*?</ref\s*>|\{\{|\}\}|\[\[|\]\]|\|',re.S|re.I)
    stack=[];start=None;parts=[];found=[]
    for t in token.finditer(lead):
        x=t.group();a,b=t.span()
        if x.startswith('<'):continue
        if x=='{{':
            if not stack:start=a;parts=[]
            stack.append('template')
        elif x=='[[':stack.append('link')
        elif x==']]':
            if not stack or stack[-1]!='link':return None
            stack.pop()
        elif x=='}}':
            if not stack or stack[-1]!='template':return None
            stack.pop()
            if not stack and start is not None:
                ends=parts+[a];begins=[start+2]+[p+1 for p in parts]
                name=lead[begins[0]:ends[0]].strip().lower().replace('_',' ')
                if name.startswith('infobox '):
                    fields=[]
                    for lo,hi in zip(begins[1:],ends[1:]):
                        raw=lead[lo:hi];m=re.match(r'\s*([a-zA-Z_ ]+)\s*=\s*',raw)
                        if m:
                            vstart=lo+m.end();vend=hi
                            while vend>vstart and lead[vend-1].isspace():vend-=1
                            fields.append({'key':m[1].strip().lower().replace(' ','_'),'field_start':lo-1,'start':vstart,'end':vend,'value':lead[vstart:vend] if vend-vstart<=500 else None})
                    found.append({'type':name,'start':start,'end':b,'fields':fields})
                start=None
        elif x=='|' and stack==['template']:parts.append(a)
    if stack or len(found)!=1 or found[0]['type'][8:] not in BOXES:return None
    box=found[0]
    if any(f['key']=='embed' and (f['value'] or '').strip().lower() not in ('','no','n','0','false') for f in box['fields']):return None
    if any(x in lead[box['start']:box['end']].lower() for x in ('<nowiki','{{{')):return None
    return box


def explicit_date(raw,field):
    m=re.fullmatch(r'\{\{\s*([a-z ]+)\s*\|([^{}]+)\}\}',raw,re.I)
    if not m:return None
    name=m[1].lower().strip()
    if name not in DATE_TEMPLATES or not name.startswith(field.split('_')[0]+' date'):return None
    nums=[];flags=set()
    for s in m[2].split('|'):
        s=s.strip()
        if re.fullmatch(r'\d{1,4}',s):nums.append(int(s))
        elif re.fullmatch(r'(df|mf)\s*=\s*(yes|y|1|no|n|0)',s,re.I) and s.split('=')[0].strip().lower() not in flags:flags.add(s.split('=')[0].strip().lower())
        else:return None
    if len(flags)>1:return None
    if len(nums) not in DATE_TEMPLATES[name] or not 1583<=nums[0]<=9999:return None
    try:
        d=date(*nums[:3]);
        if len(nums)==6 and date(*nums[3:])>d:return None
        return d.isoformat()
    except ValueError:return None


def exact_link(raw):
    m=re.fullmatch(r'\[\[([^\[\]|#:\n]+)(?:\|[^\[\]{}|<>\n]+)?\]\]',raw)
    return m[1].strip().replace(' ','_') if m else None


def prepare_source(s,body,primary,props,facets,resolution=None):
    headings=list(HEAD.finditer(body));sections=[]
    for i,h in enumerate(headings):
        sections.append({'heading':h[2].strip()[:200],'level':len(h[1]),'start':h.start(),'end':headings[i+1].start() if i+1<len(headings) else len(body)})
    box=infobox(body);facts=[]
    if box and primary and primary in {n['id'] for n in s['nodes']}:
        nodes={n['id'] for n in s['nodes']}
        links=(resolution or {}).get('resolved_links',{})
        for field,pid in {**DATE_FIELDS,**LINK_FIELDS}.items():
            candidates=[x for x in box['fields'] if x['key']==field]
            if len(candidates)!=1 or pid not in props:continue
            f=candidates[0];raw=body[f['start']:f['end']]
            if field in DATE_FIELDS:
                value=explicit_date(raw,field);kind='date';origin='LOCAL_EXPLICIT_INFOBOX_DATE/1'
            else:
                value=links.get(exact_link(raw));kind='entity';origin='LOCAL_EXPLICIT_INFOBOX_LINK/1'
                if value not in nodes or value==primary:continue
            quote=body[f['field_start']:f['end']]
            if value and 5<=len(quote)<=500:
                fact={'source_id':s['source_id'],'subject_id':primary,'predicate':pid,'object':{'type':kind,'value':value},'statement':field+' = '+value,'context':{},'quote':quote,'start_offset':f['field_start'],'facets':facets,'origin':origin}
                enr_contract.validate_fact(fact,{s['source_id']:{'body':body,'nodes':nodes}},{tuple(x) for x in facets},props)
                facts.append(fact)
    return {'source_id':s['source_id'],'source_sha256':s['sha256'],'primary_qid':primary,'offset_unit':'unicode_codepoint','lead_end':headings[0].start() if headings else len(body),'sections':sections,'infobox':box,'table_starts':[m.start() for m in re.finditer(r'(?m)^[ \t]*\{\|',body)],'resolution':resolution,'local_fact_count':len(facts)},facts
