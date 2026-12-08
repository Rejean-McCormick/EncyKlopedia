"""Explicit local file transfers; delegate all knowledge imports to the existing V10 CLI."""
from pathlib import Path
import re
from zipfile import BadZipFile
from encyk_v9 import codec, sdk, clipboard
from . import counter_review, reference_library
from .production import safe, digest

MID = re.compile(r'(SEL|ENR|repair|REV)-[0-9a-f]{32}\Z')
MAX = 128 * 1024 * 1024


def mission(root, mid):
    if not isinstance(mid, str) or not MID.fullmatch(mid):
        raise ValueError('Invalid mission ID')
    prefix = mid.split('-')[0]
    sub, filename, field = {
        'SEL': ('selections', 'mission.zip', 'mission_id'),
        'ENR': ('missions', 'mission.zip', 'mission_id'),
        'repair': ('repairs', 'repair.zip', 'request_id'),
        'REV': ('reviews', 'review.zip', 'review_id'),
    }[prefix]
    path = safe(root, f'{sub}/{mid}/{filename}')
    if not path.is_file() or path.stat().st_size > MAX:
        raise ValueError('Missing or oversized mission')
    m, files = (counter_review.read_pack if prefix == 'REV' else sdk.read_pack)(path)
    if m.get(field) != mid or (prefix in ('SEL', 'ENR') and m.get('kind') != prefix):
        raise ValueError('Mission identity mismatch')
    return path, m, files


def named_transfer(root, path, mid):
    """Stable, byte-identical transport alias. Never rename the pinned original."""
    raw = path.read_bytes()
    offered = safe(root, 'station/transfers/'+mid+'.zip')
    if offered.exists():
        if digest(offered) != codec.sha(raw):
            raise ValueError('Named transfer differs from original mission')
    else:
        codec.atomic(offered, raw)
    return offered


def copy(root, mid=None):
    """Native Windows text + file clipboard, with explicit manual fallback elsewhere."""
    if mid is None:
        info = reference_library.context_info(root)
        if not info['ready']:
            raise ValueError(info['reason'])
        h=info['sha256']
        path=safe(root,'reference-library/'+h+'.zip')
        prompt=info['prompt']
    else:
        path, manifest, files = mission(root, mid)
        instructions = 'LIRE_MOI.md' if mid.startswith('ENR-') and 'LIRE_MOI.md' in files else 'INSTRUCTIONS.md'
        prompt = files[instructions].decode('utf-8-sig')
        if mid.startswith(('SEL-', 'ENR-')):
            prompt += '\n\nRetour : ' + mid + '_RETURN.zip (nom issu du manifeste).'
    extra={'native_reference_entries':info['native_reference_entries'],'context_sha256':info['context_sha256']} if mid is None else {}
    if mid is not None:
        extra['filename'] = mid+'.zip'
    try:
        offered = path if mid is None else named_transfer(root, path, mid)
        clipboard.copy_windows(prompt, offered)
    except (OSError, ValueError, RuntimeError) as exc:
        return {'ok': False, 'mode': 'MANUAL', 'reason': str(exc), 'prompt': prompt, 'sha256': digest(path), **extra}
    h = digest(path)
    if mid is not None:
        from . import posts
        posts.note_copied(root, mid, manifest.get('manifest_sha256'), h)
    return {'ok': True, 'mode': 'WINDOWS_CLIPBOARD', 'prompt': prompt, 'sha256': h, **extra}


def return_envelope(path):
    """Read a bounded envelope without consulting a collection. No admission."""
    path = Path(path)
    if not path.is_file() or path.stat().st_size > MAX:
        raise ValueError('Missing or oversized return')
    raw = path.read_bytes()
    if path.suffix.lower() == '.zip':
        fs = codec.unpack(raw)
        if len(fs) != 1 or next(iter(fs)) not in ('return.json', 'repair-return.json', 'review-return.json'):
            raise ValueError('Unexpected return package')
        raw = next(iter(fs.values()))
    d = codec.loads(raw.decode('utf-8-sig'))
    if not isinstance(d, dict):
        raise ValueError('Return envelope must be an object')
    return d


def return_target(root, path):
    """Route from the internal envelope, never a filename; original pack remains authoritative."""
    d = return_envelope(path)
    fmt = d.get('format')
    if fmt == 'encyk.v9.return/1' and d.get('kind') in ('SEL', 'ENR'):
        kind = d['kind']; mid = d.get('mission_id'); action = 'import-' + kind.lower()
    elif fmt == 'encyk.v9.repair/1':
        kind = 'repair'; mid = d.get('request_id'); action = 'import-repair'
    elif fmt == 'encyk.v10.counter-report/1':
        kind = 'REV'; mid = d.get('review_id'); action = 'import-review'
    else:
        raise ValueError('Unsupported return type; use the original definition or review import for other formats')
    if not isinstance(mid, str) or not MID.fullmatch(mid) or not mid.startswith(kind + '-'):
        raise ValueError('Return identity mismatch')
    pack, m, _ = mission(root, mid)
    fields = ('review_id', 'material_sha256') if kind == 'REV' else ('request_id', 'manifest_sha256', 'generation_id', 'original_return_hash') if kind == 'repair' else ('mission_id', 'manifest_sha256', 'generation_id', 'kind')
    if any(d.get(k) != m.get(k) for k in fields):
        raise ValueError('Return does not match the original mission')
    return action, mid, pack


class StorageUnavailable(RuntimeError):
    """A pinned storage path disappeared or no longer identifies the same object."""


def storage_guard(root, config=None):
    """Read-only boundary check. Does not monitor I/O inside a running import."""
    paths=[Path(root)]
    if config is not None:paths.append(Path(config))
    def identity(path):
        try:
            st=path.stat()
        except OSError as e:raise StorageUnavailable('Storage inaccessible: '+str(path)) from e
        return st.st_dev,st.st_ino
    pins={path:identity(path) for path in paths}
    def check():
        for path,expected in pins.items():
            if identity(path)!=expected:raise StorageUnavailable('Storage identity changed: '+str(path))
    return check


def import_many(root, paths, config=None):
    """Independent sequential imports; stop on a detected storage outage."""
    from .production import main
    if not 1 <= len(paths) <= 100:
        raise ValueError('Select 1 to 100 return files')
    rows = []
    stopped = None
    try:check=storage_guard(root,config)
    except StorageUnavailable as exc:stopped=str(exc)
    for path in paths:
        row = {'file': str(path)}
        if stopped is not None:
            row.update(state='NOT_ATTEMPTED_STORAGE',error=stopped);rows.append(row);continue
        try:
            check()
        except StorageUnavailable as exc:
            stopped=str(exc);row.update(state='NOT_ATTEMPTED_STORAGE',error=stopped);rows.append(row);continue
        try:
            action, mid, pack = return_target(root, path)
            row['mission_id'] = mid
            args = ['--collection', str(root), action, '--mission', str(pack), '--return-file', str(path)]
            if action in ('import-enr', 'import-repair'):
                if not config:
                    raise ValueError('Partner configuration required for this return')
                args += ['--config', str(config)]
            code = main(args)
            row['state'] = 'IMPORTED_OR_ALREADY_PRESENT' if code == 0 else 'FAILED'
            row['exit_code'] = code
        except (OSError, ValueError, KeyError, TypeError, RuntimeError, BadZipFile) as exc:
            row.update(state='FAILED', error=str(exc))
        try:check()
        except StorageUnavailable as exc:
            stopped=str(exc);row.update(state='OUTCOME_UNCONFIRMED_STORAGE',storage_error=stopped)
        rows.append(row)
    return {'results': rows, 'failed': sum(r['state'] != 'IMPORTED_OR_ALREADY_PRESENT' for r in rows), 'storage_interrupted':stopped is not None, 'storage_error':stopped, 'publication_authorized': False}
