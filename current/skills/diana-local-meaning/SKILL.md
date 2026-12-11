---
name: diana-local-meaning
description: Resolve scientific noun, object and process mentions from a reviewed Diana source map and claim forest into source-anchored local meanings before paper-wide Ground construction.
---

# Diana local meanings

Read [shared rules](../../CORE_RULES.md) once per run. Use the
[shared runtime](../../pipeline/README.md) for stage `03a-local` as the normal execution
path. Read this stage's section of the [authoring guide](../../pipeline/AUTHORING.md)
and the stage-specific references directed below. Keep the
bundle layout with `skills/` beside `pipeline/` and the shared rules.

This is Stage 03A's first step: produce the
local input for the separate group-based Ground build and polish, followed by deterministic
compact export. Do not construct semantic frames or merge meanings across the paper.
Use Stage 01 source and its matching Stage02 forest. For new work use the
[combined workflow](../../pipeline/WORKFLOW.md): resolve local meanings in the
same worker context after drafting and compiling claims. Draft corrections may
revise02 and rebuild affected bindings; source text and accepted artifacts remain
immutable. Do not use prior Stage03 graphs or ledgers as fresh scientific answers.

## Resolve meaning before symbols

Read one exact paragraph with all its atoms and parent claims, surrounding source
context and section heading. For captions/equations use their accompanying prose.
Identify meaningful scientific noun phrases, roles, quantities, methods,
nominalized processes and collections. Include pronouns and deictics such as
"it", "this version", "both treatments" and "the remaining component".

This is the established all-nouns pass, not a terminology-only dictionary. Resolve
short mentions to what they identify locally. A participant, estimate, report,
underlying state, experimental version and resulting quantity may be different
things even when their words resemble one another. Do not split established
scientific names into meaningless tokens or represent a whole claim as one noun.

Write a short concrete meaning for each local referent, in this paper's sense.
Collapse clear local aliases; preserve roles, ownership, input/output, version and
conditions needed to distinguish referents. Keep results out of definitions.
Classify an event/process as such rather than hiding it inside an object label.
Literal numerical values need not become concepts, but named quantities, units,
statistical measures and formula variables need appropriate local meaning.

Anchor the expression that identifies the referent, with its actual semantic
head. "Its accuracy" identifies an accuracy quantity, not the owning computer;
"its decision-making process" identifies a process. A judgement about a stimulus
is not an alias of the stimulus. Anchor participant pronouns themselves rather
than action clauses such as "you need to observe". Do not assign an identical
span to incompatible object/process meanings merely because both are related.

Keep this pass local and economical: do not create an entry for every finite
verb/action clause. Resolve scientifically identifiable nominal processes and
events needed as referents; relation/frame extraction comes later. A role phrase
may identify the existing object—for example, a named task described as the
control task—rather than a second role object. Do not multiply estimate/report/
process objects without distinct source referents. A hypothetical or expected
contrast can be defined without claiming that it was observed.

Use source context to expand references, not to silently add assertions to an
atom. Source-only anchors are allowed; they do not imply a new atom. If additional
raw source context resolves an antecedent, read it. Do not invent study procedures
or silently repair suspicious source statistics. Correct draft02 through the
explicit combined workflow; report disagreements with accepted02 for repair.

For a genuinely ambiguous reference, choose the most reasonable interpretation,
mark it guessed and explain the specific ambiguity. The final Ground stage will
flag affected atoms exactly `not understandable`. Ordinary context resolution is
not automatically a guess. Record a source/atom contradiction explicitly.

In shared runs, edit the combined `decisions.json` only; compilation generates
per-block drafts and matching full/compact outputs. Do not synchronize generated
files manually. The selector contract supports reviewed exact formula positions.

## Output and tools

Read [references/local-contract.md](references/local-contract.md) for the compact
draft format and script commands. The model decides meanings and anchors; scripts
expand exact occurrences, supply global local-entry IDs and validate source/claim
binding. Mechanical coverage is not proof that all scientific nouns were found.

Review every provided atom and source block. All repeated relevant source/atom
mentions must remain traceable. Check capitalization variants explicitly; exact
matching is case-sensitive and must not silently merge different senses. Include non-scientific exclusions when necessary
to distinguish intentional omission from a missing scientific mention. Publication
metadata and bibliography remain provenance; ordinary scientific role words are
not excluded just because they are not technical terminology.

Audit the local meanings against the source while context is present. Save
specific corrections. Finish local work only with declared block/claim coverage,
valid anchors and an honest account of guesses or source conflicts.

For independent batches, each worker owns complete paragraphs, their atoms and
local review. Workers do not spawn agents. The primary retains scientific
decisions and reviews every source block together with its claims and actual local
output for incorrect meanings and omitted referents. Worker self-review or a
sample of blocks does not replace this review. Direct focused corrections, inspect
the revised outputs, and accept each block before integrating. Record reviewed
block IDs, corrections and unresolved issues in the existing review trail. Keep local
explanations in the intermediate audit input; the global output will replace
most of that prose with Ground links.

Local meaning and Ground have different jobs. This pass resolves what each
mention refers to; it does not nominate a Ground entry for every noun phrase.
Ordinary words and understandable combinations may remain local-only later.
For example, resolve "this suppression" to the earlier suppression without
explaining the ordinary word or equating the action with the affected perspective.
Use plain words, preserve source terminology, and avoid combining cognitive
state and mental state into one category without contextual evidence.

## Stage 03A handoff

The integrated local artifact is consumed by the Ground skill's group build and
polish, rather than a separate polish pass for every noun. The Ground skill produces the
authoritative `paper.ground.json` and its companion audit. After Ground validation,
the Ground skill exports numeric binding and mention-span indexes for downstream
lookup. Compact indexes do not replace this local artifact: downstream work must
return to it for local meaning prose, source-only entries, local-entry provenance,
and any context not represented in the compact files. Local meaning detection and
Ground calculation remain separate jobs; compact export is deterministic
post-processing only. Deliver the combined compact local drafts and the expanded
local artifact with their hash audit. The Ground skill assembles the complete
matching delivery; see its compact contract.
