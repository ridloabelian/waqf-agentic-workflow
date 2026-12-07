# Node A — n8n Workflow Templates (LSP BWI Orchestration)

These workflow JSON files are mounted read-only inside the `waqf-n8n` container at `/home/node/workflows`.

## Workflows Included

1. **`ss001-ss002-investment-asset-monitoring.json`** (`SS.001 + SS.002`)
   - **Trigger**: Daily schedule at `07:00 WIB` (`Asia/Jakarta`).
   - **Flow**: Fetches productive waqf asset & investment summaries from Odoo (`http://odoo:8069`), routes ROI & maintenance analysis through Node E 9Router (`http://${NODE_E_HOST:-macbook-pro}:20128/v1/chat/completions`), formats an auditable LSP BWI JSON evidence record, and posts a summary alert to a configured webhook/Odoo endpoint.
2. **`ss003-ss004-wakif-intake-pipeline.json`** (`SS.003 + SS.004`)
   - **Trigger**: Webhook `POST /webhook/waqf/intake`.
   - **Flow**: Validates incoming wakif & waqf asset payload, calls Node B Ollama/Hermes (`http://${NODE_B_HOST:-rog}:11434/v1/chat/completions`) for SS.003 due-diligence & SS.004 AIW/APAIW document completeness verification, branches on approval (`IF`), creates a draft waqf pledge record in Odoo when compliant, and responds to the caller with a structured `trace_id`.
3. **`ss007-ss008-benefit-distribution.json`** (`SS.007 + SS.008`)
   - **Trigger**: Monthly schedule (`1st day of month, 08:00 WIB`) or manual execution.
   - **Flow**: Fetches available net waqf yields and *mauquf 'alaih* (beneficiary) candidates from Odoo, invokes Node D Ollama/Hermes (`http://${NODE_D_HOST:-zenbook}:11434/v1/chat/completions`) for SS.007 eligibility & impact scoring, builds the distribution batch payload for SS.008 disbursement, and ships an audit summary to Node E (`SS.009 + SS.010`) for PSAK 412 reporting.

## Importing into n8n

### Option 1 — Web UI
1. Open `http://<NODE_A_HOST>:5678` (e.g., `http://gmktec:5678`).
2. Create your owner account on first launch (basic auth env vars are deprecated in n8n v1+).
3. Click **Add workflow → Import from File** and select files from `node-a/n8n/workflows/`.

### Option 2 — CLI inside container
```bash
docker exec -u node waqf-n8n n8n import:workflow --separate --input=/home/node/workflows
```

## Required Environment Variables in `waqf-n8n`
Already passed via `node-a/docker-compose.yml`:
- `NODE_B_HOST` (default `rog`)
- `NODE_D_HOST` (default `zenbook`)
- `NODE_E_HOST` (default `macbook-pro`)
- `ROUTER_API_KEY`
- Optional: set `WAQF_ALERT_WEBHOOK_URL` and `ODOO_API_TOKEN` in `.env` / n8n Variables before activating production triggers.
