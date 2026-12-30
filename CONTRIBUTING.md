# Contributing

## Scope

Odoo Access Visualizer audits security snapshots and lets Settings administrators
manage source security records through native Odoo forms. Changes must preserve
the Odoo authorization boundary, snapshot lifecycle and evidence model.

## Local development

1. Put the parent directory containing `OdooAccessViusalizer` in an Odoo 19 `addons_path`.
2. Install/update `OdooAccessViusalizer` in a disposable database using the current technical directory name.
3. Run the module tests with `--test-enable`.
4. Run Python, JavaScript and XML syntax checks before opening a pull request.

## Pull requests

- Explain the security semantics affected by the change.
- Add or update a regression test for scanner/analyzer behavior.
- Do not include database dumps, credentials, local configuration or private
  workspace files.
- Keep findings evidence-backed; label heuristic analysis as Warning.

