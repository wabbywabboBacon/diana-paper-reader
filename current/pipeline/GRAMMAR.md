# Diana v2 statement grammar

Keep `"diana_version": 2` and `"statement_grammar": 2` on prepared 03B, 04 and 05
decisions. New v2 compilation always checks the strict grammar. The reader still
opens earlier maps. Keep the original evidence and use a separate run for upgrades.

## 03B · Write the scientific statement once

Give each F frame one `v2` record. Keep its existing IDs, arguments, modifiers,
source claims, coordinates, values and assertion status. Each independently
addressable finding or interpretation needs its own frame. Conditions, statistics,
parameters and goals stay with their owners. A heading belongs to a group.

```json
{"type":"finding","condition":"After cooling","aspect":"Temperature",
 "a":"Center","op":"gt","b":"Edge","qual":"sig:**"}
```

The required fields are `type`, `a` and `op`. Place the second object in `b`.
Use `question`, `hypothesis`, `prediction`, `method`, `finding`,
`interpretation`, `definition` or `assumption`. Distinguish an open question,
a proposed explanation and its expected observation. Keep prior work and
conditions explicit in scope. Use an aspect only when it adds meaning.

| Meaning | Operator codes |
| --- | --- |
| Compare | `gt`, `lt`, `gte`, `lte`, `equals`, `neq`, `approx` |
| Change | `up`, `down` |
| Positive or negative slope | `slope_pos`, `slope_neg` |
| Positive, negative or unsigned correlation | `pos`, `neg`, `corr` |
| General association, effect, prediction | `association`, `affects`, `predicts` |
| Definition or arithmetic | `define`, `add`, `subtract`, `multiply`, `divide` |

Use symbols first. Keep the verb in its base form, e.g. `reflect`, `depend on`,
`explain`, `select`, `swap`, `partition into`. Keep `predicts` and `affects` as the
canonical codes for those two named arrows. Use the top-level `verbs` dictionary
in **03B** for additional verbs. Declare each once, with a short example.

```json
{"verbs":{"rewire":"Rewire the control network.","vary with":"Response time varies with task difficulty."}}
```

Choose a lowercase verb with at most one necessary preposition. The compiler
rejects undeclared operations, aliases and prose such as `may reflect`.
Run `python -c "from pipeline.grammar import vocabulary; print(vocabulary())"`
from the bundle for exact codes, verbs and constraints. Review base forms and
scientific meaning against the source. A vocabulary check cannot identify every
synonym or infer whether a novel word is a verb.

The type carries the authors' interpretation, hypothesis or prediction. Preserve
the original wording of any uncertainty in `strength` and the natural reverse.
Put uncertainty specific to one object or condition in its qualification.
Use `"negated":true` for an explicitly denied relationship. The reader puts ✕
on the relationship. Keep `ns` beside the matching test. The arithmetic × means
multiplication.

An action on one object can omit B. Each operation in the table except up/down requires B. For
questions, supply both known operands when asking if the relationship holds.
Put `"?"` in the unknown operand when asking for its identity or value. Keep
alternatives in the aspect when asking which of them applies. A stated result
of a derivation is a finding under its assumptions. A prediction describes an
expected outcome. Keep the scientific object as the operand when reporting
an author's interpretation. Preserve the authors' attribution in the type
and source. For a proposed mechanism, put the proposed reason first. Keep
direction separate from `qual` such as `ns` or `sig:***`. Preserve exact statistics
in the existing structured fields. Do not infer equality from nonsignificance.

### Grouped operands

Either operand may contain a list of at least two parallel objects with a shared
qualification, or a whole statement. The example means that density and variance
alone could not explain the association between volume and performance.

```json
{"type":"interpretation","a":{"items":["Density","Variance"],"qual":"alone"},
 "op":"explain","negated":true,"strength":"could not",
 "b":{"expr":{"a":"Volume","op":"association","b":"Performance"}}}
```

An inner `expr` uses the same fields with type defaulting to `finding`. To reuse
an existing statement, include `"refs":[["P2","F3"]]` beside `expr` only when
those exact frames express it. Omit the reference when no exact match exists.
This adds no scientific link. Show two nested levels on a front. Give the first
deeper group a readable `label` beside its `expr`. Details retain the full tree.

## 04 · Connect exact statements

Keep the existing link, its precise endpoint references, direction, rank review,
basis, evidence and coverage. Add one `v2` object to each scientific link.

```json
{"type":"Supports","reason":"The measured difference confirms the predicted ordering."}
```

`reason` defaults to the reviewed basis and `role` to `other`. Use `Process`
with an explicit `role` of `input`, `output` or `next`. For the other types,
orient evidence → claim (`Supports` or `Challenges`), proposed cause → phenomenon
(`Explains`) and question or gap → investigation (`Motivates`). A confirming
retest supports the earlier claim. A procedure alone supplies no confirmation.
Preserve what the authors actually argue and identify missing evidence.

Use the actual endpoints to choose the Process role. A measurement supplied
to a calculation is an input. A calculation linked to the statistic it
produces is an output. Reserve next for ordering two operations when neither
of those more specific descriptions applies. Use Motivates when the paper
gives a reason for an investigation. A related premise alone can be a reference.

Use `Reference` for a pointer without a logical assertion. An answer → question
pointer uses `role: "answer"` and never sets rank. Keep containment and sibling
order structural. Retain each distinct meaning and let the reader combine paths.

## 05 · Select and project

On each card, put the chosen [block, F] pairs in `title_semantic_refs` in
reading order. The compiler copies the statements, lifts an identical shared
condition into the heading, and keeps differing conditions on their rows.
It supplies `semantic_front` for search and compatibility. Match `front_terms`
to this generated text. For an organizational group with no title frames, supply
its heading as `semantic_front`. Keep natural wording, source and detailed
evidence as described in [READING.md](READING.md).

Frame details reuse the 03B statement as `row.v2`. The compiler generates their
expression. Keep the existing `semantic_ref` and term declarations. Parameters,
statistics and labels stay simple values. A detail's visible term selectors
must occur in the structured statement. Select actual operand words for inline
links. The reader can reorder the operation and the operands for fluency.
Use conditions and qualifications only where supported by that frame.

Each substantive front has one statement type. Split an independent interpretation
from its finding at 04. Keep additional same-type rows on the same card when they
answer the same question. Use an existing supported link for a repeated statement
only if the connected claim already conveys its full meaning.

For an explicitly reviewed consolidation, supply the complete replacement `v2`
front and a `v2_basis` on the card declaration. Its row refs together must preserve
exact title scope, statement type and each operation. Check all values, qualifiers,
wording and conditions against the selected frames. For example:

```json
{"type":"finding","condition":"After cooling","rows":[
  {"a":"Center","op":"gt","b":"Edge","aspect":"Temperature","qual":"sig:**",
   "refs":[["P1","F1"],["P1","F2"]]}
]}
```

When a reviewed 03B cross-card connection has no matching 04 link, add the
same link `v2` object to its `semantic_connection_reviews` entry. A frame modifier
defaults to a modifier reference. No extra type is needed for a review pointing
at an existing 04 link.

Run `python pipeline/grammar.py --strict paper.reading.json` from the bundle to
check the v2 grammar independently. Omit `--strict` when checking a legacy RC1
export. Normal compilation also runs the existing validators.
An older map upgraded outside the compiler may preserve explicitly reviewed
source-backed front references in `front_semantic_refs`. New runs derive their
references from the accepted frame inventory. Structural checks cannot establish
that the paper supports a scientific interpretation.
