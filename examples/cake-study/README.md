# A very serious imaginary cake study

Open [the offline study](../../reader/cake.html). In Results, expand the
finding and click the line from mean height. Only the height row of the parent
lights up. The texture comparison has its own evidence. Flip a card for a
sentence or choose Source for the invented passage.

Under Appearance, try Midnight or High Contrast. Export your settings and
import them into another copy of the reader. The [theme guide](../../reader/themes/README.md)
lists the fields you can edit.

Start with the [illustrated before-and-after walkthrough](WALKTHROUGH.md) to see
what each of Diana's seven skills does to this same example.

Quick previews: [methods](previews/methods.png), [results](previews/results.png),
and [equation explanation](previews/equation.png).

Open `cake.reading.json` in the Diana reader, or use the package's identical
`reader/example.reading.json`. Every measurement and score is invented. No
experiment was performed. This is an original, hand-authored demonstration of a
reading map, not a paper extraction benchmark.

Explore several views of the same scientific graph:

- **Overview:** the question, comparison, combined finding and qualified discussion.
- **Methods:** expand “A fair contest between two mixing times” to see preparation,
  mixing, baking and assessment in order.
- **Results:** expand the combined finding to see parallel height and crumb findings.
- **Focus:** choose “Long-mixing mean height is 20% lower” to follow its specific
  measurement context and downstream interpretation. Open **Details** for the six
  invented batch means and **Equation** for the worked percentage calculation.

Click a card's face to switch between its compact statement and ordinary wording.
Use **Source** for its original invented passages. Linked words such as *gluten*
and *crumb* open short definitions. The discussion's return connection revisits
the tentative prediction; it does not turn the method sequence into a cycle.

The three independent batches per condition are the preparation units. The twelve
cupcakes per condition are subsamples, and the crumb scores are illustrative
condition-level assignments. There are no p-values or real significance claims.

`source.md` is the 575-word fictional paper; `source.json` stores its exact source
blocks. `cake.reading.json` contains thirteen cards, fifteen scientific connections,
complete rank accounting, two definitions and one source-bound equation story.
All views use those same records and retain their exact endpoints.

To rebuild these files deterministically from their authored content:

```text
python examples/cake-study/build_example.py
```

Run that command from the public package root. The script finds the nearest
ancestor containing `current/pipeline`; it also works in the Diana workspace.
It checks the means and percentage with exact rational arithmetic and uses the
shared rank and equation compilers. These mechanical checks do not claim that
the fictional paper passed a scientific extraction or experimental review.
