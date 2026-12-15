# Compact Stage 05 reading declarations

In new runs keep `diana_version: 2` and use the [v2 projection rules](GRAMMAR.md).
Select the front with `title_semantic_refs`. The compiler generates the
`semantic_front` shown in the legacy example below except for structural
headings. Keep exact term selections. Any new cross-card semantic connection
requires its reviewed v2 classification.

This is the input to `compile 05`, not a new reader format. Follow the
[Stage 05 skill](../skills/diana-reading-transfer/SKILL.md) for scientific wording,
placement and visual review. All inputs must be matching accepted files:
`source`, `claims`, `local`, `ground`, `semantic`, `links`, `structure`.

The model authors wording and explicit placement decisions. Code copies exact
source text, definitions, scientific frames, values, groups, order and link scopes
from those inputs. It computes IDs, references and output indexes. It never chooses
a new family, merges different findings or derives a scientific claim from a label.

## Declaration

```json
{
  "paper": {"id": "example", "title": "Example paper", "subtitle": "A treatment response example"},
  "cards": {
    "R1": {
      "semantic_front": "Treatment → response ↑",
      "natural": "The treatment increased the measured response.",
      "title_semantic_refs": [["P1", "F1"]],
      "front_terms": [
        {"text": "Treatment", "semantic_refs": [["P1", "N1"]]},
        {"text": "response", "semantic_refs": [["P1", "N2"]]}
      ]
    }
  },
  "details": [
    {"semantic_ref": ["P1", "F1"], "retained_in": "front", "basis": "The front states this same finding."}
  ],
  "block_introductions": {
    "B1": {"text": "The researchers measured the response after treatment.", "card_ids": ["R1"]}
  },
  "overview": ["R1"]
}
```

IDs above are illustrative. Supply `natural` or `natural_ref`, exclusively. A
`natural_ref` such as `{"input":"claims","id":"A086"}` uses the accepted claim's
`natural` verbatim. Use `{"input":"semantic","id":"A086"}` to reuse its accepted
03B `normalized` sentence. The ID must belong to the exact title frame evidence.
Use the reference only after checking the entire card statement and its qualifiers.
The compiler records its origin in `reading-evidence.json.working_titles` and
uses the resolved wording as `title` by default. Supply a nonempty separate title
only when helpful for search/navigation.
`cards` keys are canonical Stage 04 node IDs. Each Stage 04 node has exactly one
main-card or detail placement. Wording must express the paper's actual meaning;
its source wording remains separately accessible. `title_semantic_refs` records
the frames supporting the title. `front_terms` binds exact literal words in
`semantic_front` to already recorded identities; it is not a synonym search.

Each owned frame has one `details` declaration. Use `expression` and optional
`terms` for a displayed detail, or `retained_in: "front"` with a basis when the
same statement is already fully represented in the front. For ownership shared
by multiple Stage 04 nodes, `card_id` explicitly chooses the canonical owner.
Code does not pick the first matching card.

Additional fields:

| Field | Meaning |
|---|---|
| `placements` | Explicitly move a Stage 04 node into structured detail on an existing card: `{node_id,card_id,expression?,terms?,basis}`. Same-block ownership and reviewed order must remain representable. |
| `local_targets` | Map a paper-specific local identity to its canonical card: `{LOCAL_ID:{card_id,target_scope?}}`. |
| `semantic_connection_reviews` | Record `{source:[packet,frame],target:[packet,frame],kind,relation,basis,claim_ids?,link_id?,source_text?,target_text?}` for an existing cross-card 03B connection. `claim_ids` selects evidence-distinct records; without it the review applies to parallel evidence for that same relationship. |
| `internal_endpoints` | Exact source/target frame selections for internal Stage 04 links where needed. An override cannot narrow a multi-frame scope. |
| `rank_review` | Version `1.0.0` supplement for newly exposed semantic links and affected projection decisions; accepted Stage04 review is inherited. See complete ranking below. |

Scientific words open Ground definitions. Useful named experiment, task, dataset
or analysis references may navigate to their reviewed method/card through
`local_targets`; generic local meanings do not need visible links. A genuine
collection phrase can select several recorded identities. Overlapping selectors
do not establish a collection and must not be unioned into one popup.

Every term retains its exact `semantic_refs`, resolved `ground_ids` and
`local_refs`. Optional `visibility: "internal"` preserves identities without a
visible link and counts toward complete identity coverage. It is the only allowed
explicit visibility value; omit it for an ordinary literal word binding. Internal
terms may omit `text` (the output then contains `text: ""`), or supply a string
without requiring its presence in the expression. All identity membership checks
still apply. Ordinary terms require nonempty text present in the owning expression.
Use internal terms for generic local identities and identities without precise
displayed wording. Legacy `binding_role: "components"` remains parseable with its
exact owning-statement selector, but sentence-wide visible fallbacks are deprecated.

Optional `local_note` is a nonempty string containing an explicitly reviewed,
paper-specific explanation alongside Ground. It requires both Ground and local
identities in the term and is preserved verbatim. By default, show Ground once
without a synonymous local restatement; author a note only when it adds a real
distinction. Do not infer notes or equivalence from text similarity. Missing or
unrelated identities still raise diagnostics; no standalone Ground-name inventory
is added.

## Complete ranking

Stage04 supplies complete `structure.rank_review` with version `1.0.0`, every
reviewed node ID in `cards`, and every scientific link classified in `links`.
Stage05 inherits those decisions through the reviewed node-to-card mapping.
Author a top-level `rank_review` supplement only for new cross-card semantic links
or affected projection decisions. Use `link_id` or grouped `link_ids`,
`disposition: "order" | "reference" | "return"`, a source-checked `basis`, and
`source_refs`. Optional `cards` explicitly adds reviewed retained card IDs;
optional `scope_notes` maps owning `block:<id>`/`family:<id>` to concise notes.
Do not repeat unchanged upstream reviews or author numeric ranks.

The compiler derives missing `logical_order` constraints from reviewed order
links and emits complete versioned `rank_review` plus `rank_accounting` for the
retained cards. It checks exact prerequisite paths, owning-level ranks, deliberate
peers and family/block projection. Missing classification/accounting fails.
References and returns do not impose precedence. Parent cards remain containers;
a mixed reviewed family can use null arrangement while its exact dependencies
order the relevant children. Conflicting independence or a collapsed projection
conflict requires an affected declaration correction, not invented scientific links.
Original node/frame/link endpoints, internal order and projection evidence remain
available. Older reading files remain readable without these additive fields.

## Focused runs

Use the [shared workflow](WORKFLOW.md) for selection and run commands. The runtime
provides `run_scope`; do not author it from the resulting output. Stage05 checks
the same declared selection as Stage04 and accounts for all claims in every
selected paragraph at normal depth. Preserve neighboring claims in saved
cards/details even when they lie outside the requested claim's visible focus.
Full Stage01 source remains available for lookup. Methods runs may end at reviewed
Stage04 `method_output` boundaries; results and claim runs retain their necessary
producing work and supporting chains. Normal full-paper rules remain unchanged.

## Preserved structure

Reviewed group children and arrangements retain their actual order and scope.
Explicit noun/literal children remain children; they do not become inherited
settings. Only recorded shared settings are inherited. Frame settings, values,
modifiers and children remain attached to their owning semantic record.
Calculation operands carry their resolved labels, values and units in the exact
authored order, including repeated operands.

Local logic may also connect nouns or literals. These operand relations appear
inside the details reached through their exact argument, modifier, setting or
component occurrences. Collection members keep their own bindings; membership
does not create a scientific arrow between cards. Mixed frame/operand relations
attach to their explicit frame. The export retains direction, original relation,
endpoint payloads and claim evidence, with an `operand_semantic_connections`
placement ledger. Missing endpoints or relations with no actual reading placement
raise errors. Cycles retain their closing relation without recursive expansion.

Stage 04 links retain the original link and precise endpoint placement in the
export. Several evidence records for the same displayed relationship remain
distinct records. A cross-card local semantic connection must either map to an
exact corresponding Stage 04 edge or be explicitly reviewed for visible transfer.
Reversing its direction or widening/narrowing its scope fails validation.
An internal multi-frame endpoint gets an exact scoped detail. Internal symmetric
or undirected relationships require separate cards because the unchanged detail
renderer draws directed arrows only.

The resulting `paper.reading.json` uses the existing reader contract. The companion
`reading-evidence.json` records canonical placements, original references and
transfer decisions for inspection. `reader.html` preloads that JSON into a copy
of the generic reader. It does not edit the shared app or the upstream inputs.

Review the authored wording/placement and generated diagnostics, then complete the schema, ranked scopes,
structure/overview sidecar and rendered review described in [README.md](README.md).
Keep the current skill's soft count reviews and source-led primary checks; a
compiler pass cannot certify readability or scientific completeness.

## Reviewed display coverage

The optional `display_coverage` array suppresses redundant detail presentation
within one owning card. All raw rows, groups, scientific links and payloads remain
in the reading JSON. The reader projects their visible endpoints onto the retained
statement. No wording-based deduplication establishes scientific equivalence.

```json
{
  "card_id": "R1",
  "hidden_id": "exact-generated-row-or-group-id",
  "target_id": "front",
  "kind": "parent_statement",
  "basis": "The visible front includes this complete value and condition.",
  "hidden_sha256": "hash-from-display-inventory",
  "target_sha256": "hash-from-display-inventory"
}
```

`reading-evidence.json.display_inventory` supplies each generated unit's ID,
parent, kind, label and hash. Inspect the relevant card's inventory, author the
coverage decision, and rebuild. `same_fact` targets another retained row/group or
the front; `parent_statement` requires an enclosing unit or front. Selection covers
the whole chosen unit and its descendants. For partial repetition, select only
the fully covered subunit or retain/reword the additional information normally.
Distinct supporting findings are not redundant merely because their parent
summarizes them. Retain definition access on the surviving meaningful words.

Both hashes bind the reviewed complete content, including qualifiers and nested
details. Unknown/cross-card IDs, stale hashes, self-targets, hidden targets,
overlapping hidden subtrees and alias cycles are rejected. Coverage belongs to
this card's reading context; independent cards retain their own complete context.
Hashes are the pipeline's canonical JSON digest (`common.digest`). Recheck only
affected decisions after changes; never update a stale hash without reviewing.

## Ground reading supplement

After identities and bindings are accepted, optional `ground_reading` maps Ground
IDs to `{ground_sha256, explanation?, example?}`. The hash covers the full accepted
Ground record. Explain only concepts needing additional help; keep the definition
itself plain and sufficient. Examples are short illustrations, explicitly labeled
by the reader. They are not reported observations from the paper.

The supplement is authored for reading, copied only to the reading map's
`grounds[].reading_help`, and recorded in reading evidence. It never modifies
Ground/local artifacts or feeds embedding, adjudication or binding. Unknown IDs,
stale hashes, empty help and attempts to override definition/identity fields fail.
One compact group-level authoring/review pass is sufficient; no per-noun task.

## Equation stories

Optional `equation_stories` are reading-only explanations, separate from Ground
identity, semantic calculations and scientific links. One story can serve several
equations and repeated uses of the same calculation. Author once in Stage 05,
after the scientific meaning is settled:

```json
{
  "id": "paired-activity",
  "title": "Combine regions into larger groups",
  "purpose": "Compare activity at different group sizes to see whether similar patterns remain as we zoom out.",
  "steps": [{
    "id": "sum",
    "semantic_refs": [["packet-id", "frame-or-noun-id"]],
    "source_ref": "equation-source-block",
    "source_sha256": "digest-of-the-full-source-block",
    "inputs": "Each region is labelled 0 or 1 at each moment: inactive or active under the paper's definition.",
    "operation": "Choose the pair whose activity changes together most closely, then add their two values.",
    "output_meaning": "The new value counts how many of the two regions are active: 0 means neither, 1 means one, and 2 means both.",
    "symbols": [{"symbol": "σ", "meaning": "Activity value; the subscripts identify the region or group."}]
  }]
}
```

IDs in this shape are illustrative. Place story objects in the declaration's
`equation_stories` array. Story IDs are unique; step IDs are unique within a story;
steps retain declared calculation order. `title`, `purpose`, `inputs`, `operation`
and `output_meaning` are nonempty plain text. `symbols` lists `{symbol,meaning}`
with optional existing `ground_id`; an optional `example` is labelled as an
illustration. Primary review checks the explanation and its scientific purpose.

`source_sha256` is `common.digest(source_block)`, covering the full accepted source
record. For a source block of kind `equation`, omission of `span` copies its full
text exactly. For an equation embedded in other text, supply `span:[start,end]`:
zero-based Unicode code-point offsets, end exclusive. The compiler extracts the
exact substring. Do not author a replacement `expression`; stale hashes, missing
identities and invalid spans fail. Never derive an unreported equation from prose.

The compiler emits the registry with each step's exact `expression` and attaches
`equation_refs:[{story_id,step_id}]` to matching fronts, detail rows or calculation
groups. Every story step needs an actual semantic placement. Evidence retains the
authored supplement and placements. Attachments follow display-coverage hashing,
so existing reviewed coverage hashes remain valid; the reader transfers access
from a hidden unit to its explicitly retained owner. Original scientific payloads
and source data remain unchanged. Old maps without stories remain readable.

The app opens a separate Equation sidebar, keeps Ground terms independently
clickable, and targets the selected step of a shared story. Formula statements are
preserved verbatim, including Unicode or textual notation. The portable validator
checks expression equality against exported source text and spans; full-source
record hashes are checked by the compiler against its accepted inputs.

Optional story-step `display_math` supplies separate reviewed typesetting:
`{latex,placement:"inline"|"detail",review:{status:"accepted",source_sha256,
expression_sha256,note}}`. `source_sha256` equals the step's full-source-record
digest; `expression_sha256` is SHA-256 of the exact extracted expression's UTF-8
bytes. `latex` and the source-equivalence review `note` are nonempty strings.
The compiler checks the hashes; the primary checks mathematical equivalence.
Short expressions may use `inline`; long expressions use `detail` with a short
semantic front. Typesetting never replaces `expression`, its provenance or the
story. Retain readable source text when markup cannot render.

## Detail presentation

Named, indented groups show containment. Only `sequence` groups receive numbered
steps; numbering does not infer order for independent siblings. `simultaneous`
and `either` keep their existing meanings. Selecting a detail highlights its direct
connections, projected through reviewed coverage and collapsed ancestors. Clicking
elsewhere clears selection. Arrows have a separate gutter outside bullets/text;
the full relationships, direction and evidence remain in the map.

## Review scope

Use the prepared `agent/index.json`, section inventories and `agent/paper-graph.json`
to find exact statements, placements, links and source. Retrieve underlying records
when inspecting scope or evidence.

Review all new wording, changed ownership/grouping and explicit coverage decisions
against accepted semantics, resolving discrepancies against source. Exact unchanged
copied details receive deterministic preservation checks; do not read the whole
expanded JSON again merely to attest that copying occurred. Review exact sentence
reuse against the card's full claim. Keep all-scope script audits and record actual
review coverage plus exceptions/corrections in the existing ledger.

Run from `current/` for the Stage 05 skill's selected rendered views:

```text
node skills/diana-reading-transfer/scripts/reader/review-paper.cjs --reader READER.html --data PAPER.reading.json --output NEW_DIRECTORY
```

The script uses installed Edge, captures Overview, nonempty parts and one Focus
with available Details opened, and saves a report. `--focus CARD_ID` selects an
exact card for the representative view. `--playwright PATH` and `--edge PATH`
can supply local installations. Inspect the captures and check one representative
formula against its source in Focus when present. The report records browser
results and identifies a candidate expression when found.
