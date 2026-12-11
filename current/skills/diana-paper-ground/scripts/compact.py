"""Diana 03A deterministic compact export; authoritative Ground stays unchanged.

Ports the tested numeric binding/span prototypes. No semantic/model operations.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

VERSION = 'diana-stage03a/0.3.0'
BINDINGS = 'paper.ground.bindings.numeric.json'
SPANS = 'paper.ground.spans.numeric.json'
AUDIT = 'paper.ground.compact.audit.json'
WORD_FIELDS = ('surface_refs', 'local_meaning_refs')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    return json.loads(Path(path).read_bytes())


def number(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def dictionary(value, name):
    require(isinstance(value, list) and all(isinstance(x, str) and x for x in value), f'{name}: expected string dictionary')
    require(value == sorted(set(value)), f'{name}: dictionary must be sorted and unique')
    return value


def claim_id(value):
    require(isinstance(value, str) and re.fullmatch(r'[AC][0-9]{3,}', value) is not None,
            f'unsupported claim ID: {value!r}; expected A/C plus at least three digits')
    require(value == f'{value[0]}{int(value[1:]):03d}', f'noncanonical claim ID: {value}')
    return value


def claims(rows):
    return sorted(rows, key=lambda a: (a[0], int(a[1:])))


def tables(rows):
    return {kind: [[int(a[1:]), *rows[a]] for a in claims(rows) if a[0] == kind] for kind in ('A', 'C')}


def rows(value, name):
    require(isinstance(value, dict), f'{name}: expected A/C tables')
    require(set(value) == {'A', 'C'}, f'{name}: expected exactly A and C tables')
    for kind in ('A', 'C'):
        require(isinstance(value[kind], list), f'{name}.{kind}: expected rows')
        seen = set()
        for row in value[kind]:
            require(isinstance(row, list) and row and number(row[0]), f'{name}.{kind}: invalid claim row')
            require(row[0] not in seen, f'{name}.{kind}: duplicate claim number {row[0]}')
            seen.add(row[0])
            yield f'{kind}{row[0]:03d}', row[1:]


def target(value, values, where):
    require(number(value) and value < len(values), f'{where}: invalid dictionary index {value!r}')
    return values[value]


def span(start, end, where):
    require(number(start) and number(end) and start < end, f'{where}: invalid span [{start!r},{end!r}]')


def decode_bindings(index):
    require(isinstance(index, dict) and set(index) == {'ground', 'A', 'C'}, 'bindings: invalid fields')
    ground = dictionary(index['ground'], 'ground')
    result = {}
    for atom, refs in rows({k: index[k] for k in ('A', 'C')}, 'bindings'):
        require(all(number(i) for i in refs) and refs == sorted(set(refs)), f'{atom}: binding indices must be sorted and unique')
        result[atom] = [target(i, ground, atom) for i in refs]
    return result


def decode_spans(index):
    required = {'ground', 'local', 'A', 'C', 'local_mentions'}
    require(isinstance(index, dict) and required <= set(index) <= required | set(WORD_FIELDS), 'spans: invalid fields')
    ground = dictionary(index['ground'], 'ground')
    local = dictionary(index['local'], 'local')
    result = {}
    for atom, occurrences in rows({k: index[k] for k in ('A', 'C')}, 'spans'):
        result[atom] = {'ground': [], 'local': [], **{f: [] for f in WORD_FIELDS}}
        for row in occurrences:
            require(isinstance(row, list) and len(row) == 3, f'{atom}: expected [start,end,ground_index]')
            start, end, ref = row
            span(start, end, atom)
            result[atom]['ground'].append([start, end, target(ref, ground, atom)])
    for atom, occurrences in rows(index['local_mentions'], 'local_mentions'):
        require(atom in result, f'local_mentions: unknown claim {atom}')
        for row in occurrences:
            require(isinstance(row, list) and len(row) == 3, f'{atom}: expected [start,end,local_index]')
            start, end, ref = row
            span(start, end, atom)
            result[atom]['local'].append([start, end, target(ref, local, atom)])
    for field in WORD_FIELDS:
        for atom, occurrences in rows(index.get(field, {'A': [], 'C': []}), field):
            require(atom in result, f'{field}: unknown claim {atom}')
            for row in occurrences:
                require(isinstance(row, list) and len(row) == 5, f'{atom}.{field}: expected [local_ordinal,start,end,ground_index,occurrence]')
                ordinal, start, end, ref, occurrence = row
                require(number(ordinal) and ordinal < len(result[atom]['local']), f'{atom}.{field}: invalid local occurrence ordinal')
                span(start, end, f'{atom}.{field}')
                require(number(occurrence) and occurrence > 0, f'{atom}.{field}: occurrence must be positive')
                result[atom][field].append([ordinal, start, end, target(ref, ground, atom), occurrence])
    return result


def encode(full):
    require(isinstance(full, dict) and full.get('format') == 'diana-paper-ground/v2', 'expected authoritative diana-paper-ground/v2 JSON')
    require(isinstance(full.get('ground'), list) and isinstance(full.get('mentions'), list), 'Ground and mentions must be arrays')
    require(all(isinstance(g, dict) and isinstance(g.get('id'), str) and g['id'] for g in full['ground']), 'invalid Ground ID')
    ground = sorted(g['id'] for g in full['ground'])
    dictionary(ground, 'ground')
    gid = {g: i for i, g in enumerate(ground)}
    mentions = []
    for m in full['mentions']:
        require(isinstance(m, dict), 'mentions: expected objects')
        if m.get('from') == 'source':
            continue
        atom = claim_id(m.get('from'))
        span(m.get('start'), m.get('end'), atom)
        require(isinstance(m.get('text'), str) and len(m['text']) == m['end'] - m['start'], f'{atom}: span/text length mismatch')
        refs = m.get('ground_ids')
        require(isinstance(refs, list) and all(isinstance(g, str) and g in gid for g in refs), f'{atom}: unknown Ground ID')
        require(len(refs) == len(set(refs)), f'{atom}: duplicate Ground ID within mention')
        require(m.get('binding') in {'single', 'collection', 'local_only'}, f'{atom}: invalid binding type')
        require((m['binding'] == 'local_only') == (not refs), f'{atom}: binding/targets mismatch')
        require(m['binding'] != 'single' or len(refs) == 1, f'{atom}: single binding needs one target')
        require(isinstance(m.get('entry_id'), str) and m['entry_id'], f'{atom}: missing local entry ID')
        for field in WORD_FIELDS:
            require(isinstance(m.get(field, []), list), f'{atom}.{field}: expected array')
            prose = m['text'] if field == 'surface_refs' else m.get('local_meaning', '')
            for ref in m.get(field, []):
                require(m['binding'] == 'local_only', f'{atom}.{field}: requires local_only mention')
                require(isinstance(ref, dict), f'{atom}.{field}: expected reference object')
                start, end = ref.get('start'), ref.get('end')
                span(start, end, f'{atom}.{field}')
                require(isinstance(prose, str) and end <= len(prose) and prose[start:end] == ref.get('text'), f'{atom}.{field}: word span/text mismatch')
                require(isinstance(ref.get('ground_id'), str) and ref['ground_id'] in gid, f'{atom}.{field}: unknown Ground ID')
                require(number(ref.get('occurrence')) and ref['occurrence'] > 0, f'{atom}.{field}: invalid occurrence')
        mentions.append(m)
    mentions.sort(key=lambda m: (m['from'][0], int(m['from'][1:]), m['start'], m['end']))
    local = sorted({m['entry_id'] for m in mentions if m['binding'] == 'local_only'})
    lid = {e: i for i, e in enumerate(local)}
    atoms = claims({m['from'] for m in mentions})
    bindings = {a: set() for a in atoms}
    grounded = {a: [] for a in atoms}
    locals_ = {a: [] for a in atoms}
    words = {f: {} for f in WORD_FIELDS}
    for m in mentions:
        atom, start, end = m['from'], m['start'], m['end']
        bindings[atom].update(gid[g] for g in m['ground_ids'])
        grounded[atom].extend([start, end, gid[g]] for g in m['ground_ids'])
        if m['binding'] == 'local_only':
            ordinal = len(locals_[atom])
            locals_[atom].append([start, end, lid[m['entry_id']]])
            for field in WORD_FIELDS:
                for ref in m.get(field, []):
                    words[field].setdefault(atom, []).append([ordinal, ref['start'], ref['end'], gid[ref['ground_id']], ref['occurrence']])
    binding_index = {'ground': ground, **tables({a: sorted(v) for a, v in bindings.items()})}
    span_index = {'ground': ground, **tables(grounded), 'local': local,
                  'local_mentions': tables({a: v for a, v in locals_.items() if v})}
    for field in WORD_FIELDS:
        if words[field]:
            span_index[field] = tables(words[field])
    return binding_index, span_index


def validate(full, binding_index, span_index):
    decoded = decode_bindings(binding_index), decode_spans(span_index)
    expected = encode(full)
    require((binding_index, span_index) == expected, 'compact indexes differ from authoritative bindings/spans/references')
    require(decoded == (decode_bindings(expected[0]), decode_spans(expected[1])), 'compact decoding mismatch')
    return decoded


def validate_directory(ground_path, directory):
    source = Path(ground_path).read_bytes()
    directory = Path(directory)
    audit = load(directory / AUDIT)
    require(audit.get('version') == VERSION, 'unsupported compact audit version')
    require(audit.get('source_sha256') == sha(source), 'authoritative Ground hash mismatch')
    binding_index, span_index = (load(directory / name) for name in (BINDINGS, SPANS))
    decoded = validate(json.loads(source), binding_index, span_index)
    for name in (BINDINGS, SPANS):
        require(audit.get('files', {}).get(name) == {'bytes': (directory / name).stat().st_size,
                                                    'sha256': sha((directory / name).read_bytes())}, f'{name}: compact audit hash/size mismatch')
    return decoded


def export(ground_path, out_dir):
    source = Path(ground_path).read_bytes()
    full = json.loads(source)
    binding_index, span_index = encode(full)
    validate(full, binding_index, span_index)
    directory = Path(out_dir)
    require(not directory.exists(), f'output directory already exists: {directory}')
    directory.mkdir(parents=True)
    files = {}
    for name, index in ((BINDINGS, binding_index), (SPANS, span_index)):
        payload = compact(index)
        (directory / name).write_bytes(payload)
        files[name] = {'bytes': len(payload), 'sha256': sha(payload)}
    decoded = decode_spans(span_index)
    audit = {'version': VERSION, 'source_file': Path(ground_path).name, 'source_sha256': sha(source),
             'files': files, 'counts': {'claims': len(decoded), 'Ground': len(binding_index['ground']),
             'grounded_span_edges': sum(len(x['ground']) for x in decoded.values()),
             'local_occurrences': sum(len(x['local']) for x in decoded.values()),
             **{f: sum(len(x[f]) for x in decoded.values()) for f in WORD_FIELDS}},
             'scope': 'Direct A/C bindings, Ground/local occurrence edges and existing word-reference offsets; full JSON remains authoritative.'}
    (directory / AUDIT).write_bytes(compact(audit))
    validate_directory(ground_path, directory)
    require(Path(ground_path).read_bytes() == source, 'authoritative Ground changed during export')
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='command', required=True)
    p = subs.add_parser('export'); p.add_argument('--ground-json', required=True); p.add_argument('--out-dir', required=True)
    p = subs.add_parser('validate'); p.add_argument('--ground-json', required=True); p.add_argument('--index-dir', required=True)
    for command in ('decode-bindings', 'decode-spans'):
        p = subs.add_parser(command); p.add_argument('--index', required=True)
    args = parser.parse_args()
    try:
        if args.command == 'export':
            result = export(args.ground_json, args.out_dir)
        elif args.command == 'validate':
            validate_directory(args.ground_json, args.index_dir); result = {'validated': True, 'version': VERSION}
        else:
            result = (decode_bindings if args.command == 'decode-bindings' else decode_spans)(load(args.index))
        print(json.dumps(result, ensure_ascii=False, separators=(',', ':')))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
