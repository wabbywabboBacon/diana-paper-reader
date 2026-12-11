# Compact draft input

Each fragment is source-bound and contains independently processed blocks:

```json
{
  "source_sha256": "COPY_THE_SOURCE_SHA_FROM_MANIFEST",
  "blocks": [
    {
      "block_id": "S04.P008",
      "roots": [
        {
          "natural": "A coherent scientific assertion.",
          "role": "result",
          "evidence": [{"block_id": "S04.P008"}],
          "children": [
            {
              "natural": "An independently useful component of the assertion.",
              "role": "result",
              "evidence": [{"block_id": "S04.P008", "figures": ["F01"]}]
            }
          ]
        }
      ]
    },
    {"block_id": "S04.H001", "zero": "context heading"}
  ]
}
```

Examples illustrate shape, not real scientific content or valid source IDs for a particular paper. Copy IDs and hash from the supplied source/prepared batch.

Each claim requires `natural`, `role`, and non-empty `evidence`. Omit default `status: claim`, empty `children`, and empty evidence arrays. Each evidence entry requires `block_id`; optional `cite`, `figures`, `tables`, and `equations` default to empty arrays. Optional `pages` defaults to that source block's pages; override with a non-empty subset when supported. No citation/figure/table information is inherited from the source paragraph or parent claim.

The script restores final IDs, nearest-heading/section context, source hash/binding, pages, default status, empty arrays, and root references. Generated provenance is deterministic bookkeeping; scientific reference selection remains the author's responsibility.

Every reviewed block requires roots or a non-empty `zero` reason, never both. Every root must include evidence for the block whose entry lists it. To reconcile identical roots across blocks, repeat the reviewed assertion with its local evidence; compatible exact matches accumulate provenance on integration. This trades a little repeated text for a simpler authoring contract. More complex merges can wait.

Prepared manifests may supply safe automatic zero entries. A reviewed fragment for the same block takes precedence, allowing correction. Do not label an evidenced block zero; equation/caption blocks that support a root need their own coverage entry listing a supported root. Additional source evidence never automatically creates new semantic parent–child links.

No Ground fields, compact symbolic notation, temporary IDs, audit prose, or full source-block context are required in fragments.

## Python interface and use

Use `scripts/diana_compact.py` as the public command-line entrypoint. It has small functions for preparation, expansion, and integration; the bundled `diana_forest.py` retains the detailed format validator and integration engine. This keeps compact authoring separate from the final storage schema without adding a framework, service, API calls, or model dependency. Python 3.10+ is required; `jsonschema` is optional because the engine also performs built-in shape and invariant checks.

For example, from the skill directory:

```powershell
$source = 'example.source.json'
$run = 'runs/example'
python scripts/diana_compact.py prepare $source "$run\input"
# Read the generated batches and write reviewed compact fragments.
python scripts/diana_compact.py integrate $source "$run\paper.claim-forest.json" "$run\draft-01.json" "$run\draft-02.json" --manifest "$run\input\manifest.json" --paper-type research
python scripts/diana_compact.py stats "$run\paper.claim-forest.json" --source $source
```

These are example paths; substitute the actual source and all reviewed fragment paths. Set `PYTHONUTF8=1` if the Windows terminal mishandles Unicode. `prepare --max-chars 12000` adjusts the approximate character ceiling per batch; a single long block is kept intact. Batch size is a reading aid, not a requirement to make one model call per file: read several short neighboring batches together when useful.

`prepare` includes source preflight and needs a new or empty work directory. Integration requires a matching source SHA in each fragment, enforces research/review roles, and rejects unknown draft fields. Missing claim evidence is an error; defaults never manufacture scientific provenance. It validates a temporary candidate before publishing the destination. An existing output requires `--force`; input files cannot be used as output paths. Exit 0 means success; nonzero means inspect the concise error and fix the affected fragment.

Mechanical regression can be rerun with `python scripts/test_compact.py SOURCE KNOWN_GOOD_FOREST`. It uses temporary files and checks preservation, coverage, source binding, and rejection behavior. It does not test fresh extraction speed or scientific judgment.
