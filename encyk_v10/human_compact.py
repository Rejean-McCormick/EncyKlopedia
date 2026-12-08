"""Lossless operational compact partitions, not a new native Kristal format."""
from __future__ import annotations
import gzip, hashlib, json, re, shutil, subprocess, sys
from pathlib import Path

OMIT = {'candidate/source-entities.jsonl', 'candidate/lexical-observations.json', 'candidate/source-catalog.json'}
FORMAT = 'encyk.human-compact-part/1'

def require(condition, message):
    if not condition:
        raise ValueError(message)

def load(path):
    return json.loads(path.read_bytes())

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')

def safe_file(root, rel):
    require(isinstance(rel, str) and re.fullmatch(r'(?:candidate/)?[a-z][a-z0-9.-]*', rel), 'Unsafe relative path')
    path = root / rel
    require(path.resolve().is_relative_to(root.resolve()) and not path.is_symlink(), 'Unsafe file path')
    return path

def json_write(path, value):
    path.write_bytes(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2).encode('utf-8') + b'\n')

def source_records(root, name, receipt):
    folder = root/'acquisition'/name
    manifest_path = folder/'manifest.json'; raw_path = folder/'entities.jsonl.gz'
    require(sha(manifest_path) == receipt['source_manifest_sha256'], 'Source manifest changed')
    manifest = load(manifest_path)
    require(manifest['sha256'] == receipt['source_gzip_sha256'] == sha(raw_path), 'Source gzip changed')
    require(manifest['compressed_bytes'] == raw_path.stat().st_size, 'Source size changed')
    meta = {x['qid']:x for x in manifest['records']}
    require(len(meta) == len(manifest['records']) == receipt['humans'] and set(meta) == {'Q'+str(q) for q in manifest['qids']}, 'Source membership mismatch')
    records = {}; total = 0
    with gzip.open(raw_path,'rb') as f:
        while True:
            line = f.readline(25000002)
            if not line: break
            total += len(line)
            require(len(line)<=25000001 and total<=512*1024**2 and line.endswith(b'\n'), 'Source budget or boundary violation')
            raw = line[:-1]; obj = json.loads(raw); q = obj['id']; m = meta.get(q)
            require(m is not None and q not in records and obj.get('type') == 'item' and isinstance(obj.get('claims'),dict), 'Invalid record')
            require(len(raw)==m['raw_bytes'] and hashlib.sha256(raw).hexdigest()==m['sha256'], 'Record hash mismatch')
            records[q] = obj
    require(set(records)==set(meta) and sha(manifest_path)==receipt['source_manifest_sha256'] and sha(raw_path)==receipt['source_gzip_sha256'], 'Source incomplete or changed')
    return records

def pretty_restore(value, dest, expected):
    text = json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n'
    for sep in ('\n','\r\n'):
        data = text.replace('\n',sep).encode('utf-8')
        if hashlib.sha256(data).hexdigest() == expected:
            dest.write_bytes(data); return
    raise ValueError('Reconstruction mismatch: '+str(dest))

def unpack_part(root, packed, dest, expected_manifest_sha):
    mp=packed/'compact.json'
    require(sha(mp)==expected_manifest_sha, 'Compact manifest changed')
    m=load(mp); receipt_path=packed/'receipt.json'; receipt=load(receipt_path)
    require(m['format']==FORMAT and m['part']==packed.name and re.fullmatch(r'part-[0-9]{8}',packed.name), 'Invalid compact manifest')
    require(sha(receipt_path)==m['receipt_sha256'] and receipt['publication_authorized'] is False, 'Receipt mismatch')
    files=receipt['files']; stored=m['stored']; sizes=m['sizes']
    require(set(files)==set(sizes)==set(stored)|OMIT and not set(stored)&OMIT, 'File coverage mismatch')
    require(sum(sizes.values())==receipt['output_bytes'], 'Byte count mismatch')
    require({p.relative_to(packed).as_posix() for p in packed.rglob('*') if p.is_file()}=={'compact.json','receipt.json'}|{rel+'.gz' for rel in stored}, 'Unexpected compact file')
    records=source_records(root,packed.name,receipt)
    dest.mkdir(); (dest/'candidate').mkdir()
    for rel, digest in stored.items():
        src=safe_file(packed,rel+'.gz'); target=safe_file(dest,rel)
        require(sha(src)==digest, 'Compressed hash mismatch: '+rel)
        n=0
        with gzip.open(src,'rb') as f, target.open('xb') as out:
            for block in iter(lambda:f.read(1024*1024),b''):
                n+=len(block);require(n<=sizes[rel], 'Inflated size exceeds receipt: '+rel);out.write(block)
        require(n==sizes[rel] and sha(target)==files[rel] and sha(src)==digest, 'Restored hash mismatch: '+rel)
    candidate=dest/'candidate'
    with (candidate/'source-entities.jsonl').open('xb') as f:
        for q in sorted(records): f.write(canonical(records[q])+b'\n')
    pretty_restore({q:{k:r.get(k,{}) for k in ('labels','aliases','descriptions')} for q,r in records.items()}, candidate/'lexical-observations.json',files['candidate/lexical-observations.json'])
    proofs=load(candidate/'statement-proofs.json');report=load(candidate/'report.json')
    catalog={'format':'kristal.source-catalog/2.0.0','sources':[{'id':p['KS'],'title':'Wikidata statement '+p['statement_id'],'kind':'wikidata-statement-observation','locator':'sources/wikidata/statement-proofs.json','entity_sha256':p['entity_sha256'],'statement_sha256':p['statement_sha256'],'statement_id':p['statement_id'],'source_snapshot':report['source_snapshot']} for p in proofs]}
    pretty_restore(catalog,candidate/'source-catalog.json',files['candidate/source-catalog.json'])
    for rel,digest in files.items():
        f=safe_file(dest,rel);require(f.stat().st_size==sizes[rel] and sha(f)==digest, 'Final reconstruction mismatch: '+rel)
    require(sha(mp)==expected_manifest_sha and sha(receipt_path)==m['receipt_sha256'], 'Compact input changed')
    shutil.copyfile(receipt_path,dest/'receipt.json')
    require(sha(dest/'receipt.json')==m['receipt_sha256'], 'Restored receipt mismatch')
    return len(files)+1

def run_native(framework, part, output):
    tool=framework/'tools/v11/qualify_batch_local.py'
    require(tool.is_file(), 'Missing Framework qualification tool')
    subprocess.run([sys.executable,'-B',str(tool),str(part/'native-cases.json'),'--output',str(output)],check=True,stdout=sys.stderr)
    report=load(output); expected={x['id'] for x in load(part/'native-cases.json')}; rows=report['cases']
    require(bool(expected) and len(rows)==len(expected) and {x['id'] for x in rows}==expected and all(x['status']=='PASS_NATIVE_CHECK' for x in rows), 'Native checks failed')
    require(report['publication_authorized'] is False and report['qualification']=='NOT_ESTABLISHED', 'Unexpected native qualification')

def pack_part(original, dest, level=3):
    """Pack once; caller must restore and validate before committing."""
    receipt_path=original/'receipt.json'; receipt=load(receipt_path); receipt_sha=sha(receipt_path)
    files=receipt['files']; require(receipt['publication_authorized'] is False and OMIT <= set(files), 'Missing private candidate files')
    require({x.relative_to(original).as_posix() for x in original.rglob('*') if x.is_file()} == set(files)|{'receipt.json'}, 'Unexpected output files')
    dest.mkdir(); (dest/'candidate').mkdir(); stored={}; sizes={}
    shutil.copyfile(receipt_path,dest/'receipt.json')
    for rel,digest in sorted(files.items()):
        src=safe_file(original,rel); require(sha(src)==digest, 'Original hash mismatch: '+rel); sizes[rel]=src.stat().st_size
        if rel not in OMIT:
            target=safe_file(dest,rel+'.gz')
            with src.open('rb') as f,target.open('xb') as raw:
                with gzip.GzipFile(filename='',mode='wb',fileobj=raw,compresslevel=level,mtime=0) as gz:
                    shutil.copyfileobj(f,gz,1024*1024)
            stored[rel]=sha(target)
        require(sha(src)==digest, 'Original changed while packing')
    require(sum(sizes.values())==receipt['output_bytes'] and sha(receipt_path)==receipt_sha==sha(dest/'receipt.json'), 'Receipt mismatch')
    json_write(dest/'compact.json',{'format':FORMAT,'part':dest.name,'receipt_sha256':receipt_sha,'stored':stored,'sizes':sizes})
    return sha(dest/'compact.json')


def verify_packed(packed, expected_manifest_sha):
    """Verify the physical envelope without inflating it."""
    mp=packed/'compact.json';require(sha(mp)==expected_manifest_sha,'Compact manifest changed')
    m=load(mp);rp=packed/'receipt.json';r=load(rp)
    require(m['format']==FORMAT and m['part']==packed.name and re.fullmatch(r'part-[0-9]{8}',packed.name),'Invalid compact manifest')
    require(sha(rp)==m['receipt_sha256'] and r['publication_authorized'] is False,'Receipt mismatch')
    require(set(r['files'])==set(m['sizes'])==set(m['stored'])|OMIT and not set(m['stored'])&OMIT,'File coverage mismatch')
    require(sum(m['sizes'].values())==r['output_bytes'],'Byte count mismatch')
    require({x.relative_to(packed).as_posix() for x in packed.rglob('*') if x.is_file()}=={'compact.json','receipt.json'}|{rel+'.gz' for rel in m['stored']},'Unexpected compact file')
    for rel,digest in m['stored'].items():require(sha(safe_file(packed,rel+'.gz'))==digest,'Compressed hash mismatch: '+rel)
    return r
