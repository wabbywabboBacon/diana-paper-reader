# Local meaning draft contract

Use Python 3.10+ and `scripts/local.py`. The helper requires only the standard
library. The caller supplies all paths; scientific source/forest bytes are bound
by SHA-256. This contract deliberately separates source text, model meanings and
mechanical bookkeeping.

```text
python scripts/local.py prepare --source-json SOURCE --forest-json FOREST --run-dir NEW_RUN
python scripts/local.py validate --run-dir RUN
python scripts/local.py integrate --run-dir RUN
```

Integration writes `RUN/local.meanings.json`: the complete reviewed local meanings,
qualified entry IDs and exact source/claim anchors consumed by the Ground skill.
Integration also writes:
- `RUN/local.meanings.compact.json`: a compact JSON array of complete block drafts,
  sorted by block ID, preserving all draft content.
- `RUN/local.meanings.compact.audit.json`: hashes linking the compact drafts,
  expanded local artifact, individual drafts and original source/forest.

Retain the run manifest, packets and local drafts as the local review trail.
In a [shared runtime](../../../pipeline/README.md) run, the combined
`decisions.json` array is the one editable input. The compiler generates each
`local/BLOCK.json` and both delivered representations from it. In a standalone
native run, `local/BLOCK.json` remains the editable input and the combined compact
file is a generated review/export copy. Neither replaces source text. Rebuild
dependent Ground and index outputs after a local change; never edit a generated
representation and retain its old audit.

The prepared packet has the complete source block, exact claims and boundary
context. Review each selected scientific paragraph, caption and equation. Heading
and bibliography dispositions are recorded in the manifest.

Write `local/BLOCK.json`:

```json
{
  "block_id": "BLOCK",
  "reviewed_atom_ids": ["ATOM"],
  "entries": [
    {
      "id": "R1",
      "label": "short concrete label",
      "kind": "object",
      "meaning": "Precise local meaning; identify the thing, not its findings.",
      "mentions": [["source", "exact expression"], ["ATOM", "exact expression", 1]],
      "context": {},
      "guessed": false
    }
  ],
  "exclusions": [],
  "review_note": "Specific source issues, or an empty string."
}
```

`from` in a mention tuple is `source` or an exact packet atom ID. Without the
optional third value, expand all exact occurrences in that text. With the third
value, select the 1-based occurrence. Case and punctuation are exact.
Validation reports selector counts separately from expanded occurrence counts,
including unnumbered selectors and multiple-match expansions. An omitted number
intentionally means all exact matches; review that these matches share a meaning.
Use explicit numbers for different senses, and check capitalization variants for
omissions. This allows
different senses of the same spelling to be anchored to different occurrences.
Overlapping phrases may represent distinct meaningful referents; do not create
redundant aliases for the same local thing.

Ordinary selectors reject matches adjoining letters or digits. For a reviewed
formula operand whose printed text runs into neighboring symbols, use an explicit
fourth value, for example in `C = maxp(X)I(X; Y) (10)`:

```json
["source", "p(X)", 1, {"start": 7, "end": 11, "reason": "Reviewed input-distribution operand inside the printed maximum."}]
```

Positions are zero-based Unicode character offsets with an exclusive end, in the
selected source block or claim. This form selects exactly one literal match; its
1-based occurrence number counts **all literal substring matches**, including
those adjoining letters/digits. The usual forms count boundary-valid matches.
If mixing the forms assigns one occurrence number to two different positions
within an entry and text, validation fails. Use explicit positions for both.
The compiler requires exact text, matching positions and occurrence number, and
a non-empty review reason; it records these selectors in `reviewed_spans` in the
validation report. Source/claim hashes still bind the run to the original text.
Use this form only after reviewing that operand, never to guess token boundaries
or repair the source. Full mention records keep the existing span format; the
reason remains in the compact draft and validation report. Older compilers need
this workspace extension to read the fourth value.

Check the semantic head as well as literal containment: an owning agent's process
or quantity is not an alias of that agent. Exact case matters. Avoid redundant
article/non-article spans for one occurrence when they add no distinct meaning.

Use sensible kinds: `object`, `role`, `quantity`, `process`, `method`, `concept`,
or `collection`. Kinds aid review; they are not a new scientific ontology.
`context` contains only identity/scope distinctions needed downstream. A genuinely
guessed entry needs `guessed: true` and a specific `reason`. Exclusions use
`{"from":"source","text":"exact expression","reason":"non-scientific role here"}`.

Use concrete labels, paper symbols and experiment/role names in `context` values.
Do not leave naked paragraph-local IDs such as `R2` as unexplained context text;
these free-form values are not typed graph references. Final Ground bindings
provide the formal definition IDs, and the entry ID preserves local provenance.

For a guessed source-only reference, provide `affected_atom_ids` identifying the
claims whose meaning depends on that reference. Direct atom mentions already
identify ownership. An empty list is valid only for a genuinely source-only
mention without atom ownership. Context presence alone does not make every atom
in the paragraph affected.

Every packet atom ID must appear in `reviewed_atom_ids`. If a scientific block
contains no independent noun meaning, record an explicit review reason rather
than manufacture an entry. Preserve original source/atom text; document a
contradiction in `review_note`, with the supported local interpretation.

The integrated intermediate retains local meanings, exact expanded spans, context,
and qualified IDs such as `BLOCK.R1`. The final Ground artifact should retain
minimal mappings rather than duplicate those local definitions.

## Stage 03A handoff

The local integrated JSON is the input to Ground calculation. Ground produces the
authoritative full JSON and audit; a later deterministic compact-export step may
write numeric binding and mention-span indexes. The local artifact remains the
source for local meaning prose, source-only mentions, context and local-entry
provenance when a downstream reader needs information omitted from the indexes.
Do not change local semantic decisions during compact export. Primary review of
every block and its claims is required before acceptance; retain the coverage and
correction record.
