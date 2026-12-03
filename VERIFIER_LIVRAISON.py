"""Verify every delivered file, excluding the manifest itself."""
import hashlib,json,sys
from pathlib import Path
root=Path(__file__).resolve().parent
m=json.loads((root/'MANIFEST_LIVRAISON.json').read_text(encoding='utf8'))
for name,expected in m['files'].items():
    p=root/name
    if not p.is_file():raise SystemExit('ABSENT : '+name)
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    if h.hexdigest()!=expected:raise SystemExit('EMPREINTE INCORRECTE : '+name)
print('V9 LIVRAISON VERIFIEE :',len(m['files']),'fichiers')
