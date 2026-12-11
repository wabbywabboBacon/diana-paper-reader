---
name: diana-local-claim-forest-compact
description: Convert a reviewed Diana Stage-01 source JSON into a local claim forest using compact drafts, subsection batches, and source-bound validation. Use for Stage-02 extraction of research or review papers.
---

# Diana Stage 02 — compact draft workflow

Read [shared rules](../../CORE_RULES.md) once per run. Use the
[shared runtime](../../pipeline/README.md) for stage `02` as the normal execution
path. Read this stage's section of the [authoring guide](../../pipeline/AUTHORING.md)
and the stage-specific references directed below. Keep the
bundle layout with `skills/` beside `pipeline/` and the shared rules.

For new work follow the [combined workflow](../../pipeline/WORKFLOW.md): declare
every source block's 0/1 selection, draft claims, then resolve their local meanings
in the same worker context. Keep both output contracts and primary source review.
Ground and 03B semantics remain separate from this batch task.

Preserve coherent scientific claims and their useful local hierarchy. A coherent parent can retain independently useful child claims; coherence does not require a single leaf. Output remains DianaClaimForest v0.1.

Read [scientific rules](references/scientific-rules.md) once before extraction. Use the command help and [draft contract](references/draft-contract.md) when preparing fragments. Execute scripts without loading their implementation into model context unless debugging.

## Run

Use one reviewed DianaSourceMap v0.5 JSON as the scientific input. Retain its IDs. For a fresh extraction, do not use earlier atomizations, forests, or paper-specific extraction scripts as scientific input. Choose a fresh output directory.

The shared runtime prepares and compiles the compact decisions. For native
compatibility or diagnosis, these commands are relative to this skill's folder:

```powershell
python scripts/diana_compact.py prepare SOURCE WORKDIR
python scripts/diana_compact.py integrate SOURCE OUTPUT FRAGMENT... --manifest WORKDIR/manifest.json --paper-type research
python scripts/diana_compact.py validate SOURCE OUTPUT
python scripts/diana_compact.py stats OUTPUT
```

Use `review` for review papers. Integration validates before publishing the output. A fresh output path is preferred; inspect CLI help for overwrite options.

1. Prepare once. Inspect the manifest summary, including automatically accounted blocks. Only explicit, trusted furniture classifications may be excluded mechanically. Unclassified reference prose remains available for review; do not build a heuristic classifier during a run.
2. Read each prepared batch once. Batches share subsection context but each paragraph still yields its own roots or a zero-claim reason. Do not invent a batch-wide parent. Read boundary neighbors only when needed to resolve references or conditions.
3. Draft and review the batch while its source is in context. Check both excessive splitting and missing hierarchy: inspect long leaves and related standalone roots for independently useful components under a source-supported coherent parent. Apply the granularity criteria in the scientific rules. Check qualifiers, quantitative meaning, citation attachment, and parent–child fit; retain scientific definitions. Save only the compact fragment; avoid an additional narrative explaining every decision.
4. Fix issues in that fragment before moving on. Keep a brief pending-issues list only when there are unresolved questions; no per-claim audit essay or compulsory second agent pass.
5. After all batches, make one bounded reconciliation pass for obvious repeats noticed during extraction. Reuse the same assertion wording only after checking scope, role, certainty, conditions, and meaning. Leave uncertain matches separate; do not run exhaustive pairwise or fuzzy comparisons. The integrator handles exact compatible repeats.
6. Integrate and resolve reported structural errors. Inspect summary counts and any pending issues. If a section contains long compound leaves or many related roots but almost no hierarchy, spot-check its granularity against the source; a low parent count alone is not an error or a reason to invent parents. Revisit affected claims and their sources after substantive changes; do not reread the whole paper and forest by default. Expand review only if errors suggest a systematic problem.
7. Deliver the final JSON with a short count/coverage report and any material limitations. Validation proves structure and binding, not scientific fidelity. Batch semantic review must be completed before calling the work finished.

## Stage boundary

Stage 02 keeps source-provided definitions as ordinary claims using the paper-appropriate role. In combined authoring, finish those claims before drafting the separate 03A-local meanings. Paper-wide Ground reconciliation follows local review; 03B then builds the semantic graph. Do not add textbook explanations or generate Ground inside the claim forest. Source wording and ambiguity remain visible.

## Efficiency decisions

Compact authoring saves repeated IDs, context, binding, defaults, and empty arrays; the script restores the detailed output. Claim-specific references are always selected by the model. Prepared batches are the primary reading input: avoid separately dumping the full source JSON, ledger, expanded fragments, and final JSON into context.

Token savings must come from bookkeeping and reduced repeated reading. Do not reduce scientific structure to shorten the output: useful parent–child trees remain useful in compact JSON. Neither claim count nor parent count is an optimization target. Apply the same granularity rules in delegated batch instructions; do not substitute requests for fewer claims or faster drafting.

Only explicit trusted furniture classifications may be excluded mechanically.
