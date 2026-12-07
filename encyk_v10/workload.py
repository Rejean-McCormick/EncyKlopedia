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
