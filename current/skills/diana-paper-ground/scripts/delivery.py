"""Package and verify a matched Stage 03A delivery without changing its inputs."""
import argparse
import json
import shutil
from pathlib import Path
import compact

VERSION = 'diana-stage03a-delivery/0.3.2'
NAMES = ('local.meanings.compact.json', 'local.meanings.json', 'local.meanings.compact.audit.json',
         'paper.ground.json', 'paper.ground.audit.json', 'paper.ground.draft.compact.json',
         compact.BINDINGS, compact.SPANS, compact.AUDIT)


def info(path):
    data = Path(path).read_bytes()
    return {'bytes': len(data), 'sha256': compact.sha(data)}


def check_links(directory):
    d = Path(directory)
    full = compact.load(d / 'local.meanings.json')
    ga = compact.load(d / 'paper.ground.audit.json')
    la = compact.load(d / 'local.meanings.compact.audit.json')
    for key, name in [('output_sha256', 'paper.ground.json'), ('compact_draft_sha256', 'paper.ground.draft.compact.json'), ('local_json_sha256', 'local.meanings.json')]:
        compact.require(ga.get(key) == info(d / name)['sha256'], f'Ground audit {key} mismatch')
    for key in ('source_sha256', 'forest_sha256'):
        compact.require(isinstance(full.get(key), str) and full[key] == ga.get(key), f'{key} identity mismatch')
    check_local_audit(la, d)
    drafts = la.get('drafts')
    combined = compact.load(d / 'local.meanings.compact.json')
    compact.require(isinstance(drafts, dict) and isinstance(combined, list), 'invalid local drafts')
    ids = [item['block_id'] for item in combined]
    compact.require(len(ids) == len(set(ids)) and set(ids) == set(drafts), 'local draft set mismatch')
    compact.validate_directory(d / 'paper.ground.json', d)
    return {key: full[key] for key in ('source_sha256', 'forest_sha256')}


def check_local_audit(audit, directory):
    compact.require(audit.get('format') == 'diana-local-compact-audit/v1', 'unsupported local audit format')
    local = compact.load(Path(directory) / 'local.meanings.json')
    for key in ('source_sha256', 'forest_sha256'):
        compact.require(audit.get(key) == local.get(key) and isinstance(local.get(key), str), f'local audit {key} mismatch')
    for key, name in [('compact_sha256', 'local.meanings.compact.json'), ('expanded_sha256', 'local.meanings.json')]:
        compact.require(audit.get(key) == info(Path(directory) / name)['sha256'], f'local audit {key} mismatch')


def validate(directory):
    d = Path(directory)
    manifest = compact.load(d / 'delivery.json')
    compact.require(manifest.get('version') == VERSION, 'unsupported delivery version')
    compact.require(set(manifest.get('files', {})) == set(NAMES), 'delivery file list mismatch')
    for name in NAMES:
        compact.require(manifest['files'][name] == info(d / name), f'{name}: delivery hash/size mismatch')
    compact.require(manifest.get('identity') == check_links(d), 'delivery identity mismatch')
    return manifest


def export(run, ground, index, out):
    run, ground, index, out = map(Path, (run, ground, index, out))
    compact.require(not out.exists(), f'output already exists: {out}')
    paths = [run / n for n in NAMES[:3]] + [ground, ground.with_name(ground.stem + '.audit.json'), ground.with_name(ground.stem + '.draft.compact.json')] + [index / n for n in NAMES[6:]]
    for p in paths:
        compact.require(p.is_file(), f'missing file: {p}')
    # Check all relationships before creating the destination.
    ga = compact.load(paths[4]); local = compact.load(paths[1]); la = compact.load(paths[2])
    for key, p in [('output_sha256', paths[3]), ('compact_draft_sha256', paths[5]), ('local_json_sha256', paths[1])]:
        compact.require(ga.get(key) == info(p)['sha256'], f'Ground audit {key} mismatch')
    for key in ('source_sha256', 'forest_sha256'):
        compact.require(isinstance(local.get(key), str) and local[key] == ga.get(key), f'{key} identity mismatch')
        compact.require(local[key] == info(run / ('source.json' if key == 'source_sha256' else 'forest.json'))['sha256'], f'{key} run file mismatch')
    check_local_audit(la, run)
    check_drafts(la, run)
    compact.validate_directory(ground, index)
    out.mkdir(parents=True)
    for name, path in zip(NAMES, paths):
        shutil.copyfile(path, out / name)
    identity = check_links(out)
    manifest = {'version': VERSION, 'identity': identity, 'files': {name: info(out / name) for name in NAMES}}
    (out / 'delivery.json').write_bytes(compact.compact(manifest))
    validate(out)


def check_drafts(audit, run):
    drafts = audit.get('drafts')
    expected = compact.load(run / 'manifest.json')['packet_sha256']
    compact.require(isinstance(drafts, dict) and set(drafts) == set(expected), 'local audit draft set mismatch')
    combined = compact.load(run / 'local.meanings.compact.json')
    compact.require(isinstance(combined, list) and len(combined) == len(drafts), 'combined local draft count mismatch')
    combined_by_id = {item['block_id']: item for item in combined}
    compact.require(set(combined_by_id) == set(drafts), 'combined local draft set mismatch')
    for block in drafts:
        path = run / 'local' / (block + '.json')
        compact.require(info(path)['sha256'] == drafts[block], f'local draft hash mismatch: {block}')
        compact.require(compact.load(path) == combined_by_id[block], f'combined local draft mismatch: {block}')


def main():
    p = argparse.ArgumentParser()
    subs = p.add_subparsers(dest='command', required=True)
    e = subs.add_parser('export')
    for arg in ('local-run', 'ground-json', 'index-dir', 'out-dir'):
        e.add_argument('--' + arg, required=True)
    v = subs.add_parser('validate'); v.add_argument('--directory', required=True)
    args = p.parse_args()
    try:
        if args.command == 'export':
            export(args.local_run, args.ground_json, args.index_dir, args.out_dir)
        else:
            validate(args.directory)
        print('delivery ' + args.command + ' succeeded')
    except (ValueError, OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
