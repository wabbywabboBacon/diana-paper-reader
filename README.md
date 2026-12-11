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

| Stage | Output |
|---|---|
| 01 Source map | Source text, references and page provenance |
| 02 Local claim forest | Claims and local hierarchy |
| 03A Local meanings | Exact referents and mention spans |
| 03A Ground | Scientific definitions and compact reference indexes |
| 03B Local semantics | Semantic statements and groups |
| 04 Paper links | Reviewed paper-wide connections, groups and ranks |
| 05 Reading transfer | Reading JSON and offline reader |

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
