# Odoo 19 Custom Addons (`waqf-odoo-modules`)

Direktori ini di-mount ke `/mnt/extra-addons` di container `waqf-odoo` (Odoo 19).

Untuk mengaktifkan modul wakaf berstandar **PSAK 112 / PSAK 412** dan **LSP BWI**, klon repositori `asosiasinazhir/waqf-odoo-modules` ke dalam direktori ini pada Node A:

```bash
git clone https://github.com/asosiasinazhir/waqf-odoo-modules.git /tmp/waqf-odoo-modules
cp -r /tmp/waqf-odoo-modules/waqf_core ./
cp -r /tmp/waqf-odoo-modules/waqf_asset_management ./
cp -r /tmp/waqf-odoo-modules/waqf_distribution ./
cp -r /tmp/waqf-odoo-modules/l10n_id_waqf_psak112 ./
```

Model utama yang digunakan oleh agen WAQF:
- `waqf.pledge`, `waqf.type` (Node B — SS.003+004)
- `waqf.asset` (Node A — SS.001+002)
- `waqf.asset.inspection` (Node C — SS.005+006)
- `waqf.distribution`, `waqf.distribution.program`, `waqf.beneficiary` (Node D — SS.007+008)
- `waqf.nazhir.share`, `waqf.psak112.report.wizard` (Node E — SS.009+010)
