---
name: diana-source-map
description: Convert one scientific PDF into a source-faithful, auditable Diana Stage 01 source map. Use for born-digital, scanned, or hybrid scientific PDFs when ordered prose, captions, references, citation links, figure/table links, and page provenance must be preserved before later Diana atomization or graph-building. Do not use this skill to summarize, interpret, atomize, or build scientific relationships.
---

# Diana Stage 01 — Source Map

Read [shared rules](../../CORE_RULES.md) once per run. Use the
[shared runtime](../../pipeline/README.md) for stage `01` as the normal execution
path. Follow the mandatory source contract and review-protocol reads below. Keep the
bundle layout with `skills/` beside `pipeline/` and the shared rules.

**The original PDF is the source authority.** Bundle components are fallible
extraction evidence. When evidence views conflict or a scientifically meaningful
detail remains ambiguous, resolve against the PDF. If the PDF itself cannot
resolve the ambiguity, preserve the uncertainty rather than guessing.

**Preserve source-authored errors and unusual details.** Retain unusual wording,
notation, and apparent inconsistencies when confirmed in the PDF. Repair
extraction errors only; do not silently correct what the author probably intended.

Create a source-faithful Stage 01 map from exactly one local PDF. One agent
reads the whole paper. Do not divide reading or reconstruction among agents and
do not add a user review as an acceptance safeguard.

Read [contract.md](references/contract.md) and
[review-protocol.md](references/review-protocol.md) before starting. Validate
the normal source map against [source-map.schema.json](references/source-map.schema.json).

Register the finalized source bundle through the shared runtime; registration
does not perform either required complete read. The native commands below retain
the full evidence-capture and review workflow.

## The eight-step route

### 1. Capture an immutable evidence bundle

Start a fresh output directory and run:

```powershell
python scripts/diana_source_map.py capture PAPER.pdf --output-dir DIR
```

The capture must retain an immutable bundle with:

```text
paper.pages.md        # page-marked reading view
paper.positioned.json # spans/coordinates and other positioned evidence
paper.plain.txt       # unpositioned extraction view
paper.diagnostics.json # extraction, coverage, and anomaly-router evidence
bundle.json           # component hashes and capture manifest
```

`pages.md` is the primary reading view, not an assembled reconstruction. Never
overwrite a bundle component to repair it. A later capture is a new bundle and
requires a new raw review. The router's diagnostics advise where to inspect;
the reader independently judges scientific and layout anomalies. A missing
router flag is not evidence of correctness, and a flag is not proof of error.

Capture should use `pdf-inspector` by default. If it is unavailable, report its
missing dependency honestly; do not imply capture completed. Select source
channels from the evidence rather than forcing native text first. Recover usable
native text before OCR where possible, use OCR only where needed, and visually
review every OCR-derived region used in the source map.

### 2. Read the raw bundle completely

Open `paper.pages.md` from disk and read every included page sequentially.
Record findings, PDF checks, page inclusions/exclusions, and anomaly decisions
in the evidence ledger. Do not repair bundle files during this read. Record the
completed read immediately:

```powershell
python scripts/diana_source_map.py record-review DIR --kind primary --reader NAME --statement TEXT
```

The user may exclude named content for this run; record the exact exclusions.
Do not impose a universal exclusion for reporting forms, tables, captions,
appendices, or other content classes.

### 3. Form repair batches from evidence

Compare suspicious passages against the PDF or positioned evidence and prepare
coherent, source-supported repair batches. A repair corrects extraction or
layout recovery only; it never paraphrases, interprets, selects claims, or
changes scientific meaning. Preserve qualifiers, negative findings, citations,
captions, provenance, and reference wording.

Local corrections are the default. Broader native reconstruction may be used
automatically only when the evidence justifies it. Record its reason and pages,
then expand review scope accordingly. Never infer the need for broad repair
from page count alone.

### 4. Recheck the invalidated scope

Before a saved source baseline exists, recheck each repair batch directly
against its recorded evidence, findings, and required PDF inspections. After a
saved source baseline, use the review helper to inspect the minimum required
scope since that review:

```powershell
python scripts/diana_source_map.py inspect-review DIR
```

For a local text correction, reread the changed block and adjacent context. A
section-link or block-kind change requires the section. A reference or
figure/table change requires its affected index and dependent blocks. Candidate
ledger changes, global index/order mutations, or `--global-repair` require a
complete source review.
Record the agent's actual reread with `record-review`; the helper stores an
attestation and verifies hashes, but never claims it performed the reading.
PDF inspection is triggered by material disagreement between extraction views
or the reader's independent judgment: suspicious statistics, notation, units,
signs, references, ordering, geometry, captions, equations, or OCR content.
These examples are not an
exhaustive or rigid checklist.

### 5. Author the normal source map directly

After raw review and evidence-backed batches, the agent writes these ordinary
Stage 01 artifacts directly from the bundle and repair evidence:

```text
paper.source.json
citation_candidates.json
layout_notes.json
```

Do not create an assembled-text artifact or use a helper that automatically
rewrites the whole paper. Preserve v0.5 schema compatibility: the legacy
`source.assembled_file` value is `paper.pages.md`, explicitly documented as an
immutable page-marked evidence alias rather than an assembled reconstruction.

Before the source review, fill `layout_notes.json.relationship_rules` from
the paper's actual figure, table, and supplementary naming conventions.
The same reader authors the patterns, label-to-ID mappings, and source examples,
then checks both the rules and every block's links against the PDF.
See [paper relationship rules](references/relationship-rules.md) for the format.
Audit compares all three relationship fields with these paper-specific rules.

### 6. Complete the baseline source review

Read the saved `paper.source.json` literally and sequentially: every block,
all metadata and provenance/relationship fields, and every reference raw entry.
Read all included references even where their prose duplicates the raw bundle.
Record this as a `source` review. A schema check, search, sample, or helper
output is not a read.

### 7. Make bounded final repairs and rereads

Apply only a coherent batch, then rerun the required scoped review. The review
record must prove unchanged components outside the dependency closure. A
structural or global change invalidates broad review and requires a complete
source review. Do not automatically reread the raw bundle unless the bundle
itself changed through new capture or restart.

Use only an explicit user-provided time or effort budget. There is no default
15-minute stop. If a stated budget expires, preserve the evidence and report an
incomplete result rather than abbreviating a required read.

### 8. Audit and accept

Run:

```powershell
python scripts/diana_source_map.py audit DIR
python scripts/diana_source_map.py finalize DIR
```

Acceptance is hash-bound. The audit checks the raw-bundle hashes, normal source
schema and invariants, candidate ledger, findings, baseline/full and bounded
review records, and scope closure. `finalize` may mark a map clean only after
the mechanical audit passes; otherwise retain `status: incomplete` with exact
residuals.

## Review records and commands

```powershell
python scripts/diana_source_map.py record-review DIR --kind primary --reader NAME --statement TEXT [--components key ...]
python scripts/diana_source_map.py record-review DIR --kind source --reader NAME --statement TEXT [--components key ...]
python scripts/diana_source_map.py record-review DIR --kind bounded --reader NAME --statement TEXT [--components key ...]
```

`primary` records the complete raw `pages.md` read. `source` records the
complete normal-source review. `bounded` records a recheck allowed by the
invalidation rules. `--global-repair` on `inspect-review` or `record-review`
requires a full source baseline. See the protocol for the repair, review, and
component rules.

## Scientific fidelity and relationship rules

Use `null` for unknown scalar metadata. Use `[]` only after the relationship
class was examined and confirmed empty. Never invent metadata, prose, citations,
figures, tables, references, page locations, or relationships.

Capture citation candidates before resolving them. Preserve the existing
families: superscript numeric, bracketed numeric, parenthetical numeric,
author-year, mixed, and unknown. Every candidate is mapped, rejected, or
ambiguous; ambiguous candidates prevent a clean map. Preserve the
bidirectional candidate-to-block citation invariant.

Map ordinary figure mentions, including panels, lists, and ranges, to their
parent figures; exclude explicitly supplementary figures. Keep captions
separate from prose, preserve source order, keep display equations together,
and use visual/positioned evidence before relocating floats. `unflagged` means
only that no router condition fired, never that the text is accepted.

## Non-goals

Do not summarize, interpret, atomize, select useful knowledge, create Ground,
or build a graph, hierarchy, or scientific edges. Stage 01 preserves and
normalizes source evidence for later Diana stages.
