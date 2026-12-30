# Technical module identity migration

The addon is now published as `OdooAccessViusalizer`, matching the repository
directory and the OEC deployment. Earlier local builds used the technical name
`odoo_access_visualizer`. Odoo treats these as separate modules, so an existing
database under the old name must be migrated before upgrading the new source.

This procedure changes only Odoo module metadata and XML-ID namespaces. It keeps
the installed module row and business records in place. Run it only during a
maintenance window, after a tested full database and filestore backup.

## Preconditions

- Stop all Odoo workers connected to the database.
- Make sure the new source directory `OdooAccessViusalizer` is present on the
  configured `addons_path`.
- Confirm `odoo_access_visualizer` is installed and
  `OdooAccessViusalizer` is not already registered in `ir_module_module`.
- Do not run an install or upgrade command under the new name until this
  transaction completes.

## Migration SQL

Run this transaction against the target database with a PostgreSQL account
allowed to update Odoo metadata. It aborts if the database does not match the
expected old-only state.

```sql
BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM ir_module_module
         WHERE name = 'odoo_access_visualizer' AND state = 'installed'
    ) THEN
        RAISE EXCEPTION 'Expected installed module odoo_access_visualizer';
    END IF;
    IF EXISTS (
        SELECT 1 FROM ir_module_module
         WHERE name = 'OdooAccessViusalizer'
    ) THEN
        RAISE EXCEPTION 'OdooAccessViusalizer already exists; refusing duplicate identity';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM ir_model_data
         WHERE module = 'base' AND model = 'ir.module.module'
           AND name = 'module_odoo_access_visualizer'
    ) THEN
        RAISE EXCEPTION 'Old base module XML ID is missing';
    END IF;
    IF EXISTS (
        SELECT 1 FROM ir_model_data
         WHERE module = 'base' AND model = 'ir.module.module'
           AND name = 'module_OdooAccessViusalizer'
    ) THEN
        RAISE EXCEPTION 'New base module XML ID already exists';
    END IF;
END $$;

UPDATE ir_model_data
   SET module = 'OdooAccessViusalizer'
 WHERE module = 'odoo_access_visualizer';

UPDATE ir_module_module_dependency
   SET name = 'OdooAccessViusalizer'
 WHERE name = 'odoo_access_visualizer';

UPDATE ir_module_module_exclusion
   SET name = 'OdooAccessViusalizer'
 WHERE name = 'odoo_access_visualizer';

UPDATE ir_module_module
   SET name = 'OdooAccessViusalizer'
 WHERE name = 'odoo_access_visualizer';

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
         WHERE table_schema = current_schema()
           AND table_name = 'ir_translation'
           AND column_name = 'module'
    ) THEN
        EXECUTE 'UPDATE ir_translation
                    SET module = ''OdooAccessViusalizer''
                  WHERE module = ''odoo_access_visualizer''';
    END IF;
END $$;

UPDATE ir_model_data
   SET name = 'module_OdooAccessViusalizer'
 WHERE module = 'base' AND model = 'ir.module.module'
   AND name = 'module_odoo_access_visualizer';

COMMIT;
```

## Finish and verify

1. Start Odoo with the updated source and refresh the Apps list.
2. Upgrade `OdooAccessViusalizer` once.
3. Confirm the installed module list contains exactly one installed entry with
   that name and that the existing snapshots/findings remain present.
4. Open `/odoo` with `?debug=assets` and verify JS, XML and SCSS requests load.

If any post-migration check fails, stop Odoo and restore the database and
filestore backup. Do not install the old and new names side by side.

The OEC demo database was inspected before this procedure was written: it
already reports the installed technical name `OdooAccessViusalizer`, so it does
not need this identity migration; it only needs the module upgrade after the
new source is deployed.

