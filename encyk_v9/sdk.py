"""Offline SDK shared by native missions and correction packs."""
import argparse,re
from pathlib import Path
from .codec import loads,dumps,unpack,pack,sha,atomic
from .validation import fact,sel_decision

def read_pack(path):
    files=unpack(Path(path).read_bytes());manifest='repair.json' if 'repair.json' in files else 'manifest.json';m=loads(files[manifest]);h=m['manifest_sha256'];payload={k:v for k,v in m.items() if k!='manifest_sha256'}
    if sha(dumps(payload))!=h or set(files)!=set(m['files'])|{manifest} or any(sha(files[n])!=v for n,v in m['files'].items()):raise ValueError('Manifest invalide')
    return m,files

def build(m,files,data):
    sources={x['source_id']:{'nodes':{n['id'] for n in x['nodes']},'body':files[x['file']].decode('utf8')} for x in m.get('source_scope',[])};facets={tuple(x) for x in m.get('facets',[])}
    if m['format']=='encyk.v9.repair-pack/1':
        allowed={x['ordinal']:x['source_id'] for x in m['issues']};seen=set()
        for item in data['corrections']:
            i=item['ordinal'];f=item['fact']
            if i not in allowed or i in seen or f.get('source_id')!=allowed[i]:raise ValueError('Issue hors scope')
            fact(f,sources,facets);seen.add(i)
        data.update({k:m[k] for k in ('generation_id','request_id','manifest_sha256','original_return_hash')});data.update(format='encyk.v9.repair/1',canonical_admissions=0,publication_authorized=False);return pack({'repair-return.json':dumps(data)})
    contract = None
    if m.get('enr_input_contract'):
        from . import enr_contract
        if not enr_contract.enabled(m):raise ValueError('Contrat ENR inconnu')
        contract = enr_contract
        data = contract.normalize(m,data)
        data = contract.merge_local_facts(m,files,data)
    data.update({k:m[k] for k in ('generation_id','mission_id','manifest_sha256','kind')});data.update(format='encyk.v9.return/1',canonical_admissions=0,publication_authorized=False)
    if m['kind']=='ENR':
        properties=set(loads(files['properties.json'])) if contract else None
        for i,f in enumerate(data['facts']):
            try:
                if contract:
                    values=contract.validate_fact(f,sources,facets,properties,manifest=m)
                    if values[-1]:
                        if 'start_offset' in f:f['original_start_offset']=f['start_offset']
                        f['start_offset']=values[-2]
                else:fact(f,sources,facets)
            except Exception as e:raise ValueError(f'Fait {i}: {e}') from e
    else:
        allowed={x['candidate_id']:set(x['route_ids']) for x in m['candidates']};seen=set()
        for d in data['decisions']:
            cid,choice,reason,route=sel_decision(d,allowed);rs={route} if route else allowed[cid]
            if any((cid,r) in seen for r in rs):raise ValueError('Décision répétée')
            seen.update((cid,r) for r in rs)
    return pack({'return.json':dumps(data)})
def default_return_name(m):
    """Transport name from the verified mission manifest, never the input filename."""
    mid=m.get('mission_id');kind=m.get('kind')
    if m.get('format')!='encyk.v9.pack/1' or kind not in ('SEL','ENR') or not isinstance(mid,str) or not re.fullmatch(kind+r'-[0-9a-f]{32}',mid):
        raise ValueError('Destination explicite requise pour ce type de pack')
    return mid+'_RETURN.zip'

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['inspect','build','validate','read','locate','read-span','read-prepared','read-annex','locate-prepared']);p.add_argument('mission');p.add_argument('--data');p.add_argument('--out');p.add_argument('--source');p.add_argument('--quote');p.add_argument('--start',type=int);p.add_argument('--end',type=int);p.add_argument('--annex-id',type=int);a=p.parse_args();m,files=read_pack(a.mission)
    if a.action=='inspect':print(dumps(m));return
    if a.action in ('read','locate','read-span','read-prepared','read-annex','locate-prepared'):
        s=next((x for x in m.get('source_scope',[]) if x['source_id']==a.source),None)
        if not s:raise ValueError('Source hors scope')
        body=files[s['file']].decode('utf8')
        if a.action in ('read-prepared','read-annex','locate-prepared'):
            if m.get('reading_view',{}).get('format')!='encyk.enr.reading-view/1':raise ValueError('Vue préparée non épinglée à cette mission; utiliser read')
            from . import reading_view
            if sha(body)!=s['sha256']:raise ValueError('Source hash mismatch')
            view=reading_view.reading(body)
            if a.action=='read-prepared':print(view['body'],end='');return
            if a.action=='read-annex':
                rows=view['annex']
                if a.annex_id is not None:
                    rows=[r for r in rows if r['id']==a.annex_id]
                    if not rows:raise ValueError('Annexe inconnue')
                print(dumps({'source_id':a.source,'state':view['state'],'annex':rows}));return
            if not a.quote:raise ValueError('Citation requise')
            print(dumps(reading_view.locate(view,a.quote,a.start)));return
        if a.action=='read':print(body);return
        if a.action=='read-span':
            if a.start is None or a.end is None or not 0<=a.start<a.end<=len(body):raise ValueError('Intervalle Unicode invalide')
            print(body[a.start:a.end],end='');return
        if not a.quote:raise ValueError('Citation requise')
        offsets=[];start=0
        while True:
            off=body.find(a.quote,start)
            if off<0:break
            offsets.append(off);start=off+1
        print(dumps({'source_id':a.source,'offsets':offsets,'unique':len(offsets)==1}));return
    payload=Path(a.data).read_bytes()
    if a.action=='validate' and Path(a.data).suffix.lower()=='.zip':
        bundle=unpack(payload)
        if set(bundle)!={'return.json'}:raise ValueError('return.json seul attendu')
        data=loads(bundle['return.json'])
        if data.get('format')!='encyk.v9.return/1' or any(data.get(k)!=m[k] for k in ('mission_id','generation_id','manifest_sha256','kind')) or type(data.get('canonical_admissions')) is not int or data['canonical_admissions']!=0 or data.get('publication_authorized') is not False:raise ValueError('Enveloppe de retour invalide')
        build(m,files,data);print('VALIDATED');return
    raw=build(m,files,loads(payload))
    if a.action=='validate':print('VALIDATED');return
    out=a.out or default_return_name(m)
    atomic(out,raw);print(out)
if __name__=='__main__':main()
