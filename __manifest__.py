{
    "name": "Odoo Access Visualizer",
    "version": "19.0.1.2.0",
    "category": "Administration/Security",
    "summary": "Audit and manage Odoo security configuration",
    "description": """
Odoo Access Visualizer gives administrators an evidence-backed view of users,
groups, implied groups, access controls, record rules, privileges and menus.
Administrators can manage source records through native Odoo forms, while
background snapshots keep large scans out of web requests.
    """,
    "author": "NicoOdooV19EE",
    "license": "Other OSI approved licence",
    "depends": ["base", "web"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
        "views/access_snapshot_views.xml",
        "views/menu.xml",
    ],
    "demo": ["demo/demo.xml"],
    "assets": {
        "web.assets_backend": [
            "OdooAccessViusalizer/static/lib/cytoscape.min.js",
            "OdooAccessViusalizer/static/src/js/access_visualizer_api.js",
            "OdooAccessViusalizer/static/src/js/graph_renderer.js",
            "OdooAccessViusalizer/static/src/js/access_visualizer_action.js",
            "OdooAccessViusalizer/static/src/xml/access_visualizer.xml",
            "OdooAccessViusalizer/static/src/scss/access_visualizer.scss",
        ],
    },
    "installable": True,
    "application": True,
    "auto_install": False,
}
