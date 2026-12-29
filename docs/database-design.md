# Database design

## Core models

| Model | Purpose |
| --- | --- |
| `oav.access.snapshot` | Scan lifecycle, requester, timestamps and counts |
| `oav.access.snapshot.node` | Normalized users, groups, models, ACLs, rules and menus |
| `oav.access.snapshot.edge` | Stable relationships between normalized nodes |
| `oav.access.finding` | Evidence-backed deterministic/heuristic findings and triage state |
| `oav.access.audit.event` | Changes inferred between completed snapshots |

Snapshot child records use cascade deletion because they are evidence owned by
their snapshot. Audit events keep `previous_snapshot_id` nullable so retention
does not require the historical source snapshot to remain available.

## Stable identity

Nodes use `node_type:source_model:source_id` keys. Edges use
`source_key + target_key + edge_type`. Snapshot comparison therefore remains
stable across scans even when child database IDs differ.

## Audit semantics

Audit history records inferred added/removed/modified node and relationship
evidence. The scan requester is stored separately from the source-change actor;
the latter remains unknown unless an actual source audit trail exists.

