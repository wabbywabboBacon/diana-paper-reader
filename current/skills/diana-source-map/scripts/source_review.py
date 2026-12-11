"""Review attestations and mechanical checks, not an automatic scientific reader."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

COLLECTIONS = ('sections', 'blocks', 'references', 'figures', 'tables', 'supplementary')
RAW = ('paper.pages.md', 'paper.positioned.json', 'paper.plain.txt', 'paper.diagnostics.json')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, f'Duplicate JSON key: {key}')
            result[key] = value
        return result
    def constant(value):
        raise ValueError('Non-finite JSON value: ' + value)
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=pairs, parse_constant=constant)


def write(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def item_key(item, index):
    # v0.5 supplementary entries may have no ID; preserve those entries too.
    return str(item.get('id', '@' + str(index)))


def evidence(directory):
    manifest = read(directory / 'bundle.json')
    for name in RAW:
        require(file_hash(directory / name) == manifest['files'][name], f'Raw evidence changed: {name}')
    require(file_hash(manifest['input_pdf']) == manifest['input_sha256'], 'Input PDF changed')
    return manifest


def snapshot(source, candidates, relationship_rules=None):
    # Acceptance state is controlled by finalize; every other source field is hashed.
    content = copy.deepcopy(source)
    content.pop('status')
    content['source']['extraction'].pop('quality')
    components = {}
    for key, value in content.items():
        if key in COLLECTIONS:
            for index, item in enumerate(value):
                components[f'{key}/{item_key(item, index)}'] = digest(item)
        else:
            components[key] = digest(value)
    if relationship_rules is not None:
        components['relationship_rules'] = digest(relationship_rules)
    structure = {key: [item_key(x, i) for i, x in enumerate(source[key])] for key in COLLECTIONS}
    structure['orders'] = [[x['id'], x['order']] for key in ('sections', 'blocks') for x in source[key]]
    dependencies = {b['id']: {k: b[k] for k in ('section_id', 'kind', 'citations', 'figure_refs', 'table_refs', 'supplement_refs')} for b in source['blocks']}
    return {'components': components, 'structure': structure, 'dependencies': dependencies,
            'candidates_hash': digest(candidates)}


def required_scope(old, new, global_repair=False):
    if old['components'].get('relationship_rules') != new['components'].get('relationship_rules'):
        return {'full': True, 'components': sorted(new['components']), 'reason': 'Paper relationship rules changed; reread source relationships in full source review'}
    if global_repair or old['structure'] != new['structure'] or old['candidates_hash'] != new['candidates_hash']:
        return {'full': True, 'components': sorted(new['components']), 'reason': 'Structure, candidate ledger, or declared global repair changed'}
    changed = {k for k in new['components'] if old['components'].get(k) != new['components'][k]}
    scope = set(changed)
    ids = new['structure']['blocks']
    for key in changed:
        if key.startswith('blocks/'):
            bid = key.split('/', 1)[1]
            i = ids.index(bid)
            scope.update('blocks/' + x for x in ids[max(0, i-1):i+2])
            a, b = old['dependencies'][bid], new['dependencies'][bid]
            for field, collection in (('citations', 'references'), ('figure_refs', 'figures'), ('table_refs', 'tables'), ('supplement_refs', 'supplementary')):
                if a[field] != b[field]:
                    scope.update(collection + '/' + x for x in set(a[field]) | set(b[field]))
            if any(a[k] != b[k] for k in ('section_id', 'kind')):
                for deps in (old['dependencies'], new['dependencies']):
                    scope.update('blocks/' + x for x, d in deps.items() if d['section_id'] in (a['section_id'], b['section_id']))
        elif key.startswith('sections/'):
            sid = key.split('/', 1)[1]
            scope.update('blocks/' + x for x, d in new['dependencies'].items() if d['section_id'] == sid)
        elif '/' in key:
            collection, identifier = key.split('/', 1)
            field = {'references': 'citations', 'figures': 'figure_refs', 'tables': 'table_refs', 'supplementary': 'supplement_refs'}.get(collection)
            if field:
                for deps in (old['dependencies'], new['dependencies']):
                    scope.update('blocks/' + x for x, d in deps.items() if identifier in d[field])
    return {'full': False, 'components': sorted(scope), 'reason': 'Changed components and affected context/dependencies'}


def load_state(directory):
    manifest = evidence(directory)
    notes = read(directory / 'layout_notes.json')
    source = read(directory / 'paper.source.json')
    candidates = read(directory / 'citation_candidates.json')
    return manifest, notes, source, candidates


def primary_binding(manifest, notes):
    return digest({'bundle': manifest, 'included_pages': notes['included_pages'], 'exclusions': notes['exclusions']})


def review_scope(directory, global_repair=False):
    _, notes, source, candidates = load_state(directory)
    records = notes.get('review', {}).get('source_reads', [])
    current = snapshot(source, candidates, notes.get('relationship_rules'))
    if not records:
        return {'full': True, 'components': sorted(current['components']), 'reason': 'Complete baseline source read required'}
    events = notes.get('reconstruction_events', [])[records[-1].get('reconstruction_count', 0):]
    global_repair = global_repair or any(event.get('scope') == 'global' for event in events)
    return required_scope(records[-1]['snapshot'], current, global_repair)


def record(directory, kind, reader, statement, components=(), global_repair=False):
    require(reader.strip() and statement.strip(), 'Reader and actual review statement are required')
    manifest = evidence(directory)
    notes = read(directory / 'layout_notes.json')
    review = notes.setdefault('review', {})
    primary = review.get('primary')
    require(not primary or primary['reader'] == reader, 'The same reader must complete all reviews')
    entry = {'reader': reader, 'statement': statement, 'at': datetime.now(timezone.utc).isoformat()}
    if kind == 'primary':
        entry['binding'] = primary_binding(manifest, notes)
        review.clear()
        review['primary'] = entry
    else:
        require(primary and primary['binding'] == primary_binding(manifest, notes), 'Complete sequential pages.md read must be recorded first')
        if 'relationship_rules' in notes:
            require(notes['relationship_rules'] is not None, 'Fill paper relationship_rules before source review')
            from relationship_rules import compile_rules
            compile_rules(notes['relationship_rules'])
        source = read(directory / 'paper.source.json')
        candidates = read(directory / 'citation_candidates.json')
        scope = review_scope(directory, global_repair)
        earlier = review.get('source_reads', [])
        if earlier:
            current = snapshot(source, candidates, notes.get('relationship_rules'))
            changed = {k for k, v in current['components'].items() if earlier[-1]['snapshot']['components'].get(k) != v}
            if changed or current['candidates_hash'] != earlier[-1]['snapshot']['candidates_hash']:
                repairs = notes.get('repairs', [])[earlier[-1].get('repair_count', 0):]
                require(repairs, 'Record the evidence-backed repair batch before rereview')
                covered = set()
                for repair in repairs:
                    require(repair.get('reason') and repair.get('evidence') and repair.get('recheck'), 'Repair requires reason, evidence and recheck')
                    covered.update(repair.get('components', []))
                require('ALL' in covered or changed <= covered, 'Repair records do not cover changed source components')
        if kind == 'bounded':
            require(not scope['full'], 'A complete source read is required')
            require(set(scope['components']) <= set(components), 'Bounded reread must cover: ' + ', '.join(scope['components']))
        entry.update(kind=kind, components=sorted(components) if kind == 'bounded' else ['ALL'],
                     snapshot=snapshot(source, candidates, notes.get('relationship_rules')), repair_count=len(notes.get('repairs', [])),
                     reconstruction_count=len(notes.get('reconstruction_events', [])),
                     notes_hash=digest({k:v for k,v in notes.items() if k != 'review'}))
        review.setdefault('source_reads', []).append(entry)
        review.pop('acceptance', None)
    write(directory / 'layout_notes.json', notes)
    # Any review action withdraws a former acceptance until a fresh final audit.
    path = directory / 'paper.source.json'
    if path.exists():
        source = read(path)
        source['status'] = 'incomplete'
        source['source']['extraction']['quality'] = 'provisional'
        write(path, source)
    return {'recorded': kind, 'reader': reader}


def audit(directory, acceptance=False):
    import diana_source_map as legacy
    manifest, notes, source, ledger = load_state(directory)
    candidates = ledger['candidates']
    # Validate as a proposed clean artifact, without changing the saved file.
    proposed = copy.deepcopy(source)
    proposed['status'] = 'clean'
    proposed['source']['extraction']['quality'] = 'verified'
    if 'relationship_rules' in notes:
        require(notes['relationship_rules'] is not None, 'Fill paper relationship_rules before source review and audit')
    legacy.validate_output(proposed, candidates, notes.get('relationship_rules'))
    require(source['source']['assembled_file'] == 'paper.pages.md', 'Legacy assembled_file must alias paper.pages.md')
    require(Path(source['source']['input_pdf']).resolve() == Path(manifest['input_pdf']).resolve(), 'Input provenance mismatch')
    require(source['source']['total_pdf_pages'] == manifest['total_pdf_pages'], 'PDF page count mismatch')
    require(source['source']['full_text_available'], 'Full text is unavailable')
    require(ledger['citation_style'] == source['source']['citation_style'], 'Citation style mismatch')
    all_pages = set(range(1, manifest['total_pdf_pages'] + 1))
    included = set(notes['included_pages'])
    excluded = set()
    for item in notes['exclusions']:
        require(item.get('user_instruction') and item.get('pages'), 'Exclusions require the user instruction and pages')
        excluded.update(item['pages'])
    require(included and not included & excluded and included | excluded == all_pages, 'Included/excluded page partition is incomplete')
    blocks = {b['id']: b for b in source['blocks']}
    sections = {s['id'] for s in source['sections']}
    for key in COLLECTIONS:
        require(len({item_key(x, i) for i, x in enumerate(source[key])}) == len(source[key]), f'Duplicate IDs in {key}')
    require([s['order'] for s in source['sections']] == list(range(1, len(sections)+1)), 'Section order is invalid')
    represented = set()
    for block in blocks.values():
        require(block['section_id'] in sections, 'Unknown section')
        require(set(block['pages']) <= included, 'Block pages outside included scope')
        require({int(x[1:]) for x in block['source_chunks']} == set(block['pages']), 'Block page/chunk mismatch')
        require(block['uncertainty'] is None, 'Unresolved block uncertainty')
        represented.update(block['pages'])
    # Included pages without textual source need an evidenced reviewed disposition.
    no_text = set()
    for finding in notes['findings']:
        require(finding.get('status') in ('repaired', 'false_alarm', 'resolved'), 'Unresolved reader finding')
        require(finding.get('reason') and finding.get('evidence') and finding.get('recheck'), 'Finding needs reason, evidence and recheck')
        if finding.get('no_text'):
            no_text.update(finding.get('pages', []))
    diagnostics = read(directory / 'paper.diagnostics.json')
    for error in diagnostics.get('extraction_errors', []):
        require(any(f.get('extraction_stage') == error['stage'] for f in notes['findings']),
                'Extraction failure lacks reviewed recovery/disposition: ' + error['stage'])
    require(included <= represented | no_text, 'Included pages have no source or reviewed no-text disposition')
    checked_pages = set()
    for check in notes['pdf_checks']:
        require(check.get('pages') and check.get('region') and check.get('reason') and check.get('result'), 'PDF check lacks scope/reason/result')
        require(set(check['pages']) <= all_pages, 'PDF check page out of bounds')
        checked_pages.update(check['pages'])
    for event in notes['reconstruction_events']:
        require(event.get('reason') and event.get('evidence') and event.get('pages') and event.get('recheck'), 'Reconstruction requires justification, evidence, pages and expanded recheck')
        require(set(event['pages']) <= included, 'Reconstruction scope out of bounds')
    require(set(notes['ocr_pages']) <= checked_pages, 'OCR-recovered pages require visual checks')
    if notes['ocr_pages']:
        require(source['source']['extraction']['mode'] in ('ocr', 'hybrid'), 'OCR mode not declared')
    refs = {r['id']: r for r in source['references']}
    for reference in refs.values():
        require(set(reference['pages']) <= included, 'Reference page out of scope')
    require(len({c['id'] for c in candidates}) == len(candidates), 'Duplicate citation candidate IDs')
    for candidate in candidates:
        require(candidate.get('reason') and candidate.get('text') and candidate.get('page') in included, 'Citation candidate lacks evidence/disposition')
        require(candidate.get('context_before') or candidate.get('context_after') or candidate.get('evidence'), 'Citation candidate lacks context/evidence')
        if candidate['status'] == 'mapped':
            require(candidate.get('block_id') in blocks and candidate.get('references'), 'Mapped candidate lacks block/reference')
            require(set(candidate['references']) <= refs.keys(), 'Mapped candidate has unknown reference')
            require(candidate['page'] in blocks[candidate['block_id']]['pages'], 'Candidate page disagrees with block')
    for key in ('figures', 'tables', 'supplementary'):
        index = {item_key(x, i): x for i, x in enumerate(source[key])}
        field = {'figures':'figure_refs', 'tables':'table_refs', 'supplementary':'supplement_refs'}[key]
        require({x for b in blocks.values() for x in b[field]} <= index.keys(), f'Unresolved {key} links')
        for item in index.values():
            if 'pages' in item:
                require(set(item['pages']) <= included, 'Object page out of scope')
            caption = item.get('caption_block_id')
            if key != 'supplementary':
                require(caption in blocks, 'Object lacks caption block')
                require(blocks[caption]['kind'] in ('caption', 'table_caption'), 'Object target is not a caption')
    review = notes.get('review', {})
    require(review.get('primary', {}).get('binding') == primary_binding(manifest, notes), 'Primary read missing or stale')
    reads = review.get('source_reads', [])
    require(reads and reads[0]['kind'] == 'source', 'Complete baseline source read missing')
    require(all(r['reader'] == review['primary']['reader'] for r in reads), 'Reader changed')
    for before, after in zip(reads, reads[1:]):
        if after['kind'] == 'bounded':
            needed = required_scope(before['snapshot'], after['snapshot'])
            require(not needed['full'] and set(needed['components']) <= set(after['components']), 'Invalid bounded review history')
    require(reads[-1]['snapshot'] == snapshot(source, ledger, notes.get('relationship_rules')), 'Source or candidate ledger changed since review')
    require(reads[-1]['notes_hash'] == digest({k:v for k,v in notes.items() if k != 'review'}), 'Findings changed since review; review affected scope and record again')
    if acceptance or source['status'] == 'clean' or source['source']['extraction']['quality'] == 'verified':
        stamp = review.get('acceptance', {})
        require(stamp.get('source_sha256') == file_hash(directory / 'paper.source.json'), 'Final acceptance absent or stale')
        require(stamp.get('evidence_binding') == primary_binding(manifest, notes), 'Acceptance evidence changed')
    return {'audit': 'PASS', 'relationship_mode': 'paper' if notes.get('relationship_rules') is not None else 'legacy', 'blocks': len(blocks), 'references': len(refs),
            'visually_inspected_pages': len(checked_pages), 'localized_pdf_checks': sum(c['region'] != 'full_page' for c in notes['pdf_checks'])}


def finalize(directory):
    audit(directory)
    path = directory / 'paper.source.json'
    source = read(path)
    source['status'] = 'clean'
    source['source']['extraction']['quality'] = 'verified'
    write(path, source)
    notes = read(directory / 'layout_notes.json')
    notes['review']['acceptance'] = {'source_sha256': file_hash(path),
        'evidence_binding': primary_binding(evidence(directory), notes), 'at': datetime.now(timezone.utc).isoformat()}
    write(directory / 'layout_notes.json', notes)
    try:
        return audit(directory, acceptance=True)
    except Exception:
        source['status'] = 'incomplete'
        source['source']['extraction']['quality'] = 'provisional'
        write(path, source)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    capture = commands.add_parser('capture')
    capture.add_argument('pdf', type=Path)
    capture.add_argument('--output-dir', type=Path, required=True)
    for name in ('inspect-review', 'record-review', 'audit', 'finalize'):
        sub = commands.add_parser(name)
        sub.add_argument('directory', type=Path)
        if name in ('inspect-review', 'record-review'):
            sub.add_argument('--global-repair', action='store_true')
        if name == 'record-review':
            sub.add_argument('--kind', choices=('primary', 'source', 'bounded'), required=True)
            sub.add_argument('--reader', required=True)
            sub.add_argument('--statement', required=True)
            sub.add_argument('--components', nargs='*', default=[])
    args = parser.parse_args(argv)
    try:
        if args.command == 'capture':
            from pdf_inspector_bundle import capture as capture_bundle
            require(not (args.output_dir / 'layout_notes.json').exists(), 'Existing review notes; use a fresh output directory')
            result = capture_bundle(args.pdf, args.output_dir)
            write(args.output_dir / 'layout_notes.json', {'included_pages': list(range(1, result['total_pdf_pages']+1)),
                'relationship_rules': None, 'exclusions': [], 'findings': [], 'repairs': [], 'pdf_checks': [], 'reconstruction_events': [], 'ocr_pages': [], 'review': {}})
            if result.get('partial'):
                print(json.dumps(result, ensure_ascii=False))
                return 2
        elif args.command == 'inspect-review':
            result = review_scope(args.directory, args.global_repair)
        elif args.command == 'record-review':
            result = record(args.directory, args.kind, args.reader, args.statement, args.components, args.global_repair)
        elif args.command == 'finalize':
            result = finalize(args.directory)
        else:
            result = audit(args.directory)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({'error': str(exc) or type(exc).__name__}, ensure_ascii=False))
        return 2
