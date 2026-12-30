from collections import defaultdict


class AccessGraphQuery:
    NODE_LIMIT = 250
    EDGE_LIMIT = 1500
    SEED_LIMIT = 50
    EXPANSION_HOPS = 3

    NODE_LABELS = {
        "category": "Module categories",
        "privilege": "Privileges",
        "user": "Users",
        "group": "Security groups",
        "model": "Models",
        "acl": "Access controls",
        "rule": "Record rules",
        "menu": "Menus",
    }

    FINDING_LABELS = {
        "implied_overlap": "Implied group overlap",
        "acl_redundancy": "ACL redundancy",
        "acl_complexity": "ACL complexity",
        "rule_duplicate": "Duplicate record rule",
        "rule_potential_conflict": "Potential rule interaction",
    }

    def __init__(self, env):
        self.env = env

    def _snapshot_nodes_by_source(self, snapshot, node_type):
        Node = self.env["oav.access.snapshot.node"].sudo()
        return {
            node.source_id: node
            for node in Node.search(
                [("snapshot_id", "=", snapshot.id), ("node_type", "=", node_type)]
            )
        }

    @staticmethod
    def _node_payload(node):
        return {
            "id": node.node_key,
            "key": node.node_key,
            "type": node.node_type,
            "label": node.label,
            "module": node.module or "unknown",
            "category": node.category or "",
            "source_model": node.source_model or "",
            "source_id": node.source_id or 0,
            "technical_name": node.technical_name or "",
            "metadata": node.metadata_json or {},
        }

    @staticmethod
    def _edge_payload(edge):
        return {
            "id": f"{edge.source_key}>{edge.target_key}:{edge.edge_type}",
            "source": edge.source_key,
            "target": edge.target_key,
            "type": edge.edge_type,
            "label": edge.label or "",
            "metadata": edge.metadata_json or {},
        }

    def get_graph(self, snapshot, filters):
        if not snapshot:
            return {
                "nodes": [],
                "edges": [],
                "budget_exceeded": False,
                "needs_focus": False,
                "total_nodes": 0,
                "total_edges": 0,
            }
        Node = self.env["oav.access.snapshot.node"].sudo()
        Edge = self.env["oav.access.snapshot.edge"].sudo()
        domain = [("snapshot_id", "=", snapshot.id)]
        node_types = filters.get("node_types") or []
        if node_types:
            domain.append(("node_type", "in", node_types))
        if filters.get("search"):
            search = filters["search"]
            domain.extend(["|", ("label", "ilike", search), ("search_text", "ilike", search)])
        if filters.get("module"):
            domain.append(("module", "=", filters["module"]))

        total_nodes = Node.search_count(domain)
        total_edges = Edge.search_count([("snapshot_id", "=", snapshot.id)])
        if not filters.get("explore"):
            return {
                "nodes": [],
                "edges": [],
                "budget_exceeded": total_nodes > self.NODE_LIMIT,
                "needs_focus": bool(total_nodes),
                "total_nodes": total_nodes,
                "total_edges": total_edges,
                "render_limits": {"nodes": self.NODE_LIMIT, "edges": self.EDGE_LIMIT},
            }

        seed_limit = min(self.NODE_LIMIT, self.SEED_LIMIT)
        seed_nodes = Node.search(domain, order="node_type, label, id", limit=seed_limit + 1)
        seed_count = total_nodes
        budget_exceeded = seed_count > seed_limit
        ordered_keys = list(seed_nodes[:seed_limit].mapped("node_key"))
        known_keys = set(ordered_keys)

        # Expand up to three permission hops so model focus can reach
        # Model -> ACL/Rule -> Group -> User/Menu/Privilege.
        for _hop in range(self.EXPANSION_HOPS):
            if not ordered_keys:
                break
            neighborhood_edges = Edge.search(
                [
                    ("snapshot_id", "=", snapshot.id),
                    "|",
                    ("source_key", "in", ordered_keys),
                    ("target_key", "in", ordered_keys),
                ],
                order="id",
                limit=self.EDGE_LIMIT * 2 + 1,
            )
            added = 0
            for edge in neighborhood_edges:
                for key in (edge.source_key, edge.target_key):
                    if key not in known_keys:
                        known_keys.add(key)
                        if len(ordered_keys) < self.NODE_LIMIT:
                            ordered_keys.append(key)
                        else:
                            budget_exceeded = True
                        added += 1
            if not added:
                break

        node_domain = [("snapshot_id", "=", snapshot.id), ("node_key", "in", ordered_keys)]
        nodes = Node.search(node_domain, order="node_type, label, id")
        keys = nodes.mapped("node_key")
        edge_domain = [("snapshot_id", "=", snapshot.id)]
        if keys:
            edge_domain.extend([("source_key", "in", keys), ("target_key", "in", keys)])
        else:
            edge_domain.append(("id", "=", 0))
        edges = Edge.search(edge_domain, order="edge_type, id", limit=self.EDGE_LIMIT + 1)
        if len(edges) > self.EDGE_LIMIT:
            budget_exceeded = True
            edges = edges[: self.EDGE_LIMIT]
        return {
            "nodes": [self._node_payload(node) for node in nodes],
            "edges": [self._edge_payload(edge) for edge in edges],
            "budget_exceeded": budget_exceeded,
            "needs_focus": False,
            "total_nodes": total_nodes,
            "rendered_nodes": len(nodes),
            "total_edges": total_edges,
            "seed_count": seed_count,
            "render_limits": {"nodes": self.NODE_LIMIT, "edges": self.EDGE_LIMIT},
        }

    def get_node_detail(self, snapshot, node_key):
        Node = self.env["oav.access.snapshot.node"].sudo()
        node = Node.search([( "snapshot_id", "=", snapshot.id), ("node_key", "=", node_key)], limit=1)
        if not node:
            return None
        Edge = self.env["oav.access.snapshot.edge"].sudo()
        edges = Edge.search(
            [
                ("snapshot_id", "=", snapshot.id),
                "|",
                ("source_key", "=", node_key),
                ("target_key", "=", node_key),
            ],
            limit=200,
        )
        related_keys = set()
        for edge in edges:
            related_keys.add(edge.target_key if edge.source_key == node_key else edge.source_key)
        related_nodes = Node.search(
            [("snapshot_id", "=", snapshot.id), ("node_key", "in", list(related_keys))]
        )
        related_by_key = {related.node_key: related for related in related_nodes}
        relationships = []
        for edge in edges:
            related_key = edge.target_key if edge.source_key == node_key else edge.source_key
            related = related_by_key.get(related_key)
            if not related:
                continue
            relationships.append(
                {
                    "edge_type": edge.edge_type,
                    "direction": "out" if edge.source_key == node_key else "in",
                    "node": self._node_payload(related),
                    "metadata": edge.metadata_json or {},
                }
            )
        relationships.sort(key=lambda item: (item["edge_type"], item["node"]["label"]))
        return {
            "node": self._node_payload(node),
            "edges": [self._edge_payload(edge) for edge in edges],
            "relationships": relationships,
        }

    def get_findings(self, snapshot, filters):
        Finding = self.env["oav.access.finding"].sudo()
        domain = [("snapshot_id", "=", snapshot.id)]
        if filters.get("severity"):
            domain.append(("severity", "=", filters["severity"]))
        if filters.get("finding_type"):
            domain.append(("finding_type", "=", filters["finding_type"]))
        limit = min(int(filters.get("limit", 500)), 500)
        findings = Finding.search(domain, order="severity desc, certainty, id", limit=limit)
        return [
            {
                "id": finding.id,
                "type": finding.finding_type,
                "severity": finding.severity,
                "risk_level": finding.risk_level,
                "workflow_state": finding.workflow_state,
                "workflow_note": finding.workflow_note or "",
                "certainty": finding.certainty,
                "title": finding.title,
                "description": finding.description,
                "recommendation": finding.recommendation or "",
                "model_name": finding.model_name or "",
                "evidence": finding.evidence_json or {},
                "node_keys": finding.affected_node_keys or [],
                "edge_keys": finding.affected_edge_keys or [],
            }
            for finding in findings
        ]

    def get_permission_matrix(self, snapshot, filters=None):
        """Return an evidence-backed ACL matrix from the selected snapshot.

        This is intentionally an ACL matrix, not a claim about final runtime
        access: record rules and request context can still restrict a result.
        """
        filters = filters or {}
        Node = self.env["oav.access.snapshot.node"].sudo()
        acl_domain = [("snapshot_id", "=", snapshot.id), ("node_type", "=", "acl")]
        acl_nodes = Node.search(acl_domain, order="label, id")
        model_by_id = self._snapshot_nodes_by_source(snapshot, "model")
        group_by_id = self._snapshot_nodes_by_source(snapshot, "group")
        rows = []
        for acl in acl_nodes:
            metadata = acl.metadata_json or {}
            model_id = metadata.get("model_id")
            model_node = model_by_id.get(model_id)
            model_name = model_node.technical_name or model_node.label if model_node else "Unknown model"
            if filters.get("search") and filters["search"].lower() not in f"{model_name} {acl.label}".lower():
                continue
            group = group_by_id.get(metadata.get("group_id"))
            rows.append({"id": acl.id, "acl_key": acl.node_key, "model": model_name, "model_label": model_node.label if model_node else model_name, "acl": acl.label, "group_id": metadata.get("group_id") or False, "group": group.label if group else "All users", "active": bool(metadata.get("active", True)), "read": bool(metadata.get("perm_read")), "write": bool(metadata.get("perm_write")), "create": bool(metadata.get("perm_create")), "unlink": bool(metadata.get("perm_unlink")), "source_module": acl.module or "unknown", "note": "ACL union; record rules may further restrict runtime access."})
        total = len(rows)
        return {"rows": rows[:1000], "total": total, "limited": total > 1000}

    def get_record_rule_explorer(self, snapshot, filters=None):
        """Return rule evidence without evaluating dynamic domains."""
        filters = filters or {}
        Node = self.env["oav.access.snapshot.node"].sudo()
        rules = Node.search([("snapshot_id", "=", snapshot.id), ("node_type", "=", "rule")], order="label, id")
        model_by_id = self._snapshot_nodes_by_source(snapshot, "model")
        rows = []
        for rule in rules:
            metadata = rule.metadata_json or {}
            model_id = metadata.get("model_id")
            model = model_by_id.get(model_id)
            model_name = model.technical_name or model.label if model else "Unknown model"
            if filters.get("search") and filters["search"].lower() not in f"{model_name} {rule.label} {metadata.get('domain_force', '')}".lower():
                continue
            rows.append({"id": rule.id, "rule": rule.label, "model": model_name, "model_label": model.label if model else model_name, "domain": metadata.get("domain_force") or "[]", "global": bool(metadata.get("global")), "active": bool(metadata.get("active", True)), "read": bool(metadata.get("perm_read")), "write": bool(metadata.get("perm_write")), "create": bool(metadata.get("perm_create")), "unlink": bool(metadata.get("perm_unlink")), "note": "Domain is shown as configured; runtime context and dynamic values are not evaluated."})
        total = len(rows)
        return {"rows": rows[:1000], "total": total, "limited": total > 1000}

    def get_user_inspector(self, snapshot, filters=None):
        """Return snapshot-based group, ACL and rule evidence per user.

        ACL permissions are additive across effective groups. Record rules are
        listed as relevant evidence, but are never evaluated as final runtime
        access because their result depends on request and company context.
        """
        filters = filters or {}
        Node = self.env["oav.access.snapshot.node"].sudo()
        Edge = self.env["oav.access.snapshot.edge"].sudo()
        users = Node.search([("snapshot_id", "=", snapshot.id), ("node_type", "=", "user")], order="label, id", limit=500)
        edges = Edge.search([("snapshot_id", "=", snapshot.id), ("edge_type", "in", ["membership", "implied", "grants", "applies"] )])
        by_source = {}
        for edge in edges:
            by_source.setdefault(edge.source_key, []).append(edge)
        groups = {node.node_key: node for node in Node.search([("snapshot_id", "=", snapshot.id), ("node_type", "=", "group")])}
        models = {node.source_id: node for node in Node.search([("snapshot_id", "=", snapshot.id), ("node_type", "=", "model")])}
        acl_nodes = Node.search([("snapshot_id", "=", snapshot.id), ("node_type", "=", "acl")])
        rule_nodes = Node.search([("snapshot_id", "=", snapshot.id), ("node_type", "=", "rule")])
        rules_by_key = {node.node_key: node for node in rule_nodes}
        acl_by_group = defaultdict(list)
        acl_global = []
        for node in acl_nodes:
            metadata = node.metadata_json or {}
            (acl_by_group[metadata.get("group_id")] if metadata.get("group_id") else acl_global).append(node)
        rules_by_group = defaultdict(list)
        global_rules = []
        for node in rule_nodes:
            metadata = node.metadata_json or {}
            if metadata.get("global"):
                global_rules.append(node)
        for edge in edges:
            if edge.edge_type == "applies":
                rule = rules_by_key.get(edge.target_key)
                if rule:
                    rules_by_group[edge.source_key].append(rule)
        implied = {}
        for edge in edges:
            if edge.edge_type == "implied":
                implied.setdefault(edge.source_key, set()).add(edge.target_key)
        rows = []
        for user in users:
            if filters.get("search") and filters["search"].lower() not in f"{user.label} {user.technical_name or ''}".lower():
                continue
            memberships = [edge.target_key for edge in by_source.get(user.node_key, []) if edge.edge_type == "membership"]
            all_groups = set(memberships)
            pending = list(memberships)
            while pending:
                group_key = pending.pop()
                for implied_key in implied.get(group_key, set()):
                    if implied_key not in all_groups:
                        all_groups.add(implied_key)
                        pending.append(implied_key)
            group_nodes = [groups[key] for key in all_groups if key in groups]
            relevant_acls = acl_global + [acl for group in group_nodes for acl in acl_by_group.get(group.source_id, [])]
            permissions = {}
            for acl in relevant_acls:
                metadata = acl.metadata_json or {}
                model = models.get(metadata.get("model_id"))
                if not model or not metadata.get("active", True):
                    continue
                row = permissions.setdefault(model.source_id, {"model": model.technical_name or model.label, "model_label": model.label, "read": False, "write": False, "create": False, "unlink": False})
                for mode in ("read", "write", "create", "unlink"):
                    row[mode] = row[mode] or bool(metadata.get(f"perm_{mode}"))
            relevant_rules = global_rules + [rule for group in group_nodes for rule in rules_by_group.get(group.node_key, [])]
            rows.append({"id": user.id, "user": user.label, "login": user.technical_name or "", "active": bool((user.metadata_json or {}).get("active", True)), "groups": [{"id": group.id, "name": group.label} for group in group_nodes], "group_count": len(group_nodes), "permissions": sorted(permissions.values(), key=lambda item: item["model"])[:100], "permission_count": len(permissions), "rule_count": len(relevant_rules), "note": "ACL union from snapshot; record rules and runtime context may further restrict access."})
        return {"rows": rows, "total": len(rows), "limited": len(users) >= 500}

    def compare_snapshots(self, left, right):
        """Compare normalized snapshot nodes using stable source keys."""
        Node = self.env["oav.access.snapshot.node"].sudo()
        Edge = self.env["oav.access.snapshot.edge"].sudo()
        def index(snapshot):
            return {node.node_key: {"type": node.node_type, "label": node.label, "technical_name": node.technical_name or "", "module": node.module or "", "metadata": node.metadata_json or {}} for node in Node.search([("snapshot_id", "=", snapshot.id)])}
        before, after = index(left), index(right)
        added = [{"key": key, **value} for key, value in after.items() if key not in before]
        removed = [{"key": key, **value} for key, value in before.items() if key not in after]
        changed = []
        for key in before.keys() & after.keys():
            if before[key] != after[key]:
                changed.append({"key": key, "before": before[key], "after": after[key]})
        def edge_index(snapshot):
            return {(edge.source_key, edge.target_key, edge.edge_type): edge for edge in Edge.search([("snapshot_id", "=", snapshot.id)])}
        old_edges, new_edges = edge_index(left), edge_index(right)
        added_edges = [{"source": key[0], "target": key[1], "type": key[2]} for key in sorted(new_edges.keys() - old_edges.keys())]
        removed_edges = [{"source": key[0], "target": key[1], "type": key[2]} for key in sorted(old_edges.keys() - new_edges.keys())]
        return {"left": {"id": left.id, "name": left.name}, "right": {"id": right.id, "name": right.name}, "added": added[:1000], "removed": removed[:1000], "changed": changed[:1000], "added_edges": added_edges[:1000], "removed_edges": removed_edges[:1000], "counts": {"added": len(added), "removed": len(removed), "changed": len(changed), "added_edges": len(added_edges), "removed_edges": len(removed_edges)}, "limited": any(len(items) > 1000 for items in (added, removed, changed, added_edges, removed_edges))}

    def get_overview(self, snapshot):
        if not snapshot:
            return {
                "layers": [],
                "severity_counts": {},
                "finding_type_counts": [],
                "top_findings": [],
            }
        Node = self.env["oav.access.snapshot.node"].sudo()
        Finding = self.env["oav.access.finding"].sudo()
        layer_rows = Node.read_group(
            [("snapshot_id", "=", snapshot.id)],
            ["node_type"],
            ["node_type"],
        )
        layer_counts = {
            row["node_type"]: row["node_type_count"]
            for row in layer_rows
            if row.get("node_type")
        }
        layers = [
            {"type": node_type, "label": label, "count": layer_counts.get(node_type, 0)}
            for node_type, label in self.NODE_LABELS.items()
        ]
        severity_rows = Finding.read_group(
            [("snapshot_id", "=", snapshot.id)],
            ["severity"],
            ["severity"],
        )
        severity_counts = {
            row["severity"]: row["severity_count"]
            for row in severity_rows
            if row.get("severity")
        }
        type_rows = Finding.read_group(
            [("snapshot_id", "=", snapshot.id)],
            ["finding_type"],
            ["finding_type"],
        )
        finding_type_counts = [
            {
                "type": row["finding_type"],
                "label": self.FINDING_LABELS.get(row["finding_type"], row["finding_type"]),
                "count": row["finding_type_count"],
            }
            for row in type_rows
            if row.get("finding_type")
        ]
        return {
            "layers": layers,
            "severity_counts": severity_counts,
            "finding_type_counts": sorted(
                finding_type_counts, key=lambda row: row["count"], reverse=True
            ),
            "top_findings": self.get_findings(snapshot, {"limit": 5}),
        }
