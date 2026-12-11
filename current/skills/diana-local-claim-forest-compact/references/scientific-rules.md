# Scientific rules

## Relevance and granularity

The Stage-01 paragraph defines the default local boundary. It may yield no claims, a standalone leaf, one tree, or several trees. Headings provide context and become evidence only when they assert useful scientific content.

Retain knowledge useful to understand, compare, reproduce, evaluate, interpret, or extend the science. Omit rhetorical transitions, publication furniture, generic importance rhetoric, and incidental details. Preserve material definitions, hypotheses, null/negative findings, robustness checks, limitations, and source inconsistencies.

Do not create claims whose only content is where or how a result/method is displayed (for example, “RT correlates are shown in Figure X” or “Panel A plots X against Y”). Keep relevant figure/table links in the scientific claim's evidence instead; if a block contains only display/navigation information, record a zero-claim reason such as “figure/table navigation only,” leaving its provenance in Stage 01. Review captions for actual scientific content: retain stated methods, comparisons, values, findings, and mechanistic interpretations, omitting only the display wording. Do not infer a relationship or result merely because variables are plotted together.

Start with a coherent assertion, then identify its independently useful components. Preserve both levels when the paragraph supports them: the parent expresses the shared scientific statement and children expose components useful for retrieval, comparison, qualification, or synthesis. Do not bury independently useful assertions inside a long leaf merely because they read coherently together.

Consider decomposition when components have scientifically meaningful differences in population, condition, comparison, outcome, direction, evidence, certainty, interpretation, or scientific role. Logical separability alone is insufficient; the distinction must matter scientifically. Keep material qualifiers and sufficient context in each child so it remains independently understandable.

For each paragraph, choose among a standalone claim, a parent with useful children, or independent roots. Related roots warrant a parent only when the paragraph itself expresses a coherent encompassing assertion; that assertion may be faithfully paraphrased rather than quoted. A topical label such as “Study methods” is not a scientific parent.

Methods describe meaningful operations/designs/measurements. Keep dose, timing, thresholds, and other parameters inside the operation they qualify unless independently useful. When a paragraph describes a coherent procedure with independently reusable operations, preserve the procedure and its component operations as a local tree. Do not flatten those operations merely because they occur in one procedure.

Related statistics may remain one result, but independently useful outcomes or robustness analyses can be children of its coherent parent. Stop before producing isolated numbers, grammatical fragments, or individual tests meaningful only inside a larger assertion.

For example, if one paragraph reports that two regions showed no significant treatment or target effects, with those null findings repeated under independent ROI definitions, useful local structure may be:

```text
Neither region showed significant treatment or target effects in the original or independently defined ROIs.
├── Region A showed no significant treatment, target, or interaction effects in the original ROI.
├── Region B showed no significant treatment, target, or interaction effects in the original ROI.
└── The null pattern was reproduced using independently defined ROIs.
```

Use this structure when regional comparisons and ROI robustness are independently useful and the source supports the full parent. Keep each family's statistics with its claim; do not turn each p-value into a leaf. Evidence for independent-ROI robustness must not be inherited by children restricted to the original ROIs. This is a granularity example, not a mandatory tree template.

A child must decompose its parent. Mere association, shared paragraph membership, or a method producing a result is not enough. Use separate roots for independent limitations, implications, or future directions. Global typed edges and paper-wide synthesis belong to later stages.

## Fidelity and evidence

Use only supplied Stage-01 scientific content. Preserve direction, population, condition, comparison, material quantitative details, and epistemic force. Do not strengthen association into causation, nonsignificance into equality, or possibility into certainty. Check quantitative interpretations against the actual stated values and reference levels.

Preserve errors or inconsistencies in what the paper reports; do not silently repair them. Explicit source definitions survive extraction even if Ground construction is deferred.

Evidence belongs to each individual claim. Select citations from their clause/sentence placement, and figures/tables/equations only when relevant to that assertion. Never inherit a parent's references or copy every reference in a paragraph to each child. A caption supports only its actual content. When attachment is ambiguous, preserve the ambiguity in the affected assertion or pending issue rather than invent precision.

## Roles and status

Research: `background_fact`, `hypothesis`, `method`, `result`, `interpretation`, `discussion`.

Review: `evidence`, `hypothesis`, `method`, `interpretation`, `discussion`. Literature-derived findings, definitions, mechanisms, and methods are `evidence`; `method` is reserved for the review's own methodology. Review-author synthesis is `interpretation`.

Use `discussion` for limitations, gaps, implications, and future directions. Definitions use the existing role appropriate to context, not a new Ground role.

Default status is `claim`. Set `tentative` only for explicit author framing such as exploratory, preliminary, nominal, or trend-level. Words such as “may” remain in the claim but do not automatically change status.

## Reconciliation and review

Merge only repeated assertions with matching scope, conditions, role, and certainty. Accumulate only supporting provenance. Keep local copies when a merge would create multiple parents or make a child a root. Do not weaken locality to achieve fewer nodes.

Before closing a batch, check granularity in both directions: are children merely fragments that belong together, or do long leaves/related roots hide useful source-supported hierarchy? Verify parent–child fit, retained definitions/null findings, accurate qualifiers/numbers, and claim-specific evidence. Check zero-claim decisions for omitted scientific content. Make corrections while the source is in context; no additional per-claim audit document is needed. Later review focuses on flagged ambiguity, changed claims, obvious repeats, and validation failures; systematic errors justify a broader pass.
