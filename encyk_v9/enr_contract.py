"""V10 ENR transport adapter. No changes to V9 missions without the marker."""
from . import codec, validation

VERSION = 'encyk.v10.enr-input/1'
STATES = {'processed', 'incomplete', 'no_relevant_claim', 'blocked'}


def enabled(m):
    return m.get('kind') == 'ENR' and m.get('enr_input_contract') == VERSION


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


def validate_fact(f, sources, facets, properties):
    values = validation.fact(f, sources, facets)
    if values[2] not in properties:
        raise ValueError('PREDICATE_OUT_OF_SCOPE')
    return values


def template(scope):
    return {'facts':[], 'proposals':[], 'coverage':{s['source_id']:{'state':None,'note':''} for s in scope}}
