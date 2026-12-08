"""Read-only partner capability probe. Source code only, no indexes or corpus."""
import argparse, ast, hashlib, json, zipfile
from pathlib import Path

TERMS=('wikitext','wikimedia','wikipedia','infobox','template','table','markup','documentary','parse','extract','normalize','resolve','render','section','token')

def run(config,out):
    cfg=json.loads(Path(config).read_text(encoding='utf-8-sig'));report={};files={};total=0
    for key in ('skope','kristalizer'):
        base=Path(cfg[key]).resolve(strict=True);package=base/key
        if not package.is_dir():raise ValueError('Missing configured package: '+str(package))
        rows=[]
        for p in sorted(package.rglob('*.py')):
            if p.is_symlink() or not p.resolve().is_relative_to(package.resolve()) or '__pycache__' in p.parts:continue
            if len(rows)>=500 or p.stat().st_size>2*1024*1024:raise ValueError('Probe file limit exceeded')
            b=p.read_bytes();total+=len(b)
            if total>20*1024*1024:raise ValueError('Probe total limit exceeded')
            rel=key+'/'+p.relative_to(base).as_posix();files[rel]=b
            try:
                tree=ast.parse(b);symbols=[{'name':n.name,'line':n.lineno,'kind':type(n).__name__} for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and any(t in n.name.lower() for t in TERMS)]
            except SyntaxError:symbols=[]
            rows.append({'file':rel,'sha256':hashlib.sha256(b).hexdigest(),'candidate_symbols':symbols})
        report[key]={'files':rows,'scope':'static code inventory; symbols are leads, not qualified interfaces'}
    files['report.json']=json.dumps(report,ensure_ascii=False,indent=2).encode('utf8')
    with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for n,b in sorted(files.items()):z.writestr(n,b)
    print('PARTNER CODE PROBE:',out,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--config',required=True);p.add_argument('--output',required=True);a=p.parse_args();run(a.config,a.output)
