---
name: diana-paper-links
description: Build and review Diana Stage 04 paper-wide structures and precise scientific connections from reviewed local semantic graphs. Use after Stage 03B for original research papers, before reading transfer.
---

# Diana Stage 04 · Paper structure and connections

Use the [shared rules](../../CORE_RULES.md) once per run, the [runtime](../../pipeline/README.md)
and the [04 declaration](../../pipeline/AUTHORING.md#stage-04). Keep the prepared
`diana_version: 2` and `statement_grammar: 2`. Start from accepted 01–03B records,
input hashes and complete section inventories for original research papers.
For [focused runs](../../pipeline/WORKFLOW.md),
keep all claims in each selected paragraph and the full source for lookup.

## Five decisions in order

1. **Extend each part separately.** Read its original passages alongside 03B,
   including captions, abstract and Discussion where applicable. Follow the
   [authors’ argument](references/argument-review.md) through detailed statements,
   earlier inputs and later uses. Reuse exact local links and groups. Resolve
   branches and apparent isolates before forming larger families and blocks.
   Give each block a question or job. Preserve justified independent branches.
   When the authors switch to a different scientific question, record one
   short `motivation` on the first relevant node if its purpose would otherwise
   be unclear. Use `{"question":"What do the longest connections contribute?",
   "source_refs":["B225"]}` with the actual passage IDs. Keep this cue separate
   from the claim. Preserve the existing families, blocks, links and ranks.
2. **Clean up ownership.** Compare each statement with its parent and siblings.
   Give the same fact one home with all evidence. Distinguish operations,
   conditions, replications and conflicting findings. Separate topic
   containers from sourced parent claims. Split mixed records, log aliases and
   moves, and replace cross-part containment with supported links. For each
   apparent orphan distinguish an existing off-scope link from a missing one.
3. **Complete cross-part links.** Follow the authors’ reasoning at the most
   precise supported endpoints. Preserve each [relationship and reason](../../pipeline/GRAMMAR.md).
   Trace each finding through all producing work and derivation inputs. In a
   full paper each performed method must reach a result. A methods run may stop
   at a declared output. Record genuine gaps with affected IDs and source checks.
4. **Resolve rank and cycles.** Keep scientific direction, sibling arrangement,
   containment and reading order separate. Cover every node and scientific link
   in `structure.rank_review`. Classify each link as `order`, `reference` or
   `return`. Scripts derive ranks. Inspect every directed cycle against source
   and endpoints. Retain supported feedback. Resolve conflicts in containment,
   prerequisites and projected order without changing evidence to fit a layout.
5. **Review the graph.** The primary checks authored attachments, links, order
   and scope. An independent reviewer reads the original passages and local
   semantics with whole-part context **before** seeing the proposed graph.
   Compare expected chains with actual exact links and paths, including omissions
   inside connected chains. Resolve disagreements and validator flags from source.
   Check that the question, approach and main answer can be traced at Overview
   scale through their exact links. Keep independent branches independent.
   Record block dispositions and available supplements in the existing review.

## Acceptance

Apply the [graph and rank checks](references/contract.md#validation-and-review).
Verify claim coverage, endpoint scope, provenance, method paths and deterministic
rebuild. Correct errors in preserved revisions at the owning stage, search for
affected uses and recheck changes. Reuse unaffected accepted evidence.

Deliver `paper.links.json`, `paper.structure.json`, `validation.json`, decisions
and concise hash-bound review evidence. Report source coverage, reused and new
work, limitations and unresolved items. A pending source review remains incomplete.
Stage 05 uses this structure for reading and chooses the card presentation.
