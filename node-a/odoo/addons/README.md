# Odoo Custom Addons (`node-a/odoo/addons`)

Place custom Odoo 17 modules for Indonesian Waqf management & PSAK 412 (PSAK 112) accounting in this directory before starting Node A.

Recommended modules from the sibling `waqf-odoo-modules` / `waqf-odoo-docker` ecosystem:
- `waqf_core` — Wakif, pledge, and core waqf registry (SS.003+004)
- `waqf_asset_management` — Productive waqf assets, inspections, and ROI tracking (SS.001+002, SS.005+006)
- `waqf_distribution` — Beneficiary (*mauquf 'alaih*) & benefit distribution programs (SS.007+008)
- `l10n_id_waqf_psak112` — PSAK 412 / 112 chart of accounts & financial reporting (SS.009+010)

Mount point inside container: `/mnt/extra-addons` (configured in `node-a/odoo/config/odoo.conf`).
