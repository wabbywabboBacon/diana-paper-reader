# Single-paper Ground Tree

Use the existing definition review to make the scientific decisions once. Keep one
ID across the topic index, learning paths and reading text. The base paper file
owns original definitions and mentions. This companion owns the additional
structure and any new background entries.

## During group review

1. Write the shortest scientifically sufficient definition. Identify the
   broader class and distinguishing features where useful. Keep the
   paper's operation, formula and conditions. Choose one Tag and one scientific
   topic. **Concept** covers entities and phenomena, **Quantity** measures and
   parameters, **Method** procedures, models and tools. A topic can mix Tags.
2. Apply the usual Ground selection test to both class and features during
   this same review. Reuse confirmed exact-word references. Check meaning
   and role before selecting them. A mention can describe an application.
   Review missing scientific meanings too. Keep ordinary words, comparisons,
   study conditions and local values in their own roles. Stop at each linked
   meaning. Its definition owns its deeper prerequisites. Record the selected
   IDs and reasons once, resolving temporary labels after the groups agree.
   Use the selections to build the direct links. Keep all direct prerequisites
   together with equal prominence, without a numerical limit or taxonomic inference.
3. For **every original** select a meaningful Concept, Quantity and Method.
   The target's Tag determines its column. Prefer the actual paper connection.
   For brain volume, select the organ, a directly informative quantity such as
   log volume, and volumetry. Thresholding alone does not measure volume.
   If the paper omits its measurement protocol, keep that unknown and mark
   general volumetry as background.
4. Reuse existing IDs first. Add a **supplement** for a missing scientific
   target. Follow the prerequisites in its own definition down to
   high-school knowledge. Give it the same scientific and reading fields, with
   its own basis. Stop when understandable. Supplements have no three-column
   quota. Every supplement must be reachable from an original.
5. After identity and links settle, explain the same relationships in plain
   English for a scientist from another field. Unpack symbols and what a value
   means. Add one concrete illustration and say why to study the phenomenon,
   measure the quantity or use the method. Changing this prose cannot change
   the graph. Keep illustrative material out of the source evidence.

## Decisions

`prepare` supplies a version and binding. Fill `entries` keyed by exact ID.
Use a distinct unused ID for each supplement. This is one example row in a
larger inventory. Its target IDs must also exist.

```json
{
  "Gopt": {
    "tag": "Quantity",
    "topic": "Collective dynamics",
    "definition_roles": {"Gcouple": "class", "Gmeta": "feature"},
    "links": [
      ["Gcouple", "prerequisite", "local", "paper", "The search varies global coupling."],
      ["Gmeta", "prerequisite", "local", "paper", "Compare synchrony variability at each setting.", "One network at a time"],
      ["Gsync", "related", "general", "background", "Synchrony is the phenomenon whose variation is optimized."],
      ["Ghopf", "related", "local", "paper", "The simulation supplies the curve being searched."]
    ],
    "operation": {
      "inputs": ["Gcouple", "Gmeta"],
      "action": "Find the tested coupling at which metastability is highest.",
      "output": "A maximizing coupling rate",
      "units": "s⁻¹"
    },
    "reading": {
      "explanation": "Try different coupling rates for one network. Find the peak and read the rate on the horizontal axis.",
      "example": "For rates 1, 2 and 3 with spreads 0.1, 0.3 and 0.2, the optimum is 2.",
      "why": "It identifies where this network varies most in how closely its regions synchronize."
    }
  }
}
```

- Original name, definition and evidence come from `inventory.json`. A
  supplement adds `name`, `definition` and `basis` explaining its source.
  Verify non-obvious background using an appropriate scientific reference.
- For new reviews supply `definition_roles` as an ID-to-role map, empty
  when no scientific meaning needs its own direct link. Use `class` for a
  broader meaning being specialized and `feature` for a defining concept,
  quantity or method. Definitions can have features alone. These keys must
  match the outgoing `prerequisite` targets exactly. The compiler accepts
  legacy entries without this field. For an existing accepted inventory,
  review missing references in the companion without editing accepted text.
- Each link is `[target, role, scope, basis, reason, optional condition]`.
  **prerequisite** means a direct scientific meaning needed to understand
  the definition, including its distinguishing operation. **related** means
  useful and optional for learning this definition. Check the reverse separately.
  Use one link per target. Preserve meaningful conditions.
- Scope is `general` or `local` to this paper. Basis is `paper` or `background`.
  These choices are independent. A supplement's outgoing links use background.
  In a focused run use `external` mapping excluded block IDs to reasons for
  missing paper-specific information. External pointers never fill a column.
- When `inspect` proposes an incoming link, confirm scientific relevance. For
  example, add `"reuse": {"Glog": "Log volume uses this measured volume."}`
  to brain volume. This selects the existing incoming edge without reversing
  it. Other incoming links remain searchable. If no candidate fits, supply a
  genuine direct connection. Never create a reciprocal link for coverage.
- Include `operation` when a calculation distinguishes the meaning. Preserve
  the inputs, action and output, plus `formula`, `units` and `condition` when
  applicable. Each input must resolve to another ID in this inventory. An
  intermediate can remain in the calculation alone or have a reviewed related
  link. Input IDs alone supply neither learning edges nor column coverage.
  For temporal SD of R(t), select standard deviation and R(t) directly. Keep
  temporal variance available in the calculation. For one network's optimal
  coupling, select global coupling and metastability. “Largest” states the
  comparison. “For one network” gives its scope. A maximum returns the peak
  height and an argmax returns the setting at that peak, with the same inputs.
- Optional `aliases` is a list of names. Optional `paths` is a list of
  verified classifications with string fields `vocabulary`, `version`, `id`
  and `path`. Keep alternate paths. Clustering never establishes a subtype.

## Build and verify

After the base `03a-ground` acceptance and compact export, run from the
directory containing `pipeline/`. Use fresh work and output directories
outside accepted revisions. Use the existing Ground embedding environment
and metadata with `model`, `revision` and `cache_folder`.

```text
python -B pipeline/ground_tree.py prepare --run RUN --work WORK
python -B pipeline/ground_tree.py inspect --run RUN --work WORK
python -B pipeline/ground_tree.py compile --run RUN --work WORK --out OUT/ground-tree --model-setup EMBEDDING/metadata.json
python -B pipeline/ground_tree.py validate --run RUN --work WORK --out OUT/ground-tree
```

Fill `WORK/decisions.json` after preparation. Keep `WORK/inventory.json`
frozen. On a failed check repair the affected judgments and repeat the whole
automated check in this run. Keep valid decisions. Resolve required cycles
by correcting direction, meaning or applicable conditions. The graph represents
one jointly applicable selection. Write a new output directory for revisions.
If the paper meaning changes, repair the base stage and prepare against the
new acceptance. Reconcile changed IDs before carrying decisions forward.

For an archived 03A delivery replace `--run RUN` with `--delivery DIRECTORY`.
The archive has legacy scope unless the accepted run itself is supplied.
For an explicitly requested lightweight comparison, use `--lexical` on
both compile and validate. This changes topic similarity and is recorded.

Deliver the whole `ground-tree/` folder with the base paper files. Keep
the work folder for replay. Validation rebuilds from cached vectors offline.

| File | Contents |
| --- | --- |
| `manifest.json` | Accepted identity, source and upstream hashes, scope, decisions and file hashes |
| `paper.ground.tree.json` | Original record references, supplements, direct edges, columns and both indexes |
| `paper.ground.reading.json` | Explanation, illustrative Example and Why keyed to the same scientific IDs |
| `validation.json` | Coverage and structural checks for the selected set |

Within reviewed topics the script clusters name and definition similarity
(75%) with weighted graph-neighborhood similarity (25%). Related neighbors
carry half weight. These are local pilot settings. Learning order starts at
rank 1 and places every prerequisite before its dependent. Required paths
follow only prerequisite edges from originals. Related-only branches are
available for browsing. Scripts check structure. Judge scientific relevance,
definition sufficiency and source accuracy during the existing group review.
