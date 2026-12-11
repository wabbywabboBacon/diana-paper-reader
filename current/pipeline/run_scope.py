"""Exhaustive, hash-bound paragraph selection; source evidence is never truncated."""
from copy import deepcopy
from .common import digest

MODES = {'full', 'methods', 'results', 'claim'}
FORMAT = 'diana.pipeline.scope'
DERIVED_FIELDS = {'scope_sha256', 'selected_block_ids', 'excluded_block_ids',
                  'selected_claim_ids', 'whole_selected_paragraphs'}

def validate(value, source, sha):
    if not isinstance(value, dict) or value.get('format') != FORMAT:
        raise ValueError('scope requires format diana.pipeline.scope')
    if DERIVED_FIELDS & value.keys():
        raise ValueError('scope declaration must not author derived context fields: ' + ', '.join(sorted(DERIVED_FIELDS & value.keys())))
    if value.get('source_sha256') != sha:
        raise ValueError('scope source SHA-256 is stale')
    if value.get('mode') not in MODES or not isinstance(value.get('goal'), str) or not value['goal'].strip():
        raise ValueError('scope requires mode full/methods/results/claim and a concrete goal')
    ids = [b['id'] for b in source['blocks']]
    tags = value.get('blocks')
    if len(set(ids)) != len(ids) or not isinstance(tags, dict) or set(tags) != set(ids):
        raise ValueError('scope must explicitly tag every source block exactly once')
    if any(type(v) is not int or v not in (0, 1) for v in tags.values()):
        raise ValueError('scope tags must be integer 0 or 1, never booleans')
    if not any(tags.values()) or value['mode'] == 'full' and not all(tags.values()):
        raise ValueError('scope must select blocks; full mode requires every block')
    return deepcopy(value)

def selected_view(source, scope):
    return {**deepcopy(source), 'blocks': [deepcopy(b) for b in source['blocks'] if scope['blocks'][b['id']] == 1]}

def context(scope, claims=None):
    result = {**deepcopy(scope), 'scope_sha256': digest(scope),
              'selected_block_ids': [k for k,v in scope['blocks'].items() if v == 1],
              'excluded_block_ids': [k for k,v in scope['blocks'].items() if v == 0],
              'whole_selected_paragraphs': True}
    if claims is not None:
        selected = set(result['selected_block_ids'])
        rows = claims.get('claims', [])
        if any(not {e['block_id'] for e in r['evidence']} <= selected for r in rows):
            raise ValueError('claims cite excluded blocks; include those whole blocks in the scope')
        result['selected_claim_ids'] = [r['id'] for r in rows]
        inventory = {r['block_id']:r for r in claims.get('source_blocks', [])}
        if set(inventory) != set(scope['blocks']):
            raise ValueError('claim source inventory differs from exhaustive scope')
        for bid in result['excluded_block_ids']:
            if inventory[bid].get('root_ids'):
                raise ValueError('excluded source block contains extracted claims')
    return result
