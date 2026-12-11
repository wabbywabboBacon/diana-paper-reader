# Ground authoring and compilation (v2)

`ground.py embed` is unchanged. `integrate` compiles reviewed declarations against the original local meanings, source JSON and claim forest. It verifies both original file hashes and every bound mention span.

For formula operands adjoining letters/digits, the local compiler may record an
explicit `reviewed_spans` exception in its validation report (see the
[local selector contract](../../diana-local-meaning/references/local-contract.md)).
Ground accepts it only for the same entry, source block/claim, literal text,
positions and occurrence, with a review reason and unchanged source/forest hashes.
It independently checks the literal occurrence number. Ordinary spans still
require alphanumeric boundaries. The resulting Ground/index formats are unchanged.

Author and polish the declarations by candidate group, with the group's resolved
local meanings and necessary source context available together. Reuse accepted
definitions across local entries; do not schedule a separate polish for each
noun. Group review preserves distinct referents/calculations and still gives
every local entry an explicit disposition. Numeric export happens afterward.

```text
python scripts/ground.py integrate --local-json LOCAL --draft-json DRAFT --out-json NEW_OUTPUT
```

A draft has this shape:

```json
{
  "ground": [
    {
      "id": "G_measure",
      "name": "Paper-specific measure",
      "definition": "A value derived from task-specific responses.",
      "definition_refs": [
        {"text": "task-specific responses", "ground_id": "G_responses"}
      ],
      "local_ids": ["BLOCK.R1"],
      "definition_basis": "paper",
      "evidence_local_ids": ["BLOCK.R1"],
      "evidence_blocks": ["BLOCK"],
      "external_sources": [],
      "calculation": null
    }
  ],
  "bindings": {},
  "local_only": {
    "BLOCK.R2": {"category": "ordinary"},
    "BLOCK.R3": {
      "category": "reference",
      "meaning": "The responses in the task-specific measure.",
      "meaning_refs": [{"text": "task-specific measure", "ground_id": "G_measure"}]
    }
  },
  "exclusions": {},
  "mention_bindings": [],
  "atom_flags": {}
}
```

Every qualified local entry must receive exactly one disposition: membership in a Ground `local_ids` list or an explicit `bindings` mapping, `local_only`, or `exclusions`. Exclusions require a nonempty reason and omit that entry's mentions; use them only for source provenance that is outside the reading object. `local_only` preserves source and atom mentions with `binding: "local_only"` and `ground_ids: []`. Its `category` is `ordinary`, `compositional`, or `reference`. Supply a short `meaning` only when needed to resolve a paper-specific reference or composition; `meaning_refs` link exact words in that meaning to Ground. `local_meaning` and compiled `local_meaning_refs` appear on that entry's final mentions only when supplied. Original guessed status, reason, affected atom IDs, flags, context, and spans remain visible. A suppression action is not, by itself, a perspective Ground.

Every `definition_refs` and `meaning_refs` item selects literal text in its own `definition` or local `meaning`. It needs `text` and an existing `ground_id`; optional `occurrence` is a positive 1-based match index. Matching is case-sensitive, requires alphanumeric boundaries, and rejects ambiguous repeated text unless `occurrence` is supplied. The compiler emits `text`, `ground_id`, `occurrence`, `start`, and `end`. Bare Ground ID strings in these arrays are invalid. `calculation` may contain fields ending `_ground`; those fields validate known Ground targets without claiming a literal text span. Unknown calculation details stay JSON `null`. Structured calculation relationships
are deferred to 03B; 03A definitions must still retain identifying operations and
essential explicit formulas with exact grouping. Null calculation fields alone
are not a validation failure.

A `bindings` entry can override default Ground membership or map a collection. It specifies `ground_ids`, `binding` (`single` or `collection`), optional `resolution` (`confirmed` or `guessed`), and a reason for a guessed resolution. Optional `affected_atom_ids` limits the atoms flagged by a new guess. Original local guesses remain guessed. Disposition collisions and unknown IDs are errors.

Optional `mention_bindings` select an expanded mention by `entry_id`, `from`, exact `text`, and optional 1-based `occurrence`. They provide `ground_ids`, `binding`, and optional `context`. Without `occurrence`, all matching mentions are changed. Overlapping selectors and selectors that match nothing are errors. A local-only baseline can assign a specific atom mention to Ground with `binding: "single"` or `"collection"`; that mention loses its inherited local meaning fields. A Ground baseline can assign a specific mention to `binding: "local_only"` with `ground_ids: []`, a required `category`, and optional `meaning` and `meaning_refs`. This handles a source phrase and claim phrase that have different paper-specific roles while preserving their shared frozen local entry. Original resolution, guess reason, atom anchors and exact spans remain intact.

A `local_only` mention override can also declare `surface_refs` without adding explanatory prose. These use the same exact-text selectors, but match words inside that selected mention's original `text`; compiled `start` and `end` are relative to that text. For example, a local-only mention of `"suppression of egocentric perspective taking"` may link `"egocentric perspective taking"` to its Ground while leaving the whole suppression action local-only. `surface_refs` require `binding: "local_only"`; a later Ground binding clears local-only fields. Every component link is explicitly authored and validated against a known Ground ID.

For paper-specific identities, the existing mention `context` object can retain
`local_referent_ids` (nonempty distinct qualified local-entry IDs) and
`local_binding` (`single` or `collection`). Choose a reviewed canonical local
entry for each actual study object; repeated aliases point to that entry, and a
collection retains its exact members. `single` requires one referent. The
compiler validates these IDs against the supplied local artifact. These fields
describe the local object, not an additional Ground binding. They do not assign
every member to every component word. The original mention's own `entry_id`,
offsets, resolution and flags remain unchanged.

Local-only whole expressions may still have exact scientific `surface_refs`
and definition links in their local meaning. For `sham with oxytocin`, the
condition's referent stays local while `sham` and `oxytocin` link separately.
Plain “Experiment 1” does not acquire a scientific Ground merely to retain a
cross-paragraph identity.

The final JSON has exactly `format`, `ground`, `mentions`, and `atom_flags`. Each Ground object has `id`, `name`, `definition`, compiled `definition_refs`, and optional source-supported `calculation`. Evidence, local memberships, basis, external sources, hashes, paths, review details, exclusions, dependency cycles and source issues go into `<output-stem>.audit.json`. Integration also emits `<output-stem>.draft.compact.json`, a compact complete
copy of the accepted declaration. The audit records its hash and the authoritative
output hash alongside the input local/draft hashes. All three output paths must
be new. The original local artifact and embedding candidates remain separate audit inputs. Scientific definitions and dispositions must be authored by review, not inferred by the compiler or embedding similarity.

## Stage 03A compact handoff

After the full Ground JSON and its audit pass, run the deterministic standard-library
post-processor described in
[compact-contract.md](compact-contract.md). It does not recalculate meanings or
change `paper.ground.json`. It writes numeric binding and mention-span indexes
to the supplied new export directory. Downstream skills should use the compact indexes
for lookup and exact occurrence navigation, then read the full JSON whenever they
need definitions, calculations, flags, context, local meaning prose, source-only
mentions, collection grouping, grounded-record provenance, or other metadata not
represented by the indexes.
