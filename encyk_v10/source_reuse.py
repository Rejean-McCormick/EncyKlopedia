"""Reuse exact verified source records, never infer identity or merge knowledge."""
from __future__ import annotations
import json
from pathlib import Path
from .production import load,digest,safe,write,QID
from encyk_v9 import codec

def matching_batches(root,rs,pin):
    for r in rs:
        folder=root/'batches'/r['batch_id'];s=load(folder/'selection.json')
        if s['pin'].get('source_inputs')==pin.get('source_inputs') and not s.get('source_provenance'):
            yield r,folder

def prepare_raw(root,rs,pin,selected,pending):
    """Use the existing Kristalizer JSONL transport only when every QID is present.
    A partially covered selection falls back to the original indexed dump.
    """
    wanted=set(selected);found={};origins={};total=0
    if not wanted:return None
    for r,folder in matching_batches(root,rs,pin):
        if not (wanted-found.keys()).intersection(r['qids']):continue
        path=folder/'candidate/raw-entities.jsonl';rel='candidate/raw-entities.jsonl'
        if rel not in r['files'] or digest(path)!=r['files'][rel]:raise ValueError('Prior raw file not pinned')
        with path.open('rb') as f:
            for line in f:
                x=json.loads(line);q=x.get('id')
                if q not in wanted:continue
                if not QID.fullmatch(q) or x.get('type')!='item' or not isinstance(x.get('claims'),dict):raise ValueError('Invalid cached entity')
                normalized=codec.dumps(x).encode('utf-8')
                if q in found and found[q]!=normalized:raise ValueError('Conflicting source records in same source generation: '+q)
                if q not in found:total+=len(normalized)+1
                if total>128*1024*1024:return None
                found[q]=normalized;origins[q]={'batch_id':r['batch_id'],'raw_sha256':r['files'][rel]}
        if wanted<=found.keys():break
    if wanted!=found.keys():return None
    dest=pending/'reused-entities.jsonl';data=b''.join(found[q]+b'\n' for q in sorted(wanted,key=lambda q:int(q[1:])))
    codec.atomic(dest,data);proof={'file':dest.name,'sha256':digest(dest),'origins':origins,'count':len(found),'status':'EXACT_COMPLETE_CACHE'};write(pending/'source-reuse.json',proof)
    return dest

def documents(root,rs,pin):
    result={}
    for r,folder in matching_batches(root,rs,pin):
        p=folder/'documentary-sources.json'
        if 'documentary-sources.json' not in r['files']:continue
        if digest(p)!=r['files']['documentary-sources.json']:raise ValueError('Prior document manifest changed')
        for row in load(p)['documents']:
            key=(str(row['page_id']),str(row['revision_id']))
            rel=row['file']
            if r['files'].get(rel)!=row['body_sha256']:raise ValueError('Prior document not pinned')
            if key in result and result[key][0]['body_sha256']!=row['body_sha256']:raise ValueError('Conflicting document revisions')
            result[key]=(row,safe(folder,rel),r['batch_id'])
    return result
