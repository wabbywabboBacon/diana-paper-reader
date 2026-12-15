# Diana v2 release checks

The public study is fictional and hand-authored. It illustrates the reader contract.
It is not a scientific benchmark. For a new paper the agent must still read
the source, review each scientific inference and resolve ambiguous links.

From the extracted folder, run these checks with Python 3.10 or later.

```
python -B verify_package.py
python -B -m unittest discover -s tests
python -B -m unittest discover -s current/pipeline/tests
python -B current/pipeline/grammar.py --strict reader/example.reading.json
```

The last command should report 13 cards, 16 statement rows and 17 connections.
The older map format stays readable. Strict checks require a declared verb or
standard relationship on every scientific row, including Details. Verify that
the grouped crumb finding in Discussion opens the correct Results row. No new
graph edge is needed for that preview.

To rebuild the example, run `python -B examples/cake-study/build_example.py`.
Compare its JSON with `reader/example.reading.json`. The example uses the same
rank and equation compilers as scientific papers. It does not simulate extraction.

The reader tests and source build are described in [SETUP.md](SETUP.md).
Check the height and crumb links separately in Results. A click highlights
only the matching parent row. Reopen the same paper with a different theme
to confirm that changing appearance leaves the science intact.

The manifest covers distribution files. A checksum can detect changes after
packaging. It cannot verify scientific conclusions.
