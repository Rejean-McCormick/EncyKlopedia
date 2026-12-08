"""Measured pack sizes and explicitly optional token estimate; no model-specific
capacity assumption and no corpus mutation. Original bytes remain evidence."""
from math import ceil


def profile(files,scope,*,tokenizer=None):
    corpus={s['file'] for s in scope}
    raw={k:v.encode('utf8') if isinstance(v,str) else v for k,v in files.items()}
    if not corpus<=raw.keys():raise ValueError('Missing corpus in workload profile')
    groups={'corpus':0,'human_mesh':0,'semantic_frame':0,'instructions':0,'sdk':0,'other':0}
    for name,body in raw.items():
        group='corpus' if name in corpus else 'human_mesh' if name=='human_mesh.json' else 'semantic_frame' if name in ('properties.json','mesh-definitions.json','data.template.json') else 'instructions' if name.endswith('.md') else 'sdk' if name.startswith('encyk_v9/') else 'other'
        groups[group]+=len(body)
    words=sum(len(raw[name].decode('utf8').split()) for name in corpus)
    result={'format':'encyk.v10.workload/1','source_count':len(scope),'corpus_words':words,'payload_utf8_bytes_by_group':groups,'payload_uncompressed_bytes':sum(groups.values()),'manifest_and_external_library_excluded':True,'token_estimate':None,'tokenizer':None}
    if tokenizer is not None:
        # Optional caller-supplied tokenizer, not installed or downloaded implicitly.
        name,encode=tokenizer
        result['tokenizer']=name;result['token_estimate']=sum(len(encode(body.decode('utf8'))) for body in raw.values())
    else:
        # A range of arithmetic scenarios, not tokenizer measurements or bounds.
        result['token_scenarios_by_bytes_per_token']={str(n):ceil(sum(groups.values())/n) for n in (3,4,5)}
    return result

# Transport and extraction policy, not a model context-size guarantee.
TARGET_WORDS=70000
UPPER_WORDS=80500
CORPUS_BYTE_CAP=100*1024*1024
WINDOW_POLICY='contiguous-upper-fill/1'


def fits_next(count, words, size, next_words, next_size, *, legacy=False):
    """A complete oversized article is isolated, never truncated or skipped."""
    if next_size>CORPUS_BYTE_CAP:
        if count:return False
        raise ValueError('Source exceeds ENR transport limit')
    if not count:return True
    return (not legacy or words<TARGET_WORDS) and words+next_words<=UPPER_WORDS and size+next_size<=CORPUS_BYTE_CAP


def plan(sources, article_cap, *, legacy=False):
    """Read-only ordered simulation; sources are (words, UTF-8 bytes)."""
    if type(article_cap) is not int or not 1<=article_cap<=60:raise ValueError('Invalid article cap')
    result=[];start=0;count=words=size=0
    for n,b in sources:
        if count and (count==article_cap or not fits_next(count,words,size,n,b,legacy=legacy)):
            result.append({'offset':start,'count':count,'words':words,'bytes':size});start+=count;count=words=size=0
        fits_next(count,words,size,n,b,legacy=legacy)
        count+=1;words+=n;size+=b
    if count:result.append({'offset':start,'count':count,'words':words,'bytes':size})
    return result


def mission_report(root, mission_ids, *, historical_article_cap=None):
    """Audit existing packs without changing missions, returns or collection."""
    import re
    from encyk_v9 import sdk,codec
    if not mission_ids or len(set(mission_ids))!=len(mission_ids):raise ValueError('Specify distinct ENR missions')
    if historical_article_cap is not None and (type(historical_article_cap) is not int or not 1<=historical_article_cap<=60):raise ValueError('Invalid historical article cap')
    rows=[]; groups={}; seen=set()
    for mid in mission_ids:
        if not re.fullmatch(r'ENR-[0-9a-f]{32}',mid):raise ValueError('Invalid mission ID')
        m,fs=sdk.read_pack(root/'missions'/mid/'mission.zip')
        if m['mission_id']!=mid or m['kind']!='ENR':raise ValueError('Invalid mission identity')
        fs.pop('manifest.json');p=profile(fs,m['source_scope']);lengths=[]
        for s in m['source_scope']:
            raw=fs[s['file']]
            if codec.sha(raw)!=s['sha256']:raise ValueError('Source hash mismatch')
            lengths.append((len(raw.decode('utf8').split()),len(raw)))
        rows.append({'mission_id':mid,'manifest_sha256':m['manifest_sha256'],'workload':p,'source_word_budget':m.get('source_word_budget'),'source_lengths':[{'source_id':s['source_id'],'words':n,'bytes':b} for s,(n,b) in zip(m['source_scope'],lengths)]})
        # Do not combine unrelated selection scopes or unproven manual windows.
        key=(m.get('batch_id'),m.get('selection_mission_id'),m.get('campaign_sha256'))
        if key[1] is not None:
            groups.setdefault(key,[]).append((m['document_offset'],m['next_offset'],lengths,m.get('source_word_budget',{}).get('article_cap')))
        seen.update((s['source_id'],s['sha256']) for s in m['source_scope'])
    comparisons=[]
    for key,windows in sorted(groups.items(),key=lambda x:str(x[0])):
        windows.sort(key=lambda x:x[0]);caps={w[3] for w in windows}
        if len(caps)!=1 or any(w[1]-w[0]!=len(w[2]) for w in windows) or any(a[1]!=b[0] for a,b in zip(windows,windows[1:])):continue
        cap=caps.pop();cap_origin='manifest'
        if cap is None:
            if historical_article_cap is None:continue
            cap=historical_article_cap;cap_origin='caller_supplied_historical_assumption'
        sources=[s for w in windows for s in w[2]]
        comparisons.append({'batch_id':key[0],'selection_mission_id':key[1],'campaign_sha256':key[2],'first_offset':windows[0][0],'end_offset':windows[-1][1],'observed_missions':len(windows),'article_cap':cap,'article_cap_origin':cap_origin,'legacy_same_cap':len(plan(sources,cap,legacy=True)),'upper_fill_same_cap':len(plan(sources,cap)),'upper_fill_cap_60':len(plan(sources,60))})
    return {'format':'encyk.v10.enr-workload-report/1','missions':rows,'unique_source_revisions_with_hash':len(seen),'corpus_words_occurrences':sum(r['workload']['corpus_words'] for r in rows),'ordered_window_simulations':comparisons,'scope_note':'Observed contiguous prefixes only; no forecast of model capacity or extraction quality; no cross-SEL packing.','publication_authorized':False}
