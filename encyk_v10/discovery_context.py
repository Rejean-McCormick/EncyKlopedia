"""Bridge discovery to SEL without promoting leads or changing the acquired scope.
Exact page/revision matches or QID-only leads with a separately attested
batch membership are attached as context, not as evidence. A bounded LINK preview never claims exhaustiveness.
"""
from pathlib import Path
from . import branch_discovery as bd, link_discovery as ld, document_selection as sel
from .production import digest, load
from encyk_v9 import codec


def build(root, rs, batch_id, campaign_id, dossier, wiki=None, limit=100):
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise ValueError('Invalid discovery context limit')
    folder, stock = sel.pages(root, rs, batch_id)
    rec = next(r for r in rs if r['batch_id'] == batch_id)
    report = bd.dossier_report(root, campaign_id, dossier, limit)
    if report['stale'] or not report['complete']:
        raise ValueError('Discovery context is stale or incomplete')
    if not report['definition_sha256'] or rec.get('dossier_definitions') != {dossier: report['definition_sha256']}:
        raise ValueError('Discovery context requires a batch exclusively pinned to this definition')
    matched = {}; leads = []; total = 0
    by_qid = {}
    for sid, source in stock.items():
        for qid in source['qids']:
            by_qid.setdefault(qid, []).append(sid)
    def add(coord, routes, title):
        nonlocal total
        total += 1
        sid = 'wiki-en:'+str(coord.get('page_id'))+':'+str(coord.get('revision_id'))
        entry = {'coordinate': coord, 'routes': routes, 'title': title}
        if sid in stock:
            # A page match does not attest that the candidate QID is correct.
            entry['qid_attested_in_batch'] = coord.get('qid') in stock[sid]['qids']
            entry['match_basis'] = 'EXACT_PAGE_REVISION'
            matched.setdefault(sid, []).append(entry)
        elif coord.get('page_id') is None and coord.get('revision_id') is None and coord.get('qid') in by_qid:
            # GRAPH/HUMAN coordinates have no page. Attach only to an already
            # attested batch QID, never infer a new page or semantic relation.
            for existing in by_qid[coord['qid']]:
                matched.setdefault(existing, []).append({**entry,'match_basis':'ATTESTED_BATCH_QID_ONLY','qid_attested_in_batch':True})
        else:
            leads.append(entry)
    for x in report['candidates']:
        add(x['coordinate'], x['routes'], x['title'])
    link_reports = []
    if wiki is not None:
        # Bound the whole operation (not only each source). Existing LINK
        # window can be invoked separately for complete exploration.
        for sid in list(stock)[:min(limit, 20)]:
            row = stock[sid]['row']
            result = ld.window(root, rs, batch_id, str(row['page_id']), str(row['revision_id']), wiki, min(limit,100))
            link_reports.append({k: result[k] for k in ('pin','complete','cursor','gaps','targets_total','rows_examined')})
            for x in result['candidates']:
                add({k:x.get(k) for k in ('qid','page_id','revision_id')}, [x['route']], x['title'])
    return {'format':'encyk.v10.sel-discovery-context/1','batch_id':batch_id,
            'batch_receipt_sha256':digest(folder/'receipt.json'),'dossier_id':dossier,
            'definition_sha256':report['definition_sha256'], 'discovery_campaign':campaign_id,
            'discovery_spec_sha256':report['campaign_spec_sha256'],
            'discovery_preview_truncated':report['preview_truncated'],
            'matched':matched,'unacquired_leads':leads,'candidate_groups':total,
            'link_windows':link_reports,'link_source_count':len(stock),
            'link_preview_incomplete':wiki is not None and (len(link_reports)<len(stock) or any(not x['complete'] for x in link_reports)),
            'publication_authorized':False,'note':'Discovery leads only; exact revision or separately attested batch QID matches supply context, not mapping approval, source admission or claims. Unacquired leads are not in SEL scope.'}


def validate(root, rs, batch_id, context):
    folder, stock = sel.pages(root, rs, batch_id)
    rec = next(r for r in rs if r['batch_id']==batch_id)
    if (context.get('format')!='encyk.v10.sel-discovery-context/1' or context.get('batch_id')!=batch_id
        or context.get('batch_receipt_sha256')!=digest(folder/'receipt.json')
        or context.get('publication_authorized') is not False
        or rec.get('dossier_definitions')!={context.get('dossier_id'):context.get('definition_sha256')}
        or not set(context['matched']).issubset(stock)):
        raise ValueError('Discovery context not pinned to the batch')
    return context
