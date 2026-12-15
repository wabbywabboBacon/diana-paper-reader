---
name: diana-semantic-groups
description: Build a source-faithful Diana Stage 03B semantic graph and readable named groups from finalized 03A meanings. Use after Stage03A for full-paper local semantic extraction and review before paper-wide links; retains the portable 0.1.0 JSON contract.
---

# Diana Stage 03B — semantic extraction and grouping

Read [shared rules](../../CORE_RULES.md) once per run. Use the
[shared runtime](../../pipeline/README.md) for stage `03b` as the normal execution
path. Read this stage's section of the [authoring guide](../../pipeline/AUTHORING.md)
and the stage-specific references directed below. Keep the
bundle layout with `skills/` beside `pipeline/` and the shared rules.

This stage stays separate from combined02/03A-local authoring. It consumes finalized Stage 03A local meanings and
Ground bindings. It preserves 03A; it does not redefine meanings, merge
occurrences, or expand Ground definitions into every atom. The output is a
portable JSON contract for review and later implementation, not a promise of
compatibility with the legacy semantic compiler.

Use [the shared symbol vocabulary](../../SYMBOLS.md) in readable relations.

For every new run follow the [v2 statement contract](../../pipeline/GRAMMAR.md).
Set `diana_version` to 2. Give each F, including a detailed action, a typed
`v2` statement. Use its original frame ID. Put a question, a proposed answer
and an expected observation in the same research family while preserving the
precise type. Separate the reported finding from the author's interpretation.
Keep constraints, conditions and statistics attached to the right operation.
An unknown operand in a question is `?`. An unused operand can stay empty.

Keep `statement_grammar: 2` on the draft. Use a standard code first. For a new
scientific verb, declare the base form and a short example once in the paper's
`verbs` dictionary. Write `reflect`, never `may reflect`. Carry the uncertainty
in the type and `strength`, with narrower limits attached to the affected row.
Use `negated` for a denied relation and `ns` for a nonsignificant test.
When a whole statement is an operand, give it its own `expr`. Only include
references to frames that actually express it. Keep each simple value with its owner.

## Working rules

Use the prepared compact packet and its built-in key to read a paragraph's atoms,
source context, section heading and frozen 03A bindings together. Meaning indices
select exact text in that packet; the occurrence carries its scientific identities.
Keep each atom ID separate. Every claim retains its exact
original text and a readable normalized view in which resolved Ground meanings
use consistent display names. A readable name is a label, never an identity key:
preserve occurrence, condition and local-entry identity in the binding records.
Do not silently repair a disagreement with 03A; record it for review.

Extract the main scientific information with the old semantic core:

- `N` is a noun/referent, `F` an event or relation, and `L` a simple value.
- An `F` frame has an explicit predicate and frame-local `ARG0`–`ARG6` positions.
  Store explicit topology pairs; do not add a free-form argument-role schema.
  Keep the predicate and named labels explicit.
- Keep a shared relationship/effect separate from an experiment-specific
  finding or its statistics. An `F` may use `relationship_ref` to point to the
  shared `F`; replication and power claims may refer to that shared relationship
  without inheriting all prior treatment-specific values. Preserve source-stated
  `assertion` and `significance` fields when present; do not infer them from a
  different finding.
- Modifiers are separate source-role/target records (for example `ARGM-TMP`,
  `ARGM-LOC`, `ARGM-MNR`, `ARGM-CAU`, `ARGM-PRP`, `ARGM-EXT`, `ARGM-CND`), not
  hidden in a node label.
- Preserve reported values, units, explicit equations and calculation operand
  order. Keep the exact source equation accessible alongside its semantic
  operation; a verbal description alone does not replace an equation. Stage 05
  authors the separate plain-language equation story from these records.
- Keep links between findings, such as author interpretation or support, as
  separate `logic` records with `source`, `relation`, `target` and claim evidence.
  Use frame polarity for source-stated yes/no outcomes. Do not invent an
  elaborate closed logic or defensive qualification system.

Then organize units into named groups, which are named organizational branches
separate from semantic `F` frames. Establish membership and shared-setting scope
before assigning rank. A group is valid only when its children belong to the
same parent and named branch and the arrangement fits those siblings. Use a
small, flexible vocabulary such as `Steps`, `Parameters`, `Goals`, `Conditions`,
`Findings`, and `Statistics`; choose another short descriptive label when the
content requires it. An unnamed parent may receive a descriptive organizing
label, but that label is not a new scientific claim or automatic Ground entry.

Supported arrangements are exactly:

- `sequence`: order supported by context, such as an output used by a later
  step; sentence order alone is insufficient.
- `simultaneous`: actions occur together in time.
- `either`: one-selected alternatives.
- `independent`: siblings are added separately and their order does not matter;
  this does not imply optionality, scientific/statistical independence, or that
  all children must occur together.

Each group has one arrangement; nested groups may use different arrangements.
Logical links, support/dependency, and calculation structure are distinct from
group membership and rank. In particular, calculation operand order is not
execution rank, and a reference to “either condition” is not automatically an
`either` choice group.

Source-supported settings that apply to a whole group belong at the parent and
are inherited by its steps. An explicit child setting takes priority. Move a
setting upward only when group-wide applicability is source-supported. Do not
propagate a parent's arrangement, goals, or every assertion into nested
children. If order or membership is unclear, keep it pending review rather than
guessing an arrangement. If review changes an attachment or membership, repeat
the affected rank and inheritance checks. The final organization should read
naturally in its surrounding paragraph and larger group, not merely form a neat
tree.

## Author and inspect generated views

Use [the portable contract](references/contract.md) when expanded field details
are needed; its JSON example is a shape contract, not a fixed ontology. Author
scientific frames, topology, group membership, calculations and exact bindings;
the shared compiler copies source/provenance and creates review views. Explicitly
mark normalization unchanged only after reviewing that the original already
satisfies normalization; omission is not a reviewed equivalence decision. Otherwise
author the resolved normalized sentence.

Default review uses original/normalized text, generated nested groups and explicit
relations. Review every claim and semantic attachment in this form. Open a diagram
when attachment, scope or order remains unclear; rendering every packet is not a
completion gate. When used, check diagrams against JSON for N/F/L nodes, arguments,
children, detail branches, arrangements and shared settings; distinguish membership
from semantic links. Ordinary views may hide already-visible input/inherited
settings, while full views retain them. A main relationship must name its
participants in its readable line or immediately visible parent; a hidden Measures
branch does not supply visible correlation participants.

Deliver graph JSON, original paragraph and normalized claims, generated readable
groups/relations, and the concise review/validation record.

## Review and validation

Before delivery, review each paragraph's original and normalized claim views
against the frozen bindings and source. Check semantic attachments first:
statistics, conditions, participants, values, and references must belong to the
correct finding. Check group membership and shared-setting scope next, then
arrangement and inheritance. Verify that logical/calculation links remain
separate from rank, that no Ground definition was automatically expanded, and
that unresolved ambiguities appear in the `review` object.

Run the available structural checks (valid JSON, required identifiers, reference
targets, frame argument range and topology coverage, supported arrangements,
acyclic hierarchy, source hashes, and no duplicate identity records). A check
may write its validation report alongside the draft; do not mutate source or
03A artifacts. These checks do not certify scientific fidelity. The main/primary
reviewer inspects the actual output against the source and frozen bindings,
including attachment of statistics and conditions; a worker self-review or a
passing structural validator is not a substitute. Report the input hashes,
reviewed claim/atom IDs, material corrections, unresolved issues, and validation
results with the stage artifact.
