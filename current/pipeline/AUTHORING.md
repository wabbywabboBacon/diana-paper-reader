# Authoring Diana pipeline decisions

Author the scientific decisions for the stage you are working on. The shared
runtime looks up exact upstream records, expands provenance, and checks the
compiled artifact. Review the compiled artifact against the source before
acceptance. See [the runtime guide](README.md) for commands and revision handling.

## Existing source and meaning formats

| Stage | Input names | Authored material | Main output |
| --- | --- | --- | --- |
| 01 | `pdf` for capture | Reviewed source map and its capture/review evidence | `paper.source.json` |
| 02 | `source` | [Compact claim forest draft](../skills/diana-local-claim-forest-compact/references/draft-contract.md) | `paper.claims.json` |
| 03A local | `source`, `claims` | Combined array of [local block drafts](../skills/diana-local-meaning/references/local-contract.md) | `local.meanings.json` |
| 03A Ground | `local` | [Ground draft](../skills/diana-paper-ground/references/ground-contract.md) | `paper.ground.json` and numeric indexes |

Use the [source-map contract](../skills/diana-source-map/references/contract.md)
and native review workflow before registering Stage 01. For 02, use the prepared
batches and manifest to retain source coverage. For 03A, use `agent/index.json`
to find exact source/claim packets or scoped local entries. Edit the combined
local `decisions.json` with all prepared block IDs and reviewed atom IDs. Assign
each qualified local entry a reviewed Ground disposition. Keep source and forest
hashes bound to the local artifact. During Ground group review capture the
[single-paper Ground Tree](../skills/diana-paper-ground/references/ground-tree.md)
decisions. After base acceptance, compile and validate the companion before 03B.
Use the accepted paper Ground IDs for every downstream stage.

## Stage 03B

For new runs keep `diana_version: 2` and add the [statement grammar](GRAMMAR.md)
to every F frame, including those in details. The examples below illustrate
the underlying version 0.1.0 fields shared with legacy drafts.

The compiler takes `source`, `claims`, `local`, and `ground`. `prepare` emits
`packets/<block_id>.json` and a starter `decisions.json`. A packet covers one
connected set of original source blocks that share Stage 02 claim evidence.
Its ID is the first evidence block in source order. This rule scopes the work
and gives each claim one packet. Scientific group membership and links are authored
separately. Read `agent/packets/<block_id>.json` as the model-facing packet. It
includes its own field key, exact source/context, original claims, frozen occurrence
bindings and scoped Ground/local records. The exact-text dictionary stores each
distinct local meaning wording once, including distinct wordings for the same
entry. Each occurrence keeps its original scientific IDs, spans, qualifiers and
meaning reference when present. Invalid references are errors. For exact expanded
evidence use `packets/<block_id>.json`.
Read the [Stage 03B scientific rules](../skills/diana-semantic-groups/SKILL.md).

Use `format: "diana.pipeline.semantic.draft"`, `version: "0.1.0"`, and `blocks`.
Include one authored record for each prepared packet. The optional
`source_block_ids` asserts the complete ordered set of evidence block IDs.

| Field per packet | Author |
| --- | --- |
| `block_id` | The exact prepared packet ID. |
| `claims` | One row per packet claim: `{id, normalized}` or `{id, normalized_unchanged: true}` after checking no normalization is needed. These alternatives are exclusive; omission is an error. The compiler supplies `original` and frozen `bindings`, expands the marker to exact original wording and removes it from output. Keep reported numeric tokens in order. |
| `nodes` | An `id`, `kind` (`N`, `F`, or `L`), readable `label`, and nonempty `claim_ids` per node. Use `binding_refs` where an exact 03A occurrence identifies the node. Include reported literal values and units where supplied. |
| `modifiers` | Explicit `{source, role, target}` edges. Evidence `claim_ids` are optional. A modifier can target a value. |
| `logic` | Explicit `{source, relation, target, claim_ids}` edges with claim evidence. |
| `groups` | An `id`, `label`, `owner`, `children`, `arrangement`, and `rank_basis`. Supply `claim_ids`, `shared_settings`, or `detail_groups` where applicable. |
| `roots` | Explicit group IDs that begin the named tree. |
| `claim_frames` | Map every packet claim ID to its main frame IDs. Each mapped frame must cite the claim. |
| `review` | Record limitations and unresolved decisions. `pending_links` can preserve exact open cross-packet questions. |

An `F` frame requires a `predicate`, `args` with explicit frame-local `ARG0`
through `ARG6` slots targeting N/F nodes, and `topology` covering exactly those
slots. Use `["ARG0"]` as the topology entry for a unary `ARG0`. Several arguments
use explicit pairs such as `["ARG0", "ARG1"]`. Keep reported `assertion`,
`significance`, `polarity`, and `relationship_ref` where applicable. Preserve
calculation order. For structured calculations with node operands, `calculation.operand_refs`
is the ordered list of those node IDs. Modifier roles are `ARGM-TMP`, `ARGM-LOC`,
`ARGM-MNR`, `ARGM-CAU`, `ARGM-PRP`, `ARGM-EXT`, and `ARGM-CND`.

Choose `sequence`, `simultaneous`, `either`, or `independent` based on the source.
Use `null` for a single-member group or a pending multi-child arrangement, and
record the affected group and reason when pending. `children` supplies traversal
order. `detail_groups` supplies additional named branches and each detail group
records its owning node or group. `owner` alone adds no traversal edge. In
`shared_settings`, map setting names to node IDs only when the source supports
group-wide applicability. Preserve explicit child settings and review the
scope, ranks, and inheritance after membership changes.

### Select an exact frozen occurrence

Copy `from`, `entry_id`, `start`, and `end` from a frozen Ground mention supplied
in the packet. Use the Stage 02 claim ID as `from` for a claim occurrence. For
`from: "source"`, include the original `block_id`. Offsets are zero-based and end
exclusive in the exact original text corresponding to `from`. If the frozen
claim row carries a `block_id`, retain it in the selector as well.

```json
[
  {"from": "A001", "entry_id": "S01.P001.R1", "start": 4, "end": 10},
  {"from": "source", "entry_id": "S01.P001.R1", "block_id": "S01.P001", "start": 4, "end": 10}
]
```

The compiler supplies the node's `ground_ids`, `local_entry_ids`, and, for
selected occurrences, complete `meaning_bindings`. A `local_only` binding keeps
its qualified local entry and occurrence. Keep differing spans and conditions
distinct even when they use the same display label. An unbound node may omit
`binding_refs`. For existing portable `diana.semantic-groups.draft` 0.1.0 blocks,
the compiler checks supplied originals, bindings, and input records against the
prepared evidence. A standalone portable block is supported for a one-packet
run. A portable collection can also be recompiled against its bound inputs.

### Inspect the compiled Stage 03B artifacts

- `paper.semantic.json` contains the portable 0.1.0 semantic collection. Node
  and group IDs are local to `block_id`. `outputs/<block_id>.json` contains the
  same portable record for an individual packet.
- `packets/<block_id>.json` retains the exact evidence handed to the validator
  in Stage 04. Use the accepted packets with their matching semantic collection.
- `review/<block_id>.json` contains source blocks, original and normalized claim
  views with occurrence bindings, the ordinary and full trees, the combined
  Mermaid graph text, and the authored review record.
- `validation.json` reports structural coverage, pending arrangements, and the
  source inventory. Review original and normalized text, semantic attachments,
  group membership, scope, and arrangement against the source. Use generated
  text, nested groups and explicit relations by default. Inspect a diagram when
  that view leaves attachment, scope or order unclear; every claim still receives
  scientific review. Do not manually regenerate the same review views.

## Stage 04

Keep `diana_version: 2` and `statement_grammar: 2`. Add the [link grammar](GRAMMAR.md)
to every scientific link, alongside the structural fields and evidence below.

The Stage 04 workflow covers original research. The compiler takes `source`,
`claims`, and `semantic`. It emits `paper.links.json`
(`diana.paper-links` 0.3.0) and `paper.structure.json`
(`diana.reviewed-reading-structure` 0.2.0). The runtime validates the saved graph
with the exact accepted 03B packets and saves `validation.json`. Use both the
[scientific workflow](../skills/diana-paper-links/SKILL.md) and the
[portable graph contract](../skills/diana-paper-links/references/contract.md).

Start with `agent/index.json` and the complete section inventories in
`agent/sections/`. They carry statements, descendants, conditions, scientific
identities, groups, existing links, exact endpoints and source pointers, including
connections outside the section. Follow exact references for detail and original
passages. Read each whole part's source as required by the scientific workflow.

Follow the [five ordered decisions](../skills/diana-paper-links/SKILL.md#five-decisions-in-order)
and keep the prepared `diana.pipeline.04.draft` 0.1.0 envelope. Author these fields.

- `nodes` carries `id`, `label`, `part`, `role`, and explicit boolean `performed`.
  Parts are `background`, `methods`, `results`, and `discussion`. Roles are
  `group`, `background`, `question`, `prediction`, `method`, `finding`, and
  `interpretation`. Only a method can be `performed`. Give each claim-bearing
  node `semantic_refs` as `[packet_id, frame_id]` pairs. Add reviewed `children`
  within the part and set their arrangement. Leaves use `null` or omit it.
  A fully reviewed mixed family can use `null` when only some siblings depend
  on one another. Preserve each specific prerequisite.
  The compiler expands the selected frame evidence, adds any explicit
  `claim_ids` and `source_refs`, and derives the graph roots from containment.
  Every Stage 02 claim must have at least one canonical node home.
- `links` carries `id`, canonical `source` and `target`, `kind` (`study`,
  `reasoning`, or `procedure`), `direction` (`directed` or `symmetric`),
  `relation`, source-grounded `basis`, explicit `coverage` and `v2`. Select only
  supported `source_semantic_refs` and `target_semantic_refs` from their
  respective node's provenance. An endpoint with frames requires a nonempty
  selection. Provide `claim_ids` or `evidence_semantic_refs` for the link's
  evidence. The compiler resolves those evidence picks to claim IDs and
  original source block IDs without widening either endpoint scope.
- `coverage` is `produces` for method-to-finding, `procedure` for
  method-to-method, `derives` for finding-to-finding use as an actual input, or
  `null` for other links. Coverage edges are directed. Use `shared_scopes` to
  declare exact `method_id` and `finding_ids` with `id`, claim evidence, and
  `basis` when shared applicability is source-supported. Enumerate it at the
  level justified by evidence.
- `aliases`, `ownership_changes`, `issues`, and `review` preserve the reviewed
  identity, attachment, and source-gap decisions. In an alias use `from`, `to`,
  `reason`, and `claim_ids`. When retaining a checker candidate, copy the emitted
  `diagnostic_id` into `review.graph_checks` and write the source-grounded
  `basis`, `source_refs`, and `decision: "retain"`. Use affected-node issues for
  genuine source gaps and record their reason, evidence, and source checks.
- `structure.view_blocks` supplies `id`, `label`, `purpose`, `part`, finite
  `order`, `roots`, and `members`. Every canonical node belongs to exactly one
  block of its part. `order` resolves otherwise independent block ties. Block
  sources expand from member evidence and any explicit `source_refs`.
  Keep each containment family in one block.
- `structure.rank_review` is required. Use version `"1.0.0"`, `cards` listing
  every canonical node ID once, and `links` covering every scientific link
  once. Each decision gives `link_id` or grouped `link_ids`, `disposition`
  (`order`, `reference` or `return`), `basis` and original `source_refs`.
  Group only decisions with the same justification and evidence. Only a directed
  prerequisite may impose order. Answer references never do.
- Use `structure.logical_order: []` when the reviewed `order` links cover all
  prerequisites. The compiler derives those constraints. For additional
  operational or explanatory precedence give `source`, `target`, `basis` and
  `claim_ids` or `source_refs`. An optional `link_id` must match the exact
  directed endpoints of an `order` link. The compiler checks sibling and block
  projections, derives `rank_accounting` and binds the structure to the graph
  hash. See [ranked reading structure](../skills/diana-paper-links/references/contract.md#ranked-reading-structure)
  for sequences, mixed families and scope notes.

## Synthetic examples

[Upstream inputs](examples/synthetic.inputs.json), a
[Stage 03B draft](examples/03b.decisions.json), and a
[Stage 04 draft](examples/04.decisions.json) show one measurement and its result.
The inputs are intentionally small fragments for the Python compiler functions.
The run CLI uses accepted stage artifacts with the complete upstream validation
and hash records. Try the examples from the repository root.

```python
from pathlib import Path

from current.pipeline import links, semantic
from current.pipeline.common import load

example = Path("current/pipeline/examples")
inputs = load(example / "synthetic.inputs.json")
local = semantic.compile_stage(load(example / "03b.decisions.json"), inputs)
graph = links.compile_stage(load(example / "04.decisions.json"), {
    "source": inputs["source"],
    "claims": inputs["claims"],
    "semantic": local["paper.semantic.json"],
}, require_rank_review=True)
assert graph["paper.structure.json"]["logical_order"][0]["link_id"] == "measurement_yields_value"
```
