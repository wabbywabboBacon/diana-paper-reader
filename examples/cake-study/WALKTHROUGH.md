# From cake prose to a reading map

![Two illustrated cupcakes beside a whisk and research notebook](cake-study.png)

**Author's tip: This skill is for papers, not for cake.**

Our [575-word fictional paper](source.md) compares mixing batter for 20 seconds
and 120 seconds after adding flour. It supplies invented height measurements and
crumb-density scores. This walkthrough explains each stage using that same text.
The snippets below illustrate the intended transformations in plain language;
they are not intermediate JSON exports from a full extraction run. The supplied
reading map was authored specifically for this demonstration.

## 01. Preserve something we can check

**Before — the source paragraph:**

> Our question was whether extending mixing after flour addition from 20 seconds
> to 120 seconds would change cupcake height and crumb density in one fixed recipe.
> The practical dilemma is familiar: when does enthusiastic stirring stop being
> helpful? The whisk declined to comment, so we designed a comparison rather than
> consulting its publicist.

**→ After — a source block:**

```text
Block: question
Text: the complete paragraph above, including its joke
Later claims can refer back to: question
```

A real PDF run also records page provenance and source relationships. Our
invented example is supplied as Markdown and source blocks instead of a PDF.
This stage makes the original material retrievable; it does not summarize it away.

## 02. Extract useful statements and their local structure

**Before — the question paragraph above.**

**→ After — the research question:**

```text
Does extending mixing after flour addition from 20 s to 120 s
change cupcake height and crumb density in this recipe?
```

The whisk's publicist gets no scientific claim. It still exists in the source.

For the results passage, related information can form a small local family:

```text
Longer-mixed cupcakes were lower relative to the short-mixing mean
├─ Difference: 1.2 cm
└─ Relative reduction: 20%
```

Other useful facts remain available: three independent batches per group,
four cupcakes within each batch, the measurement procedure and the original
batch means. Extracting claims is not simply choosing the shortest sentence.

## 03A local. Resolve the referents

**Before:**

> Their condition means were 6.0 and 4.8 cm. The longer-mixed cupcakes were
> therefore 1.2 cm, or 20%, lower relative to the short-mixing mean.

**→ After — the words have precise targets:**

| Words in the passage | Meaning here |
|---|---|
| “Their condition means” | The mean heights of the 20 s and 120 s groups, respectively |
| “longer-mixed cupcakes” | Cupcakes in the 120 s mixing condition |
| “short-mixing mean” | The 20 s group's mean height: 6.0 cm |

That last resolution matters: the percentage uses **6.0**, not 4.8, as its
reference denominator. “Their” also refers to two groups, not two individual cakes.

Local meanings and claims can be authored in the same working session, but
they remain separate outputs. Paper-wide Ground and 03B follow them.

## 03A Ground. Give scientific terms useful definitions

**Before:** “crumb,” “gluten,” and study-specific group names occur in the text.

**→ After — reusable definitions:**

- **Crumb:** the interior texture of a baked product, distinct from its outer crust.
- **Gluten:** a protein network that can form when wheat flour is hydrated and mixed.

The 120 s group is a local study object, not a reusable scientific definition.
“Long mixing produced denser crumb” is a finding, not the definition of crumb.

Ground links attach to the relevant words. Compact indexes let later stages
look up those references without repeatedly reading the expanded records.

## 03B. Represent what relates to what

**Before:** prose reports height means, crumb scores and a percentage reduction.

**→ After — compact semantic expressions:**

```text
Mean height
  20 s mixing: 6.0 cm > 120 s mixing: 4.8 cm

Assigned crumb-density score (1 = airy; 5 = dense)
  20 s mixing: 2 < 120 s mixing: 4

Relative height reduction
  (6.0 − 4.8) / 6.0 × 100 = 20%
```

Both quantities retain their names, units or scale, conditions and values.
These are parallel findings. The methods have a different structure: preparing
batches, mixing, baking and assessment form a sequence.

## 04. Connect the whole argument

**Before:** methods and results are separated by the paper's prose layout.

**→ After — methods connect to their findings, and findings to their interpretation:**

```mermaid
flowchart TD
  Q[Does mixing duration change height and crumb?] --> P[Prepare independent batches]
  P --> M[Mix for 20 s or 120 s]
  M --> B[Bake and cool under common conditions]
  B --> A[Assess height and crumb]
  A --> H[120 s: lower mean height]
  A --> C[120 s: denser crumb score]
  H --> R[Longer-mixed cupcakes were shorter and denser]
  C --> R
  R --> I[Possible explanation: gluten development]
  I --> N[Follow-up: measure gluten development]
```

This is a simplified teaching diagram. The full map retains the source links,
details, groups and ranks. Gluten development was not measured in the fictional
study: the explanation remains a possibility, not a demonstrated mechanism.

## 05. Turn the map into something a person can read

In v2, the height finding has two operands and a comparison. The condition
identifies the measurement. The row keeps its own evidence when it shares
a card with the texture finding.

| Condition | A | Operation | B | Qualification |
| --- | --- | --- | --- | --- |
| Mean height | 120 s (4.8 cm) | `lt` → < | 20 s (6.0 cm) | 20% lower with longer mixing |

Click the line from the height comparison to see **Supports**. The proposed
gluten mechanism instead **Explains** the crumb result. The fictional lab
never measured gluten, so the mechanism stays an interpretation.

**Before:** structured scientific statements, links and their detailed references.

**→ After — a readable finding family:**

![A parent finding with height and crumb child cards](previews/results.png)

The parent says what the findings mean together. Expand it to inspect the two
findings separately. Open Details for measurements, Source for the original
wording, or a linked term for its definition.

For the percentage, the Equation button explains the calculation in words:
the gap is 1.2 cm; divide by the 6.0 cm reference mean to get 0.20; multiply by
100 to express it as 20%. The original equation stays accessible.

[View the method sequence](previews/methods.png) ·
[View the equation explanation](previews/equation.png) ·
[Back to setup](../../SETUP.md)
