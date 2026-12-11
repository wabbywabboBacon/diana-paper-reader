# Combined authoring and focused runs

Use this workflow for new work. Keep separate stage outputs: only the working
session for 02 and 03A-local is combined. Ground and 03B remain separate.
Use the [runtime](README.md) for acceptance, lookup and affected-unit review.

## Select the source

Stage 01 captures the complete paper and retains both complete source reads.
Reuse accepted unchanged source when available. Before02, record the goal and an
explicit integer 0/1 decision for every source block, including captions/equations.
Missing decisions are errors, not zeros. The primary checks the complete inventory
and necessary context. Select by content, not headings alone.

```json
{
  "format": "diana.pipeline.scope",
  "source_sha256": "SHA256_OF_COMPLETE_SOURCE_FILE",
  "mode": "methods",
  "goal": "Understand the preprocessing and its outputs",
  "blocks": {"S01.P001": 0, "S02.P001": 1, "F01.CAP": 1}
}
```

IDs illustrate shape; list all actual IDs. Modes: `full`, `methods`, `results`,
`claim`. Full mode selects all blocks; ordinary trusted furniture exclusions still
apply during extraction. Overview-only extraction is not a mode; the reader's
overview remains available.

```text
python -B pipeline/diana.py scope --run RUN --source SOURCE --declaration SCOPE.json
python -B pipeline/diana.py prepare 02 --run RUN --input source=SOURCE
```

The full source stays authoritative and accessible. Preparation writes a selected
view and bound scope record. Extract every claim in each selected paragraph;
neighboring findings stay in saved data with valid homes even when outside the
chosen claim's view. Display selection does not alter extraction coverage.

Read outside passages when needed to resolve a referent or method. If they become
extraction/evidence inputs, change their tags to 1 and rebuild affected work.
Context lookup alone is not a new assertion. Preserve prior revisions and avoid
silently converting a focused task into a full-paper task.

## Author claims, then local meanings in the same context

Give a worker a bounded source batch and both contracts. Draft its 02 forest first,
compile actual claim IDs, then resolve local meanings while the paragraph and
claims remain in context. Keep separate compact drafts and outputs. Do not replace
the forest with meaning extraction directly from PDF.

```text
python -B pipeline/diana.py compile 02 --run RUN --input source=SOURCE --draft CLAIM_DRAFT
python -B pipeline/diana.py prepare 03a-local --run RUN --input source=SOURCE --input claims=CLAIMS --claims-candidate REV02
python -B pipeline/diana.py compile 03a-local --run RUN --input source=SOURCE --input claims=CLAIMS --draft LOCAL_DRAFT --claims-candidate REV02
```

`CLAIMS` is the exact file for the current validated `REV02`.

### Multiple batches: provisional IDs and exact final rebinding

Keep the run's parent scope unchanged while workers author batches. Each worker
uses the complete original source and a unique subset of the parent-selected
blocks. Compile its provisional forest and prepare local decisions together:

```text
python -B pipeline/combined.py batch --source SOURCE --parent-scope SCOPE.json --blocks B012 B030 --draft BATCH_CLAIM_DRAFT.json --output BATCH_DIR --prepare-local
```

This writes `BATCH_DIR/02/paper.claims.json`, `batch.json` and
`local-work/decisions.json`. The batch inventory records every source block;
only this batch is extracted, and excluded blocks are explicitly accounted for.
The source file and its SHA-256 remain complete. These are provisional authoring
outputs, not accepted revisions or a new product scope. Author the local decisions
against this exact forest while retaining the batch's source context.

After all batches, reconcile their compact claim drafts and combine their `blocks`
arrays into one `INTEGRATED_CLAIM_DRAFT.json`, with the original source hash and
exactly one entry per selected block. Compile it using the normal runtime:

```text
python -B pipeline/diana.py compile 02 --run RUN --input source=SOURCE --draft INTEGRATED_CLAIM_DRAFT.json
python -B pipeline/combined.py rebind --source SOURCE --parent-scope SCOPE.json --batch BATCH_DIR --local BATCH_DIR/local-work/decisions.json --final-claims FINAL_CLAIMS --output REBOUND_BATCH_DIR
```

Run `rebind` separately for every batch. It maps IDs only when assertion text,
role, status, source-owned evidence and hierarchy match exactly. Exact compatible
merges may accumulate evidence from outside the provisional batch. Changed text,
qualifiers, original evidence or hierarchy, missing identities and ambiguous
matches fail with the affected claim ID; the worker must reconcile those claims
and meanings against source. There is no fuzzy matching or fallback to equal
numeric IDs.

The helper remaps `reviewed_atom_ids`, claim origins in mention selectors,
`affected_atom_ids`, `context_atom_ids` and exclusion origins. Source selectors and
reviewed span coordinates stay unchanged. It validates local decisions against
both the provisional and final forests, and writes the exact mapping in
`REBOUND_BATCH_DIR/rebind.json` and the rebound array in `decisions.json`.

Combine the rebound arrays into the final `LOCAL_DRAFT`, with each selected local
block exactly once. Compile against the current final02 candidate with
`--claims-candidate REV02` as above. Inspect any new source/claim context and
changed interpretations before joint acceptance. Final02 changes require fresh
rebinding and validation; an earlier successful mapping is not transferable to a
new forest. Keep all provisional drafts and mapping reports as review evidence.


If resolving “this effect” reveals a missing condition in a draft claim, correct
both against source. Recompile 02 and rebuild affected bindings. Generated claim
numbers can change after edits: never reuse a binding merely because its number
still exists. Preserve source wording and flag ambiguities instead of silently
repairing the paper.

The primary reviews each selected source block together with its claims and local
meanings, directs corrections and inspects repairs. Joint review covers both
stages; worker self-review is not acceptance. Accept 02, then the local revision
bound to that exact accepted forest:

```text
python -B pipeline/diana.py accept 02 --run RUN --review CLAIM_REVIEW.json
python -B pipeline/diana.py accept 03a-local --run RUN --review LOCAL_REVIEW.json
```

The candidate exception applies only to local preparation/compilation. Ground
and 03B require accepted inputs. Reconcile batches, build Ground across the declared
scope, then run separate 03B. Standalone local work remains available for existing
accepted claims and repairs.

## Check the requested product

Every mode retains scientific review, exact bindings, complete selected-paragraph
coverage and true links/hierarchy. Checks use the declared selection, not the
records an agent happened to produce.

- Full: retain ordinary paper-wide requirements.
- Methods: cover procedures, inputs, settings and outputs. A reviewed method-output
  boundary may end a chain without importing every downstream finding.
- Results: cover findings and their actual producing methods.
- Claim: cover the target, supporting findings and necessary methods/context.

Stage 04 records source-supported method-output boundaries. Stage 05 preserves the
run scope; deliberate exclusions differ from missing evidence. The normal views
show the selected map; unrelated saved neighbors need not appear in claim focus.

For expansion/repair, reuse unchanged authored decisions, compile against the new
inventory, and review additions, changed meanings and affected uses under the
runtime's review-plan rules. Matching IDs or labels alone do not justify reuse.
