from odoo.tests.common import TransactionCase

from .common import AccessVisualizerCase


class AccessSnapshotLifecycleTest(AccessVisualizerCase):
    def test_scan_transaction_uses_repeatable_read_snapshot(self):
        self.env.cr.execute("SHOW transaction_isolation")
        self.assertEqual(self.env.cr.fetchone()[0], "repeatable read")

    def test_enqueue_returns_queued_snapshot(self):
        result = self.Snapshot.enqueue_scan()
        self.assertIn(result["state"], ("queued", "running"))
        self.assertTrue(result["id"])

    def test_active_scan_is_reused(self):
        first = self.Snapshot.enqueue_scan()
        second = self.Snapshot.enqueue_scan()
        self.assertEqual(first["id"], second["id"])

    def test_finding_workflow_update_records_actor_and_time(self):
        snapshot = self.Snapshot.create({"name": "Workflow test", "state": "completed"})
        finding = self.Finding.create({
            "snapshot_id": snapshot.id,
            "finding_type": "acl_complexity",
            "severity": "warning",
            "certainty": "heuristic",
            "title": "Workflow test",
            "description": "Test finding",
        })
        result = self.Snapshot.update_finding_workflow(finding.id, "accepted", "Reviewed by admin")
        self.assertEqual(result["workflow_state"], "accepted")
        self.assertEqual(finding.workflow_note, "Reviewed by admin")
        self.assertEqual(finding.workflow_updated_by, self.env.user)
        self.assertTrue(finding.workflow_updated_at)

