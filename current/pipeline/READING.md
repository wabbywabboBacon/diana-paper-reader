# Stage 05 reading declarations

Use the [Stage 05 skill](../skills/diana-reading-transfer/SKILL.md) for decisions
and [runtime](README.md) for commands. Start with the prepared
`diana.pipeline.05.draft` and matching accepted `source`, `claims`, `local`,
`ground`, `semantic`, `links` and `structure`. Keep both v2 markers.

## Declaration

This example uses the [synthetic measurement](AUTHORING.md#synthetic-examples).
Those input fragments omit source page metadata required by the reader. For a
local compiler example only, give each synthetic source block `"pages": [1]`
before compiling 03B. Use exact accepted pages in a paper run.

```json
{
  "format": "diana.pipeline.05.draft",
  "version": "0.1.0",
  "diana_version": 2,
  "statement_grammar": 2,
  "paper": {"id": "example", "title": "Sample measurement", "subtitle": "A synthetic example"},
  "cards": {
    "measure": {
      "title_semantic_refs": [["S01.P001", "F_measure"]],
      "front_terms": [{"visibility": "internal", "semantic_refs": [["S01.P001", "N_sample"]]}],
      "natural_ref": {"input": "claims", "id": "A001"}
    },
    "value": {
      "title_semantic_refs": [["S02.P001", "F_value"]],
      "front_terms": [{"visibility": "internal", "semantic_refs": [["S02.P001", "N_sample"]]}],
      "natural": "The sample measured 2 units."
    }
  },
  "details": [],
  "block_introductions": {
    "sample_measurement": {"text": "The researchers measured the sample.", "card_ids": ["measure"]},
    "sample_result": {"text": "The measurement yielded 2 units.", "card_ids": ["value"]}
  },
  "overview": ["measure", "value"]
}
```

### Front, reverse and introduction

Key `cards` by canonical 04 node ID. Account for every node once as a main or
child card, or through `placements` below. Each card requires ordered
`title_semantic_refs` and `front_terms` (empty when no identities need binding).
A claim-free organizational group may use empty title refs and a heading in
`semantic_front`. For substantive cards the compiler generates `semantic_front`
from the selected frames. Bind literal words in that generated text.

Choose the main action, finding, question or prediction at the card's level.
Keep actor, action and object clear. Preserve experiment and condition
distinctions even when a child opens alone. Each substantive front has one
statement type. Related rows of that type can share a front. Separate findings
from interpretations using their actual evidence links. Keep negation, question
marks, direction, uncertainty and significance on the right relation. Follow the
[v2 projection rules](GRAMMAR.md) for shared conditions, two visible levels of
grouped operands, readable labels for deeper expressions and full trees in
Details. A reviewed replacement front requires `v2` and `v2_basis`. Check its
operation, exact scope, values and qualifications. Inspect an existing reference
target before relying on it to convey a repeated statement.

Supply exactly one of `natural` or `natural_ref`. Reuse a claim's verbatim
`natural` with `{"input":"claims","id":"A001"}` or its accepted 03B
`normalized` with `{"input":"semantic","id":"A001"}`. Check that the sentence
expresses the whole claim with its scope and belongs to the title frame
evidence. Write a fresh, short natural reverse for changed scope, combinations
or awkward wording. Preserve hypothesis and interpretation status and the
distinction between association and causation. The compiler records reuse in
`reading-evidence.json.working_titles` and defaults `title` to this reverse.
Add a separate title only for a useful search or accessibility distinction.
Original quotations remain in Source.

For every block write one or two short introductory sentences naming the actual
actors, tasks, questions or findings. Bind them to supporting `card_ids` so code
can recover source references. A supporting card outside the block creates no
membership or link. The introduction also appears in partial Focus views. A
statement of purpose needs evidence and must preserve the status of the claim.

Stage 04 may give a node a source-bound `motivation` question. Stage 05
inherits it on the projected owner. If the introduction already answers the
same purpose, use the question there verbatim so the compiler suppresses the
extra line. Keep distinct directions on distinct branch entrances.

### Single-paper Ground access

Use existing term selectors for context-dependent meanings. Optional
`ground_aliases` maps a Ground ID to a list of reviewed, paper-wide spellings,
for example `{"Ghopf":["Hopf models"]}`. Script matching uses whole phrases
and ignores case. Conflicting names, short symbols and local senses need
explicit bindings. Check uncovered scientific phrases while reading the
front and Details. Every repetition stays clickable. Only the first visible
occurrence in a card needs the ordinary underline.

From the bundle root, after 03A tree validation and 05 acceptance, run
`python -B -m pipeline.reading_ground ACCEPTED/paper.reading.json OUT/ground-tree DELIVERY/paper.reading.json`.
Choose a fresh delivery path. This checks source and Ground hashes, sidecar
bindings, IDs and definitions. It adds the two indexes and English reading
content to the portable copy. Keep the accepted map and the sidecar unchanged.
Use the delivery copy for standalone HTML export and rendered checks.
Earlier maps without a sidecar still open.

Focus follows upstream Process chains at exact endpoints. Eligible direct
Supports, Challenges, Explains and Motivates neighbors stop after one step.
Only then does the reader fold context into visible families. Reading order,
scope filters and recorded return links stay intact.

### Inherited frames and exceptions

Code carries forward the 03B statements, groups, order, values, settings,
calculations, bindings and links. `details` defaults to `[]`. Omit a frame
when it has one owner and needs no new selectors. The compiler generates its
v2 `expression` from the accepted statement. It can retain an identical frame
on its owning front when its exact bindings are covered there. Additional
measurements and links remain available. A revised front, custom detail plan
or explicit display coverage requires its own coverage decisions.

Add one `details` record per exception. Use `semantic_ref: [packet_id, frame_id]`
and add the relevant fields below.

- `card_id` chooses the exact 04 owner if several nodes cite this frame.
- `terms` supplies missing Ground/local selectors, including internal bindings.
  Use exact argument references and the words of the generated frame.
- `retained_in: "front"` with `basis` records reviewed full coverage by the
  owning front. Preserve every identity and any distinct information below it.

### Placement and link fields

| Field | Meaning |
|---|---|
| `placements` | Explicitly move a Stage 04 node into structured detail on an existing card: `{node_id,card_id,expression?,terms?,basis}`. Keep the same block and reviewed order. Only a single owned frame can supply this placement without an explicit expression. Placement terms require an expression. |
| `local_targets` | Map a paper-specific local identity to its canonical card: `{LOCAL_ID:{card_id,target_scope?}}`. |
| `semantic_connection_reviews` | Record `{source:[packet,frame],target:[packet,frame],kind,relation,basis,claim_ids?,link_id?,v2?,source_text?,target_text?}` for an existing cross-card 03B connection. `claim_ids` selects evidence-distinct records; without it the review applies to parallel evidence for that same relationship. |
| `internal_endpoints` | Exact source/target frame selections for internal Stage 04 links where needed. An override cannot narrow a multi-frame scope. |
| `rank_review` | Version `1.0.0` supplement for newly exposed semantic links and affected projection decisions; accepted Stage04 review is inherited. See complete ranking below. |

### Bindings

Scientific words open Ground definitions. Use a meaningful literal phrase or
recorded acronym, even when the paper uses a different name from Ground. Keep
the 03A occurrence fixed. Never infer a global synonym or append canonical
names to provide access. Preserve unmatched information in ordinary details.
Useful named experiment, task, dataset
or analysis references may navigate to their reviewed method/card through
`local_targets`. Mark a broader procedure as a related reference. Generic local
meanings do not need visible links. A genuine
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
displayed wording. Avoid sentence-wide selectors. After normalization check
changed and overlapping selectors on the visible words. A valid identity in
the export does not guarantee a reader can open it.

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
available.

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
distinct records. For a cross-card 03B frame connection use `semantic_connection_reviews` to
identify its exact 04 counterpart by `link_id` or classify the visible link
with the [v2 link grammar](GRAMMAR.md) and supplement rank review. A frame
modifier defaults to a modifier reference. Keep the original direction and
scope. Preserve argument, relationship-reference and logic links.
An internal multi-frame endpoint gets an exact scoped detail. Internal symmetric
or undirected relationships require separate cards because the unchanged detail
renderer draws directed arrows only.

Keep packet-qualified endpoints, evidence and precise applicability for each
relationship, including distinct meanings between the same pair. A projected
family link leads to its actual child endpoints. Never copy a sibling's method
or settings to another child. Preserve nested and nonadjacent cross-frame links
at the smallest containing group without reordering children. If ownership
is ambiguous, resolve it from evidence.

## One-home review

For each visible child, identify what a reader learns beyond its parent and
peers. Keep the added step, parameter, evidence, result or qualification in the
same semantic grammar. Move a shared heading or condition to the common level.
When a source group feeds several cards, the source heading describes the whole
group. Check that it still describes each projected subset. Never turn another
child's topic into this card's detail. Use short purpose labels only where useful.

* Entire fact on the front → reuse exact automatic retention or declare
  `retained_in: "front"` with the reason for a reviewed paraphrase.
  `retained_front_refs` lets the reader skip the repeated statement while
  keeping new measurements and links.
  Automatic coverage leaves steps, alternatives and simultaneous actions in
  their original positions. It also keeps earlier work, gaps and goals visible
  when their attribution depends on a detail heading. A reviewed exception
  must preserve that information.
* Duplicate details in one card → use reviewed `display_coverage` below.
  Preserve independent qualifiers, conditions and additional evidence.
* Duplicate across cards → consolidate at Stage 04 or use the reviewed placement
  mechanism for the same scientific unit. Preserve sources and link to the owner.
  Different findings can share words or values. Keep their distinguishing scope.

For example, a front stating that activity recordings are unavailable already
covers “no direct activity measurements”. A useful detail explains how researchers
would normally use recordings to constrain a model. If there is no new information,
omit the display unit. Preserve its underlying provenance.

## Detail reading

Use existing groups by default. Give a group one short heading explaining its
role under the visible claim. Preserve earlier work, assumptions, predictions
and interpretations as such. A single row can still require a heading. A number
under an unambiguous comparison often needs none. Keep exact r and p values in
Details even when significance is on the front. Reuse the existing authoring
review. Scripts flag exact repeats and possible partial repeats of definitions
or fronts, without deleting either side. Resolve changed or uncertain cases in
context. A repeated p-value on unrelated cards is not evidence of duplication.

Apply this to every child and root. When no details add meaning, omit the panel.
Never hard-code step numbers. Keep the original sequence even when only one
step remains visible. A shared heading appears once. For instance, “One point
represents one animal” needs the Figure key and plot identifier if its parent
does not identify the plot.

Use **Definition, Supporting evidence, Measurement, Calculation, Conditions,
Explanation, Limitation, Method, Statistics** by default. For a distinct role,
use Earlier work, Research gap, Research goal, Assumption, Prediction,
Interpretation, Figure key, Table key, Data source or Code availability.
Other precise headings and self-explanatory rows can pass with a reviewed
exception. A test name or subset alone tells the reader where a result comes
from and leaves its purpose unclear. Keep that information below the role.

The compiler fills clear purposes from structured evidence, such as a prior
evidence tag, a definition, a method, calculation operands or an unambiguous
statistic and p-value pair. When direct siblings have the same clear purpose,
use their existing group to show it once and retain its scope, such as a plot
identifier. A finding alone cannot establish the group's purpose.
Resolve ambiguous roles or scope changes while writing the card. Preserve prior
work as Background and mark the transition to current findings once.

Two optional fields are keyed by card ID.

* `detail_headings` maps existing raw group IDs to local heading strings.
  A reviewed heading takes precedence over the automatic choice. Retain the
  original group and sequence.
* For a card needing a different grouping, `detail_plans` supplies the complete
  reviewed display for that card. The compiler stores it as `card.detail_plan`
  alongside the unmodified details. Do not combine a plan with `detail_headings`
  or `display_coverage` on that card. Keep ordinary
  ordered steps, nested operands, branching choices and shared settings in
  their original groups. Use `display_coverage` for simple duplication.

```json
{
  "detail_plans": {
    "R1": {
      "onFront": [["P1","F1"]],
      "groups": [{
        "title": "Statistics",
        "scope": "Unadjusted · 196 networks",
        "rows": [
          {"type":"finding","a":"Pearson r","op":"equals","b":"0.53","refs":[["P1","F2"]]},
          {"type":"finding","a":"p","op":"lt","b":"0.001","refs":[["P1","F2"]]}
        ]
      }]
    }
  }
}
```

The example uses illustrative IDs. The union of `onFront` and row `refs` must
equal the card's detail frame inventory. Include any prior front retentions
in `onFront`. Front retention requires an actual front reference. Use
`groups: []` for a fully covered card and avoid empty individual groups.
A group can give a shared `scope` under its title. Use separate
adjacent groups with the same purpose and distinct scopes for parallel tests.
The reader shows the common heading once. Row-specific conditions stay on
their rows. Stage 05 derives order from original sibling groups and exact
block/frame references. When every displayed row maps to a distinct step,
the compiler orders the rows and inherits sequence, either or simultaneous
(display code `both`). The reader numbers sequences automatically. Leave
`arrangement` out for inherited order. Supply it only for reviewed regroupings
whose order spans separate source groups. It requires at least two rows and
cannot combine with parallel or supported. Merged or split steps never create
extra ranks. Conflicting orders stop export. Use ordinary groups
for deeper nesting. Rows use the paper's v2 vocabulary
and text operands. Optional `links` maps literal phrases to Ground IDs.
Preserve distinct measurements, conditions, source scope and useful term links.
Coverage by ID alone cannot verify meaning. If one frame supplies multiple
rows, put its link destination first. Cross-card previews use the original
records. Unchanged cards need no custom plan.

Set `supported: true` on a group only when each later row has an explicit
support link to the first. The reader shows “Supported by” once. Optional
`parallel: true` lets peer findings share an identical relation, object and
qualifications. Keep distinct source rows and leave them separate when they
have different outcomes, contexts, or additional links to inspect. The
compiler records per-card input digests in `reading-evidence.json.detail_inputs`.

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

For a combined fact covered by multiple visible units, use `same_fact` with
one primary `target_id` for navigation and add `covered_by` entries shaped
like `{"id":"other-visible-unit","sha256":"inventory-digest"}`. The combined
targets must preserve every Ground and local identity. Keep all targets visible.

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

Consider every source equation and recorded calculation. Explain unfamiliar
calculations for readers outside the field. Only ordinary counts and totals,
arithmetic, proportions and percentages, arithmetic means and simple unit
conversions can be exempt, and only when the quantities and result also have
clear everyday meanings. Even simple addition of unfamiliar quantities needs
an explanation. If no equation is supplied, explain the reported procedure
in ordinary details. Never invent an equation.

Use `equation_stories` for reading help after meaning is settled. Keep concept
definitions in Ground. Explain the mathematical purpose, inputs, operation and
meaning of the output in ordinary words. Attribute a purpose to the authors only
when supported. Reuse one ordered story for a calculation with multiple equations
and repeated uses. Retain source expressions, semantic attachments and symbol
meanings. Review new prose and attachment in the ordinary wording review. The
example illustrates one step of a coarse-graining procedure.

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

## Review scope

Start from `agent/index.json`, section inventories and `agent/paper-graph.json`.
Open the exact source and semantic records for decisions under review. Check
new and changed fronts, reverses, separate titles, introductions, combinations,
ownership, group purpose, bindings and coverage. Verify that a reused sentence
fits the entire claim. For broad caption or detail attachments, record retained
owners and removed duplicate displays. Resolve conflicting Ground identities,
ambiguous coverage and other flags against source in this review. Keep uncertain
rows visible and report the outstanding decision.

Reuse verified unchanged information when identity, owner, grouping, bindings,
values, qualifiers and connections survive exactly. Numbering and layout alone
need no scientific review. Run deterministic rebuild, source and reference
checks, claim and frame coverage, grammar, schema, graph projection, all-scope
ranked audits and the [structure audit with its final review sidecar](../skills/diana-reading-transfer/references/structure-review.md#deterministic-audit-and-primary-review).
Use the original detail IDs from `reading-evidence.json.placements` for sidecar
placements. Assess the **visible** groups in `detail_coverage` across all cards.
Record actual coverage, corrections and exceptions in the existing review evidence.

With an unchanged reader inspect **Overview and one complex Focus** with Details
open. Run from `current/` using Playwright and installed Edge.

```text
node skills/diana-reading-transfer/scripts/reader/review-paper.cjs --data PAPER.reading.json --output NEW_DIRECTORY
```

The script uses the shared reader by default. Inspect captures and interactions
for readability, term and detail access, overlap and connection routes. Include
a representative equation when available, comparing the displayed formula with
its source. Use `--focus CARD_ID` to choose a better example if needed. If no
card has visible details, record that limitation. Recheck affected views for
concrete problems. Optional `--sections` includes nonempty part views.
`--reader HTML`, `--playwright PATH` and `--edge PATH` select local resources.
Reader changes warrant broader regression checks of affected features. See the
[reader contract](../skills/diana-reading-transfer/references/reading-contract.md)
for maintenance and compatibility.

## Delivery

Deliver one `paper.reading.json` per paper for the shared offline reader. Keep
`reading-evidence.json`, reviews, hashes, audits and rendered evidence separately.
The reader needs no review sidecar. To package an optional preloaded copy from
the same data, run from `current/` with a new output path.

```text
python -B pipeline/diana.py export-html --data PAPER.reading.json --output NEW.html
```
