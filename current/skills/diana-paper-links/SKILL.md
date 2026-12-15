---
name: diana-paper-links
description: Build and review Diana Stage 04 paper-wide structures and precise scientific connections from reviewed local semantic graphs. Use after Stage 03B for original research papers, before reading transfer.
---

# Diana Stage 04 — paper structure and connections

Read [shared rules](../../CORE_RULES.md) once per run. Use the
[shared runtime](../../pipeline/README.md) for stage `04` as the normal execution
path. Read this stage's section of the [authoring guide](../../pipeline/AUTHORING.md)
and the stage-specific references directed below. Keep the
bundle layout with `skills/` beside `pipeline/` and the shared rules.
Use the [shared workflow](../../pipeline/WORKFLOW.md) for combined authoring and
full-paper, methods, results or one-claim run commands.

## Inputs and boundaries

Use reviewed source blocks, claim forest, local meanings, Ground references and
03B semantics. Preserve their files, IDs, source wording, local detail groups,
calculations and qualified frame references. Record input hashes. Start linking
with each complete prepared section inventory, including descendants and links
to other sections. Use exact pointers to open the underlying records and read
the original passages, including captions, abstract and discussion.

Paper-specific experiments, cohorts and combined treatment conditions are local
study identities, not scientific Ground definitions. Keep existing upstream
disagreements in the review record rather than silently changing 03A/03B.
Review-paper organization is not covered by this draft.

For a focused run, use the runtime's declared source selection and process all
claims in every selected paragraph, including retained neighboring statements.
Selection explicitly marks every original scientific block 0 or 1; a missing
decision is unreviewed, not an exclusion.
Bring in needed outside context through that selection; do not infer scope from
the graph produced. Preserve the complete Stage 01 source for lookup. Methods may
end at a reviewed method output using `scope_boundaries`; results and claim runs
retain their necessary producing methods and supporting chains. Full-paper
coverage rules remain unchanged. The runtime supplies `run_scope`.

Preserve the distinction between a topic container and a sourced parent finding.
When its children support a useful combined statement, record that statement and
its sources explicitly; do not present every organizational heading as a claim.
Retain precise child-to-interpretation evidence links instead of inventing a new
parent-level scientific arrow. Section labels must not hide otherwise relevant
connections during reading transfer or Focus projection.

## Ordered workflow

1. **Extend each part separately.** Read the whole part with its original passages
   and reviewed 03B statements. Sketch a few branching lines of reasoning or work,
   assign the detailed statements and existing exact local links, and revise the
   sketch whenever the source or assignments reveal a different structure. These
   chains are the actual graph, not a separate prose plan. Trace earlier premises
   and later uses, including concrete inputs to calculations and reused operations.
   Account for each statement as a chain step/branch, an attached detail, a real
   cross-part use or a reviewed independent item. Inspect breaks and apparent
   isolates; minimize unnecessary fragments without forcing joins or a chain count.
   Preserve existing local groups. Build larger paper-level families/blocks only
   after detailed links are established, and verify their endpoints survive.
   Background arguments converge toward questions.
   Each logical block serves an identifiable question or job, including its
   preparation, actions, analysis and supporting details as applicable. Shared
   preparation has one earlier canonical home feeding its consumers. A shared
   topic, software package or statistical category alone does not define a block.
   Methods group procedures accomplishing coherent work; experiments/workflows
   may provide enclosing groups. Distinguish the main workflow/argument from
   supporting operations and explanatory detail: extracted A/C claims are evidence,
   not a compulsory inventory of first-level nodes. Consolidate descriptions of
   the same scientific unit, preserving conditions and provenance. Use child
   nodes for distinct supporting operations/findings; notation, definitions and
   equivalent formulations belong to the unit they explain. Adding a parent
   wrapper above unchanged redundant peers is not sufficient. Results organize
   claims, supporting findings and their connections. Build the section's
   developing argument alongside its hierarchy: trace which specific statements
   are compared, explained, tested, replicated, extended or interpreted across
   paragraphs and subsections. Read [argument review](references/argument-review.md)
   for the source-led procedure and optional example shapes. Follow the author's
   reasoning without demanding necessary/sufficient proof or completing missing
   reasoning yourself. Review Discussion independently, then place its content according
   to meaning. Reuse local semantic groups; do not impose one universal tree.
2. **Clean ownership and audit orphans.** Background, Methods and Results must
   not contain one another. Move method/background content out of result
   containment into its proper home, completing that home from the supplied
   source. For every apparent orphan, distinguish an existing but off-scope link
   from a genuinely missing supported link; retain that distinction in the review
   record rather than repairing either by proximity. When two records represent
   the same thing, retain one canonical identity and all provenance; keep an alias
   ledger. When a record mixes different things, split it explicitly. Replace
   removed cross-part containment with the actual supported relation.
3. **Complete cross-part connections.** Link at the most specific supported
   endpoints. In a full-paper run, every performed-method chain must eventually
   reach a reported result; a methods run may reach its declared method-output
   boundary. Every reported result must trace its producing work. A reviewed
   derivation may carry this trace through earlier results; ordinary relatedness,
   containment and arbitrary paths do not. Preserve any intervening analysis and
   all actual inputs when a result uses several branches. A cycle cannot provide
   its own missing input origin. Use the contract's explicit coverage markers.
   Prefer the proper experiment-specific analysis or procedure over a generic
   experiment label or an earlier general analysis group. Earlier procedures can
   reach a result through later analyses; no direct edge from every earlier step
   is required. Source context may establish a connection without an explicit
   linking sentence. A shared topic, nearby wording, shared Ground ID or
   containment never establishes a directional arrow.
4. **Record order and inspect cycles.** Preserve source-supported logical order
   and independence relationships, including checks that precede or follow a
   finding according to their actual role/dependency; do not impose a universal
   checks-first order. Audit every detected directed cycle against its source and
   endpoints together: retain genuine supported feedback, correct unsupported
   arrows or mixed groups, and keep containment acyclic. Grouping or relatedness
   alone never justifies reciprocal arrows. Record reviewed precedence separately
   from scientific edges. Logical dependencies govern order; source order orders
   peers without turning them into dependencies. Parts read Background → Methods
   → Results → Discussion. Retain genuine cross-part returns as scientific links,
   not forward-order constraints. Check that block membership admits this order.
   Complete `structure.rank_review`: explicitly list every reviewed node ID and
   classify every scientific link as `order`, `reference` or `return`. Group link
   IDs sharing a reviewed basis; do not write per-card rank essays. Include both
   operational and explanatory prerequisites. Code derives missing precedence,
   sibling ranks and owning block/family accounting. Missing review is not peer
   status. Resolve conflicting independence metadata and collapsed-family/block
   projection conflicts without changing exact scientific endpoints.
5. **Review and validate.** Primary review checks every authored attachment,
   connection and order decision against source context, conditions, direction
   and identity. An independent reviewer first reads original passages with local
   semantics and sufficient whole-part context, then compares the expected chains
   against the built graph. Check omissions within connected chains as well as
   across paragraphs. Reuse exact local relations rather than author duplicate
   copies; identify the actual relation/path satisfying each reviewed connection.
   Record each block's existing, recovered or unresolved connections, including
   off-part connections and justified independent branches. Check available
   supplements for missing information; record what was actually available.
   Run the graph validator and inspect its affected-node
   diagnostics against the source. Correct verified errors, then recheck. Keep
   genuine source gaps explicit; pending review is not completed review. Correct
   an upstream meaning error in a preserved new revision, search for newly relevant
   uses, and update only affected downstream work. Do not rerun unaffected semantic
   extraction. Graph calculations flag structural problems; they cannot infer an
   unrecorded scientific input or establish scientific completeness.

Use [the shared symbol vocabulary](../../SYMBOLS.md) for readable relations.
Keep existing `kind`/`relation` fields; a concrete source-supported dependency
deserves a link, while shared topic or proximity alone does not. Use clear short
verbs such as supports, challenges, explains, produces or precedes when accurate.
Procedure coverage markers remain exact even when reading presents a next step.

## Relationship rules

For new runs use [v2 link declarations](../../pipeline/GRAMMAR.md) and
`diana_version: 2`. At the exact statement endpoints, follow the authors'
reasoning even where a different interpretation seems preferable. Keep an
unsupported step visible and identify missing evidence. Record one specific
reason per connection. Preserve multiple meanings between the same cards.
Keep the prepared `statement_grammar: 2` marker and exact frame addresses.
A grouped operand may point to an existing result for inspection. This
pointer alone supplies no evidence for a new scientific connection or rank.

- Process records input, output or next. Supports and Challenges point from
  evidence to the claim. A confirming repeat result supports the earlier claim.
- Explains goes from a proposed explanation to what it explains. Motivates
  goes from a question, gap or observation to the investigation it prompted.
- Use Reference for pointers. An answer points back to its question and never
  imposes precedence. Record procedure order independently of a return link.

- Containment is acyclic; scientific cross-links may cycle. A shared method or
  finding has one identity, even if used by several claims.
- Assign roles by meaning, not by whether an item has children. Related findings,
  interpretations and future tests do not automatically become parts of one
  another; use their actual reasoning links or a meaningful shared group.
- Keep containment, sibling arrangement, reasoning and study connections distinct.
  Named arrangements remain `sequence`, `simultaneous`, `either`, `independent`.
  A completely reviewed ranked container may use `arrangement: null` when no
  family-wide arrangement applies: A → B can coexist with independent C. Its
  exact prerequisites still determine ranks. This does not change Stage03B's
  arrangement vocabulary. Sequence needs procedural evidence; prose order alone
  is insufficient. Explanatory prerequisites belong in reading order without
  turning an argument into a procedural sequence.
- Scope is explicit. If M1 produces F1 and M2 produces F2 under claim C, retain
  those two exact edges. Gathering them at C in a later overview does not make
  both methods apply to every child. Shared methods/settings require reviewed,
  enumerated applicability; containment alone never propagates them.
- Preserve assertion type: questions, predictions, findings and interpretations
  remain distinguishable. A method described inside Results stays a method.
- Missing links carry their affected IDs, reason, source checks and status:
  `review_incomplete`, `supplement_needed`, or `checked_unresolved`. A future reader
  can outline those items in red; this stage does not generate UI warning text.
- Treat an off-scope existing link and a missing supported link as different audit
  outcomes. Do not create a link merely because two nodes share a topic. For
  every directed cycle, retain the source audit, endpoint inspection and resulting
  disposition in the review record.

## Deliverables

Review each part's initial structure as a reader: what is the main work or
argument, which distinct steps support it, and which content only explains a
step? Record the source-backed ownership and exact connections once, before
Stage 05 decides card/detail presentation. A colored block alone does not supply
this hierarchy. Use scientific role to decide first-level placement.

Provide structure from which an overview can explain the question, approach
and main answer. Preserve links at their specific endpoints so collapsed
families can expose the supported connections. Do not manufacture arrows or
parent claims to make the overview connected; retain independent branches.
Stage 05 reviews soft card-count targets and selection against this structure.

Write `paper.links.json`, its `validation.json`, and the existing concise
source-linked review evidence. Retain authored decisions and hashes so the same
reviewed inputs rebuild byte-identically. Use `scripts/validate_links.py` with the
semantic file and packet directory. It calculates method/result paths, represented
derivation branches, fragments, isolates and cycles, and validates exact scopes.
Review candidates lead to focused source inspection and repairs, not an additional
prose report. Do not author a second matrix or a new mandatory expected-input list.
The contract defines statuses, diagnostic dispositions and CLI exit codes.

For ranked reading transfer, also deliver the reviewed `paper.structure.json`
declaration specified in the contract: complete logical-purpose block membership
and exact precedence constraints. Make these decisions once for the paper, not
separately for every Focus view. Stage 05 calculates structural addresses and view
selection from this declaration. Use exact child method→child finding links;
collapsing either family rolls displayed endpoints upward without creating a new
scientific link or copying a sibling's method onto another child.

Review inherited pending references as candidates. Record identified graph
targets, unresolved source ambiguities, unavailable figures/supplements and
external citations separately. Identifying a text reference does not mean its
figure image or external source was inspected, or that it needs a scientific edge.

The graph plus unchanged 03B data supplies the separate reading-transfer stage.
This skill does not choose screen layouts, hide links, rewrite card faces, install
skills or change the viewer. Report reused versus newly authored material,
unresolved items, source coverage and validation limits. The reading stage carries
reviewed order into its declaration; it does not re-infer order on each view.
