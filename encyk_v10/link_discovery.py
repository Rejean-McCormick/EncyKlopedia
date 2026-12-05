"""V9 LINK route on an explicitly chosen, byte-verified V10 source revision.
Links are documentary leads, never identity equivalences or assertions.
"""
from pathlib import Path
from contextlib import closing
import re
from .production import load, digest, safe, BATCH, QID
from .discovery import checked
from encyk_v9.references import ro, index_signature

LINK=re.compile(r'\[\[([^\[\]|#]+)')

def window(root,rs,batch_id,page,revision,wiki,limit=100,cursor=None):
    if not BATCH.fullmatch(batch_id) or not all(isinstance(x,str) and re.fullmatch('[0-9]+',x) for x in (page,revision)) or type(limit) is not int or not 1<=limit<=1000:raise ValueError('Invalid LINK window')
    rec=next((r for r in rs if r['batch_id']==batch_id),None)
    if rec is None:raise ValueError('Unknown committed batch')
    folder=safe(root/'batches',batch_id);mf=folder/'documentary-sources.json'
    if digest(mf)!=rec['files'].get(mf.name):raise ValueError('Unpinned document manifest')
    rows=[r for r in load(mf)['documents'] if str(r['page_id'])==page and str(r['revision_id'])==revision]
    if not rows:raise ValueError('Source revision unavailable')
    row=rows[0];rel=row['file'];h=row['body_sha256']
    if any(r['file']!=rel or r['body_sha256']!=h for r in rows):raise ValueError('Conflicting documentary coordinates')
    path=safe(folder,rel)
    if rec['files'].get(rel)!=h or digest(path)!=h:raise ValueError('Document bytes not pinned')
    if path.stat().st_size>64*1024*1024:raise ValueError('LINK source exceeds bounded read size')
    text=path.read_text(encoding='utf-8')
    wiki=Path(wiki).resolve(strict=True)
    pin={'batch_id':batch_id,'receipt_sha256':digest(folder/'receipt.json'),'page_id':page,'revision_id':revision,'body_sha256':h,'wiki_signature':index_signature(wiki)}
    # Preserve first occurrence per target, and its documentary offset. Namespaces/interwiki skipped as in V9.
    links={}
    for m in LINK.finditer(text):
        t=m.group(1).strip().replace(' ','_')
        if t and ':' not in t:links.setdefault(t,m.start(1))
    targets=list(links)
    pos=0
    if cursor is not None:
        if cursor.get('pin')!=pin or type(cursor.get('position')) is not int or not 0<=cursor['position']<=len(targets):raise ValueError('LINK cursor stale or invalid')
        pos=cursor['position']
    out=[];gaps=[];end=min(pos+limit,len(targets))
    with closing(ro(wiki)) as db:
        for t in targets[pos:end]:
            found=checked(db,'SELECT page_id,title,latest_revision FROM wiki_pages WHERE title=? AND ns=0 AND redirect=0 ORDER BY page_id LIMIT 2',(t,),'wiki_pages','title')
            if len(found)!=1 or found[0][2] is None:
                gaps.append({'target':t,'offset':links[t],'reason':'NO_EXACT_PAGE' if not found else 'AMBIGUOUS_OR_UNVERSIONED_PAGE'});continue
            r=found[0];qs=checked(db,'SELECT DISTINCT qid FROM wiki_qid WHERE page_id=? ORDER BY qid LIMIT 2',(r[0],),'wiki_qid','page_id')
            qid=qs[0][0] if len(qs)==1 and QID.fullmatch(qs[0][0] or '') else None
            out.append({'page_id':str(r[0]),'revision_id':str(r[2]),'title':r[1],'qid':qid,'route':{'family':'LINK','anchor':f'wiki-en:{page}:{revision}','target':t,'offset':links[t]},'state':'DISCOVERY_CANDIDATE'})
    if index_signature(wiki)!=pin['wiki_signature'] or digest(path)!=h:raise ValueError('LINK inputs changed during discovery')
    return {'format':'encyk.v10.link-discovery/1','pin':pin,'rows_examined':end-pos,'targets_total':len(targets),'candidates':out,'gaps':gaps,'complete':end==len(targets),'cursor':{'pin':pin,'position':end},'publication_authorized':False}
