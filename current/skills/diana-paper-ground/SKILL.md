---
name: diana-paper-ground
description: Reconcile Diana local meanings into scientific definitions and exact mention mappings, then build the single-paper Ground Tree with topics, prerequisites and reading help.
---

# Diana paper-wide Ground

Read [shared rules](../../CORE_RULES.md) once per run. Use the
[shared runtime](../../pipeline/README.md) for stage `03a-ground` as the normal execution
path. Read this stage's section of the [authoring guide](../../pipeline/AUTHORING.md)
and the stage-specific references directed below. Keep the
bundle layout with `skills/` beside `pipeline/` and the shared rules.

Input is a reviewed
local meaning artifact bound to Stage 01/Stage 02 and the declared run scope. A full
run reconciles the paper; a focused run reconciles selected local meanings and
retains its scope label. Source lookup remains available outside that scope.
Build definitions, both Ground Tree indexes and reading help in the same 03A run. Read
[references/ground-contract.md](references/ground-contract.md) for drafts,
then [references/ground-tree.md](references/ground-tree.md) before group review. Use
[references/compact-contract.md](references/compact-contract.md) when exporting
the downstream indexes.

## What Ground means

A Ground entry is a precise, plain-language explanation of an actual paper meaning. For a measure,
define what is measured, its inputs and its source-supported calculation. Reuse
the definition across experiments when operational meaning is unchanged; different
meanings/calculations require separate entries. Matching formulas alone do not
override different meanings. Do not add a generic dictionary definition of
"accuracy" instead of defining the paper's actual measure.

Explain scientific concepts, methods and operationally distinct measures. A
definition should describe comparable scientific meaning when the same term is
used in another paper. The paper's precise operation still matters; do not replace
its actual measure with a dictionary gloss.

Named experiments, particular datasets, treatment combinations, selected
stimulation sites and selected analysis regions are local study identities.
For example, Experiment 1 stays local; TPJ and ROI can be Ground definitions,
while the particular TPJ ROI selected in this analysis stays local. A generated
reference distribution stays local; its resampling or permutation method may
have a scientific definition. Preserve the object's short local explanation and
canonical local referent, including members of collections.

Familiar
words such as mind, brain and person do not need separate entries unless a
special scientific meaning requires one. Ordinary combinations such
as "suppression of the self-centered perspective" do not become Ground: define
the specialized perspective, and preserve the action in the source/local meaning.
A combined term with its own necessary meaning or calculation, such as residual
AUC, can qualify. Do not build an ontology of every noun phrase.

Keep sham-with-oxytocin as a local condition. Define sham stimulation and oxytocin
separately and link only the exact component words to their definitions. Verify
that the component definitions actually exist before removing a combined entry.
Neither component is an alias of the complete condition; a later “this condition”
retains the local condition identity. Negated component expressions still retain
their negation in the original local phrase. A scientific system's definition
must not turn this study's selected members into a universal member list.

Use direct words and short sentences. Explain the operation or meaning rather
than merely repeat the name, software, settings or a vague synonym. Keep results,
bookkeeping, and unnecessary contrast/caveat prose out of definitions. Preserve
different source terms such as cognitive state and mental state unless their
equivalence is established in that context; do not create an unexplained "or"
umbrella. A particular occurrence may refer to a more specific state such as
decision confidence when the source establishes that reference.

Sharing a definition does not equate observations, values, people or stimulus
instances. Keep the necessary occurrence, experiment, condition and role bindings
in minimal mention/context records. Preserve the local identity distinctions.

Put characteristics identifying a particular study object in its local meaning.
Include in Ground only distinctions needed to define the scientific method,
operation or version. Ground is not a collection of results, incidental properties or copied
claims. Preserve the source-supported operation needed to identify a quantity and any
essential explicit formula, including parentheses, in its definition. In the tree,
record the inputs, action and output that distinguish a calculation. Stage 03B
still represents each occurrence in its full statement. Preserve existing supported
calculation data when supplied. Never invent an unreported formula, model family,
parameter or preprocessing step. 03B receives original wording and resolved
references together; replacing words must not erase the original text or scope.

Definitions may reference other Ground definitions. The linked system must be
understandable to a reader with basic scientific knowledge outside the field—for
example, a physicist reading about viruses. Add concise prerequisite scientific
explanations when needed, distinguish their standard explanatory basis and verify
non-obvious details with primary sources. Explain the paper's actual meaning;
do not expand into an unrelated textbook. Definitions must add meaning rather
than form empty circular aliases.

Every definition reference must select literal words or a phrase in that
definition and point to the meaning of those words. A shared topic is insufficient.
For example, "Neurosynth" can reference the platform; "Neurosynth activation map"
must not identify the platform as though the map and platform were one thing.
Use plain explanations without links when no prerequisite term remains.

## Candidate review

Embed name + local meaning + distinguishing context once with the supplied pinned
model/cache. Retrieve candidate neighbours and explicit label/alias candidates.
Similarity proposes comparisons, never equivalence. No vector database is needed
for this paper-sized artifact. Cache vectors and bind them to local content hashes.

Build and polish a candidate group together, using its resolved local meanings
and necessary source context. Reuse the group's accepted definitions and review
their consistency as a group; do not add an independent polish pass for every
local noun. A group is a review batch, not a decision to merge its members.

During this review apply the same selection test to the broader class and
distinguishing features of the shortest sufficient definition. Reuse confirmed
exact references and record qualifying direct meanings in `definition_roles`.
Stop at each linked meaning. Preserve the full operation separately, including
intermediates. Capture the Tag, topic, related entries, conditions and sources
with each definition. Resolve targets once the inventory is stable.
Every paper Ground needs a meaningful Concept, Quantity and Method
connection. Supplementary entries need only their defining dependencies. Write
Explanation, Example and Why in English for both kinds after settling the science.

Review candidate groups against local meanings and original source. Decide whether
entries share one operational definition, identify different things, or need a
standard prerequisite. Avoid transitive chain-merging from numerical scores.
Inspect missed matches outside candidate neighbours, especially abbreviations,
short references and differently worded definitions. A nearest neighbour may be
unrelated; a singleton definition is valid.

Give every local entry a disposition. Specialized scientific meanings bind to Ground;
ordinary or understandable compositional meanings may stay local-only. A local
reference such as "this suppression" identifies an earlier action without teaching
the ordinary word suppression or generating another Ground. Preserve the action
rather than equating it with the perspective being suppressed. Exact component
words inside a local-only mention may link to Ground through surface references.
Keep a short local meaning only when needed to resolve its referent or scope.
Coordinated expressions may point to
member definitions as a collection; create a group Ground only when that group
has scientific identity. Source-only mentions are legitimate and do not create
invented atom ownership. Non-scientific exclusions need a reason.

If a reference remains genuinely ambiguous, choose the most reasonable target,
mark that mapping guessed with the reason, and flag affected atoms exactly
`not understandable`. Do not promote the guess to confirmed identity. A guessed
mention link does not automatically invalidate the target definition. Keep
source/atom mismatches explicit without rewriting the input artifacts.

## Completion and review

The primary reviews every Ground candidate group and its accepted definitions,
local dispositions and occurrence bindings. Check false aliases, omitted
referents, individual collection members, repeated mentions, scope/ownership,
definition sufficiency and exact-word links. Combine this with the local skill's
required primary review of every source block and its claims. Delegate focused
repairs, inspect the results, and record group/block coverage, corrections and
remaining source ambiguities in the existing audits before acceptance. Worker
reports and structural validation cannot replace primary semantic review.
Build and polish groups together; do not add a separate polish pass for each noun.

The base paper output contains compact Ground definitions, minimal exact
mention bindings (including local-only resolutions) and atom flags. Definition
objects contain id, name, definition, exact-word references and optional essential
calculation data. Keep evidence_blocks, evidence_local_ids, local_ids, explanatory
basis, external citations and other provenance in the companion audit JSON.
Preserve the
full local input as an intermediate audit artifact rather than copying every
local meaning into the final JSON.

Check exact source/hash binding, complete local-entry dispositions, known Ground
and calculation references, definition sufficiency/dependency closure and correct
guessed-reference flags. Read original source for difficult identities, measurement
calculations and conflicts. Report remaining limitations and guesses explicitly.

After audited Ground, run the deterministic compact export described in
[references/compact-contract.md](references/compact-contract.md). Keep
`paper.ground.json` as the authoritative output; compact files are additional
read-only handoff indexes for downstream skills. Deliver both compact authoring
files, expanded outputs, numeric indexes and their matching hash manifest using
the compact contract. Review remaining source ambiguities explicitly.

Accept the base inventory, then run the [tree commands](references/ground-tree.md#build-and-verify)
before handing off to 03B. This requirement covers full and focused runs.
Repair every reported gap in this run, check the full selection again and deliver
the validated companion directory beside the base outputs. Preserve accepted files.

## Reading help

Make the definition itself plain and direct for a reader with basic scientific
knowledge outside the field. Say what the concept is and what it means; for a
quantity, explain what its value tells the reader and how it is calculated when
useful. Do not replace unfamiliar terms with equally unfamiliar synonyms. Keep
the paper's operational definition precise; distinguish general background from
the particular implementation used here. Keep reading text out of embeddings,
identity, links, grouping and ranks. Reuse the tree explanation and illustrative
example for original IDs if supplying the reader's optional `reading_help` defined in
the [Ground reading supplement](../../pipeline/READING.md#ground-reading-supplement).
Formula stories belong to Stage 05's separate Equation help: they explain why a
calculation is used, what goes in, what happens and what the answer means. They
do not create new Ground entries or participate in embedding/binding.
