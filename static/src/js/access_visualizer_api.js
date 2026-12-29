export class AccessVisualizerApi {
    constructor(orm) {
        this.orm = orm;
        this.model = "oav.access.snapshot";
    }

    dashboard(filters = {}) {
        return this.orm.call(this.model, "get_dashboard_data", [filters]);
    }

    enqueueScan() {
        return this.orm.call(this.model, "enqueue_scan", []);
    }

    status(snapshotId) {
        return this.orm.call(this.model, "get_snapshot_status", [snapshotId]);
    }

    nodeDetail(snapshotId, nodeKey) {
        return this.orm.call(this.model, "get_node_detail", [snapshotId, nodeKey]);
    }

    findings(snapshotId, filters = {}) {
        return this.orm.call(this.model, "get_findings", [snapshotId, filters]);
    }

    permissionMatrix(snapshotId, filters = {}) {
        return this.orm.call(this.model, "get_permission_matrix", [snapshotId, filters]);
    }

    recordRules(snapshotId, filters = {}) {
        return this.orm.call(this.model, "get_record_rule_explorer", [snapshotId, filters]);
    }

    userInspector(snapshotId, filters = {}) {
        return this.orm.call(this.model, "get_user_inspector", [snapshotId, filters]);
    }

    compareSnapshots(leftId, rightId) {
        return this.orm.call(this.model, "compare_snapshots", [leftId, rightId]);
    }

    compareLatestSnapshots() {
        return this.orm.call(this.model, "compare_latest_snapshots", []);
    }

    auditHistory(limit = 500) {
        return this.orm.call(this.model, "get_audit_history", [limit]);
    }

    exportFindingsCsv(snapshotId) {
        return this.orm.call(this.model, "export_findings_csv", [snapshotId]);
    }

    exportFindingsXlsx(snapshotId) {
        return this.orm.call(this.model, "export_findings_xlsx", [snapshotId]);
    }

    updateFindingWorkflow(findingId, state, note = "") {
        return this.orm.call(this.model, "update_finding_workflow", [findingId, state, note]);
    }
}

