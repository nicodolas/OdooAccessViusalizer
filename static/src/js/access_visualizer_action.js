import { Component, onPatched, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";

import { AccessVisualizerApi } from "./access_visualizer_api";
import { AccessGraphRenderer } from "./graph_renderer";

export class AccessVisualizerAction extends Component {
    static template = "odoo_access_visualizer.AccessVisualizerAction";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.api = new AccessVisualizerApi(this.orm);
        this.graphRef = useRef("graph");
        this.state = useState({
            loading: true,
            error: null,
            dashboard: null,
            graph: { nodes: [], edges: [], needs_focus: false },
            findings: [],
            matrix: { rows: [], total: 0 },
            rules: { rows: [], total: 0 },
            users: { rows: [], total: 0 },
            comparison: null,
            audit: [],
            selectedNode: null,
            activeTab: "overview",
            filters: {
                search: "",
                module: "",
                node_types: [],
                explore: false,
            },
        });
        this.pollTimer = null;
        this.renderer = null;
        this.renderedGraphKey = null;
        onWillStart(() => this.reload());
        onPatched(() => {
            this.renderGraph();
            this.startPollingIfNeeded();
        });
        onWillUnmount(() => {
            this.stopPolling();
            this.renderer?.destroy();
        });
    }

    async reload() {
        const previousSnapshotId = this.state.dashboard?.latest?.id;
        this.state.loading = true;
        this.state.error = null;
        try {
            this.state.dashboard = await this.api.dashboard(this.state.filters);
            if (previousSnapshotId && previousSnapshotId !== this.state.dashboard.latest?.id) {
                this.state.matrix = { rows: [], total: 0 };
                this.state.rules = { rows: [], total: 0 };
                this.state.comparison = null;
                if (["matrix", "rules", "users"].includes(this.state.activeTab) && this.state.dashboard.latest) {
                    await this.loadEvidenceTab(this.state.activeTab, this.state.dashboard.latest.id);
                }
            }
            this.state.graph = this.state.dashboard.graph || { nodes: [], edges: [], needs_focus: false };
            const latest = this.state.dashboard.latest;
            this.state.findings = latest
                ? (this.state.dashboard.overview?.top_findings || await this.api.findings(latest.id))
                : [];
        } catch (error) {
            this.state.error = error.message || _t("Unable to load Access Visualizer.");
        } finally {
            this.state.loading = false;
            this.renderGraph();
            this.startPollingIfNeeded();
        }
    }

    renderGraph() {
        if (!this.graphRef.el) {
            if (this.renderer) {
                this.renderer.destroy();
                this.renderer = null;
                this.renderedGraphKey = null;
            }
            return;
        }
        if (this.state.loading) {
            return;
        }
        if (!this.renderer) {
            this.renderer = new AccessGraphRenderer(this.graphRef.el, (key) => this.selectNode(key));
        }
        const graphKey = JSON.stringify({
            needsFocus: this.state.graph.needs_focus,
            nodes: this.state.graph.nodes.map((node) => node.id),
            edges: this.state.graph.edges.map((edge) => edge.id),
        });
        if (graphKey !== this.renderedGraphKey) {
            this.renderedGraphKey = graphKey;
            this.renderer.render(this.state.graph);
        }
    }

    setTab(event) {
        const tab = event.currentTarget.dataset.tab;
        this.state.activeTab = tab;
        if (["matrix", "rules", "users"].includes(tab) && this.state.dashboard?.latest) {
            this.loadEvidenceTab(tab, this.state.dashboard.latest.id);
        }
        if (tab === "findings" && this.state.dashboard?.latest) {
            this.api.findings(this.state.dashboard.latest.id, { limit: 500 })
                .then((findings) => { this.state.findings = findings; })
                .catch((error) => { this.state.error = error.message; });
        }
    }

    async loadEvidenceTab(tab, snapshotId) {
        try {
            const filters = this.state.filters.search ? { search: this.state.filters.search } : {};
            const result = tab === "matrix"
                ? await this.api.permissionMatrix(snapshotId, filters)
                : tab === "rules" ? await this.api.recordRules(snapshotId, filters) : await this.api.userInspector(snapshotId, filters);
            if (this.state.dashboard?.latest?.id !== snapshotId) return;
            if (tab === "matrix") this.state.matrix = result;
            if (tab === "rules") this.state.rules = result;
            if (tab === "users") this.state.users = result;
        } catch (error) {
            this.state.error = error.message || _t("Unable to load evidence.");
        }
    }

    async openSnapshotHistory() {
        await this.action.doAction("OdooAccessViusalizer.action_oav_snapshot");
    }

    async compareLatestSnapshot() {
        try {
            const result = await this.api.compareLatestSnapshots();
            this.state.comparison = result;
            this.state.activeTab = "compare";
        } catch (error) {
            this.state.error = error.message || _t("Unable to compare snapshots.");
        }
    }

    async openAuditHistory() {
        try {
            this.state.audit = await this.api.auditHistory();
            this.state.activeTab = "audit";
        } catch (error) {
            this.state.error = error.message || _t("Unable to load audit history.");
        }
    }

    async openSourceRecord() {
        const node = this.state.selectedNode?.node;
        if (!node?.source_model || !node.source_id) return;
        await this.action.doAction({
            type: "ir.actions.act_window",
            res_model: node.source_model,
            res_id: node.source_id,
            views: [[false, "form"]],
            target: "new",
        });
    }

    async openSecurityManager(event) {
        const managers = {
            users: { model: "res.users", label: _t("Manage users") },
            groups: { model: "res.groups", label: _t("Manage groups") },
            acl: { model: "ir.model.access", label: _t("Manage access controls") },
            rules: { model: "ir.rule", label: _t("Manage record rules") },
        };
        const manager = managers[event.currentTarget.dataset.manager];
        if (!manager) return;
        try {
            await this.action.doAction({
                type: "ir.actions.act_window",
                name: manager.label,
                res_model: manager.model,
                view_mode: "list,form",
                views: [[false, "list"], [false, "form"]],
                target: "new",
            });
        } catch (error) {
            this.state.error = error.message || _t("Unable to open Odoo security manager.");
        }
    }

    async exportFindingsCsv() {
        const snapshot = this.state.dashboard?.latest;
        if (!snapshot) return;
        try {
            const file = await this.api.exportFindingsCsv(snapshot.id);
            const link = document.createElement("a");
            link.href = `data:${file.mime};base64,${file.content}`;
            link.download = file.filename;
            link.click();
        } catch (error) {
            this.state.error = error.message || _t("Unable to export findings.");
        }
    }

    async exportFindingsXlsx() {
        const snapshot = this.state.dashboard?.latest;
        if (!snapshot) return;
        try {
            const file = await this.api.exportFindingsXlsx(snapshot.id);
            const link = document.createElement("a");
            link.href = `data:${file.mime};base64,${file.content}`;
            link.download = file.filename;
            link.click();
        } catch (error) {
            this.state.error = error.message || _t("Unable to export findings.");
        }
    }

    async updateFindingWorkflow(event) {
        const findingId = Number(event.currentTarget.dataset.findingId);
        const state = event.currentTarget.value;
        try {
            const current = this.state.findings.find((finding) => finding.id === findingId);
            await this.api.updateFindingWorkflow(findingId, state, current?.workflow_note || "");
            const latest = this.state.dashboard?.latest;
            if (latest && this.state.activeTab === "findings") this.state.findings = await this.api.findings(latest.id, { limit: 500 });
            if (latest && this.state.activeTab === "overview") this.state.findings = await this.api.findings(latest.id, { limit: 5 });
        } catch (error) {
            this.state.error = error.message || _t("Unable to update finding.");
        }
    }

    chooseLayer(event) {
        const nodeType = event.target.value;
        this.state.filters.node_types = nodeType ? [nodeType] : [];
        this.state.filters.explore = Boolean(nodeType || this.state.filters.search);
    }

    async applyGraphFilters() {
        this.state.filters.explore = Boolean(
            this.state.filters.search || this.state.filters.node_types.length
        );
        await this.reload();
    }

    async openGraphLayer(event) {
        this.state.activeTab = "graph";
        this.state.filters.node_types = [event.currentTarget.dataset.layer];
        this.state.filters.explore = true;
        await this.reload();
    }

    async clearGraphFilters() {
        this.state.filters.search = "";
        this.state.filters.module = "";
        this.state.filters.node_types = [];
        this.state.filters.explore = false;
        await this.reload();
    }

    async enqueueScan() {
        try {
            await this.api.enqueueScan();
            this.notification.add(_t("Security scan queued."), { type: "success" });
            await this.reload();
        } catch (error) {
            this.state.error = error.message || _t("Unable to queue a scan.");
        }
    }

    async selectNode(nodeKey) {
        const latest = this.state.dashboard?.latest;
        if (!latest) {
            return;
        }
        try {
            this.state.selectedNode = await this.api.nodeDetail(latest.id, nodeKey);
        } catch (error) {
            this.state.error = error.message || _t("Unable to load node details.");
        }
    }

    async focusFinding(event) {
        const findingId = Number(event.currentTarget.dataset.findingId);
        const finding = this.state.findings.find((item) => item.id === findingId);
        if (!finding) {
            return;
        }
        this.state.activeTab = "graph";
        this.state.filters.search = finding.model_name || "";
        this.state.filters.node_types = finding.model_name ? ["model"] : [];
        this.state.filters.explore = true;
        await this.reload();
    }

    formatJson(value) {
        return JSON.stringify(value || {}, null, 2);
    }

    getAccessModes(metadata) {
        const labels = {
            perm_read: _t("Read"),
            perm_write: _t("Write"),
            perm_create: _t("Create"),
            perm_unlink: _t("Delete"),
        };
        return Object.entries(labels)
            .filter(([key]) => metadata?.[key])
            .map(([, label]) => label);
    }

    startPollingIfNeeded() {
        if (this.state.dashboard?.active && !this.pollTimer) {
            this.pollTimer = setInterval(() => this.reload(), 5000);
        } else if (!this.state.dashboard?.active) {
            this.stopPolling();
        }
    }

    stopPolling() {
        if (this.pollTimer) {
            clearInterval(this.pollTimer);
            this.pollTimer = null;
        }
    }
}

registry.category("actions").add("odoo_access_visualizer", AccessVisualizerAction);
