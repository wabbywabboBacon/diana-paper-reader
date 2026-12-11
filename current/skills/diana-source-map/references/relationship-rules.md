# Paper relationship rules

After the complete raw read, the same reader fills `relationship_rules` in
`layout_notes.json` using the actual paper. Preserve source wording. Section
titles remain directly authored strings. This profile covers figure, table,
and supplementary mentions.

Each rule has a destination field, a Python regular expression containing a
named `label` group, and a mapping from captured labels to ordered canonical
IDs. Matching is case-insensitive. Specify the labels actually used, including
panels, lists, and ranges. A captured list or range maps to its full ordered
set of parent IDs. Multiple rules may target the same field.

This illustrative profile recognizes two table conventions. Add the paper's
other conventions and examples before reviewing the source.

```json
{
  "rules": [
    {
      "field": "supplement_refs",
      "pattern": "\\bSupplementary Material,\\s*Table\\s+(?P<label>\\d+)\\b",
      "targets": {"1": ["SUPTAB01"]}
    },
    {
      "field": "table_refs",
      "pattern": "\\bTable\\s+(?P<label>\\d+)\\b",
      "targets": {"1": ["T01"]}
    }
  ],
  "examples": [
    {
      "text": "Supplementary Material, Table 1",
      "figure_refs": [],
      "table_refs": [],
      "supplement_refs": ["SUPTAB01"]
    },
    {
      "text": "Table 1",
      "figure_refs": [],
      "table_refs": ["T01"],
      "supplement_refs": []
    }
  ]
}
```

Use actual source excerpts as examples with expected IDs checked against the
PDF. Exercise every rule and the distinct naming forms present, plus nearby
non-mention text where confusion is plausible. For example, a captured label
`2–4` can map to `["F02", "F03", "F04"]`, and `2a` to `["F02"]`.
An unknown captured label is an error requiring review.

A complete mention takes precedence over matches entirely inside it. Thus
the ordinary-table rule cannot reclassify the inner `Table 1` of a matched
supplementary mention. Conflicting matches with equal spans or partially
overlapping spans require correction. Matching results are deduplicated in
source order and compared with each block's three relationship fields.

For a paper with no mentions in any of these classes, explicitly supply empty
`rules` and `examples` after checking the full paper. The resulting links must
all be empty. Matching cannot detect a convention omitted from both the rules
and the authored source map; the complete reader review checks that coverage.

New captures initialize the profile to null and require it to be filled before
the source review. Rule changes invalidate the source baseline because a rule
may change matches anywhere in the paper. Record an evidence-backed repair
with component `relationship_rules`, perform a complete source review, and
record it before finalization. The immutable raw-bundle review remains valid.

Existing runs without this field retain the earlier matcher for compatibility;
audit reports `relationship_mode: legacy`. To migrate one, add a profile,
record the rule repair, and complete a new source review. Profiled runs report
`relationship_mode: paper`. Existing output schemas and ID conventions apply.
