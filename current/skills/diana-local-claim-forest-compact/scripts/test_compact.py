"""Regression check using an existing reviewed forest, not a fresh extraction.

Usage: python test_compact.py SOURCE FOREST
Outputs live only in an automatically removed temporary directory.
"""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    source_path, forest_path = map(Path, sys.argv[1:])
    source = json.loads(source_path.read_text(encoding='utf-8'))
    forest = json.loads(forest_path.read_text(encoding='utf-8'))
    source_blocks = {b['id']: b for b in source['blocks']}
    claims = {c['id']: c for c in forest['claims']}
    digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
    cli = Path(__file__).with_name('diana_compact.py')

    def compact(claim_id):
        c = claims[claim_id]
        ev = []
        for e in c['evidence']:
            item = {'block_id': e['block_id']}
            for key in ('cite', 'figures', 'tables', 'equations'):
                if e[key]:
                    item[key] = e[key]
            if e['pages'] != source_blocks[e['block_id']]['pages']:
                item['pages'] = e['pages']
            ev.append(item)
        result = {'natural': c['natural'], 'role': c['role'], 'evidence': ev}
        if c['status'] != 'claim':
            result['status'] = c['status']
        if c['children']:
            result['children'] = [compact(ch) for ch in c['children']]
        return result

    fragment = {'source_sha256': digest, 'blocks': []}
    for b in forest['source_blocks']:
        entry = {'block_id': b['block_id']}
        if b['root_ids']:
            entry['roots'] = [compact(cid) for cid in b['root_ids']]
        else:
            entry['zero'] = b['zero_claim_reason']
        fragment['blocks'].append(entry)

    def run(*args, success=True):
        p = subprocess.run([sys.executable, '-B', str(cli), *map(str, args)],
                           capture_output=True, text=True, encoding='utf-8')
        assert (p.returncode == 0) == success, p.stdout + p.stderr
        return p

    # Semantic fingerprints ignore generated IDs and serialization order.
    def fingerprints(bank):
        indexed = {c['id']: c for c in bank['claims']}
        def fingerprint(cid):
            c = indexed[cid]
            return (c['natural'], c['role'], c['status'],
                    tuple(sorted(json.dumps(e, sort_keys=True) for e in c['evidence'])),
                    tuple(sorted(fingerprint(child) for child in c['children'])))
        return {fingerprint(cid) for cid in indexed}

    with tempfile.TemporaryDirectory(prefix='diana-compact-regression-') as temp:
        root = Path(temp)
        draft = root / 'fragment.json'
        draft.write_text(json.dumps(fragment, ensure_ascii=False), encoding='utf-8')
        run('prepare', source_path, root / 'work')
        manifest_path = root / 'work' / 'manifest.json'
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        auto_ids = {b['block_id'] for b in manifest['auto_zero']}
        assert all(not b['root_ids'] for b in forest['source_blocks'] if b['block_id'] in auto_ids)
        output = root / 'forest.json'
        run('integrate', source_path, output, draft, '--paper-type', 'research')
        run('validate', source_path, output)
        actual = json.loads(output.read_text(encoding='utf-8'))
        assert fingerprints(actual) == fingerprints(forest), 'Scientific content changed'
        assert len(actual['source_blocks']) == len(source['blocks'])
        reduced = copy.deepcopy(fragment)
        reduced['blocks'] = [b for b in reduced['blocks'] if b['block_id'] not in auto_ids]
        reduced_path = root / 'reduced.json'
        reduced_path.write_text(json.dumps(reduced), encoding='utf-8')
        run('integrate', source_path, root / 'manifest-forest.json', reduced_path,
            '--paper-type', 'research', '--manifest', manifest_path)
        restored = json.loads((root / 'manifest-forest.json').read_text(encoding='utf-8'))
        assert fingerprints(restored) == fingerprints(forest)
        assert len(restored['source_blocks']) == len(source['blocks'])
        before = output.read_bytes()
        run('integrate', source_path, output, draft, '--paper-type', 'research', success=False)
        assert output.read_bytes() == before, 'Existing output overwritten'
        bad = copy.deepcopy(fragment)
        bad['source_sha256'] = '0' * 64
        draft.write_text(json.dumps(bad), encoding='utf-8')
        run('integrate', source_path, root / 'bad.json', draft, '--paper-type', 'research', success=False)
        assert not (root / 'bad.json').exists()
        bad = copy.deepcopy(fragment)
        first = next(b['roots'][0] for b in bad['blocks'] if b.get('roots'))
        first['evidence'][0]['cite'] = ['REF999999']
        draft.write_text(json.dumps(bad), encoding='utf-8')
        run('integrate', source_path, root / 'bad.json', draft, '--paper-type', 'research', success=False)
        assert not (root / 'bad.json').exists()
        assert hashlib.sha256(source_path.read_bytes()).hexdigest() == digest
        print('PASS: semantic roundtrip, coverage, overwrite guard, stale hash, invalid citation, source unchanged')
        print(json.dumps({'claims': len(actual['claims']),
                          'source_blocks': len(actual['source_blocks']),
                          'prepared_batches': len(manifest['batches']),
                          'automatic_zero_blocks': len(auto_ids),
                          'compact_json_chars': len(json.dumps(fragment, ensure_ascii=False)),
                          'compact_with_manifest_chars': len(json.dumps(reduced, ensure_ascii=False)),
                          'expanded_json_chars': len(json.dumps(forest, ensure_ascii=False))}))


if __name__ == '__main__':
    main()
