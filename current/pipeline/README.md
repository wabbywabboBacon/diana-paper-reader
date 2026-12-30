# Diana shared runtime 0.1.0

The normal execution path for all seven workspace skills. Read
[shared rules](../CORE_RULES.md) once, then the current stage and its relevant
authoring section. Agents author/review scientific decisions; code preserves exact
records, expands compact declarations and tracks revisions. Release status and
historical evidence live in `release.json` and [CHANGELOG.md](../CHANGELOG.md).

Keep this directory beside `skills/` when copying the complete set:

```text
current/
  CORE_RULES.md
  SYMBOLS.md
  pipeline/diana.py
  skills/diana-source-map/
  skills/diana-local-claim-forest-compact/
  skills/diana-local-meaning/
  skills/diana-paper-ground/
  skills/diana-semantic-groups/
  skills/diana-paper-links/
  skills/diana-reading-transfer/
```

Use Python 3.10+ and the existing Node installation. Source capture retains its
existing PDF dependencies. The base runtime uses the Python standard library
and bundled reader scripts. The Ground Tree compiler reuses the pinned local
Ground embedding setup for topic similarity. Validation uses cached vectors.
Pass `--skills-root PATH` before the command to use another complete skill set.
Copy the two shared rule files with the bundle; they participate in review hashes.
Do not load the changelog, full code, or every stage contract for a normal run.

## One run, seven stages

New work follows [combined authoring and scoped runs](WORKFLOW.md): explicit 0/1
selection, shared 02/local working context, separate acceptance, then Ground and
separate 03B. The commands below also support standalone repairs.

Commands below run from `current/`. `RUN`, `SOURCE`, and other uppercase names are
paths supplied by the caller. Read each skill before authoring its decisions.

```text
python -B pipeline/diana.py init RUN
python -B pipeline/diana.py native 01 -- capture PAPER.pdf --output-dir SOURCE_RUN
```

Complete Stage 01's existing raw read, source assembly, repair and review. The
`native 01` command forwards the existing `inspect-review`, `record-review`,
`audit` and `finalize` commands unchanged. Once finalized:

```text
python -B pipeline/diana.py register-source --run RUN --source-run SOURCE_RUN
python -B pipeline/diana.py accept 01 --run RUN --review SOURCE_REVIEW.json
python -B pipeline/diana.py prepare 02 --run RUN --input source=SOURCE
python -B pipeline/diana.py compile 02 --run RUN --input source=SOURCE --draft CLAIM_DRAFT --prepared PREPARED_DIRECTORY --paper-type research
python -B pipeline/diana.py accept 02 --run RUN --review CLAIM_REVIEW.json
```

`SOURCE` must match the accepted Stage 01 artifact. The same prepare → author →
compile → inspect/correct → accept pattern applies to the remaining stages.
Each required `--input NAME=PATH` is supplied separately:

| Stage | Required named inputs | Editable decisions | Main generated files |
|---|---|---|---|
| 01 | `pdf` for capture | Existing source/repair/review files | Finalized source bundle, `paper.source.json` |
| 02 | `source` | Existing compact claim draft | `paper.claims.json` |
| 03a-local | `source`, `claims` | Combined array of block drafts | `local.meanings.json`, compact array and audit |
| 03a-ground | `local` | Ground declarations plus [tree decisions](../skills/diana-paper-ground/references/ground-tree.md) | `paper.ground.json`, numeric bindings, numeric Grounded + local spans, audit and separate `ground-tree/` |
| 03b | `source`, `claims`, `local`, `ground` | [Semantic draft](AUTHORING.md) | `paper.semantic.json`, exact packets, per-block outputs and review views |
| 04 | `source`, `claims`, `semantic` | [Links/structure draft](AUTHORING.md) | `paper.links.json`, `paper.structure.json`, validation |
| 05 | `source`, `claims`, `local`, `ground`, `semantic`, `links`, `structure` | [Reading declaration](READING.md) | `paper.reading.json` for the [shared reader](../skills/diana-reading-transfer/assets/reader.html), separate transfer evidence and audits |

For full and focused runs, `accept 03a-ground` freezes the paper inventory.
Finish 03A with `ground_tree.py` before 03B. It verifies the accepted chain,
builds both indexes outside the revision and checks the companion by replay.
The base runtime tracks the paper artifacts alone.

Use accepted artifacts from this run. The runtime verifies
their hashes and upstream review state; a file's existence is insufficient.

`prepare` creates work packets/indexes and a decisions starter. Start model reading
from `agent/index.json` in the prepared directory for 03A–05, and from the native
batches for 02. Use the compact packets for routine reading and the authoritative
files for exact lookup and source review. Stage 03A local uses one combined
editable array; generated per-block views are read-only. Stage 04 retains its
five ordered scientific steps.

Each compile creates a revision under `RUN/STAGE/revisions/REVISION/`. The printed
record gives the revision, directory, input hashes and validation outcome. Its
recipe binds the draft, preparation manifest, options, rules, code and accepted
upstream revisions. Complete input snapshots live under `RUN/inputs/`.

## Review and acceptance

Compilation success means the structural checks passed. Primary review still
reads the actual scientific output and source. Review evidence must describe work
actually performed. A fresh full-stage acceptance has this shape:

```json
{
  "revision": "EXACT_COMPILED_REVISION",
  "status": "accepted",
  "reviewer": "PRIMARY_REVIEWER",
  "source_reviewed": true,
  "whole_stage_reviewed": true
}
```

Additional stage gates:

- 01: `raw_bundle_reviewed: true`; the native finalized-source audit must pass.
  New capture requires a new complete sequential raw read.
- 03B: `normalized_views_reviewed: true`, `combined_graph_reviewed: true`.
  Inspect actual paragraph wording and combined trees/graphs against source and
  exact frozen meanings. Generated review views make this inspectable.
- 04: `source_first_independent_reviewed: true` and `independent_reviewer`.
  The independent reviewer reads source/whole-part context before comparing the
  chains, as required by the current skill.
- 05: `rendered_reviewed: true`, plus the existing
  [hash-bound placement/overview review](../skills/diana-reading-transfer/references/structure-review.md).
  Pass it with `accept 05 ... --structure-review STRUCTURE_REVIEW.json`.
  Compilation runs schema, ranked-scope and pending structure audits; acceptance
  reruns the structure audit against the reviewed sidecar. Use the [shared
  capture script](READING.md#review-scope) with Playwright and installed Edge.
  Normally inspect Overview and one complex Focus with Details open. Retain
  all-scope scripted checks. Keep scientific review focused on changes and flags.

Use `accepted_with_unresolved` for permitted, explicitly reviewed source gaps.
Unresolved compiler errors and pending scientific review cannot become accepted
through that label. Validators calculate graph properties; they cannot discover
every omitted referent or scientific connection.

## Exact lookup and targeted correction

```text
python -B pipeline/diana.py lookup FILE P1:F2
python -B pipeline/diana.py decode-packet PACKET.json --output FULL_PACKET.json
python -B pipeline/diana.py span SOURCE BLOCK_ID "exact source words" --occurrence 2
python -B pipeline/diana.py correct AUTHORED.json CORRECTION.json --output REVISED.json
python -B pipeline/diana.py impact RUN P1:F2 --effect meaning
python -B pipeline/diana.py review-plan STAGE --run RUN --output PLAN.json
```

Span offsets are Unicode code points, zero-based start and exclusive end. Repeated
text requires an explicit one-based occurrence. Lookup uses recorded IDs and
references, including in compact packets. Qualify repeated local IDs by packet/block.
Decode a whole compact packet only when its expanded form is needed.

Corrections bind the original file's SHA-256. Example:

```json
{
  "base_sha256": "SHA256_OF_AUTHORED_FILE",
  "effect": "structure",
  "edits": [
    {"record_id": "P1:F2", "set": {"label": "Corrected wording"}},
    {"op": "add", "collection": ["links"], "value": {"id": "E2", "source": "M1", "target": "R1"}},
    {"op": "delete", "record_id": "E1", "reason": "Wrong endpoint; replaced by E2"}
  ]
}
```

The example link still needs the stage's scientific fields before compilation.
`record_path` disambiguates repeated identities, e.g. `["cards","M1"]` or
`["details",0]`. Updates use `set`/`remove`; stable identity fields cannot be
rewritten. Addition appends an identified record to an existing array, or uses
an unused `key` in a dictionary. Deletion requires a reason. Overlapping
parent/child edits and stale hashes fail. Splits/merges also require the stage's
explicit alias/ownership records. The old draft remains intact.

Stage 02's native compact claims have no persistent authored IDs. Select their
stable `block_id` and an exact `within_record` path, such as `["roots",0]`, to
edit one claim under the hash-bound block. The impact record names that block;
the compiler retains its existing claim numbering. No IDs are added to the
native draft schema.

`impact` lists exact recorded uses. For meaning/structure corrections, read the
relevant source for newly applicable uses that the old graph missed. Correct the
affected decisions and compile dependent outputs.

After compiling a correction, `review-plan` identifies required, reusable and
removed units by ID, path and hash. Review the affected records and their source,
including missing uses, then carry forward the covered unchanged units. When the
plan supports scoped review, give `accept` the ordinary stage flags for combined
coverage and a `scoped_review` object in the review JSON:

```json
{
  "base_revision": "PRIOR_ACCEPTED_REVISION",
  "plan_sha256": "PLAN_SHA256",
  "reviewed": ["EXACT_AFFECTED_UNIT_KEY"],
  "source_scope_reviewed": true,
  "missing_uses_reviewed": true,
  "removed_units_reviewed": true
}
```

Include `removed_units_reviewed` when the plan reports removals. The runtime
checks affected coverage and prior acceptance. Changed rules, compiler or options,
or unavailable coverage, require fresh full review. The plan can follow recorded
dependencies; scientific review is what finds usages missing from the graph.

## Resume and reuse

```text
python -B pipeline/diana.py status RUN
python -B pipeline/diana.py resume RUN --execute --stage 04
```

Status compares inputs, decisions, rules, code, generated files and acceptance.
Keep the recorded input and draft origins available alongside immutable snapshots;
moving/removing an origin currently requires rebinding a new revision.
Resume retries saved mechanical work only; it does not ask models to fill missing
decisions. Failed attempts stay in the run history. Accepted files are immutable.

A code-only rebuild can reuse prior scientific review through an explicit
`reuse_review_from` acceptance request when unchanged decisions, scientific
inputs/rules and exact generated content satisfy the reuse checks. A changed
meaning or changed generated scientific content requires review of the affected
work. Review reuse records its originating acceptance; it never treats an old
filename as evidence. Rebuilding code is distinct from rerunning semantic work.

One explicit metadata comparison is allowed for the Ground audit's
`ground_draft_json`, `output_json` and `compact_draft_json`: each must point to its
exact file inside its own revision. Only those three paths are normalized for
comparison; hashes and all other content still match. Acceptance records these
paths in `reuse_metadata_only_paths`.

## Validation scope and limits

See the package root VERIFICATION.md for distribution checks. Synthetic tests
exercise format, exact references and failure paths; new papers still require
source-grounded scientific review.

Determinism means the same bound inputs, decisions, options and runtime produce
the same artifacts in the same run. Native audit metadata retains run paths and
the fixed run timestamp, so independent runs need not be byte-identical.
For a self-contained copy use [export-html](READING.md#delivery) after compilation.
Only this optional export uses the reader's verified preload hook.
Existing standalone stage tools remain available. Installing a lone
skill folder does not install this companion runtime.

The existing detail renderer represents directed internal connections. A same-card
symmetric/undirected relation is rejected with its exact ID rather than changed
into a directed arrow; retain separate cards for that relation in this candidate.
