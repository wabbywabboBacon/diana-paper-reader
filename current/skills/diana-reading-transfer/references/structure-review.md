# Card placement and overview review

Keep the reviewed Stage04 meaning and ownership; Stage05 chooses its reading
representation. Preserve 01–03B inputs. These rules refine presentation units,
not the quantity of scientific content retained.

## Choose the unit before its wording

- Main card: a distinct step or claim in the block's main workflow/argument.
- Child card: a distinct supporting operation, finding or reasoning step useful
  to inspect independently.
- Detail: notation, parameters, alternative formulations or explanations of the
  same unit. Retain meaningful groups/relations instead of flattening details.

Several original claim records can feed one card only when they express or
explain the same underlying claim or operation. Different findings do not merge
because they share a topic, Ground, method or conclusion. They remain distinct
cards, possibly children of a source-supported larger claim. For example, a measurement's mutual-
information formulation, equivalent calculation and notation can belong to one
measurement card. Confirm equivalence and conditions from the source; distinct
calculations/findings may instead warrant children. Keep meaningful formula
contributions prominent when they are the paper's main work.

Preserve exact claim/frame identities and attachments when consolidating. Keep
same-card relations accessible in details; retain original endpoints/evidence
under displayed cross-card links. A reference to a detail does not itself require
a standalone card. Reconcile reader roots, children, blocks, logical order,
claim index, preview targets and projected endpoints together. Do not silently
reassign a child-specific method to the entire consolidated family.

## Review visibility and overview

Use actual default collapsed section scopes: roughly 5–10 main cards per part,
review above 10. Within each semantic sibling group aim for 3–5, allow 6–7,
review at 8+. Count explicit semantic siblings, not screen rows or all roots in
a block: those roots may span different steps or branches. The audit checks
explicit containment siblings and reports block-root counts as context; primary
review also checks any semantic sibling groups represented within details.
These are review triggers, with no minimum or mandatory merge. Review genuine
exceptions with reasons; do not add count-warning badges to the reader.
Small families still expand inline at five or fewer total cards; larger families
open a branch. Children do not automatically open on section entry.

The overview explains question, approach and main answer using representative
families and supported projected connections. Role coverage is explanatory,
not a requirement to label one card from every section. Missing roles and
disconnected selections require source-based review; genuine independent branches
or absent roles may be justified. A schema-valid set of isolated findings alone
does not demonstrate a useful overview. Never invent arrows to pass this review.

## Deterministic audit and primary review

Run from the skill directory:

```text
node scripts/reader/audit-structure.mjs paper.reading.json structure-audit.json
node scripts/reader/audit-structure.mjs paper.reading.json structure-audit.json --review structure-review.json
```

The first command produces diagnostics and stable issue IDs. The second checks
a primary-authored sidecar bound to the final reading JSON's SHA-256:

```json
{
  "input_sha256": "SHA256_OF_READING_JSON",
  "placements": [
    {"claim_id":"A001","card_id":"M1","kind":"main_card"},
    {"claim_id":"A002","card_id":"M1","kind":"detail","detail_id":"D1"},
    {"claim_id":"A003","card_id":"M2","kind":"child_card"}
  ],
  "overview": {
    "question":["Q1"], "approach":["M1"], "answer":["R1"],
    "basis":"Source-backed account of why these representatives explain this paper.",
    "independent_branches":[]
  },
  "dispositions":[{"issue_id":"ID_FROM_AUDIT","reason":"Source-based justification for retaining this flagged structure."}],
  "primary_review":{"status":"PASS","basis":"What the primary checked and corrected against source and graph."}
}
```

IDs here illustrate shape, not a fixture. Placements cover all original claims
and each card's claim membership; multiple placements per claim are allowed.
`main_card`/`child_card` distinguish containment roots from children. `detail`
references an existing rendered group/row ID under the card's details. Preserve
`claims[].card_ids` and `cards[].claim_ids` consistently. The sidecar is review
evidence, not another app input or duplicate scientific graph.

Overview role IDs must appear in the selected overview. Independent branches use
`{card_ids:[...],reason:...}`. Each outstanding diagnostic needs an explicit
disposition; empty role lists require a reason rather than invented content.
After correcting the data, rerun diagnostics and update the hash/dispositions.
Stale hashes, missing placements or unknown IDs are errors. Unreviewed soft
counts mean review is pending, not that the scientific graph is invalid.

`REVIEWED` confirms structural checks plus recorded primary attestation. The
script cannot judge whether a placement or scientific explanation is correct.
Retain source-based primary review, the ordinary reader validator, ranked audit,
deterministic rebuilding and rendered review required by the acceptance standard.
