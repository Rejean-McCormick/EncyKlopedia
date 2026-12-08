"""Reversible reading aid, not a MediaWiki renderer or source of proof.
Original UTF-8 corpus stays pinned. Reference and comment blocks remain accessible.
All coordinates are Unicode code points. No external dependency or source access.
"""
import re
from .codec import sha

VERSION='encyk.enr.reading-view/1'
MAX_CHARS=4_000_000
MARK='⟦ENR-'
OPAQUE='nowiki|pre|syntaxhighlight|source|math|gallery|code|chem|score|templatedata|timeline|graph|mapframe|maplink|poem|hiero|indicator|includeonly|noinclude|onlyinclude'
START=re.compile(r'<!--|<(ref|'+OPAQUE+r')\b',re.I)
TAG=re.compile(r'''<([a-z]+)\b(?:[^<>"']|"[^"<>]*"|'[^'<>]*')*>''',re.I)

def reading(body):
    """Move complete refs/comments to an annex. Leave literal tags untouched.
    Fall back to original if ambiguous or too large; never guess malformed spans.
    """
    def original(reason):return {'format':VERSION,'body':body,'annex':[],'state':reason,'source_sha256':sha(body)}
    if len(body)>MAX_CHARS:return original('ORIGINAL_SIZE_LIMIT')
    if MARK in body:return original('ORIGINAL_MARKER_COLLISION')
    last=pos=length=0;parts=[];annex=[]
    while (m:=START.search(body,pos)) is not None:
        a=m.start();kind=m.group(1)
        if kind is None:
            b=body.find('-->',a+4)
            if b<0:return original('ORIGINAL_AMBIGUOUS_MARKUP')
            b+=3;kind='comment'
        else:
            kind=kind.lower();tag=TAG.match(body,a)
            if not tag or tag.group(1).lower()!=kind:return original('ORIGINAL_AMBIGUOUS_MARKUP')
            b=tag.end()
            if not tag.group().rstrip().endswith('/>'):
                close=re.compile(r'</'+kind+r'\s*>',re.I).search(body,b)
                if not close:return original('ORIGINAL_AMBIGUOUS_MARKUP')
                # Literal contents are never interpreted as references. Nested ref
                # syntax is ambiguous and must not be moved.
                if kind=='ref' and re.search(r'<ref\b|<!--|<nowiki\b',body[b:close.start()],re.I):return original('ORIGINAL_AMBIGUOUS_MARKUP')
                b=close.end()
        pos=b
        if kind not in ('comment','ref'):continue
        marker=f'{MARK}{len(annex)+1}⟧'
        if len(body[a:b].encode('utf8'))<=len(marker.encode('utf8')):continue
        prefix=body[last:a];parts.extend((prefix,marker));length+=len(prefix)
        annex.append({'id':len(annex)+1,'kind':kind,'start':a,'end':b,'view_start':length,'view_end':length+len(marker),'marker':marker,'text':body[a:b]})
        length+=len(marker);last=b
    parts.append(body[last:]);view=''.join(parts)
    return {'format':VERSION,'body':view,'annex':annex,'state':'PREPARED' if annex else 'ORIGINAL_NO_GAIN','source_sha256':sha(body)}

def reconstruct(view):
    text=view['body'];parts=[];last=0
    for r in view['annex']:
        a,b=r['view_start'],r['view_end']
        if a<last or text[a:b]!=r['marker']:raise ValueError('Reading marker mismatch')
        parts.extend((text[last:a],r['text']));last=b
    parts.append(text[last:]);body=''.join(parts)
    if sha(body)!=view['source_sha256']:raise ValueError('Reading view source mismatch')
    return body

def locate(view,quote,start=None):
    """Map an unchanged contiguous excerpt only. Cross-marker proof must be
    obtained from the original with read-span, never by joining fragments."""
    if not isinstance(quote,str) or not 5<=len(quote)<=500:raise ValueError('Citation de 5 à 500 caractères requise')
    text=view['body']
    if start is None:
        start=text.find(quote)
        if start<0 or text.find(quote,start+1)>=0:raise ValueError('Citation absente ou ambiguë dans la vue; préciser --start')
    if type(start) is not int or start<0 or text[start:start+len(quote)]!=quote:raise ValueError('Offset de vue invalide')
    end=start+len(quote);delta=0
    for r in view['annex']:
        if r['view_start']<end and r['view_end']>start:raise ValueError('Citation traverse une annexe; utiliser read ou read-span sur le corpus original')
        if r['view_end']<=start:delta+=r['end']-r['start']-(r['view_end']-r['view_start'])
    source_start=start+delta
    if reconstruct(view)[source_start:source_start+len(quote)]!=quote:raise ValueError('Correspondance de preuve invalide')
    return {'quote':quote,'start_offset':source_start,'end_offset':source_start+len(quote),'source_sha256':view['source_sha256']}

def metrics(view):
    original=reconstruct(view);a=len(original.encode('utf8'));b=len(view['body'].encode('utf8'))
    return {'format':VERSION,'state':view['state'],'original_utf8_bytes':a,'reading_utf8_bytes':b,'reading_bytes_saved':a-b,'annex_blocks':len(view['annex']),'annex_utf8_bytes':sum(len(r['text'].encode('utf8')) for r in view['annex']),'source_sha256':view['source_sha256']}
