"""Isolated combined-authoring batches and exact provisional-to-final claim rebinding.

These commands produce review candidates, never acceptance or Ground/03B inputs.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil
import sys

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from pipeline import native, run_scope
    from pipeline.common import digest, file_hash, load, write
else:
    from . import native, run_scope
    from .common import digest, file_hash, load, write


def _source_binding(forest):
    value = forest.get('source', {}).get('sha256')
    if not isinstance(value, str) or len(value) != 64:
        raise ValueError('claim forest requires complete-source SHA-256 binding')
    return value


def _forest_index(forest):
    rows = forest.get('claims', [])
    index = {r['id']: r for r in rows}
    if len(index) != len(rows):
        raise ValueError('duplicate claim IDs')
    parents = {}
    roots = {cid for block in forest.get('source_blocks', []) for cid in block.get('root_ids', [])}
    for cid, row in index.items():
        for child in row.get('children', []):
            if child not in index or child in parents:
                raise ValueError('unknown child or multiple claim parents')
            parents[child] = cid
    if roots - index.keys() or roots & parents.keys() or set(index) != roots | parents.keys():
        raise ValueError('claim forest has unknown roots, root/child overlap or orphans')
    cache, active = {}, set()
    def tree(cid):
        if cid in active:
            raise ValueError('cyclic claim hierarchy')
        if cid not in cache:
            active.add(cid)
            row = index[cid]
            # Child order is not a scientific change, but complete hierarchy is.
            cache[cid] = (row['natural'], row['role'], row['status'],
                          tuple(sorted(tree(child) for child in row.get('children', []))))
            active.remove(cid)
        return cache[cid]
    for cid in index:
        tree(cid)
    def ancestry(cid):
        lineage = []
        while cid in parents:
            cid = parents[cid]
            lineage.append(tree(cid))
        return tuple(lineage)
    return index, tree, ancestry


def claim_map(provisional, final, batch_ids):
    """Match exact assertion/hierarchy and source-owned evidence, permitting true merges.

    Added evidence may come only from outside this provisional batch. Changes to
    any original evidence locator or hierarchy require scientific reconciliation.
    """
    if _source_binding(provisional) != _source_binding(final):
        raise ValueError('provisional and final forests bind different complete sources')
    old, old_tree, old_ancestry = _forest_index(provisional)
    new, new_tree, new_ancestry = _forest_index(final)
    batch_ids = set(batch_ids)
    result = {}
    for cid, row in old.items():
        owned = {e['block_id'] for e in row['evidence']}
        if not owned or not owned <= batch_ids:
            raise ValueError(f'{cid}: provisional evidence must belong to its batch')
        evidence = {digest(e) for e in row['evidence']}
        matches = []
        for target, candidate in new.items():
            if old_tree(cid) != new_tree(target) or old_ancestry(cid) != new_ancestry(target):
                continue
            candidate_owned = {e['block_id'] for e in candidate['evidence']}
            if not owned <= candidate_owned or (candidate_owned - owned) & batch_ids:
                continue
            projected = {digest(e) for e in candidate['evidence'] if e['block_id'] in owned}
            if evidence == projected:
                matches.append(target)
        if len(matches) != 1:
            raise ValueError(f'{cid}: exact source-owned identity requires one final match; found {matches}. '
                             'Changed, missing or ambiguous assertions require review; no fuzzy remap.')
        result[cid] = matches[0]
    # Check actual child endpoints as well as semantic tree signatures.
    for cid, target in result.items():
        if {result[c] for c in old[cid].get('children', [])} != set(new[target].get('children', [])):
            raise ValueError(f'{cid}: final hierarchy endpoints changed')
    return result


def rebind_decisions(decisions, mapping):
    result = deepcopy(decisions)
    if not isinstance(result, list):
        raise ValueError('local decisions must be the combined block array')
    def mapped(cid):
        if cid not in mapping:
            raise ValueError(f'local decisions reference unknown provisional claim {cid}')
        return mapping[cid]
    def ids(values):
        return list(dict.fromkeys(mapped(cid) for cid in values))
    for block in result:
        block['reviewed_atom_ids'] = ids(block['reviewed_atom_ids'])
        for entry in block.get('entries', []):
            for mention in entry['mentions']:
                if mention[0] != 'source':
                    mention[0] = mapped(mention[0])
            # Exact merges can collapse duplicate identical selectors.
            entry['mentions'] = list({digest(m): m for m in entry['mentions']}.values())
            for field in ('affected_atom_ids', 'context_atom_ids'):
                if field in entry:
                    entry[field] = ids(entry[field])
        for exclusion in block.get('exclusions', []):
            if exclusion['from'] != 'source':
                exclusion['from'] = mapped(exclusion['from'])
    return result


def _validated_forest(skills, source, claims):
    with native.module(skills, '02') as mod:
        errors = mod.engine.validate_paths(source, claims)
    if errors:
        raise ValueError('claim forest validation failed: ' + '; '.join(errors))
    return load(claims)


def compile_batch(source, parent_scope, block_ids, draft, output, skills, *, paper_type='research', prepare_local=False):
    source, parent_scope, draft, output = map(lambda p: Path(p).resolve(), (source, parent_scope, draft, output))
    sha = file_hash(source)
    parent = run_scope.validate(load(parent_scope), load(source), sha)
    selected = set(block_ids)
    if not selected or len(selected) != len(block_ids) or not selected <= {b for b,v in parent['blocks'].items() if v}:
        raise ValueError('batch IDs must be unique, nonempty and selected by the parent scope')
    if output.exists():
        raise ValueError('batch output must be a new directory')
    output.mkdir(parents=True)
    # Internal adapter selection, deliberately not a claim of a complete product scope.
    selection = {'blocks': {b: int(b in selected) for b in parent['blocks']}}
    write(output / 'parent-scope.json', parent)
    shutil.copy2(draft, output / '02.decisions.json')
    native.compile_native(skills, '02', {'source': source}, output / '02.decisions.json',
                          output / '02', scope=selection, paper_type=paper_type)
    claims_path = output / '02/paper.claims.json'
    forest = _validated_forest(skills, source, claims_path)
    if any(not {e['block_id'] for e in c['evidence']} <= selected for c in forest['claims']):
        raise ValueError('batch claims cite outside blocks; enlarge the whole-block batch')
    if prepare_local:
        native.prepare(skills, '03a-local', {'source': source, 'claims': claims_path}, output / 'local-work', scope=selection)
    if file_hash(source) != sha:
        raise ValueError('complete source changed during batch compilation')
    report = {'format': 'diana.pipeline.combined-batch', 'status': 'provisional_review_required',
              'source_sha256': sha, 'source': str(source), 'parent_scope_sha256': digest(parent),
              'parent_scope': 'parent-scope.json', 'batch_block_ids': [b for b in parent['blocks'] if b in selected],
              'claims': '02/paper.claims.json', 'claims_sha256': file_hash(claims_path),
              'draft_sha256': file_hash(output / '02.decisions.json'), 'paper_type': paper_type,
              'local_draft': 'local-work/decisions.json' if prepare_local else None}
    write(output / 'batch.json', report)
    return report


def rebind_batch(source, parent_scope, batch, local, final_claims, output, skills):
    source, parent_scope, batch, local, final_claims, output = map(lambda p: Path(p).resolve(),
                                                               (source,parent_scope,batch,local,final_claims,output))
    bound_paths = [source, parent_scope, batch / 'batch.json', local, final_claims]
    bound_hashes = {str(path): file_hash(path) for path in bound_paths}
    manifest = load(batch / 'batch.json')
    parent = run_scope.validate(load(parent_scope), load(source), file_hash(source))
    if manifest.get('format') != 'diana.pipeline.combined-batch':
        raise ValueError('expected an isolated combined batch manifest')
    if manifest['source_sha256'] != file_hash(source) or manifest['parent_scope_sha256'] != digest(parent):
        raise ValueError('source or parent scope changed; review and rebuild the provisional batch')
    provisional_path = batch / '02/paper.claims.json'
    if manifest['claims_sha256'] != file_hash(provisional_path):
        raise ValueError('provisional claim forest changed after compilation')
    old = _validated_forest(skills, source, provisional_path)
    final = _validated_forest(skills, source, final_claims)
    run_scope.context(parent, final)  # final coverage must use the complete parent scope
    mapping = claim_map(old, final, manifest['batch_block_ids'])
    decisions = load(local)
    blocks = [r['block_id'] for r in decisions]
    if len(set(blocks)) != len(blocks) or not set(blocks) <= set(manifest['batch_block_ids']):
        raise ValueError('local block IDs must be unique and belong to the provisional batch')
    rebound = rebind_decisions(decisions, mapping)
    if output.exists():
        raise ValueError('rebound output must be a new directory')
    output.mkdir(parents=True)
    selection = {'blocks': {b: int(b in manifest['batch_block_ids']) for b in parent['blocks']}}
    # Validate original local declarations against the exact provisional claims first.
    native.compile_native(skills, '03a-local', {'source':source,'claims':provisional_path},local,
                          output / 'provisional-check', scope=selection)
    write(output / 'decisions.json', rebound)
    native.compile_native(skills, '03a-local', {'source':source,'claims':final_claims},output / 'decisions.json',
                          output / 'local', scope=selection)
    if any(file_hash(path) != sha for path, sha in bound_hashes.items()):
        raise ValueError('a source, scope, batch, local or final-claim input changed during rebinding')
    report = {'format':'diana.pipeline.combined-rebind','status':'review_required','claim_mapping':mapping,
              'source_sha256':file_hash(source),'parent_scope_sha256':digest(parent),
              'provisional_claims_sha256':file_hash(provisional_path),'final_claims_sha256':file_hash(final_claims),
              'input_local_sha256':file_hash(local),'output_local_sha256':file_hash(output/'decisions.json'),
              'batch_block_ids':manifest['batch_block_ids'], 'span_policy':'exact assertion text and source retained; native span validation rerun'}
    write(output / 'rebind.json',report)
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skills-root',type=Path,default=Path(__file__).resolve().parent.parent/'skills')
    sub=parser.add_subparsers(dest='command',required=True)
    for command in ('batch','rebind'):
        p=sub.add_parser(command)
        for name in ('source','parent-scope','output'):
            p.add_argument('--'+name,type=Path,required=True)
        if command=='batch':
            p.add_argument('--blocks',nargs='+',required=True)
            p.add_argument('--draft',type=Path,required=True)
            p.add_argument('--paper-type',choices=('research','review'),default='research')
            p.add_argument('--prepare-local',action='store_true')
        else:
            p.add_argument('--batch',type=Path,required=True)
            p.add_argument('--local',type=Path,required=True)
            p.add_argument('--final-claims',type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        if args.command=='batch':
            result=compile_batch(args.source,args.parent_scope,args.blocks,args.draft,args.output,args.skills_root,
                                 paper_type=args.paper_type,prepare_local=args.prepare_local)
        else:
            result=rebind_batch(args.source,args.parent_scope,args.batch,args.local,args.final_claims,args.output,args.skills_root)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except (ValueError,KeyError,TypeError,OSError) as exc:
        print(json.dumps({'status':'FAIL','error':str(exc)},ensure_ascii=False),file=sys.stderr);return 1

if __name__=='__main__':
    sys.exit(main())
