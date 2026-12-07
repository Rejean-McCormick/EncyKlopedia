"""Optional contextual NOISE screening preview. Reuse V9 typed-route matcher.
No irreversible exclusion and no change to the V9 rules registry.
"""
from pathlib import Path
from contextlib import closing
from .production import load,digest,QID
from .document_selection import pages
from encyk_v9 import noise,codec
from encyk_v9.references import index_signature

def preview(root,rs,batch_id,index,rules_path):
    folder,stock=pages(root,rs,batch_id);idx=Path(index).resolve(strict=True);epoch=index_signature(idx);rules=load(rules_path)
    if not isinstance(rules,list) or len(rules)>100:raise ValueError('Expected at most 100 contextual rules')
    prepared=[]
    for rule in rules:
        if not isinstance(rule,dict) or set(rule)-{'batch_id','anchor','p31','reason','witnesses','include_subclasses','scope'} or rule.get('batch_id')!=batch_id or not isinstance(rule.get('anchor'),str) or not (QID.fullmatch(rule['anchor']) or (rule['anchor']=='*' and rule.get('scope')=='BATCH_TYPE_FAMILY')):raise ValueError('Rule must address this batch and an exact page-QID route or an explicit batch type family')
        if rule.get('scope','EXACT_ANCHOR') not in ('EXACT_ANCHOR','BATCH_TYPE_FAMILY') or (rule.get('scope')=='BATCH_TYPE_FAMILY')!=(rule['anchor']=='*'):raise ValueError('Invalid NOISE scope')
        if not isinstance(rule.get('p31'),list) or not rule['p31'] or any(not isinstance(q,str) or not QID.fullmatch(q) for q in rule['p31']):raise ValueError('Attested P31 types required')
        w=rule.get('witnesses');reason=rule.get('reason')
        if not isinstance(w,list) or any(not isinstance(x,str) or x not in stock for x in w) or len(set(w))<3 or not isinstance(reason,str) or not reason.strip() or type(rule.get('include_subclasses',False)) is not bool:raise ValueError('Three distinct source witnesses and reason required')
        prepared.append({**rule,'concept':batch_id,'origin':'ATTESTED_BATCH_PAGE_QID','path':'page-qid','p31':sorted(set(rule['p31']))})
    types={};ancestry={};matches=[set() for r in prepared];out={}
    with closing(noise.with_wd(idx)) as wd:
        for key,item in stock.items():
            details=[]
            for q in sorted(item['qids']):
                route={'concept':batch_id,'origin':'ATTESTED_BATCH_PAGE_QID','anchor':q,'path':'page-qid'};t=noise.types_for(wd,q,types);matched=[]
                for i,rule in enumerate(prepared):
                    if noise.match({**rule,'anchor':q} if rule.get('scope')=='BATCH_TYPE_FAMILY' else rule,route,t,wd,ancestry):matched.append(i);matches[i].add(key)
                details.append({'qid':q,'p31':sorted(t),'matching_rule_ordinals':matched})
            out[key]={'suggestion':'REVIEW_NOISE' if details and all(x['matching_rule_ordinals'] for x in details) else 'KEEP_ALTERNATIVE_ROUTE','routes':details}
    for i,rule in enumerate(prepared):
        if not set(rule['witnesses'])<=matches[i]:raise ValueError('Noise witnesses do not match actual routes/types: '+str(i))
        if rule.get('scope')=='BATCH_TYPE_FAMILY' and len({r['qid'] for sid in rule['witnesses'] for r in out[sid]['routes'] if i in r['matching_rule_ordinals']})<3:raise ValueError('Batch family requires three distinct matching anchors')
    if index_signature(idx)!=epoch:raise ValueError('Index changed during screening')
    return {'format':'encyk.v10.noise-preview/1','batch_id':batch_id,'batch_receipt_sha256':digest(folder/'receipt.json'),'index_signature':epoch,'rules_sha256':digest(rules_path),'suggestions':out,'preview_only':True,'publication_authorized':False}
