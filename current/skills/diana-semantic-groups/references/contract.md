# Portable JSON contract

The main author produces one JSON object with these top-level fields. Keep the
contract extensible; absent or unsupported fields may be empty, but do not fill
missing source data with guesses.

```json
{
  "format": "diana.semantic-groups.draft",
  "version": "0.1.0",
  "block_id": "paragraph-or-block-id",
  "inputs": {
    "source": {"path": "...", "sha256": "..."},
    "claims": {"path": "...", "sha256": "..."},
    "ground": {"path": "...", "sha256": "..."},
    "local": {"path": "...", "sha256": "..."}
  },
  "labels": {"ground_id": "readable name"},
  "claims": [
    {
      "id": "claim-id",
      "original": "exact source-bound claim text",
      "normalized": "readable uniform-reference text",
      "bindings": []
    }
  ],
  "nodes": [
    {
      "id": "N_subject",
      "kind": "N",
      "label": "source-faithful subject label",
      "ground_ids": [],
      "local_entry_ids": [],
      "claim_ids": ["claim-id"]
    },
    {
      "id": "N_object",
      "kind": "N",
      "label": "source-faithful object label",
      "ground_ids": [],
      "local_entry_ids": [],
      "claim_ids": ["claim-id"]
    },
    {
      "id": "F_association",
      "kind": "F",
      "label": "source-faithful shared relationship",
      "ground_ids": [],
      "local_entry_ids": [],
      "claim_ids": ["claim-id"],
      "predicate": "ASSOCIATION",
      "args": {"ARG0": "N_subject", "ARG1": "N_object"},
      "topology": [["ARG0", "ARG1"]],
      "assertion": "referenced_relationship"
    },
    {
      "id": "F_example",
      "kind": "F",
      "label": "source-faithful relation label",
      "ground_ids": [],
      "local_entry_ids": [],
      "claim_ids": ["claim-id"],
      "predicate": "POSITIVE_CORRELATION",
      "args": {"ARG0": "N_subject", "ARG1": "N_object"},
      "topology": [["ARG0", "ARG1"]],
      "polarity": "positive",
      "significance": "source-stated",
      "relationship_ref": "F_association"
    }
  ],
  "modifiers": [],
  "logic": [],
  "groups": [
    {
      "id": "B_root",
      "owner": null,
      "label": "Findings",
      "arrangement": null,
      "children": ["F_example"],
      "rank_basis": "source-supported contextual evidence",
      "claim_ids": ["claim-id"],
      "shared_settings": {}
    }
  ],
  "roots": ["B_root"],
  "review": {"status": "awaiting-review", "coverage": "", "limitations": []},
  "claim_frames": {"claim-id": ["F_association", "F_example"]}
}
```

The illustration is a shape contract, not a fixed ontology. `inputs` records
the source paths and hashes used for the block. `bindings` should
carry the exact claim/atom occurrence, local-entry, Ground, condition and other
identity needed to trace a normalized mention; preserve the project's existing
03A IDs rather than inventing replacement identities. `args` references nodes
and uses only frame-local `ARG0`–`ARG6`; topology records the explicit links and
must cover exactly the arguments present (a unary frame uses `[["ARG0"]]`, not
an undefined `ARG1`). A frame's `predicate` carries the semantic relation,
including distinctions such as `POSITIVE_CORRELATION` and
`TRIVIAL_CORRELATION`; do not put all semantic relations exclusively in
`logic`. `polarity` preserves source assertion direction, including explicit
yes/no outcomes where applicable, rather than replacing a relation predicate.
Use the seven modifier roles explicitly: `ARGM-TMP`, `ARGM-LOC`, `ARGM-MNR`,
`ARGM-CAU`, `ARGM-PRP`, `ARGM-EXT`, and `ARGM-CND`.

`claim_frames` maps each claim ID to the `F` frames that state or organize its
main semantic findings. `owner` may be a node ID, group ID, or `null`; it records the semantic or
organizational owner and does not itself add a child to a rendered view.
`children` may reference nodes or groups and is the explicit traversal order for
that view. A node or group can also list `detail_groups`, referencing named
detail branches outside its ranked child set. For example, a Findings group
can attach a Measures detail branch without making Measures another finding.
Render explicit children and detail groups; do not infer additional membership
from `owner`. Shared references may appear in multiple groups; render repeat
occurrences as references or contextual views without cloning semantic IDs.
A group organizes existing information and need not correspond to a Ground.

For modifiers, store `source`, one of the seven `role` values, and `target`.
Core arguments target N/F nodes; modifiers may also target L values. Keep
literal statistics attached to the appropriate finding, including the statistic
name, degrees of freedom and tail convention when supplied. Logic records carry
source/target references plus relation and claim evidence; their direction does
not imply execution order.


For compact authoring, read only [Stage 03B](../../../pipeline/AUTHORING.md#stage-03b) in the shared guide. Expanded JSON remains authoritative.
