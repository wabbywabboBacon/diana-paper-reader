# DianaSourceMap v0.5 contract

## Artifact roles

The immutable Stage 01 evidence bundle contains `paper.pages.md`,
`paper.positioned.json`, `paper.plain.txt`, `paper.diagnostics.json`, and
`bundle.json`.
The bundle is evidence, never a repaired source map.

The agent directly authors three normal artifacts from that evidence:

- `paper.source.json`: canonical Stage 01 result;
- `citation_candidates.json`: candidate evidence, resolution, and disposition;
- `layout_notes.json`: findings, PDF checks, reconstruction events, scope, and
  helper-owned review ledger.

The v0.5 field `source.assembled_file` remains required for downstream
compatibility. It must name `paper.pages.md`; it is an explicit legacy alias for
the immutable page-marked evidence view, not an assembled reconstruction.

## State dimensions

`source.extraction.mode` remains `native_text`, `ocr`, or `hybrid`.
`source.extraction.quality` is `provisional` until the required reviews and
audit pass, then `verified`. Top-level `status` is `incomplete` or `clean`.
These dimensions are independent. An OCR region used in a clean map must have
been visually reviewed.

## Fidelity

- The original PDF is authoritative; extraction views are fallible evidence.
  Resolve conflicting views and scientifically meaningful ambiguity against the
  PDF. Preserve uncertainty when the PDF itself does not resolve it.
- Preserve wording, inline markers, qualifiers, null or contradictory results,
  captions, reference wording/order, and page provenance, including source-authored
  errors, unusual wording or notation, and apparent inconsistencies confirmed in
  the PDF. Do not silently substitute what the author probably intended.
- Repair only a PDF-supported extraction or layout defect; do not paraphrase or
  interpret scientific content.
- Keep captions distinct, join only demonstrably continuous page-spanning
  paragraphs, and keep display equations together with uncertainty when needed.
- Use geometry or PDF evidence before changing manuscript order for a float.
- Record actual inclusions and user-directed exclusions per run. Do not apply a
  blanket reporting-form or content-type exclusion.

## Citation and figure invariants

Candidates are evidence, not scientific interpretation. Preserve all detected
citation families. Every candidate has a `mapped`, `rejected`, or `ambiguous`
disposition. Ambiguity prevents a clean map.

```text
mapped candidate -> exactly those REF IDs in its block.citations
every block.citations ID -> at least one mapped candidate for that block
```

Every emitted reference ID exists. Match author-year citations using the full
first-author surname and year suffix; never use fuzzy substring matching.

For every block, `figure_refs` equals the source-ordered unique parent IDs from
its explicit ordinary figure mentions. Support panels and plural lists/ranges;
exclude explicitly supplementary figures. A missing indexed ordinary figure or
table is a warning and makes the map incomplete.

The reader supplies paper-specific matching rules in
`layout_notes.json.relationship_rules`. Audit checks figure, table, and
supplementary links against those rules and verifies the referenced IDs exist.
Rules and examples are reviewed against the PDF and bound into the review
snapshot. See [relationship-rules.md](relationship-rules.md).

## Review and repair invariant

The same agent performs the full raw-bundle read and the complete baseline
source-map read. The raw read is every included `pages.md` page in order. The
source read is every saved block plus all metadata, relationship/provenance
fields, and reference raw entries in `paper.source.json`.

During a read, record findings without modifying the artifact under review.
Afterward, apply a coherent PDF-supported batch. Every batch records its
`components`, `reason`, `evidence`, and `recheck`. A bounded reread is valid
only when hashes prove unchanged components outside that closure. Candidate
ledger changes or global structural changes require a complete source read. A
new raw capture requires a new raw read; source-only repair does not.

Findings are paper-neutral review triggers, not rewrite authority. Retain a
`status` of `repaired`, `false_alarm`, or `resolved`, together with `reason`,
`evidence`, `recheck`, and pages when applicable. At a minimum examine
front-matter leakage, headings, statistics/equations, float and caption
boundaries, reference boundaries, supplementary mentions, and damaged
scientific tokens. PDF inspection follows the reader's judgment and concrete
evidence; these examples are not a closed checklist. Router output is advisory;
its silence is not correctness.

## Acceptance

`clean` requires strict JSON parse and v0.5 schema validation; unique IDs and
orders; valid section links; citation and figure/table invariants; complete
candidate dispositions; accepted finding statuses; no warnings; and a
hash-bound passing audit of the immutable bundle, source map, and required
review records. The helper records agent attestations but cannot assert that an
agent read content.

Use an explicit user budget when one exists. No default time boundary applies.
If the stated budget is exhausted, preserve evidence and retain `incomplete`.
