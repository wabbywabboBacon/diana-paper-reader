# Stage 01 review protocol

This protocol defines the helper-visible evidence required for audit. It does
not turn helper output into evidence that an agent performed a read.

## Bundle and ledger

`capture` writes `bundle.json` with SHA-256 hashes for `pages.md`, positioned
JSON, plain text, and diagnostics. It initializes `layout_notes.json` with:

- `included_pages` and `exclusions`;
- `findings`: `status` (`repaired`, `false_alarm`, or `resolved`), `reason`,
  `evidence`, `recheck`, and optional `pages`/`no_text`;
- `pdf_checks`: `pages`, `region` (`full_page` or a location), `reason`, and
  `result`;
- `reconstruction_events`: `reason`, `evidence`, `pages`, and `recheck`;
- `ocr_pages`: integer page numbers that required visual checks;
- `repairs`: `components`, `reason`, `evidence`, and `recheck` for every
  source-map repair batch;
- `relationship_rules`: reader-authored paper rules, initially null until filled;
- `review`: helper-owned records and component snapshots.

The candidate ledger retains marker evidence, detected family, block/region
locator, resolution, disposition, and cited reference IDs. All arrays reflect
what was examined; unknown scalar values remain `null`.

Use `scope: "global"` on a global reconstruction event. Findings may remain
`pending` while work is unfinished; audit accepts only the resolved statuses
above. A capture API failure needs a resolved finding with `extraction_stage`
matching its diagnostics entry, explaining recovery or why the missing view
does not prevent a faithful source. Exclusions are objects with `pages` and
the exact `user_instruction`. Every candidate needs `id`, `text`, `page`,
`status`, `reason`, and context or an `evidence` locator; mapped candidates also
need `block_id` and nonempty `references`.

## Required review records

Use `record-review` only after the named reader completed the stated work.
`--statement` is the reader's attestation, and `--components` identifies the
reviewed component keys. The helper records that statement and hashes; it does
not claim to have read the PDF or artifact.

Snapshot component keys are `blocks/ID`, `references/ID`, `figures/ID`,
`tables/ID`, `supplementary/ID` where an index ID exists, and the metadata keys
`paper`, `source`, and `warnings`. Supply the component keys reported by
`inspect-review` for a bounded record.

- `primary`: complete sequential read of all included pages in `pages.md`.
- `source`: complete sequential read of the normal `paper.source.json`,
  including metadata, provenance/relationships, all blocks, and all references.
- `bounded`: scope-specific reread after a recorded repair batch.

The first clean candidate needs both `primary` and `source` records. A bounded
record is additional evidence, never a substitute for a missing baseline.

## Invalidation and minimum scope

Every repair batch declares `components`, `reason`, `evidence`, and `recheck`.
`inspect-review DIR` reports the minimum reread scope only after a saved source
baseline. Before that baseline, the agent rechecks the repair directly using
its recorded evidence, findings, and required PDF inspections.

| Change | Minimum reread |
| --- | --- |
| Local block text | Changed block and adjacent context |
| Block kind or section link | Affected section |
| Citation/reference or figure/table index | Affected index and dependent blocks |
| Relationship rules, candidate ledger, IDs, order, section order, global reconstruction, or `--global-repair` | Complete source map |

Broader native reconstruction is allowed when justified by evidence. Record the
reason and affected pages, then use its real dependency closure; page count is
not evidence of global scope. A global reconstruction requires a corresponding
`reconstruction_events` entry. Global changes cannot be accepted with only
bounded review. `--global-repair` on `inspect-review` or `record-review`
requires a complete source baseline.

For a bounded record, the audit compares source component snapshots before and
after the batch. It must show that components outside the recorded closure are
unchanged. A mismatch broadens the required scope; it does not become accepted
because the requested reread was narrow.

Source-only changes do not require a new primary read. A changed or replaced raw
bundle does: it starts a new capture/restart and invalidates its raw review.

## Audit and finalization

`audit DIR` checks bundle hashes, v0.5 schema, structural and relationship
invariants, candidate dispositions, findings, OCR visual checks, review
attestations, source snapshots, and bounded-scope hash proofs. `finalize DIR`
may mark a map clean only after this audit passes.

No command accepts `--reviewed`, produces an assembled reconstruction, or
automatically rewrites the paper. The source filename used by all commands is
`paper.source.json`.
