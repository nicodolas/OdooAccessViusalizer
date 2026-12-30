from odoo.tests.common import TransactionCase

from .common import AccessVisualizerCase


class AccessGraphQueryTest(AccessVisualizerCase):
    def test_dashboard_has_stable_contract(self):
        result = self.Snapshot.get_dashboard_data()
        self.assertIn("latest", result)
        self.assertIn("active", result)
        self.assertIn("graph", result)
        self.assertIn("nodes", result["graph"])
        self.assertIn("edges", result["graph"])

    def test_user_inspector_exposes_permission_evidence_contract(self):
        snapshot = self.Snapshot.create({"name": "User evidence", "state": "completed"})
        result = self.Snapshot.get_user_inspector(snapshot.id)
        self.assertIn("rows", result)
        self.assertIn("total", result)
        for row in result["rows"]:
            self.assertIn("permissions", row)
            self.assertIn("permission_count", row)
            self.assertIn("rule_count", row)
