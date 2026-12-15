---
name: diana-reading-transfer
description: Turn reviewed Diana semantic graphs and paper structures into readable cards with main-statement titles, shared references and connections at each viewing scale.
---

# Diana Stage 05 — reading transfer

Read [shared rules](../../CORE_RULES.md) once per run and use the
[shared runtime](../../pipeline/README.md) as the normal execution path. Read the
[reading declaration](../../pipeline/READING.md) for compact inputs. Consult the
[expanded contract](references/reading-contract.md) for field/projection details,
and [placement review](references/structure-review.md) when selecting cards.
Start with the prepared section inventories and accepted paper graph. Open exact
source/semantic records for the cards under review. The shared compiler copies
source, bindings and provenance into the reading JSON and preloaded HTML, and
computes Focus scopes and coordinates.
Use the [shared workflow](../../pipeline/WORKFLOW.md) for full-paper and focused
run commands; this stage consumes the same declared selection as Stage 04.

## Select meaningful cards and blocks

One card expresses one distinct operation, finding or reasoning step, not necessarily
one source claim. Account for every claim as a main card, child card or identified
detail while retaining exact frame endpoints and provenance. Combine records only
when they express or explain the same underlying claim/operation. Different
findings, experiments, conditions and replication results retain their identities,
even when they support one conclusion. Same-unit explanations/formulations may be
structured details; distinct supporting steps/findings become child cards. Adding
wrappers above an unchanged redundant card inventory does not fix a flat hierarchy.

Assign each card one canonical home in Stage 04's reviewed logical-purpose blocks.
A parent finding expresses what its evidence collectively establishes; an
organizational container such as Parameters may keep a category name. Shared
methods/objects retain one identity and cross-references to their actual home.
A Results reminder of study design can reference its Methods card. Record reviewed
consolidations and evidence; do not infer identity from wording or shared Ground.

Initial section views show the main workflow/argument with children collapsed.
Aim for roughly 5–10 first-level cards per part; review counts above 10. Aim for
3–5 semantic siblings, permit 6–7, and review groups of 8 or more. These are soft
diagnostics with no minimum or quota. Retain justified independent work and record
exceptions; unrelated cards sharing a row are not a semantic group. Overview
representatives explain question, approach and main answer through actual
connections. Roughly ten cards is a preference. Review missing roles, isolated
selections and zero projected links without inventing arrows or forced parents.

Transfer reviewed block membership and precedence once for the paper. Scripts
compute ranked structural addresses, reading positions and Focus selections from
that declaration. Do not change scientific ownership to fix screen layout; repair
an upstream structural error at its owning stage in a preserved revision.
New exports include complete `rank_review` and derived `rank_accounting`.
Inherit accepted Stage 04 card/link review through exact placement mapping; author
only new cross-card semantic-link classifications and affected projection
decisions in Stage 05 `rank_review`. Do not rereview unchanged links or assign ranks
by hand. Every retained card has an owning-level rank; missing review is not a peer.
Preserve original node/frame/link identities when endpoints become card or detail
placements. A mixed reviewed family may retain null arrangement, with exact
prerequisites ordering the relevant children and unrelated siblings remaining peers.

## Author two faces and block introductions

Select the main action, relation, finding, question or prediction at the card's
level. Keep actor, action and affected object explicit where needed. Prefer fluent
compact wording over disconnected topic lists; revisit a group with no coherent
main statement. A purpose statement on a power card is a reviewed reading aid,
not a new conclusion. A topic container remains an organizational label.

For new runs follow [the v2 projection contract](../../pipeline/GRAMMAR.md).
Set `diana_version: 2` and select ordered `title_semantic_refs`. Let the script
render the front. Each substantive front has one type. Keep distinct findings
and interpretations on linked cards. Closely related rows of the same type
can share a front, each retaining its references. A link to an existing parent
can carry a repeated conclusion only when the full meaning remains accessible.
Reserve free-text fronts for organization headings and legacy runs.

Keep `statement_grammar: 2`. Render each selected row separately. Apply the same
grammar to detailed scientific statements, keeping parameters and statistics
as values. For grouped operands, preserve the two visible levels and supply a
short label for the first deeper expression. Verify the full content in Details.
Check negation, question marks and conditions on the correct relation. Inspect
the existing target, if any, before relying on a local highlight or sidebar preview.

Write the reverse as a short natural statement of the same meaning.
Use `natural_ref` when an accepted sentence reads
naturally and expresses the whole card claim with its exact scope. Write fresh
`natural` for changed scope, combined findings or wording that needs revision.
Preserve hypothesis/interpretation status and association versus causation. The
compiler uses the resolved reverse as `title` by default. Supply a distinct title
only when useful for search/accessibility. Keep evidence bindings for each face
and original quotations in the Source sidebar.

Keep necessary experiment/condition distinctions visible; restore context when a
card opens without its parent. Exact statistics and procedure parameters normally
live in owned detail groups unless central to the main finding. Do not repeat a
statement in a heading and body. Details add information, preserving named groups,
child order, arrangements and shared-setting scope.

Each logical block gets one or two short source-bound introductory sentences about
its actual actors/tasks/questions/findings. Avoid “these cards describe” or label
lists; do not invent purpose or hide hypothesis status. Supporting cards can be
outside the block without creating membership or scientific links. Author once,
bound to card/source IDs; the same introduction appears in partial Focus views.
The app reserves space and never generates new prose per view.

Bind definitions/local references to meaningful literal words, not an Objects
inventory or appended canonical names. Paper wording need not equal the canonical
Ground label. Scientific terms open Ground. Useful named experiment, task, dataset
or analysis references may navigate to their reviewed method/card. Generic local
meanings stay internal. Mark broader procedure targets as references, not aliases.
Show Ground once without a synonymous local restatement. Add `local_note` only for
an explicitly reviewed paper-specific distinction; it requires both Ground and
local identities and is never inferred by the renderer.
A genuine collection phrase may retain several exact identities; overlapping
selectors alone must not create a collection. Prefer reviewed literal wording,
then source-owned discriminative phrases or recorded acronyms. If no precise
phrase exists, retain the identity with `visibility: "internal"` and optional
`text`, not a sentence-wide clickable fallback. Internal bindings retain full
identity coverage. Legacy `binding_role: "components"` stays parseable but is
deprecated for visible access.
Never infer global synonyms or change 03A occurrence identities. Revalidate terms
after normalization, especially overlapping/collection selectors; a clean exporter
does not prove rendered access. Preserve unmatched information as ordinary details.

## Explain calculations for readers outside the field

Keep concept explanations in Ground help. For formulas, author a separate
`equation_stories` supplement using [the equation contract](../../pipeline/READING.md#equation-stories).
Explain why the calculation is useful, what its inputs represent, what it does,
and what the output tells the reader. Use ordinary words and a small illustrative
example when helpful. The accepted PRG example in that contract shows the depth.
Explain the mathematical purpose directly; attribute an author's purpose only
when the source supports it.

Consider every source equation and recorded calculation. The exemption list is
ordinary counting/totals, arithmetic, proportions/percentages, arithmetic means
and simple unit conversions, only when the quantities and result also have their
ordinary clear meaning. Simple addition of unfamiliar scientific quantities still
needs explanation. Reuse one ordered story for equations forming one calculation
and its repeated uses. Do not create a separate task for each symbol or noun.
Use exact source equations/spans; explain verbally reported procedures in ordinary
details when the paper supplies no equation. Never invent a paper equation.
Optional reviewed `display_math` on a story step supplies LaTeX typesetting while
the extracted source expression stays authoritative. Keep short expressions inline;
put long expressions in Details/Equation with a short semantic front. Check markup
against source; successful rendering does not establish equivalence. Preserve
readable source text as the fallback and keep Equation/Ground access available.

Scientific words retain Ground/local links. A distinct Equation button opens the
story, actual equation and symbol meanings in the sidebar. Review new prose and
source/semantic attachment with the normal primary wording review; scripts check
exact extraction and references. This adds no full-paper rerun or usage benchmark.

Detail hierarchy retains meaningful named groups. Apply sequence styling after
display projection: two or more visible steps may be numbered; one visible step
has neither numbering nor an “In order” label. Preserve the original full sequence
and its cross-card relations. A right-side Connections control appears only on
rows with additional links and reveals them in the separate gutter. Independent
siblings stay unnumbered; display visibility does not change scientific order.

## Preserve relations through presentation

Project every applicable recorded relation onto the visible cards representing its
endpoints, including frame arguments, relationship references and logic. Retain
packet-qualified endpoints, relation, direction and source/claim evidence beneath
each displayed connection. Group-level projection is a route to an internal
relation, never a new assertion about all members. Shared method/settings scope
remains enumerated; a sibling's methods do not transfer to another child.

Same-direction relations between a visible pair may share one inspectable bundle,
retaining each exact edge. Opposite directions remain traceable. Internal relations
stay in card details; off-scope endpoints use navigable references/previews, not
lines into empty space. Do not select an arbitrary owner for a multiply represented
endpoint. Preserve reviewed cross-frame detail relations at the smallest containing
group, including nested/nonadjacent endpoints, without changing authored child order.

Keep scientific links distinct from containment and step order. Preserve sequence,
simultaneous, either and independent arrangements; attached nouns remain details
of their action, never extra action steps. Lines are normally wordless; interaction
reveals the relation, and any visible label stays at most three words. Scripts use
actual connections for layout; independent cards can remain unconnected. Boundary
bundles and forward shortcuts preserve all exact edges; genuine returns remain
visible with their direction and outside routing. Same-row peers do not assert
simultaneity. See the expanded contract for ranked geometry and projection rules.

## Scope and interaction

For methods, results or one-claim runs, cover every claim from every selected
paragraph at ordinary depth. Neighboring claims outside the target's visible
focus remain traceable in saved cards/details; retention is not a scientific link
or a reason to force them into that Focus view. The runtime copies `run_scope`
into the export and evidence and checks agreement with Stage 04. Methods may stop
at their reviewed outputs; full-paper completeness rules remain unchanged.

Provide Overview, structure within each part, and focused claim/method context.
Overview retains closed Details and ordinary child controls wherever content exists;
children already visible are not duplicated. Five or fewer unique cards in a
selected containment family may expand inline; larger families open a dedicated
branch with immediate children and expandable descendants. The threshold does not
cap a dedicated scope.

Ranked Focus uses the selected card's exact endpoints, including child endpoints
represented by a collapsed family. Follow the full relevant upstream chain and one
recorded connection downward; exclude same-part peers and stop branches at rank
reversal. Never traverse a synthetic parent-to-parent link. Focus does not auto-open
children. Expansion holds outside context fixed; a child's own Focus recalculates
its context. Collapse projects both endpoints to visible ancestors. Keep genuine
return links without changing ranks. Back restores positions, faces and expansion.
In v2 Focus, show the upstream branches folded to their nearest useful parents.
Expand the relevant children first and allow the remaining siblings on demand.
Keep the focus anchored and shared paths unique. Inspect lines to recover
individual statement endpoints. Save theme settings independently of the paper.
The app owns geometry and state, holding the interacted card anchored; dragging
changes position only. See the expanded contract for previews, routes and controls.

## Reviewed display consolidation

Use an explicit reviewed same-fact declaration to display the same accepted fact
once per owning context. Similar words or equal values alone never establish
identity. Preserve all source/semantic IDs, qualifiers and exact connections;
distinct modalities, conditions and findings remain distinct. Repeated explanations
may sit once at a supported shared group or linked Ground explanation.

An explicit reviewed parent-coverage declaration may suppress a lower displayed
item only when visible enclosing wording already expresses its complete meaning,
including conditions, values and qualifiers. Attach its identities/evidence to the
enclosing item. Preserve information that adds meaning; a summary does not replace
distinct supporting evidence. Restore necessary context when a descendant is viewed
alone. Scripts apply reviewed declarations, never infer redundancy from word overlap.
Use the shared reading guide for exact fields. Ground reading supplements are
isolated from identity/embedding and added only after binding settlement.

## Review and deliver

Review every newly authored front, reverse, separate title, introduction, merged
statement and changed placement against accepted scientific records; resolve
meaning/ownership discrepancies against source. Deterministic transfer checks may
cover unchanged copied details only when exact identity, ownership, values,
qualifiers and connections are preserved. A changed owner/group/binding invalidates
that exemption. Review broad caption/detail attachments against actual owners and
record retained owners and removed duplicate display attachments. Do not routinely
restart accepted upstream interpretation during transfer.

Run shared export/validation and deterministic rebuild, exact source preservation,
claim/frame coverage, reference/binding checks, graph projection and all-scope
ranked audits. Run `audit-structure.mjs` with the final hash-bound placement/review
sidecar, resolving each flag. Diagnostic success without completed semantic review
is not acceptance. Preserve original Stage03/04 semantics and exact scientific
connections; record each reviewed display projection/consolidation.

For an unchanged reader, inspect Overview, each nonempty part and one representative
Focus with Details open, at most six initial views. If the paper has formulas,
choose a Focus that displays one representative expression and compare it with the
source during that inspection. Check readability, detail access, overlap and
routes. Use the [shared capture script](../../pipeline/READING.md#review-scope)
with Playwright and installed Edge. Inspect the captures and interactions, retain
scripted all-scope checks, and recheck affected views for concrete problems. Reader
software changes get targeted regression checks for the features they touch.

Deliver `diana.reading-map` v0.1.0 data, preloaded reader, concise evidence-bound
wording/placement/consolidation review and validation under the shared acceptance
rules. Keep full source and Ground accessible. Report unresolved wording, bindings,
links and duplicate candidates honestly.
