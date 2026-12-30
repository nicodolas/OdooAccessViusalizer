# Security policy

Odoo Access Visualizer reads sensitive security metadata and exposes the
module only to Odoo Settings administrators. Administrators can manage source
users, groups, ACLs and record rules through native Odoo forms. Writes are
processed by Odoo's standard ORM access checks and model validation; the addon
does not provide a custom `sudo()` write endpoint. Snapshot analysis remains
evidence from the last completed scan and must be refreshed after source edits.

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting for this repository when it
is enabled. If it is unavailable, open a minimal public issue without
credentials, database dumps or exploit details and request a private channel.

Include the affected version, reproduction steps using synthetic data, impact
and any suggested mitigation. Do not disclose real customer security maps.

