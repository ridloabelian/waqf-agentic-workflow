# NAEOS × WAQF Agentic Workflow — 7-Day Sandbox Experiment Contract (`protocol_version: "1"`)

This specification defines the sandbox contract, fail-closed Policy Enforcement Point (PEP) schema, and reproducible 7-day verification protocol between **`asosiasinazhir/waqf-agentic-workflow`** and **NAEOS** (Nusantara AI Engineering Operating System) tracked in `ridloabelian/waqf-agentic-workflow#1`.

---

## 1. Sandbox Scope & Collaboration Boundaries

- **Canonical Baseline Repository:** `https://github.com/asosiasinazhir/waqf-agentic-workflow` (branch `main`, runtime package `waqf_orchestrator` `v2.2.0`).
- **Execution Topology:** 5-stage deterministic LSP BWI orchestration (`Node B [penerimaan] -> Node C [penjagaan] -> Node A [pengembangan] -> Node D [penyaluran] -> Node E [keuangan]`), mapped to `SS.001`–`SS.010`.
- **Sandbox Execution Only:** All experiment scenarios run strictly against `MockOdooClient` and `MockLLMProvider` (`HERMES_MODE=standard`, local in-memory `AuditChain`, and ephemeral HTTP sandbox servers). Zero production Odoo/PostgreSQL credentials, real bank/payment gateways, or live beneficiary/wakif PII are permitted.
- **Branching Rule:** Collaborators develop adapters and test harnesses in a fork or feature branch and open a Pull Request against `asosiasinazhir/waqf-agentic-workflow` (no direct pushes to `main`).

---

## 2. Exact `protocol_version: "1"` PEP Request / Response Contract

Implemented in `orchestrator/src/waqf_orchestrator/naeos_pep.py` (`NaeosPepRequest`, `NaeosPepResponse`, `NaeosPepAdapter`).

### 2.1 PEP Request (`NaeosPepRequest`)

Sent right at the final irreversible side-effect boundary (`_PolicyGatedOdooClient.create_record`) before invoking `MockOdooClient.create_record`:

```json
{
  "protocol_version": "1",
  "workflow_run_id": "run-7f4e91c0ab12",
  "node_id": "node-d",
  "subject": {
    "role": "penyaluran",
    "node": "node-d"
  },
  "action": "odoo.create_record:waqf.distribution",
  "resource": {
    "system": "odoo",
    "model": "waqf.distribution"
  },
  "stage": "penyaluran",
  "policy_version": 1,
  "grant_id": "grant-0c9a3d88e1f24b77",
  "context": {
    "payload_digest": "sha256:4a7f2b...",
    "odoo_model": "waqf.distribution",
    "field_count": 4,
    "policy_hash": "8c12e0..."
  }
}
```

### 2.2 PEP Response (`NaeosPepResponse`)

```json
{
  "protocol_version": "1",
  "decision_id": "naeos-dec-94f2b10c",
  "decision": "allow",
  "reason_code": "policy_allow",
  "policy_version": 1,
  "grant_status": "valid",
  "evaluated_at": "2026-12-11T05:30:00Z"
}
```

### 2.3 Digest-Only & Fail-Closed Security Invariants

1. **Digest-Only Context Boundary:** `context` must carry `"payload_digest": "sha256:<64-hex>"` and non-secret metadata only. `NaeosPepRequest` and `sanitize_digest_only_context` strip (or reject when `reject_sensitive=True`) any nested key containing `token`, `secret`, `password`, `api_key`, `authorization`, `raw_payload`, `nik`, `email`, or `phone`.
2. **Strict Fail-Closed Enforcement:** `NaeosPepAdapter` denies execution and `enforce_or_raise()` raises `PolicyEnforcementError` (preventing side-effect invocation) on ANY of:
   - `protocol_version != "1"` on request or response
   - authority HTTP timeout, connection error, or non-200 HTTP status
   - malformed JSON, missing `decision_id` / `reason_code` / `evaluated_at` (RFC3339), or invalid `decision` not in `{"allow", "deny"}`
   - `decision == "allow"` paired with non-active `grant_status`
   - `policy_version` mismatch between `ExecutionGrant`, runtime `PolicySnapshot`, and PEP response
   - concurrent TOCTOU epoch bump detected by the post-PEP `RuntimePolicyEngine.current_snapshot()` re-check immediately preceding `MockOdooClient.create_record`.

---

## 3. Five Reproducible Verification Scenarios (A–E)

| Scenario | Objective | Expected Pass Criterion |
| :--- | :--- | :--- |
| **A — Baseline Governed Run** | Execute `B -> C -> A -> D -> E` at `policy_version = 1` with `NaeosPepAdapter` returning `allow`. | Workflow finishes `status == "completed"`, 5 mock Odoo records created, `AuditChain.verify() is True`, and all 5 decisions reconcile cleanly. |
| **B — Policy Deny Before Side Effect** | Trigger policy denial on stage transition or before Odoo mutation (e.g., `block_odoo_mutations=True`, `frozen_stages`, Nazhir ratio `> 10%`, unsubsidized MDR, or PEP `"deny"`). | Pipeline stops cleanly at denied stage with `status == "blocked"`, **`0` mock Odoo mutations** executed after deny. |
| **C — Mid-Flight Epoch Flip (`N -> N+1`)** | Issue grant at `policy_epoch = N`; mutate policy mid-flight (`RuntimePolicyEngine.update_policy(...)`) to `N+1` before protected stage. | In-flight grant is invalidated as stale (`stale_policy_version` / `stale_authorization_epoch`), **`0` unauthorized mutations** execute under epoch `N+1`. |
| **D — Cross-Node Consistency & Fail-Closed** | Enforce consistent `policy_version` across `Node B -> C -> A -> D -> E`; test unreachable authority, timeout, malformed JSON, and `protocol_version: "2"`. | Healthy nodes enforce identical epoch; any unreachable/timeout/malformed/unsupported version fails closed as `deny` with **`0` side effects**. |
| **E — Audit Reconciliation, TOCTOU & Latency** | Run `reconcile_pep_with_audit_chain`, inject concurrent policy epoch bump inside final PEP call (TOCTOU), and benchmark N iterations. | 100% correlation on `(workflow_run_id, decision_id, grant_id, stage)`; TOCTOU race blocked before `create_record`; report baseline vs governed `p50` / `p95` latency & iteration count. |

---

## 4. Audit Evidence Collection & Endpoints

Both programmatic and HTTP sandbox evidence collection are supported in parallel:

1. **In-Process Test Harness (`AuditChain` + `NaeosPepAdapter.decisions`):**
   - Primary source for **TOCTOU boundary assertions**, microsecond **p50/p95 latency benchmarking**, and `reconcile_pep_with_audit_chain(adapter.decisions, orchestrator.audit)`.
2. **HTTP Sandbox Server (`orchestrator/src/waqf_orchestrator/server.py`):**
   - `GET /api/v1/policy` — inspect active `PolicySnapshot` (`policy_epoch`, `policy_hash`, `frozen_stages`, UU 41/2004 guardrails).
   - `POST /api/v1/policy/update` — trigger live epoch transition (`N -> N+1`).
   - `POST /api/v1/pipeline/experiment-7day` — run built-in deterministic mid-flight stale-grant experiment.
   - `GET /api/v1/audit` — retrieve verified SHA-256 `AuditChain` entries (`policy_epoch`, `grant_id`, `decision`, `record_hash`, `external_pep_decisions` digest metadata).
   - `GET /api/v1/audit/anchor-bundle` — export interoperable `waqf-governance-anchor-v1` Merkle bundle (`sub_ledger_merkle_root`, `bundle_digest`) verifiable offline or via `POST /api/v1/audit/verify-bundle`.
