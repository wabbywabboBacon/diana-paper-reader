# Reader contract v0.1

Use this reference for exported fields, reader maintenance and compatibility.
For paper authoring use the [reading declaration](../../../pipeline/READING.md)
and [placement review](structure-review.md). Keep the review sidecar and
transfer evidence separate from the one reading JSON. Only a requested
standalone copy needs preloading.

## Exported fields

This app consumes `diana.reading-map` version `0.1.0`. It does not infer scientific
relationships. Skill05 exports one JSON with these fields:

- Current maps carry `diana_version: 2` and `statement_grammar: 2`, the approved
  `verbs`, and [v2 statements and link types](../../../pipeline/GRAMMAR.md).
  Legacy maps remain readable. Keep historical inputs unchanged.
- `paper`: `{id, title, subtitle}`.
- `cards`: array of `{id, title, semantic_front, natural, part, role, children, arrangement,
  claim_ids, source_refs, semantic_refs, details, ground_ids, local_refs, issues}`.
  `semantic_front` is generated compact notation or an organizational heading.
  `natural` gives the reviewed reverse.
  Optional `semantic_expression` and `badge` reuse the existing reader shapes.
  `front_terms` supplies literal text selectors with `ground_ids`, `local_refs`
  and exact `semantic_refs` (legacy singular `ground_id`/`local_ref` remain reader
  inputs). Optional `visibility: "internal"` retains those identities without
  a word link; omitted text becomes `""` during compilation. No other explicit
  visibility value is allowed. Optional nonempty `local_note` is a reviewed
  paper-specific distinction requiring both Ground and local identities; preserve
  it verbatim. The viewer never identifies scientific terms by guessing.
  `details` is an array of original-style reading groups: `{id,label,arrangement,
  rows,children,shared_settings}`. Rows have `expression`, optional `ground_ids`,
  `local_refs`, `reading_groups`, `semantic_refs`. A local ref is `{id,label,target}`,
  with target a known card ID or null if unresolved; never a Ground ID. Optional
  `meaning` preserves the particular local instance, and `target_scope` marks a
  broader related procedure so it is not mistaken for an exact identity alias.
  `detail_semantic_refs` and original `details` survive display projection.
  `retained_front_refs`, `display_coverage`, `detail_headings` and `detail_plan`
  carry presentation decisions where applicable. A plan replaces the display
  of the card's groups. It cannot coexist with heading or coverage overrides.
- `links`: array of `{id,source,target,kind,relation,direction,claim_ids,source_refs,
  ...evidence}`; source/target are exact card IDs. Preserve evidence fields.
- `view_blocks`: optional array of `{id,label,purpose?,part,order?,roots,members,introduction?}` authored logical
  view containers. Each block has one `part`, IDs are distinct, `roots` are
  representative canonical card IDs included in `members`, and each card occurs in at most one static
  block (exactly one when ranked navigation is enabled). Focus intersects selected
  cards with these same blocks across parts; this does not alter scientific
  containment. The app computes block geometry, sizes,
  boundaries and routes.
  Optional `introduction: {text,card_ids,source_refs}` contains one or two reviewed
  sentences explaining actual participants/tasks, questions or findings. Supporting
  card IDs may lie outside the block; this does not create graph links. Source refs
  must resolve to unchanged passages. The same introduction accompanies partial
  Focus selections. The app wraps it beneath the title and reserves header space;
  absent introductions retain legacy geometry.
- `logical_order`: optional array of `{source,target,basis,source_refs?}` with
  exact card IDs. Each entry directs source-before-target placement. In new
  complete reviews, an explicitly reviewed card without an owning-level
  prerequisite remains a peer; a missing review is an error. These are reviewed
  source-supported constraints, not newly inferred causal links or coordinates.
- `navigation`: optional `{version:"1.0.0"}` enables ranked selection/layout.
  Compilation checks acyclic precedence, outer part order, full block membership
  and finite optional block orders. Coordinates retain part, block, unique
  containment address, global reading position and 1-based `blockPosition`.
- New accepted exports include `rank_review` and derived `rank_accounting`, both
  version `1.0.0`. The review explicitly covers all retained card IDs and
  scientific links: `order`, `reference` or `return`, with basis/source evidence.
  Code inherits unchanged Stage04 decisions, adds reviewed Stage05 semantic-link
  decisions, and computes each card's owning block/family, role, sibling rank,
  peers and prerequisite units. Missing reviewed order, incomplete inventory,
  stale accounting or conflicting independence fails validation. Parent headings
  remain containers. Null family arrangement means no family-wide arrangement;
  it does not cancel exact prerequisites. Old files remain compatible.
- `roots`: maps `background`, `methods`, `results`, `discussion` to card ID arrays.
- `overview`: authored card ID array, roughly ten coherent main cards. It may
  select descendants rather than overbroad organizational roots.
- `sources`: array `{block_id,text,pages}` of unmodified source passages.
- `grounds`: array `{ground_id,name,definition,definition_refs}` from corrected03A.
- `claims`: original claim index `{id,original,section,block_id,card_ids}`.
- `issues`: full Stage04 issue records. Cards contain affected issue IDs only.
- `provenance` includes source hashes, exact projection and binding evidence
  and reviewed shared scopes. Preserve any historical Ground migration record.
- `run_scope`, when present, is the runtime's declared full/methods/results/claim
  selection, preserved with its hash and selected-claim inventory. All claims in
  selected paragraphs remain represented, including neighbors outside the target
  Focus. Source lookup retains the complete Stage01 text. Scope-aware checks use
  this declaration, not an output-derived denominator. Methods may stop at
  reviewed outputs; full-paper rules remain unchanged. Selection commands are
  in the [shared workflow](../../../pipeline/WORKFLOW.md).

## Evidence and display projection

The [stage skill](../SKILL.md) defines the scientific acceptance checks.
Definition and local-reference links belong on the bound words, using
paper-appropriate wording rather than requiring the canonical Ground name.
Independent legacy `Objects` groups are display inventories: move matching
bindings onto the
owner's wording and retain unmatched information as ordinary details. Preserve
non-independent arrangements and qualifiers. A collection term may use
`{text, ground_ids, local_refs}` for a real collection; overlapping selectors do
not establish a collection. Scientific words open Ground once, without synonymous
local restatements. Only explicit `local_note` adds a paper-specific explanation.
Useful experiment/task/dataset/analysis references may navigate to their reviewed
method/card; generic local meanings do not create standalone popups.
State each fact once: details add information absent from the front or enclosing
heading. Use exact inherited retention or reviewed same-fact or parent-coverage
declarations. Equal numbers alone cannot establish a duplicate. Do not merge
different conditions. Semantic wording changes require reviewed export content,
not guessed aliases in the renderer. `detail_semantic_refs` retains the exact
local-semantic references when an authored export consolidates repeated details.
Preserve ordered nested detail groups and their arrangements. Attached nouns stay
with their action and must not be promoted into an action sequence. Meaning bundles may combine displayed
connections only for the same direction, while retaining every exact underlying
endpoint and opposite direction separately.

The renderer treats the loaded graph as immutable. Make scientific corrections
at the owning stage in a preserved revision with the affected evidence.

Stage05 owns fluent actor/action wording and block introductions. Stage04 remains
the authority for ownership, blocks and scientific connections. The shared reading
declaration supplies reviewed fronts/reverses and introductions; the compiler
checks evidence IDs, records hashes and rebinds changed literal terms.
`reading_context_evidence` on changed cards records supporting card/source IDs.
These presentation fields must not change ranks, members, sources or graph edges.

## Reader maintenance · navigation and layout

Keep Overview, part structure and Focus. Part views start at collapsed roots.
Focus uses the selected card or collapsed family's represented exact endpoints. Follow
upstream Process chains recursively. Include eligible direct Supports,
Challenges, Explains and Motivates neighbors of the focused family one step
away. Preserve one actual edge downward. Legacy ranked maps without typed
links retain the original traversal. Filter according to reviewed
precedence and fixed Background/Methods/Results/Discussion order. Same-part peers
remain excluded despite distinct source-order positions. Stop a branch at rank
reversal; exact scientific return links remain available and visible when both
endpoints are represented. Never traverse a synthetic collapsed link as if its
child endpoints were identical. Opening children keeps the existing outside
context fixed; focusing a child recalculates its own context. Focus does not
automatically open children. In v2 Focus, fold upstream branches to the nearest
useful parent. Expand the relevant children first and offer remaining siblings
on demand. Keep shared paths unique and the focus anchored. Older files
without `navigation` retain the legacy
family/immediate-neighbor algorithm.
Store exact edges
under projected connections. Preserve direction and separate containment styling.
Collapse endpoints to nearest unambiguous visible ancestor; outside-scope targets
use previews. Show all applicable recorded links, without a silent edge cap.
For legacy files, before displaying a collapsed directed cycle, require an exact connected cycle
through its actual endpoints. If grouping invented that cycle, reveal exact
endpoints one at a time, preferring reductions in false cyclic edges, retaining
parents and every original link. `projection_expansions` records these automatic
reveals. Genuine exact cycles are retained; the viewer does not review their
scientific validity. Source review must justify them upstream. Ranked selection
does not automatically reveal hidden endpoints to repair a projected cycle, since
that would change the selected context. Block-only false cycles fall back to
visible card endpoints; exact hidden identities remain inspectable.

Overview cards retain Details when present, initially closed, and ordinary child
controls. Overview changes selection, not access to a card's existing content.
Child controls need not repeat children already present in the scope. Transfer
the reviewed Stage04 argument links with their exact endpoint evidence; missing,
internal and off-scope connections are distinct review outcomes.

The app exports/imports reading JSON and saves UI state separately by paper/data
identity. Five or fewer distinct cards in a containment family expand inline;
larger families open a dedicated branch with immediate children and expandable
descendants. Dedicated scopes are not paginated or capped. Save theme settings
independently of the paper. Back restores faces and expansion as well as positions.
Dragging changes position only.

Blocks reserve their own bounds, with nested family bounds inside them. Focus
holds the selected card at the same screen position; Back restores the prior
camera and positions. In ranked views, inline expansion and detail growth reflow
the affected logical block, holding the interacted card fixed. Surrounding blocks
retain canonical order: earlier blocks move upward and later blocks downward only
when clearance/order requires it. Collapse leaves remaining cards in place.
Drag a block header to move its members together; individual cards remain
draggable. Tidy explicitly recalculates the current scope and Undo restores its
previous positions. Initial scope layout fits its bounds; expansion does not
automatically zoom out. Large maps use pan/zoom or a focused branch.

Keep lines wordless by default and any visible label to at most three words.
Boundary bundles retain exact members and direction. Selecting a connection
reveals hidden exact endpoints, highlights them, and shows their internal routes
and evidence. Closing the reference panel removes temporary endpoint reveals.
Blocks never add scientific arrows; cycles caused only by block projection fall
back to precise card endpoints.

Ranked layout uses reviewed precedence to order blocks downward. Within each
block, units with no local prerequisite start at level zero; each dependent unit
gets one plus the maximum level of its prerequisites. Outside expanded families, each level occupies one
centered row with no fixed column cap. Horizontal peer order uses deterministic,
bounded swaps to shorten within-block connections. Equal-length arrangements
prefer fewer crossings, then source order. This only changes x positions; row
membership, precedence, parent ownership and source coordinates remain unchanged.
Explicit sequence families retain their recorded sibling order as local precedence;
new complete-ranked exports require reviewed prerequisite paths covering it.
In v2 expanded families the anchor sits at the left. Successive dependency
levels advance to the right and parallel children share a column. Expanded
families stack in their block. Outside these families the top-down rule applies.
An anchor introduces its family without adding a scientific prerequisite.
Nested measured rectangles reserve space. Scientific return links do not assign
levels. A projected precedence cycle is an error requiring declaration review,
not a license to reverse order. Singleton blocks retain labels and fitted bounds.
Only gaps for unselected material close; required upstream intermediate steps
remain. Shared lines use existing boundaries as brackets; shortcuts may ride an
existing forward chain while preserving their original edge IDs in its bundle.
Every return edge keeps its direction and routes through an outside lane.
An explicitly reviewed return remains a return between same-rank peers and is
not absorbed as an ordinary argument reference. Original endpoints stay attached.

`audit-ranked.mjs` checks all standard scopes and exports a navigation index;
the app calculates from the same rank model. There are no per-Focus card lists or
hand-authored pixel coordinates.

## Reader maintenance · detail interactions and equations

Transfer reviewed local groups and cross-frame relations into the reading export.
Group ownership, child order, arrangement and exact semantic refs
remain upstream of geometry. `detail_attachment_review` records reviewed removed
duplicate display refs and retained owners; the original mapping remains intact.
`provenance.detail_binding_audit` reports export phrase bindings and unresolved
identities. Rendering must also validate precise visible access after duplicate
suppression and span selection. Retain all identities internally; visible access
is not required for internal bindings. Do not union overlapping selectors.
No standalone Ground inventory or canonical-name fallback is permitted. Literal
collection terms retain all Ground and local IDs through their meaningful phrase.

A detail group may carry `connections:[{id,source,target,relation,semantic_refs,
claim_ids}]`. Endpoints are original frame-group IDs, owned by the smallest
existing group containing both. Show short traceable connectors between their
content, not a second list repeating full source/target statements. Connections
can join nested or nonadjacent child groups; they never change the child order.
Sequence styling follows the visible projection: one visible step has no sequence
number or “In order” badge; preserve its meaningful heading and full source
sequence. Keep attached nouns with the operation. Independent siblings remain
unnumbered. Use a margin link icon for additional direct relationships, accessible
by keyboard and touch. Show relation, direction and the target path on selection.
Route internal connectors clear of text and bullets. Clear selection on an
outside click. Preview other cards in the sidebar without losing position. When a
reviewed group already displays support through nesting, retain the exact links
in the data and omit those duplicate controls. See the [detail reading
contract](../../../pipeline/READING.md#detail-reading) for purpose headings,
semantic rows, split coverage and optional parallel evidence.

Equation stories may carry reviewed `display_math` on each step; the exact schema
and source/expression hashes are in the [reading declaration](../../../pipeline/READING.md#equation-stories).
Keep authoritative `expression` separate from LaTeX markup. Short expressions may
render inline; long ones belong in Details/Equation with a short semantic front.
Ground access and equation explanations remain available, with readable source
fallback when typesetting fails. Rendering success is not an equivalence review.

An exact source-owned argument without its own literal selector uses
`terms:[{visibility:"internal",semantic_refs:[<exact occurrence>]}]` in the
declaration. Compilation retains all resolved Ground/local identities and exact
semantic references, and counts them toward completeness without a visible link.
Legacy `binding_role:"components"` with an exact owning-statement selector remains
parseable, but its sentence-wide visible fallback is deprecated.
Prefer exact authored wording, then auditable source-owned discriminative phrase
selectors (including recorded acronyms). Deduplicate only pure inventory rows
whose complete identities remain preserved on their owner; preserve qualifiers,
assertions and unique payload.
