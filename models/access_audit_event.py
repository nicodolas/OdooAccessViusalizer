from odoo import fields, models


class AccessAuditEvent(models.Model):
    _name = "oav.access.audit.event"
    _description = "Access Visualizer Audit Event"
    _order = "changed_at desc, id desc"

    snapshot_id = fields.Many2one("oav.access.snapshot", ondelete="set null", index=True)
    scan_requested_by = fields.Many2one("res.users", index=True)
    previous_snapshot_id = fields.Many2one("oav.access.snapshot", ondelete="set null", index=True)
    changed_by = fields.Many2one("res.users", index=True)
    changed_at = fields.Datetime(required=True, default=fields.Datetime.now, index=True)
    source_model = fields.Char(required=True, index=True)
    source_key = fields.Char(required=True, index=True)
    change_type = fields.Selection([("added", "Added"), ("removed", "Removed"), ("modified", "Modified")], required=True, index=True)
    field_name = fields.Char(default="snapshot")
    old_value = fields.Json(default=dict)
    new_value = fields.Json(default=dict)
    evidence = fields.Json(default=dict)

