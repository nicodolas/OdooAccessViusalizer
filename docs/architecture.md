# Architecture

## Runtime flow

```text
Rescan request -> queued snapshot -> cron claim -> source reader
    -> normalized graph + findings -> snapshot persistence -> retention
    -> OWL dashboard queries
```

The addon is native Odoo: ORM models store immutable scan evidence, service
classes read Odoo security sources, and OWL calls guarded model methods. The
scanner uses elevated read access only to inspect security metadata; it never
writes source ACLs, groups or record rules.

## Boundaries

- `services/scanner.py`: source collection and snapshot construction.
- `services/normalizer.py`: stable node/edge keys and provenance.
- `services/analyzers/`: deterministic and heuristic finding engines.
- `services/graph_query.py`: bounded read/query payloads for OWL.
- `models/access_snapshot.py`: queue lifecycle and access boundary.
- `models/access_audit_event.py`: inferred snapshot-change history.
- `static/src/`: OWL control room, API adapter and graph renderer.

## Security model

All public dashboard APIs call `_check_visualizer_access()` and require
`base.group_system`. Source records are opened through standard Odoo forms;
the addon does not bypass write security with `sudo()`. Record-rule domains are
displayed as evidence, not evaluated as final runtime access.

## Verification

GitHub Actions runs syntax/XML checks and installs the addon in Odoo 19 against
PostgreSQL before running the module's TransactionCase tests.

