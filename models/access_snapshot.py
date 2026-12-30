import logging
import time
import base64
import csv
import io
import zipfile
from xml.sax.saxutils import escape

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

from ..services.graph_query import AccessGraphQuery
from ..services.scanner import AccessSnapshotScanner

_logger = logging.getLogger(__name__)


class AccessSnapshot(models.Model):
    _name = "oav.access.snapshot"
    _description = "Odoo Access Visualizer Snapshot"
    _order = "create_date desc, id desc"

    name = fields.Char(required=True, copy=False, default="New scan")
    state = fields.Selection(
        [
            ("queued", "Queued"),
            ("running", "Running"),
            ("completed", "Completed"),
            ("failed", "Failed"),
        ],
        required=True,
        default="queued",
        index=True,
        copy=False,
    )
    requested_by = fields.Many2one("res.users", required=True, index=True, copy=False)
    requested_at = fields.Datetime(required=True, default=fields.Datetime.now, copy=False)
    started_at = fields.Datetime(copy=False)
    completed_at = fields.Datetime(copy=False)
    failed_at = fields.Datetime(copy=False)
    error_message = fields.Text(copy=False)
    scan_duration_seconds = fields.Float(copy=False)
    node_count = fields.Integer(copy=False)
    edge_count = fields.Integer(copy=False)
    finding_count = fields.Integer(copy=False)
    retention_count = fields.Integer(default=5, required=True)
    scan_version = fields.Char(default="1", required=True, copy=False)
    node_ids = fields.One2many("oav.access.snapshot.node", "snapshot_id")
    edge_ids = fields.One2many("oav.access.snapshot.edge", "snapshot_id")
    finding_ids = fields.One2many("oav.access.finding", "snapshot_id")

    _retention_check = models.Constraint(
        "CHECK(retention_count >= 5 AND retention_count <= 10)",
        "Snapshot retention must stay between 5 and 10.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals.setdefault("requested_by", self.env.user.id)
            vals.setdefault("requested_at", fields.Datetime.now())
        return super().create(vals_list)

    @api.model
    def _check_visualizer_access(self):
        if not self.env.user.has_group("base.group_system"):
            raise AccessError(_("Only Settings administrators can use Access Visualizer."))

    @api.model
    def _active_scan_id(self):
        self.env.cr.execute(
            """
            SELECT id
              FROM oav_access_snapshot
             WHERE state IN ('queued', 'running')
             ORDER BY id
             LIMIT 1
            """
        )
        row = self.env.cr.fetchone()
        return row[0] if row else False

    @api.model
    def enqueue_scan(self):
        self._check_visualizer_access()
        active_id = self._active_scan_id()
        if active_id:
            snapshot = self.browse(active_id)
        else:
            snapshot = self.create(
                {
                    "name": _("Security scan %s") % fields.Datetime.now(),
                    "state": "queued",
                    "requested_by": self.env.user.id,
                }
            )
        return snapshot._status_payload()

    @api.model
    def cron_process_queue(self):
        """Claim and process one scan without blocking a web request."""
        snapshot = self._claim_next_scan()
        if not snapshot:
            return False

        snapshot_id = snapshot.id
        started = time.monotonic()
        try:
            # Make the running state visible before the potentially long scan.
            # Odoo's repeatable-read transaction starts its source snapshot on
            # the scanner's first query after this commit.
            self.env.cr.commit()
            result = AccessSnapshotScanner(self.env, snapshot).run()
            snapshot = self.browse(snapshot_id)
            snapshot.write(
                {
                    "state": "completed",
                    "completed_at": fields.Datetime.now(),
                    "scan_duration_seconds": time.monotonic() - started,
                    "node_count": result["node_count"],
                    "edge_count": result["edge_count"],
                    "finding_count": result["finding_count"],
                    "error_message": False,
                }
            )
            snapshot._record_audit_events()
            snapshot._apply_retention()
            self.env.cr.commit()
        except Exception as exc:
            _logger.exception("Access Visualizer scan %s failed", snapshot_id)
            self.env.cr.rollback()
            snapshot = self.browse(snapshot_id)
            snapshot.write(
                {
                    "state": "failed",
                    "failed_at": fields.Datetime.now(),
                    "scan_duration_seconds": time.monotonic() - started,
                    "error_message": str(exc)[:2000],
                }
            )
            self.env.cr.commit()
        return True

    def _record_audit_events(self):
        self.ensure_one()
        previous = self.search(
            [("state", "=", "completed"), ("id", "!=", self.id)],
            order="completed_at desc, id desc", limit=1,
        )
        if not previous:
            return
        Node = self.env["oav.access.snapshot.node"].sudo()
        before = {node.node_key: node for node in Node.search([("snapshot_id", "=", previous.id)])}
        after = {node.node_key: node for node in Node.search([("snapshot_id", "=", self.id)])}
        values = []
        for key in after.keys() - before.keys():
            node = after[key]
            values.append({"snapshot_id": self.id, "previous_snapshot_id": previous.id, "scan_requested_by": self.requested_by.id, "source_model": node.source_model or "snapshot.node", "source_key": key, "change_type": "added", "new_value": {"label": node.label, "technical_name": node.technical_name, "module": node.module, "category": node.category, "metadata": node.metadata_json or {}}, "evidence": {"node_type": node.node_type, "actor": "unknown"}})
        for key in before.keys() - after.keys():
            node = before[key]
            values.append({"snapshot_id": self.id, "previous_snapshot_id": previous.id, "scan_requested_by": self.requested_by.id, "source_model": node.source_model or "snapshot.node", "source_key": key, "change_type": "removed", "old_value": {"label": node.label, "technical_name": node.technical_name, "module": node.module, "category": node.category, "metadata": node.metadata_json or {}}, "evidence": {"node_type": node.node_type, "actor": "unknown"}})
        for key in before.keys() & after.keys():
            old = {"label": before[key].label, "technical_name": before[key].technical_name, "module": before[key].module, "category": before[key].category, "metadata": before[key].metadata_json or {}}
            new = {"label": after[key].label, "technical_name": after[key].technical_name, "module": after[key].module, "category": after[key].category, "metadata": after[key].metadata_json or {}}
            if old != new:
                values.append({"snapshot_id": self.id, "previous_snapshot_id": previous.id, "scan_requested_by": self.requested_by.id, "source_model": after[key].source_model or "snapshot.node", "source_key": key, "change_type": "modified", "old_value": old, "new_value": new, "evidence": {"node_type": after[key].node_type, "actor": "unknown"}})
        Edge = self.env["oav.access.snapshot.edge"].sudo()
        old_edges = {(edge.source_key, edge.target_key, edge.edge_type): edge for edge in Edge.search([("snapshot_id", "=", previous.id)])}
        new_edges = {(edge.source_key, edge.target_key, edge.edge_type): edge for edge in Edge.search([("snapshot_id", "=", self.id)])}
        for key in new_edges.keys() - old_edges.keys():
            values.append({"snapshot_id": self.id, "previous_snapshot_id": previous.id, "scan_requested_by": self.requested_by.id, "source_model": "oav.access.snapshot.edge", "source_key": ":".join(key), "change_type": "added", "new_value": {"source": key[0], "target": key[1], "type": key[2]}, "evidence": {"kind": "relationship", "actor": "unknown"}})
        for key in old_edges.keys() - new_edges.keys():
            values.append({"snapshot_id": self.id, "previous_snapshot_id": previous.id, "scan_requested_by": self.requested_by.id, "source_model": "oav.access.snapshot.edge", "source_key": ":".join(key), "change_type": "removed", "old_value": {"source": key[0], "target": key[1], "type": key[2]}, "evidence": {"kind": "relationship", "actor": "unknown"}})
        if values:
            self.env["oav.access.audit.event"].sudo().create(values)

    @api.model
    def _claim_next_scan(self):
        self.env.cr.execute(
            """
            SELECT id
              FROM oav_access_snapshot
             WHERE state = 'queued'
             ORDER BY id
             LIMIT 1
             FOR UPDATE SKIP LOCKED
            """
        )
        row = self.env.cr.fetchone()
        if not row:
            return self.browse()
        snapshot = self.browse(row[0])
        snapshot.write({"state": "running", "started_at": fields.Datetime.now()})
        return snapshot

    def _apply_retention(self):
        self.ensure_one()
        successful = self.search(
            [("state", "=", "completed")], order="completed_at desc, id desc"
        )
        stale = successful[self.retention_count :]
        if stale:
            stale.unlink()

    def _status_payload(self):
        self.ensure_one()
        return {
            "id": self.id,
            "name": self.name,
            "state": self.state,
            "requested_at": self.requested_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "failed_at": self.failed_at,
            "error_message": self.error_message,
            "node_count": self.node_count,
            "edge_count": self.edge_count,
            "finding_count": self.finding_count,
        }

    @api.model
    def get_dashboard_data(self, filters=None):
        self._check_visualizer_access()
        latest = self.search(
            [("state", "=", "completed")], order="completed_at desc, id desc", limit=1
        )
        active = self.search(
            [("state", "in", ["queued", "running"])], order="id desc", limit=1
        )
        graph_query = AccessGraphQuery(self.env)
        graph = graph_query.get_graph(latest, filters or {}) if latest else {
            "nodes": [],
            "edges": [],
            "budget_exceeded": False,
            "needs_focus": False,
            "total_nodes": 0,
            "total_edges": 0,
        }
        return {
            "latest": latest._status_payload() if latest else None,
            "active": active._status_payload() if active else None,
            "overview": graph_query.get_overview(latest) if latest else {
                "layers": [],
                "severity_counts": {},
                "finding_type_counts": [],
                "top_findings": [],
            },
            "graph": graph,
        }

    @api.model
    def get_snapshot_status(self, snapshot_id):
        self._check_visualizer_access()
        snapshot = self.browse(snapshot_id).exists()
        if not snapshot:
            raise UserError(_("The requested snapshot no longer exists."))
        return snapshot._status_payload()

    @api.model
    def get_node_detail(self, snapshot_id, node_key):
        self._check_visualizer_access()
        snapshot = self.browse(snapshot_id).exists()
        if not snapshot or snapshot.state != "completed":
            raise UserError(_("Only a completed snapshot can be inspected."))
        return AccessGraphQuery(self.env).get_node_detail(snapshot, node_key)

    @api.model
    def get_findings(self, snapshot_id, filters=None):
        self._check_visualizer_access()
        snapshot = self.browse(snapshot_id).exists()
        if not snapshot or snapshot.state != "completed":
            return []
        return AccessGraphQuery(self.env).get_findings(snapshot, filters or {})

    @api.model
    def get_permission_matrix(self, snapshot_id, filters=None):
        self._check_visualizer_access()
        snapshot = self.browse(snapshot_id).exists()
        if not snapshot or snapshot.state != "completed":
            raise UserError(_("Only a completed snapshot can be inspected."))
        return AccessGraphQuery(self.env).get_permission_matrix(snapshot, filters or {})

    @api.model
    def get_record_rule_explorer(self, snapshot_id, filters=None):
        self._check_visualizer_access()
        snapshot = self.browse(snapshot_id).exists()
        if not snapshot or snapshot.state != "completed":
            raise UserError(_("Only a completed snapshot can be inspected."))
        return AccessGraphQuery(self.env).get_record_rule_explorer(snapshot, filters or {})

    @api.model
    def get_user_inspector(self, snapshot_id, filters=None):
        self._check_visualizer_access()
        snapshot = self.browse(snapshot_id).exists()
        if not snapshot or snapshot.state != "completed":
            raise UserError(_("Only a completed snapshot can be inspected."))
        return AccessGraphQuery(self.env).get_user_inspector(snapshot, filters or {})

    @api.model
    def compare_snapshots(self, left_id, right_id):
        self._check_visualizer_access()
        left = self.browse(left_id).exists()
        right = self.browse(right_id).exists()
        if not left or not right or left.state != "completed" or right.state != "completed":
            raise UserError(_("Only completed snapshots can be compared."))
        return AccessGraphQuery(self.env).compare_snapshots(left, right)

    @api.model
    def compare_latest_snapshots(self):
        self._check_visualizer_access()
        snapshots = self.search([("state", "=", "completed")], order="completed_at desc, id desc", limit=2)
        if len(snapshots) < 2:
            raise UserError(_("At least two completed snapshots are required for comparison."))
        return AccessGraphQuery(self.env).compare_snapshots(snapshots[1], snapshots[0])

    @api.model
    def get_audit_history(self, limit=500):
        self._check_visualizer_access()
        events = self.env["oav.access.audit.event"].sudo().search([], order="changed_at desc, id desc", limit=min(int(limit), 1000))
        return [{"id": event.id, "changed_at": event.changed_at, "changed_by": event.changed_by.display_name if event.changed_by else "Unknown (inferred)", "scan_requested_by": event.scan_requested_by.display_name if event.scan_requested_by else "", "source_model": event.source_model, "source_key": event.source_key, "change_type": event.change_type, "old_value": event.old_value or {}, "new_value": event.new_value or {}, "evidence": event.evidence or {}} for event in events]

    @api.model
    def export_findings_csv(self, snapshot_id):
        self._check_visualizer_access()
        snapshot = self.browse(snapshot_id).exists()
        if not snapshot or snapshot.state != "completed":
            raise UserError(_("Only a completed snapshot can be exported."))
        findings = self.env["oav.access.finding"].sudo().search([("snapshot_id", "=", snapshot.id)], order="severity desc, id")
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(["ID", "Risk", "Severity", "Certainty", "Workflow", "Type", "Title", "Model", "Description", "Recommendation"])
        for finding in findings:
            writer.writerow([finding.id, finding.risk_level, finding.severity, finding.certainty, finding.workflow_state, finding.finding_type, finding.title, finding.model_name or "", finding.description, finding.recommendation or ""])
        payload = base64.b64encode(stream.getvalue().encode("utf-8-sig")).decode("ascii")
        return {"filename": f"access-findings-{snapshot.id}.csv", "content": payload, "mime": "text/csv;charset=utf-8"}

    @api.model
    def export_findings_xlsx(self, snapshot_id):
        self._check_visualizer_access()
        snapshot = self.browse(snapshot_id).exists()
        if not snapshot or snapshot.state != "completed":
            raise UserError(_("Only a completed snapshot can be exported."))
        findings = self.env["oav.access.finding"].sudo().search([("snapshot_id", "=", snapshot.id)], order="severity desc, id")
        rows = [["ID", "Risk", "Severity", "Certainty", "Workflow", "Type", "Title", "Model", "Description", "Recommendation"]]
        rows += [[finding.id, finding.risk_level, finding.severity, finding.certainty, finding.workflow_state, finding.finding_type, finding.title, finding.model_name or "", finding.description, finding.recommendation or ""] for finding in findings]
        cells = []
        for row_index, row in enumerate(rows, 1):
            cell_xml = []
            for col_index, value in enumerate(row):
                col = ""
                n = col_index
                while True:
                    col = chr(65 + n % 26) + col
                    n = n // 26 - 1
                    if n < 0:
                        break
                value = escape(str(value if value is not None else ""))
                cell_xml.append(f'<c r="{col}{row_index}" t="inlineStr"><is><t>{value}</t></is></c>')
            cells.append(f'<row r="{row_index}">{"".join(cell_xml)}</row>')
        files = {
            "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
            "_rels/.rels": '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
            "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
            "xl/workbook.xml": '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Findings" sheetId="1" r:id="rId1"/></sheets></workbook>',
            "xl/worksheets/sheet1.xml": f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{"".join(cells)}</sheetData></worksheet>',
        }
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        return {"filename": f"access-findings-{snapshot.id}.xlsx", "content": base64.b64encode(output.getvalue()).decode("ascii"), "mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}

    @api.model
    def update_finding_workflow(self, finding_id, state, note=""):
        self._check_visualizer_access()
        if state not in {"open", "accepted", "remediated", "ignored"}:
            raise UserError(_("Invalid finding workflow state."))
        finding = self.env["oav.access.finding"].sudo().browse(finding_id).exists()
        if not finding:
            raise UserError(_("The requested finding no longer exists."))
        finding.with_context(oav_workflow_transition=True).write({"workflow_state": state, "workflow_note": note or False, "workflow_updated_by": self.env.user.id, "workflow_updated_at": fields.Datetime.now()})
        return {"id": finding.id, "workflow_state": finding.workflow_state, "workflow_note": finding.workflow_note or "", "updated_by": finding.workflow_updated_by.display_name, "updated_at": finding.workflow_updated_at}
