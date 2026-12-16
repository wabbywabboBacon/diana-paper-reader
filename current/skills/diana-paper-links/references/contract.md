# Stage 04 graph contract — skill v0.4.0

New scientific graphs use 0.3.0. The validator also reads 0.1.0/0.2.0 without
rewriting them. Reading-structure format 0.2.0 remains unchanged. Old graphs are
not automatically migrated or accepted under the newer review procedure.

UTF-8 JSON. IDs are stable strings, not labels or positions. Paths in `inputs`
are relative to an explicitly supplied workspace root; each has a SHA-256.

For the shared runtime's draft fields and evidence expansion, use the
[Stage 04 authoring guide](../../../pipeline/AUTHORING.md#stage-04). The portable
graph and reading structure compiled from those declarations follow this contract.

## `paper.links.json`

- `format` is `diana.paper-links` and `version` is `0.3.0`. New graphs use
  `diana_version: 2` and `statement_grammar: 2`. Each scientific link carries
  a [v2 classification](../../../pipeline/GRAMMAR.md) alongside the fields below.
- `inputs`: records `{path, sha256}` for the immutable inputs and authored plans.
- `nodes`: records with unique `id`, readable `label`, `part` (`background`,
  `methods`, `results`, `discussion`), `role`, `performed` boolean, `claim_ids`,
  `source_refs` (original block IDs), `semantic_refs` (`[packet_id, frame_id]`),
  `children`, and `arrangement` (one of the four arrangements, or null for a leaf).
  Compiled graphs marked `rank_review_version: "1.0.0"` also permit null for a
  completely reviewed container with no family-wide arrangement; exact
  prerequisites may order only some children. The compiler supplies this marker
  from the complete `structure.rank_review` declaration.
  Legacy graphs retain their existing arrangement checks; Stage03B is unchanged.
  Roles: `group`, `background`, `question`, `prediction`, `method`, `finding`,
  `interpretation`. `performed` marks a performed procedure/analysis requiring
  an output path; conceptual descriptions and organizational groups need not be
  marked performed. `finding` marks a reported result requiring method coverage.
  Group membership does not supply either scientific evidence or method coverage.
- `roots`: all nodes without a containment parent, grouped by part.
- `links`: unique `id`, `source`, `target`, `kind` (`study`, `reasoning`,
  `procedure`), `relation`, nonempty `claim_ids`, `source_refs`, and `basis`
  explaining why the source supports this connection. Endpoints are canonical
  node IDs; aliases never remain endpoints. `direction` is `directed` or
  `symmetric`; scientific direction is independent of reading order.
  `coverage` is `produces`, `procedure`, `derives`, or null. `produces` connects a
  method to its finding; `procedure` connects methods; `derives` connects a finding
  used as an actual input to a derived finding. Coverage edges are directed.
  All incoming `derives` inputs must have grounded method origins. A direct
  producing method does not excuse an ungrounded represented input. A derivation
  cycle cannot supply its own missing origin, even if another branch has a method.
  Ordinary reasoning, context, containment and reading order carry no method
  coverage. This is an explicit structural marker, not a new scientific relation
  vocabulary: `relation` retains the source-supported meaning. Never infer it by
  searching relation-label words or simply following every scientific arrow.
  Preserve any separate analysis actually used by the paper.
- Each link in 0.3.0 includes `source_semantic_refs` and `target_semantic_refs`:
  lists of `[packet_id, frame_id]` selecting the precise scope at each endpoint.
  Each reference must exist in 03B and in that endpoint's `semantic_refs`. A
  semantic-bearing endpoint requires a nonempty selection; use `[]` only for an
  endpoint without semantic frames. Select the supported constituent statements,
  not all provenance frames by default. Existing 0.1.0/0.2.0 links may omit these
  fields; when supplied, they are validated. Reference validity cannot prove that
  the selected frames match the written scientific justification; review that.
- `shared_scopes`: explicit records `{id, method_id, finding_ids, claim_ids,
  source_refs, basis}`. Optional; enumerate the exact findings to which the
  method applies. Never infer sibling coverage or copy all parent settings.
- `aliases`: retired ID, canonical target, reason and claim evidence. The
  canonical node retains all original provenance; no source data is deleted.
- `ownership_changes`: reviewed removals, moves, merges and additions with
  reasons. An alias is identity reuse; different findings sharing a noun cannot
  be aliased. Every removed cross-part attachment needs its replacement relation
  or an explicit unresolved record.
- `issues`: unique `id`, affected canonical `node_ids`, `status`, `reason`,
  `claim_ids`; may add `checks` describing examined source/supplement material.
  Record whether an orphan audit found an existing off-scope link or a missing
  supported link. Never interpret a missing connection as evidence of misconduct.
- `review`: review status, scope, source/supplement inventory, inherited issues,
  and remaining limitations. Do not describe a reused trial as blind extraction.
  Optional `graph_checks` records resolve candidate diagnostics after source
  inspection; see the executable-check section below. Keep them in this existing
  review object rather than producing a new prose report.
- `run_scope`, when present, is copied from the runtime's declared source
  selection, never authored to match the output. All claims from selected
  paragraphs remain accounted for; unselected source remains available for lookup.
- `scope_boundaries`: methods-run declarations
  `{node_id,kind:"method_output",output,basis,claim_ids?,source_refs?}`. The node
  must be a performed method; name its concrete output and source-supported
  stopping point. Supply claim or source evidence; compiled evidence must belong
  to that method. A reviewed method chain may end here without importing results
  merely to satisfy full-paper coverage. Results and claim runs retain their
  necessary producing work and supporting chain; full-paper rules are unchanged.
  See the [shared workflow](../../../pipeline/WORKFLOW.md) for selection commands.

`semantic_refs` are provenance/lookup references. All frames contributing to a
source claim may be listed; this does not assert that every referenced frame is
the node's main relation. The original semantic graph remains authoritative for
local arguments, modifiers, calculations, rank groups, Ground/local bindings,
statistics and exact source claims. Source blocks remain authoritative for
quotations. Keep those inputs with the graph; Stage 04 does not duplicate them.

## Validation and review

Stage 04 v0.4.0 requires source-first [chain review](argument-review.md)
alongside hierarchy review. Keep concise evidence and block dispositions in the
existing review evidence, referenced from `review`; bind their node/link/source
IDs to the delivered graph. The provisional chain sketch is revised as statements
are assigned; the actual chains are graph nodes and links. Reuse exact 03B relations
and their source identities instead of authoring a second scientific copy. Every
reviewed relationship must resolve to its actual local/graph relation or valid
chain, or an explicit unresolved candidate. Review omissions as well as authored arrows; isolation and
density are diagnostics, not a requirement to connect every block.

One original claim need not become one first-level node. Preserve claim/frame
coverage while grouping the main workflow or argument, distinct supporting
steps/findings, and explanatory detail. Same-unit consolidation retains each
source and condition; different operations or experimental identities are not
aliases. Source records can consolidate only when they express or explain the
same underlying claim/operation. Distinct supporting findings remain distinct
nodes even when they contribute to one larger conclusion. A structural parent
must have a supported combined statement or be an explicit organizational
container. Do not add wrappers solely to reduce counts.

Record these ownership/consolidation decisions in `ownership_changes` and
`review`. If evidence is represented within a larger unit, retain its qualified
semantic identity and exact scientific attachment. Grouping must not copy one
child's producing method onto its siblings. Stage05's card/detail mapping may
project this reviewed structure but must not invent its scientific relationships.

The runtime checks the graph using accepted packets. For a direct check from
the skill directory use explicit paths for the inputs and output.

```text
python -B scripts/validate_links.py --graph paper.links.json --semantic paper.semantic.json --packets packets --root workspace --output validation.json
```

Reject duplicate/dangling IDs, unknown claims/frames/source blocks, invalid
arrangements, cross-part containment, containment cycles, invalid aliases,
unreviewed inheritance, changed hashes and unsupported coverage edge shapes.
Check all 03B claims have at least one canonical home, including captions and
discussion. Every uncovered finding/performed method needs correction or an
affected-item issue. `review_incomplete` leaves work pending; `checked_unresolved`
or `supplement_needed` explicitly preserves a source-limited gap. Do not mark an
unreviewed candidate as a source limitation or treat validation as scientific
acceptance.

### Calculated paths and review candidates

The checker uses graph adjacency/traversal, not model-written prose or a second
matrix. It calculates method output paths, finding origins through reviewed
derivations, blocked represented inputs, scientific fragments, isolates and
cycles. Detail/containment attachments are separate from scientific dependencies.
An unattached isolated node and disconnected scientific fragments prompt source
review; they do not require inventing links or merging independent arguments.
Scientific cycles can be retained when supported. Containment cycles are invalid;
Stage 04 checks reading order independently and Stage 05 checks the projection.

Origin paths operate on canonical nodes. A scoped derivation also prompts review
when its selected input frames do not overlap any explicit origin-target frames
on the input node. This check requires known scopes on all recorded origins;
unscoped legacy origins or shared applicability do not establish a mismatch.
Overlap alone does not prove the scientific connection; source review checks
partial overlap and the meaning of every selected frame.

All represented derivation inputs are checked. Where the original semantic
records provide inputs, use them during scientific review and transfer. There is
no mandatory extra expected-input inventory. If a scientific input was never
recorded, topology alone cannot discover its identity or prove it unnecessary.

For a retained candidate, add a record to `review.graph_checks`:

```json
{"diagnostic_id":"ID returned by the checker","decision":"retain","basis":"Why the source supports this structure","source_refs":["S01.P001"]}
```

The diagnostic ID binds the candidate to its relevant graph content and referenced
source/03B packets. Changed relevant content invalidates a stale disposition;
unrelated packets do not. These records resolve candidate flags only;
they cannot waive structural errors, broaden link scope or supply method origins.
Genuine source gaps use `issues`, not a fabricated link or generic retain record.
An affected-node issue can acknowledge a required-path gap, but it cannot close
an unrelated isolate, fragment, cycle or scope candidate. Those candidates need
their own exact diagnostic disposition; retain a justified structure and record
any source gap separately.
The primary reviews both script flags and independent source-review findings,
corrects affected records and reruns the checker. No full semantic rerun follows
automatically from a local correction.

`validation.json` retains `errors`, `warnings`, counts and uncovered-item lists,
and adds these calculated records:

- `diagnostics`: deterministic `id`, `code`, affected `node_ids`/`link_ids`,
  `scope_ids` for explicit shared applicability, and status.
  `unattached_node`, `disconnected_fragment`, `scientific_cycle` and
  `disjoint_derivation_scope` are
  review candidates. `uncovered_finding` and `uncovered_performed_method` identify
  failed required paths; they require correction or an affected-node issue.
  An uncovered finding lists its represented `blocked_inputs` where applicable.
  A disjoint scope candidate names its `derivation_link_id` and `origin_link_ids`.
- `finding_origins`: covered finding IDs mapped to producing `method_ids`,
  represented `input_node_ids`, and `direct_origins` (`node_id`, `edge_id`).
- `performed_method_paths`: covered performed-method IDs mapped to a witness path
  of `node_ids` and `edge_ids` reaching a finding. Shared-scope IDs can occur as
  path evidence. These paths are calculated from the saved graph, not scientific
  explanations generated by a model.

Diagnostics distinguish `pending`/`retained`, affected issue statuses and
`unacknowledged` required-path failures. Unknown/stale disposition IDs cannot
resolve current candidates. Use the exact emitted IDs when reviewing them.

Status/CLI behavior:

| Status | Meaning | Exit |
|---|---|---|
| `FAIL` | Structural errors or uncovered required paths without an affected issue | 1 |
| `REVIEW_REQUIRED` | Candidate diagnostics or explicit incomplete review remain | 2 |
| `PASS_WITH_UNRESOLVED` | Checks completed with explicitly recorded source gaps | 0 |
| `PASS` | These structural checks pass and their candidates are resolved | 0 |

No status proves that all scientific links were discovered or correctly interpreted.
Source-first review remains the scientific acceptance gate.

Links retain exact endpoints. Every directional link needs source-supported basis;
shared topics, nearby wording, shared Ground IDs and containment are not evidence
of direction. Review every detected directed cycle against the source and its
endpoints, retaining genuine feedback while correcting unsupported or mixed-group
cycles. A future transfer may project a hidden endpoint
onto its visible ancestor while retaining the original edge; that projection is
not part of this graph and must not alter its coverage.

## Ranked reading structure

Deliver `paper.structure.json` alongside every new scientific graph. Its format is `diana.reviewed-reading-structure`, version `0.2.0`:

- `navigation: {version: "1.0.0"}` enables the deterministic reader algorithm.
- `view_blocks`: `{id,label,purpose,part,order,roots,members,source_refs}`. Each
  canonical card belongs to exactly one block; roots are representative members.
  `purpose` identifies the job/question. `order` breaks otherwise independent
  block ties; it never overrides a dependency. Nested card families retain their
  containment identities and receive nested addresses during compilation.
- `logical_order`: `{source,target,basis,source_refs,link_id?}` records reviewed
  operational or explanatory precedence on exact nodes. The compiler adds missing
  constraints from links explicitly reviewed as `order`; it never infers order
  from a relation label. Link-backed entries preserve exact directed endpoints.
  Precedence must be acyclic and respect outer part order. Scientific return
  links remain in `paper.links.json` independently.
- `rank_review` is mandatory for new runtime Stage04 compilation:
  `{version:"1.0.0",cards:["node-id",...],links:[...],scope_notes?}`. `cards`
  explicitly lists every reviewed node once. Each link review has `link_id` or
  compact `link_ids:[...]`, `disposition` (`order`, `reference`, `return`), a
  source-checked `basis`, and `source_refs`. Every scientific link appears once;
  grouped IDs share that decision and evidence. Optional `scope_notes` maps
  `block:<id>` or `family:<id>` to a concise note. Missing entries are unreviewed,
  not implicit peers. Do not author ranks or repetitive per-card explanations.
- `rank_accounting` is compiled with version `1.0.0`: `scopes` record each owning
  block/family and its rank rows; `cards` record ownership, family path, role,
  sibling rank, peers and prerequisite units. Parent cards remain containers.
  A shared rank does not assert simultaneity. Independent metadata conflicting
  with a prerequisite fails; use a source-reviewed correction, including null
  arrangement for a mixed family. Sequence metadata needs reviewed prerequisite
  paths. Exact scientific cycles and collapsed-only projection conflicts have
  separate diagnostics; never invent or reverse a scientific edge to fix layout.
- `source_graph_sha256` binds this declaration to its reviewed scientific graph.
  Legacy `order_review` remains historical evidence, not a substitute for the new
  complete review. Older JSON remains readable without automatic reacceptance.

Validate complete membership, existing endpoints, precedence and projected block
order. Conflicting block order calls for reviewing the block boundary/order; the
reader must not silently reverse it. This declaration represents the paper’s organization across all views. The reader validator and `audit-ranked.mjs` validate its
transfer after export, in addition to the scientific graph validator above.
