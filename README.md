# Diana

Reusable Codex skills and an offline reader for turning a scientific paper into
a source-linked reading map. This package contains the current seven skills,
their shared Python pipeline, reader source and synthetic examples.

Diana aims to help people learn difficult papers faster and keep up with the pace
of AI-assisted research. It makes the paper's ideas, methods and evidence easier
to follow, while keeping the original source within reach.

**No published paper, extracted paper text, figures, real-paper reading map,
chat history, credentials or model weights are included.** The example is invented.

## Try the reader

Open `reader/index.html`, choose **Open Paper**, and select
`reader/example.reading.json`. No server or internet is needed to view it.
The example is **The Cake Must Rise: A Needlessly Serious Study of Overmixing**.
Its fake source paper and invented results live in `examples/cake-study/`.
Use Overview, Methods, Results and Focus to see different graphs of the same study.
For a quick look, open the [results preview](examples/cake-study/previews/results.png).
The example demonstrates navigation, child cards, definitions and an equation;
it is a format demonstration, not scientific evidence or an extraction benchmark.

**Author's tip: This skill is for papers, not for cake.**

Diana is an early release. Extraction quality depends on the model and scientific
review, and full-paper runs can use substantial tokens.

## Cost in practice

The token use is still heavy. In the author's earlier runs, one full paper used
roughly **20% of the weekly allowance on a $100 Pro plan**. The current version
includes efficiency improvements, but its new per-paper usage has not yet been
measured. Treat that figure as a personal reference point; paper length, model
choice and the amount of correction all affect the cost.

## Use with Codex

Keep the whole folder together. Tell your agent:

> Read current/CORE_RULES.md and current/pipeline/WORKFLOW.md, then use the
> relevant skills in current/skills to run Diana on my paper. Keep the source
> reads and primary scientific review. Save the run outside this package.

For a methods/results/single-claim run, state that scope explicitly. Stage 01
captures the full source; later selection gives every block a recorded 0 or 1.
Claims and local meanings can share authoring context. Ground reconciliation and
Stage 03B remain separate.

## What happens to the cake paper?

<img src="examples/cake-study/cake-study.png" width="760" alt="Illustration of two cut-open cupcakes: one taller and airy, one shorter and denser, beside a whisk and research notebook.">

*AI-generated illustration for our fictional study. All measurements below are invented.*

Follow one comparison through Diana: **20 seconds versus 120 seconds of mixing**.
These are readable teaching examples; the demo map is hand-authored, not the result
of a complete extraction run. [See the fuller walkthrough](examples/cake-study/WALKTHROUGH.md).

### 01 — Keep the source

**Before:** a paper's paragraphs, equations and captions.

**→ After:** addressable source passages that later claims can point back to.
Even “The whisk declined to comment” stays in the source. Nothing has been
turned into a scientific claim yet.

### 02 — Pull out the claims

**Before:** “The assigned crumb-density scores were 2 for short mixing and 4 for
long mixing on the defined 1–5 scale. … The cake committee's confidence is not a
statistical procedure.”

**→ After:** **Crumb-density score: 20 s mixing = 2; 120 s mixing = 4, on a 1–5 scale.**
The joke does not become a claim. The definition of the scale and the fact that
these are assigned scores remain useful information.

### 03A, local meanings — Work out what the words refer to

**Before:** “The longer-mixed cupcakes were therefore 1.2 cm, or 20%, lower
relative to the short-mixing mean.”

**→ After:** “longer-mixed cupcakes” means **the 120 s group**;
“short-mixing mean” means **the 20 s group's mean height, 6.0 cm**.
We can now follow the comparison without repeatedly guessing its subjects.

### 03A, Ground — Explain the scientific terms

**Before:** the word **crumb**.

**→ After:** a reusable definition: **the interior texture of a baked product,
distinct from its outer crust.** Ground also explains gluten. The particular
20 s and 120 s groups remain local study references.

### 03B — Make the relationship explicit

**Before:** the sentences describing the height and crumb findings.

**→ After:** two distinct findings with their conditions attached:

```text
Mean height:    20 s (6.0 cm) > 120 s (4.8 cm)
Crumb density:  20 s (2/5)    < 120 s (4/5)
Height reduction relative to the 20 s mean: 20%
```

### 04 — Connect the paper's reasoning

**Before:** separate methods, findings and discussion passages.

**→ After:** prepare batches → compare mixing times → bake → measure;
height and crumb findings together support **“longer-mixed cupcakes were shorter
and denser.”** The possible gluten explanation is connected as an interpretation,
with its unmeasured status retained. This is the detailed scientific map.

### 05 — Make it readable

**Before:** that detailed map of statements and connections.

**→ After:** a parent finding card with two expandable children, links on defined
words, source buttons and a worked equation explaining the 20% height reduction.

![The cake example's parent finding and its two child findings](examples/cake-study/previews/results.png)

Open the [methods preview](examples/cake-study/previews/methods.png) or
[equation explanation](examples/cake-study/previews/equation.png), then try the
interactive reader to expand the cards yourself.

**Stage 04 is the detailed scientific map:** it connects the paper's claims,
methods, findings and interpretations, retaining the smaller statements and their
relationships. It is the structured output for further analysis or other tools.

**Stage 05 is for human reading:** it turns that map into readable cards and views,
with expandable details, definitions, equation explanations and source links.
The reader lets you explore the structure without confronting the whole graph at once.

The scripts compile and validate authored decisions. They do not replace model
interpretation or scientific review. Running a new paper uses your agent's model
access and any required source/embedding dependencies.

See [SETUP.md](SETUP.md) for verification, optional installation and dependencies.
See [VERIFICATION.md](VERIFICATION.md) for the checks run on this distribution.
The compact authoring examples under `current/pipeline/examples` are also synthetic.

## Licence and contributions

Diana's original code, instructions and synthetic examples are available under
the [MIT licence](LICENSE). Bundled libraries retain their own licences; see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Please report reproducible errors with a synthetic or shareable example. Publish
paper-derived inputs or maps only when their content licences allow it. A generated
reading JSON can contain original quotations even when it includes no PDF.

Release: `diana-public-20261211` — early public release.
