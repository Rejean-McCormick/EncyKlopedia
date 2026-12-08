"""On-demand industrial accounting, using committed local artifacts only.
No source-index access, no semantic consolidation, no inferred global denominator.
Caller owns the collection lock. Alternatives never contribute to original totals.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from encyk_v9 import sdk, codec
from . import production as p, operations, document_selection as sel, foundation_feed


def alternatives(root, originals):
    rows=[]
    for path in sorted((root/'documentary-reprojections').glob('*/*/receipt.json')):
        mid,version=path.parent.parent.name,path.parent.name
        if version.startswith('pending-'):continue
        r=p.load(path);original=originals.get(mid)
        if original is None or r.get('format')!='encyk.v10.reprojection/1' or r.get('mission_id')!=mid or r.get('version_sha256')!=version or r.get('publication_authorized') is not False or r.get('canonical_admission') is not False or r.get('accumulation_semantics')!='ALTERNATIVE_VERSION_NOT_ADDITIVE' or r.get('native_checks')!='PASS':raise ValueError('Invalid alternative '+str(path))
        origin=p.digest(root/'documentary-candidates'/mid/'receipt.json')
        expected=codec.sha(codec.dumps({'source_receipt_sha256':origin,'partner_files':r['partner_files'],'procedure':'encyk.v10.reprojection/1'}))
        if version!=expected or r['original_receipt_sha256']!=origin or r['original_assertions']!=original['assertions']:raise ValueError('Alternative origin mismatch '+mid)
        for name,h in r['files'].items():
            if p.digest(p.safe(path.parent,name))!=h:raise ValueError('Alternative file modified '+name)
        if 'native-report.json' not in r['files']:raise ValueError('Missing alternative native report')
        p.assert_native(path.parent/'native-report.json',{mid})
        rows.append({'mission_id':mid,'version_sha256':version,'original_assertions':r['original_assertions'],'alternative_assertions':r['reprojected_assertions'],'delta':r['reprojected_assertions']-r['original_assertions'],'deferred':r['reprojected_deferred']})
    return rows


def report(root):
    rs=p.receipts(root);ds=operations.documentary_receipts(root);originals={r['mission_id']:r for r in ds};batches={r['batch_id']:r for r in rs};data={};pack_hashes={}
    for bid,r in batches.items():
        docs={}
        path=root/'batches'/bid/'documentary-sources.json'
        if path.is_file():
            if 'documentary-sources.json' not in r['files']:raise ValueError('Unpinned source inventory '+bid)
            for d in p.load(path)['documents']:
                sid='wiki-en:'+str(d['page_id'])+':'+str(d['revision_id']);h=d['body_sha256']
                if sid in docs and docs[sid]!=h:raise ValueError('Conflicting source hash '+bid)
                docs[sid]=h
        data[bid]={'docs':docs,'decisions':defaultdict(set),'returned':set(),'prepared':set(),'coverage':Counter(),'counts':Counter()}
        pack_hashes[bid]=p.digest(root/'batches'/bid/'receipt.json')
    def validate(m,path,kind):
        bid=m['batch_id']
        if m['mission_id']!=path.parent.name or m['kind']!=kind or bid not in data or m['batch_receipt_sha256']!=pack_hashes[bid]:raise ValueError('Mission scope mismatch '+str(path))
        return data[bid]
    for path in sorted((root/'selections').glob('*/result.json')):
        pack=path.parent/'mission.zip';m,_=sdk.read_pack(pack);x=validate(m,pack,'SEL');sel.selected(root,rs,m['mission_id'],m['batch_id']);r=p.load(path)
        for c in m['candidates']:
            sid=c['candidate_id']
            if x['docs'].get(sid)!=c['body_sha256']:raise ValueError('Selection source mismatch '+sid)
            x['decisions'][sid].add(r['outcomes'][sid]['state'])
        x['counts']['sel_completed']+=1
    seen=set();all_returned=set()
    for path in sorted((root/'missions').glob('*/mission.zip')):
        if not operations.MID.fullmatch(path.parent.name):continue
        m,files=sdk.read_pack(path);x=validate(m,path,'ENR');mid=m['mission_id'];r=originals.get(mid);ids=set()
        for s in m['source_scope']:
            sid=s['source_id']
            if x['docs'].get(sid)!=s['sha256'] or codec.sha(files[s['file']])!=s['sha256'] or sid in ids:raise ValueError('ENR source mismatch '+sid)
            ids.add(sid)
        if r is None:x['prepared'].update(ids);x['counts']['enr_open']+=1;continue
        seen.add(mid);folder=root/'documentary-candidates'/mid
        ret=p.load(folder/'return.json');cov=p.load(folder/'coverage.json')
        if r['batch_id']!=m['batch_id'] or ret.get('manifest_sha256')!=m['manifest_sha256'] or codec.sha(codec.dumps(ret))!=r['return_logical_sha256'] or not {'return.json','coverage.json'}<=set(r['files']) or set(cov)-ids:raise ValueError('Return scope mismatch '+mid)
        x['returned'].update(ids);all_returned.update((sid,x['docs'][sid]) for sid in ids);x['coverage'].update(cov.get(sid,{}).get('state','MISSING') for sid in ids)
        x['counts'].update({'enr_completed':1,'source_occurrences':len(ids),'words':sum(len(files[s['file']].decode('utf8').split()) for s in m['source_scope']),'facts':len(ret['facts']),'proposals':len(ret.get('proposals',[])),'original_assertions':r['assertions'],'deferred':r['deferred'],'local_precompiled_facts':r.get('local_precompiled_facts',0)})
    if seen!=set(originals):raise ValueError('Missing original ENR mission')
    rows=[];totals=Counter();coverage=Counter()
    for bid,r in batches.items():
        x=data[bid];selected={k for k,v in x['decisions'].items() if 'SELECT' in v};returned=x['returned'];prepared=x['prepared'];counts=x['counts'];totals.update(counts);coverage.update(x['coverage'])
        rows.append({'batch_id':bid,'phase':r['phase'],'subjects':len(set(r['qids'])),'acquired_sources':len(x['docs']),'sel_decided':len(x['decisions']),'selected':len(selected),'hold_observed':sum('HOLD' in v for v in x['decisions'].values()),'reject_observed':sum('REJECT' in v for v in x['decisions'].values()),'multiple_decisions':sum(len(v)>1 for v in x['decisions'].values()),'selected_returned':len(selected&returned),'selected_prepared_not_returned':len((selected&prepared)-returned),'selected_not_prepared_or_returned':len(selected-returned-prepared),'unique_returned':len(returned),'returned_without_select_observed':len(returned-selected),'declared_coverage':dict(x['coverage']),**dict(counts)})
    inv=operations.inventory(root,rs,ds);phases={phase:{'batches':sum(r['phase']==phase for r in rs),'unique_subjects':len({q for r in rs if r['phase']==phase for q in r['qids']}),'wikidata_assertions':sum(r['assertions'] for r in rs if r['phase']==phase),'source_revisions':len({(sid,h) for r in rs if r['phase']==phase for sid,h in data[r['batch_id']]['docs'].items()}),'global_total':None} for phase in p.PHASES}
    alt=alternatives(root,originals)
    return {'format':'encyk.v10.industrial-progress/1','generated_at':datetime.now(timezone.utc).isoformat(),'phases':phases,'foundation_feed':foundation_feed.state(root),'mesh':{k:inv['counts'][k] for k in ('dossiers','defined','current_definition_has_batch')},'branches':inv['branches'],'batches':rows,'original_documentary':{**{k:totals[k] for k in ('enr_completed','enr_open','source_occurrences','words','facts','proposals','original_assertions','deferred','local_precompiled_facts')},'unique_source_revisions_returned':len(all_returned),'declared_coverage':dict(coverage)},'alternative_versions':alt,'alternative_missions':len({r['mission_id'] for r in alt}),'publication_authorized':False,'independent_qualification':'NOT_ESTABLISHED','limits':'Local batch/revision counts, not global source coverage. SELECT observed historically, not latest decision; one source may have several decisions. Returned is not exhaustive. Original occurrences, alternative versions non-additive. No source index scan; hashes verified on demand.'}
