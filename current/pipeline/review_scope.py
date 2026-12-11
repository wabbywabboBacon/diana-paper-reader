"""Compare exact review units and propagate changes through recorded dependencies."""
from __future__ import annotations

from .common import REF_KEYS, digest, records

_PACKET_REFS = {'args', 'children', 'detail_groups', 'members', 'operand_refs', 'owner',
                'relationship_ref', 'roots', 'shared_settings', 'source', 'target'}
_MEMBER_REFS = {'children', 'detail_groups'}


def _endpoints(value, collection):
    if collection == 'links':
        upstream = _references({key: value[key] for key in ('source', 'source_semantic_refs') if key in value})
        downstream = _references({key: value[key] for key in ('target', 'target_semantic_refs') if key in value})
        if value.get('direction') != 'directed':
            upstream = downstream = upstream | downstream
        return upstream, downstream
    if collection == 'shared_scopes':
        return _references({'method_id': value.get('method_id')}), _references({'finding_ids': value.get('finding_ids')})
    return set(), set()


def _binding_identity(value):
    if (isinstance(value.get('from'), str) and isinstance(value.get('entry_id'), str)
            and type(value.get('start')) is int and type(value.get('end')) is int):
        return 'binding:' + digest([value.get(key) for key in ('from', 'entry_id', 'block_id', 'start', 'end')])
    return None


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (dict, list)):
        for child in value.values() if isinstance(value, dict) else value:
            yield from _strings(child)


def _references(value, packet_id=None):
    found = set()

    def walk(item):
        if isinstance(item, dict):
            binding = _binding_identity(item)
            if binding:
                found.add(binding)
            for key, child in item.items():
                if key in {'semantic_ref', 'relationship_ref'} or key.endswith('_semantic_ref'):
                    pairs = [child]
                elif key == 'semantic_refs' or key.endswith('_semantic_refs'):
                    pairs = child if isinstance(child, list) else []
                else:
                    pairs = []
                for pair in pairs:
                    if isinstance(pair, list) and len(pair) == 2 and all(isinstance(part, str) for part in pair):
                        found.add(':'.join(pair))
                if pairs:
                    continue
                if packet_id and key == 'claim_frames' and isinstance(child, dict):
                    found.update(child)
                    found.update(f'{packet_id}:{ref}' for ref in _strings(child))
                elif packet_id and key in _PACKET_REFS:
                    found.update(f'{packet_id}:{ref}' for ref in _strings(child))
                elif key in REF_KEYS or key in {'detail_groups', 'from'} or key.endswith(('_id', '_ids', '_ref', '_refs')):
                    # A reference record's fields are traversed below. Its descriptive
                    # text is not itself a reference.
                    if isinstance(child, str):
                        found.add(child)
                    elif isinstance(child, list):
                        found.update(ref for ref in child if isinstance(ref, str))
                if isinstance(child, (dict, list)):
                    walk(child)
        elif isinstance(item, list):
            for child in item:
                walk(child)

    walk(value)
    return found


def _packet_edges(packet):
    dependencies = {}
    for field in ('modifiers', 'logic'):
        for edge in packet.get(field, []):
            source, target = edge['source'], edge['target']
            evidence = edge.get('claim_ids', [])
            packet_id = packet['block_id']
            dependencies.setdefault(source, set()).update([f'{packet_id}:{target}', *evidence])
            if field == 'logic':
                dependencies.setdefault(target, set()).update([f'{packet_id}:{source}', *evidence])
    return dependencies


def inventory(documents):
    units = {}
    for name, document in sorted(documents.items()):
        identified = {tuple(row['path']): row for row in records(document)}

        def key_for(path):
            # JSON paths disambiguate repeated identities without choosing an alias.
            return name + '#' + '/'.join(str(p).replace('~', '~0').replace('/', '~1') for p in path)

        def visit(value, path=(), owner=None, packet=None):
            is_packet = ((not path or len(path) == 2 and path[0] == 'blocks') and isinstance(value, dict)
                         and isinstance(value.get('block_id'), str) and isinstance(value.get('nodes'), list))
            if is_packet:
                packet = (value['block_id'], path, _packet_edges(value))
            record = identified.get(path)
            if record is not None or not path:
                key = key_for(path)
                packet_id = packet[0] if packet else None
                local = (packet is not None and len(path) == len(packet[1]) + 2
                         and path[-2] in {'nodes', 'groups'})
                aliases = {record['id'], record['qualified_id']} if record else set()
                binding = _binding_identity(value) if isinstance(value, dict) else None
                if is_packet:
                    # Sharing a spelling with a source block does not make the
                    # packet container a source-text dependency.
                    aliases = set()
                elif local and record:
                    aliases = {f"{packet_id}:{record['id']}"}
                elif binding:
                    # Only the frozen mention owns the occurrence. Binding copies
                    # depend on it without transmitting display edits upstream.
                    aliases = {binding} if len(path) >= 2 and path[-2] == 'mentions' else set()
                row = {'id': record['qualified_id'] if record else None,
                       'aliases': sorted(aliases),
                       'children': [], 'path': list(path), 'document': name}
                units[key] = row
                if owner is not None:
                    units[owner]['children'].append(key)
                payload = content(value, path, key, packet)
                row['sha256'] = digest(payload)
                dependencies = _references(payload, packet_id)
                if local and record:
                    dependencies.update(packet[2].get(record['id'], ()))
                row['references'] = sorted(dependencies)
                fields = _MEMBER_REFS | ({'members'} if local else set())
                member_fields = {k: payload[k] for k in fields if k in payload} if isinstance(payload, dict) else {}
                row['member_refs'] = sorted(_references(member_fields, packet_id))
                upstream, downstream = set(), set()
                if len(path) >= 2 and isinstance(payload, dict):
                    upstream, downstream = _endpoints(payload, path[-2])
                row['endpoint_refs'] = sorted(upstream | downstream)
                row['upstream_refs'] = sorted(upstream)
                row['downstream_refs'] = sorted(downstream)
                return {'review_unit': key}
            return content(value, path, owner, packet)

        def content(value, path, owner, packet):
            if isinstance(value, dict):
                return {k: visit(v, path + (k,), owner, packet) if isinstance(v, (dict, list)) else v
                        for k, v in value.items()}
            if isinstance(value, list):
                return [visit(v, path + (i,), owner, packet) if isinstance(v, (dict, list)) else v
                        for i, v in enumerate(value)]
            return value

        visit(document)
    return units


def compare(previous, current):
    old, new = inventory(previous), inventory(current)
    changed = {key for key in old.keys() | new.keys()
               if key not in old or key not in new or old[key]['sha256'] != new[key]['sha256']}
    combined = [*old.items(), *new.items()]
    endpoints = {ref for key, row in combined if key in changed for ref in row['endpoint_refs']}
    affected = changed | {key for key, row in combined if endpoints.intersection(row['aliases'])}
    # A direct change to group settings or membership can change its descendants.
    context_changed = set(changed)
    while True:
        descendants = {child for key, row in combined if key in context_changed for child in row['children']}
        expanded = context_changed | descendants
        if expanded == context_changed:
            break
        context_changed = expanded
    affected.update(context_changed)
    while True:
        aliases = {alias for key, row in combined if key in affected for alias in row['aliases']}
        members = {member for key, row in combined if key in affected for member in row['member_refs']}
        downstream = {ref for _, row in combined if aliases.intersection(row['upstream_refs'])
                      for ref in row['downstream_refs']}
        context = members | downstream
        dependents = {key for key, row in combined
                      if aliases.intersection(row['references']) or affected.intersection(row['children'])
                      or context.intersection(row['aliases'])}
        expanded = affected | dependents
        if expanded == affected:
            break
        affected = expanded
    return {'review_required': sorted(affected & new.keys()),
            'removed': sorted(old.keys() - new.keys()),
            'reusable': sorted(new.keys() - affected),
            'changed': sorted(changed),
            'units': new,
            'source_search_required': bool(changed)}


def validate(plan, declaration):
    if plan['mode'] != 'scoped':
        raise ValueError('scoped review unavailable; complete a full review: ' + ', '.join(plan['reasons']))
    if (declaration.get('base_revision') != plan['base_revision'] or
            declaration.get('plan_sha256') != digest(plan)):
        raise ValueError('scoped review uses a stale plan or base revision')
    reviewed = declaration.get('reviewed')
    if (not isinstance(reviewed, list) or any(not isinstance(key, str) for key in reviewed)
            or len(set(reviewed)) != len(reviewed)):
        raise ValueError('scoped review requires unique reviewed unit keys')
    if not set(plan['review_required']).issubset(reviewed) or set(reviewed) - plan['units'].keys():
        raise ValueError('scoped review does not cover the affected units or names unknown units')
    if plan['source_search_required'] and (declaration.get('source_scope_reviewed') is not True or
                                          declaration.get('missing_uses_reviewed') is not True):
        raise ValueError('scoped corrections require source-scope and missing-use review')
    if plan['removed'] and declaration.get('removed_units_reviewed') is not True:
        raise ValueError('scoped review must explicitly review removed units')
    return {'base_revision': plan['base_revision'], 'plan_sha256': digest(plan),
            'reused_units': sorted(set(plan['reusable']) - set(reviewed)),
            'reviewed_units': sorted(reviewed), 'removed_units': plan['removed']}
