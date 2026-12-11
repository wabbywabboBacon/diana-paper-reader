# Stage 03A compact export contract

This is deterministic post-processing after local meaning detection and Ground
calculation. It performs no semantic inference, embedding lookup or rewriting.
The full `paper.ground.json` remains authoritative and is never replaced.

Use the standard-library helper:

```text
python scripts/compact.py export --ground-json paper.ground.json --out-dir COMPACT_DIR
python scripts/compact.py validate --ground-json paper.ground.json --index-dir COMPACT_DIR
python scripts/compact.py decode-bindings --index COMPACT_DIR/paper.ground.bindings.numeric.json
python scripts/compact.py decode-spans --index COMPACT_DIR/paper.ground.spans.numeric.json
```

The export directory must not already exist. It contains:

```text
paper.ground.bindings.numeric.json
paper.ground.spans.numeric.json
paper.ground.compact.audit.json
```

The binding index has a sorted `ground` dictionary. Its position is a zero-based
Ground index. `A` and `C` contain rows `[number, ground_index_1, ...]`; identifiers
are reconstructed as `A`/`C` plus their three-digit-minimum number. Every A/C
identifier is retained, including an empty row. Duplicate Ground indices in a row
are removed. The decoder reconstructs the direct union of `mentions[].ground_ids`
for each A/C identifier.

The span index reuses that exact Ground dictionary. `A` and `C` contain rows
`[number, [start, end, ground_index], ...]`. `start` is inclusive and `end` is
exclusive in the original Unicode code-point string. Collection members are
separate triples at the same span; repeated original occurrences remain repeated.
Rows and dictionary entries are sorted deterministically, while members retain
their source record order.

The validated Grounded + local form additionally has a sorted zero-based `local`
dictionary of qualified local-entry IDs and `local_mentions` A/C rows
`[number, [start, end, local_index], ...]`. These rows preserve local-only
referent identity without confusing it with a Ground index.

The same span index may carry `surface_refs` and `local_meaning_refs` tables for
word-level references. Each is an A/C row containing
`[local_occurrence_ordinal, start, end, ground_index, occurrence]`. The ordinal
is zero-based in that claim's decoded local-only list. Surface-reference offsets
are relative to the mention text; local-meaning-reference offsets are relative to
the local meaning prose, not to the claim text. `occurrence` remains the original
1-based repeated-word selector.

Before downstream use, run `validate` with the matching authoritative JSON.
The compact audit binds both files to its full-JSON SHA-256 and records file
hashes and counts. Rebuild into a new directory after an authoritative change;
never reuse a dictionary index from another paper/export. The helpers return
readable CLI errors for invalid schemas, indices, spans, targets or stale hashes.

Compact indexes do not reconstruct complete mention objects. Keep reading the full
Ground JSON and local artifact for definition text, calculations, flags, context,
local meaning prose, source-only mentions, collection-group boundaries,
grounded-record local provenance, and other omitted metadata. Existing companion
audits retain evidence, hashes and review details.

In particular, `context.local_referent_ids` and `context.local_binding` are
available in full JSON, not the numeric index. The index preserves each local
occurrence's own entry ID; resolve its canonical study object or collection
members from full mention context. Surface-reference tables retain scientific
component links inside those local-only expressions. Rebuilt dictionary positions
can change when definitions are removed; never reuse old numeric indices.

## Complete delivery

After local integration, Ground integration and numeric export, assemble the
matching files with the standard-library helper:

```text
python scripts/delivery.py export --local-run RUN --ground-json FULL --index-dir INDEX --out-dir NEW_DELIVERY
python scripts/delivery.py validate --directory NEW_DELIVERY
```

The delivery includes combined `local.meanings.compact.json`, expanded
`local.meanings.json` and local audit; `paper.ground.draft.compact.json`,
authoritative `paper.ground.json` and Ground audit; both numeric indexes and their
audit; and `delivery.json` with version, original source/forest hashes and each
delivered file's hash and size. Keep original source/forest and the run's packets
and drafts accessible for recompilation and source review.

Export checks that authoring copies, expanded outputs and indexes belong together.
Validate the delivery before downstream use and rebuild it after changes.
The compact local file is an array of complete per-block draft objects; the
compact Ground draft includes definitions and dispositions. Neither is merely
a numeric reference index. Full compilation requires matching original source,
claims and reviewed drafts. Full JSON remains authoritative for downstream use.

The skill revision is candidate 0.3.2, uninstalled and not frozen. The unchanged
numeric index/audit format retains version `diana-stage03a/0.3.0` for compatibility;
the delivery identifies the skill revision separately as
`diana-stage03a-delivery/0.3.2`. See [release record](release.json).
Existing Stage 03B/04 runs use the frozen 0.3.1 hashes. Rebinding them to revised
Ground data requires an explicit migration and validation; installing a skill or
swapping JSON files does not perform that work.
