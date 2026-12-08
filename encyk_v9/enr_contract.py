"""V10 ENR transport adapter. No changes to V9 missions without the marker."""
from . import codec, validation

LEGACY_VERSION = 'encyk.v10.enr-input/1'
VERSION = 'encyk.v10.enr-input/2'
STATES = {'processed', 'incomplete', 'no_relevant_claim', 'blocked'}


def enabled(m):
    return m.get('kind') == 'ENR' and m.get('enr_input_contract') in (LEGACY_VERSION, VERSION)


def coverage(raw, source_ids):
    """Canonicalize an unambiguous list, without upgrading any coverage claim."""
    if isinstance(raw, list):
        items = {}
        for row in raw:
            if not isinstance(row, dict) or not isinstance(row.get('source_id'), str):
                raise ValueError('coverage: source_id requis')
            sid = row['source_id']
            if sid in items:
                raise ValueError('coverage: source dupliquée '+sid)
            state = row.get('state', 'incomplete' if row.get('status') == 'PARTIAL' else row.get('status'))
            if 'state' in row and 'status' in row and state != ('incomplete' if row['status']=='PARTIAL' else row['status']):
                raise ValueError('coverage: états contradictoires '+sid)
            note = row.get('note', row.get('notes', ''))
            if not note and isinstance(row.get('scope'), str):
                note = row['scope']
            if not isinstance(note,str):
                raise ValueError('coverage: note invalide pour '+sid)
            reserves = row.get('reserves', [])
            if isinstance(reserves, list) and all(isinstance(x, str) for x in reserves):
                if reserves:note = ' '.join([note, *reserves]).strip()
            items[sid] = {'state':state, 'note':note, 'original_declaration':row}
        raw = items
    if not isinstance(raw, dict) or set(raw) != set(source_ids):
        raise ValueError('coverage: une entrée par source du manifeste, sans source étrangère')
    for sid, row in raw.items():
        if not isinstance(row, dict) or not isinstance(row.get('state'), str) or row['state'] not in STATES or not isinstance(row.get('note',''),str):
            raise ValueError('coverage: état ou note invalide pour '+sid)
    return raw


def normalize(m, data):
    """Fill only mechanical fields. Never choose semantic coverage, identities or predicates."""
    if not isinstance(data, dict) or not isinstance(data.get('facts'), list):
        raise ValueError('facts: liste requise')
    result = dict(data)
    result['coverage'] = coverage(data.get('coverage'), [s['source_id'] for s in m['source_scope']])
    if 'proposals' in data and not isinstance(data['proposals'],list):
        raise ValueError('proposals: liste requise')
    result['facts'] = [dict(f) if isinstance(f,dict) else f for f in data['facts']]
    for f in result['facts']:
        if isinstance(f,dict) and 'facets' not in f and len(m['facets']) == 1:
            f['facets'] = m['facets']
    return result


def validate_fact(f, sources, facets, properties, *, manifest=None):
    values = validation.fact(f, sources, facets)
    if values[2] not in properties:
        raise ValueError('PREDICATE_OUT_OF_SCOPE')
    # Only new packs opt in. Existing packs retain their exact validation
    # contract and their original free-form context, including reservations.
    if manifest is not None and manifest.get('enr_input_contract') == VERSION:
        ctx = values[4]
        if 'qualifiers' in ctx:
            rows = ctx['qualifiers']
            if not isinstance(rows, list) or not rows:
                raise ValueError('QUALIFIERS: liste non vide requise')
            for row in rows:
                if not isinstance(row, dict) or set(row) != {'predicate', 'object'}:
                    raise ValueError('QUALIFIER_STRUCTURE')
                pid = row['predicate']
                if not isinstance(pid, str) or pid not in properties:
                    raise ValueError('QUALIFIER_PREDICATE_OUT_OF_SCOPE')
                obj = row['object']
                if not isinstance(obj, dict) or set(obj) != {'type','value'}:
                    raise ValueError('QUALIFIER_OBJECT_STRUCTURE')
                # Same typed values and source scope as the main assertion.
                # No semantic rewrite and no claim of native projectability.
                validation.fact({**f, 'predicate':pid, 'object':obj, 'context':{}}, sources, facets)
    return values


def template(scope):
    return {'facts':[], 'proposals':[], 'coverage':{s['source_id']:{'state':None,'note':''} for s in scope}}



def merge_local_facts(m, files, data):
    """Add immutable local evidence from the mission, not from an AI declaration.
    Idempotent; exact full records only, no semantic or contradiction arbitration.
    """
    if 'preparation' not in m:return data
    if m['preparation'].get('format')!='encyk.v10.preparation/1':raise ValueError('Unknown ENR preparation')
    local=codec.loads(files['local-facts.json'])
    if local.get('format')!='encyk.v10.local-facts/1' or not isinstance(local.get('facts'),list) or len(local['facts'])!=m['preparation']['local_facts']:raise ValueError('Invalid pinned local facts')
    rows=local['facts'];keys={codec.dumps(f) for f in rows}
    if len(keys)!=len(rows):raise ValueError('Repeated pinned local fact')
    result=dict(data);facts=[];seen=set()
    for f in data['facts']:
        if isinstance(f,dict) and 'origin' in f and str(f['origin']).startswith('LOCAL_EXPLICIT_INFOBOX_'):
            k=codec.dumps(f)
            if k not in keys:raise ValueError('Altered local fact')
            if k in seen:continue
            seen.add(k)
            continue
        facts.append(f)
    facts.extend(rows)
    result['facts']=facts
    return result
