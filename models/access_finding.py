from odoo import api, fields, models
from odoo.exceptions import AccessError


class AccessFinding(models.Model):
    _name = "oav.access.finding"
    _description = "Access Visualizer Finding"
    _order = "severity desc, certainty, finding_type, id"

    snapshot_id = fields.Many2one(
        "oav.access.snapshot", required=True, ondelete="cascade", index=True
    )
    finding_type = fields.Selection(
        [
            ("implied_overlap", "Implied Group Overlap"),
            ("acl_redundancy", "ACL Redundancy"),
            ("acl_complexity", "ACL Complexity"),
            ("rule_duplicate", "Duplicate Record Rule"),
            ("rule_potential_conflict", "Potential Record Rule Conflict"),
        ],
        required=True,
        index=True,
    )
    severity = fields.Selection(
        [("info", "Info"), ("warning", "Warning"), ("critical", "Critical")],
        required=True,
        default="warning",
        index=True,
    )
    risk_level = fields.Selection(
        [("critical", "Critical"), ("high", "High"), ("medium", "Medium"), ("low", "Low")],
        compute="_compute_risk_level", store=True, index=True,
    )
    certainty = fields.Selection(
        [
            ("deterministic", "Deterministic"),
            ("heuristic", "Heuristic"),
            ("unknown", "Unknown"),
        ],
        required=True,
        default="heuristic",
        index=True,
    )
    title = fields.Char(required=True)
    description = fields.Text(required=True)
    recommendation = fields.Text()
    model_name = fields.Char(index=True)
    evidence_json = fields.Json(default=dict)
    affected_node_keys = fields.Json(default=list)
    affected_edge_keys = fields.Json(default=list)
    fingerprint = fields.Char(index=True)
    workflow_state = fields.Selection(
        [("open", "Open"), ("accepted", "Accepted"), ("remediated", "Remediated"), ("ignored", "Ignored")],
        required=True, default="open", index=True,
    )
    workflow_note = fields.Text()
    workflow_updated_by = fields.Many2one("res.users", readonly=True)
    workflow_updated_at = fields.Datetime(readonly=True)

    @api.depends("severity", "certainty")
    def _compute_risk_level(self):
        for finding in self:
            finding.risk_level = {
                "critical": "critical",
                "warning": "high" if finding.certainty == "deterministic" else "medium",
                "info": "low",
            }.get(finding.severity, "medium")

    def write(self, vals):
        workflow_fields = {"workflow_state", "workflow_note", "workflow_updated_by", "workflow_updated_at"}
        if workflow_fields.intersection(vals) and not self.env.context.get("oav_workflow_transition"):
            raise AccessError("Finding workflow changes must use the audited transition method.")
        return super().write(vals)

