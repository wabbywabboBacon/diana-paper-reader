# Diana · v2

**Follow a paper's reasoning, from its question to the evidence behind its claims.**

You can understand every sentence in a paper and still struggle to put it all
together. Which experiment supports this claim? What does that equation actually
do? Where did “this effect” come from?

Diana turns a paper into a map you can explore. Follow a finding back to its
methods, see how smaller findings support a larger claim, and open explanations
of unfamiliar terms or calculations. The original passages are one click away.

The aim is to help us learn difficult papers faster and keep up with AI-assisted
research. There is still a human at the reading end of all this.

[Try the demo](#try-it) · [How the skills work](examples/cake-study/WALKTHROUGH.md) · [Setup](SETUP.md)

## First, a very serious cake study

<img src="examples/cake-study/cake-study.png" width="760" alt="Two illustrated cupcakes beside a whisk and research notebook: one taller and airy, one shorter and denser.">

We needed an example we could freely share. So we wrote
**[The Cake Must Rise: A Needlessly Serious Study of Overmixing](examples/cake-study/source.md)**.
The paper and its measurements are invented; the picture is AI-generated.

**Author's tip: This skill is for papers, not for cake.**

The study compares mixing for 20 seconds with mixing for 120 seconds. Here is
one part of it before and after Diana's kind of processing:

> “The longer-mixed cupcakes were therefore 1.2 cm, or 20%, lower relative to
> the short-mixing mean.”

↓ Resolve which groups and measurements the sentence refers to.

```text
Mean height
120 s (4.8 cm) < 20 s (6.0 cm)
20% lower with longer mixing
```

↓ Connect it to the measurement method and the other finding, then make it explorable.

![A combined finding with separate height and crumb findings beneath it](examples/cake-study/previews/results.png)

Open a child card for its details. Click **crumb** for its meaning, **Equation**
for the percentage calculation, or **Source** to read the original words.
The [full walkthrough](examples/cake-study/WALKTHROUGH.md) shows every stage,
including where the whisk jokes get left out of the scientific claims.

The demo map was made by hand to explain the format. It shows how the reader
works; it isn't a test of extraction accuracy.

## Try it

[Open the cake study in your browser](https://wabbywabbobacon.github.io/diana-paper-reader/). Choose **Ground Tree**, search for **Gluten** and switch to **Prerequisites**. You can trace unfamiliar terms back to simpler ideas, then return to the same card. Older maps without a tree still open.


1. Extract the [latest release](https://github.com/wabbywabboBacon/diana-paper-reader/releases/latest) ZIP and open `reader/cake.html` for the fictional study.
2. Click **Show children** in Results. Select the line from the height finding to see which part of the conclusion it supports.
3. Open **Appearance** to try a different theme. The [theme files](reader/themes/README.md) are editable and portable.
4. To read another paper, open `reader/index.html` and choose **Open paper**. Older maps retain their original fronts.

### What changed in v2?

Each statement keeps its operands and relationship together with its evidence.
A result and the authors’ interpretation can be read separately. Follow a line
to see what it connects and why. Focus opens with related upstream families folded.
Choose **Grammar** for labeled examples of a finding, a method and a question.
When a finding supports a claim and the claim refers back to it, one arrow
shows the support. Select it to see both records.
The [authoring guide](current/pipeline/GRAMMAR.md) explains the fields behind each row.

In Discussion, look for **More gluten development**. The proposed explanation
points to a whole finding, **Crumb density ↑**, enclosed in a small box.
Click the box to preview that finding without leaving the current card. Click
the underlined word **gluten** to see its definition instead.

The reader works offline. Start with Results and expand the cake finding, or
open Methods to follow the experiment. You can also look at the
[methods screenshot](examples/cake-study/previews/methods.png) and
[equation explanation](examples/cake-study/previews/equation.png).

## What the skills do

There are seven skills, with two parts inside Stage 03A:

- **01 · Keep the source.** Preserve the paper's text and where it came from.
- **02 · Pull out the claims.** Keep useful statements and their local structure;
  the whisk's publicist doesn't get a scientific claim.
- **03A · Resolve local meanings.** Work out that “the longer-mixed cupcakes” means
  the 120-second group, and what “their mean” refers to.
- **03A · Build Ground definitions.** Explain terms such as *crumb* and *gluten*.
  Keep study-specific groups separate from these scientific definitions.
- **03B · Make the relationships explicit.** Record what is being compared,
  which steps happen in order, and which details belong together.
- **04 · Connect the paper.** Link questions, methods, findings and interpretations
  across sections, including the smaller claims beneath the main ones.
- **05 · Prepare the reading view.** Turn that structure into cards you can open,
  follow and read at different levels of detail.

**Stage 04 gives you the detailed scientific map**, for further analysis or other
tools. **Stage 05 makes it comfortable for a person to explore.** Both are useful
outputs; the reader is the part you see here.

For concrete before → after examples of all seven skills, see the
[illustrated walkthrough](examples/cake-study/WALKTHROUGH.md).

## Use it on your own paper

The same seven skills work on your own papers. The cake study is an optional demo.
Keep the package together and give your Codex agent the paper. You can say:

> Read current/CORE_RULES.md and current/pipeline/WORKFLOW.md, then use the Diana
> skills in current/skills to run on this paper. Follow the source-reading and
> scientific-review steps. Save the run outside this package.

You can also ask for just the methods, the results, or the material needed to
understand one claim. [SETUP.md](SETUP.md) covers installation and the tools your
agent needs. The package includes the skills, their shared scripts and the reader
source code. You'll need your own agent/model access to process a new paper.

## How much of my weekly allowance did it use?

**About 3% of my weekly allowance on the $100 Pro plan** for one 32-page paper.
This measurement comes from the earlier version. That's what I saw on my usage meter when I ran Diana on 12 December 2026.

The main agent and four subagents all used **GPT-6.3 Astra High**. The full run
took **1 hour 36 minutes**, including scientific review and checks in the reader.
It produced 159 reading cards. That's one run, so expect some variation with the
paper and the model you use.

This is an early release. The agent's scientific review matters: valid JSON alone
doesn't mean it understood the paper. The [verification notes](VERIFICATION.md)
record the checks completed for this package.

## Help improve it

Try it on a paper you know, and tell us where the map gets confusing or wrong.
An [issue](https://github.com/wabbywabboBacon/diana-paper-reader/issues) with a small,
shareable example is especially helpful. Ideas that keep the quality while using
fewer tokens are very welcome.

Diana's code, instructions and invented examples use the [MIT licence](LICENSE).
Bundled libraries have their [own notices](THIRD_PARTY_NOTICES.md). No real papers
or private run history are included. If you share a map of a published paper,
check its content licence too: the map can contain original quotations.
