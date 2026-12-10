"""Cryptographic `waqf-governance-anchor-v1` Merkle bundle export and verifier."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .pipeline import AuditChain
from .policy_pep import PolicySnapshot

GOVERNANCE_ANCHOR_CONTRACT = "waqf-governance-anchor-v1"
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def _is_hex64(value: Any) -> bool:
    return isinstance(value, str) and bool(_HEX64_RE.fullmatch(value))


def _to_digest_bytes(item_hash: str) -> bytes:
    cleaned = item_hash.strip().lower()
    if _HEX64_RE.fullmatch(cleaned):
        return bytes.fromhex(cleaned)
    return hashlib.sha256(item_hash.encode("utf-8")).digest()


def compute_sub_ledger_merkle_root(item_hashes: List[str]) -> str:
    """Compute sorted-pair promote-odd SHA-256 Merkle root matching waqf-chain."""
    if not item_hashes:
        return hashlib.sha256(b"empty").hexdigest()

    level: List[bytes] = [_to_digest_bytes(item) for item in item_hashes]
    while len(level) > 1:
        next_level: List[bytes] = []
        idx = 0
        while idx < len(level):
            if idx + 1 < len(level):
                left = level[idx]
                right = level[idx + 1]
                pair = (left + right) if left <= right else (right + left)
                next_level.append(hashlib.sha256(pair).digest())
                idx += 2
            else:
                next_level.append(level[idx])
                idx += 1
        level = next_level
    return level[0].hex()


def compute_governance_bundle_digest(
    bundle_id: str,
    contract: str,
    entry_count: int,
    genesis_hash: str,
    head_record_hash: str,
    node_id: str,
    policy_epoch: int,
    policy_hash: str,
    sub_ledger_merkle_root: str,
) -> str:
    """Compute canonical compact sorted-key SHA-256 bundle_digest."""
    payload = {
        "bundle_id": bundle_id,
        "contract": contract,
        "entry_count": entry_count,
        "genesis_hash": genesis_hash,
        "head_record_hash": head_record_hash,
        "node_id": node_id,
        "policy_epoch": policy_epoch,
        "policy_hash": policy_hash,
        "sub_ledger_merkle_root": sub_ledger_merkle_root,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def export_governance_anchor_bundle(
    audit_chain: AuditChain,
    policy_snapshot: PolicySnapshot | Dict[str, Any],
    node_id: str = "node-a",
    bundle_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Export an interoperable `waqf-governance-anchor-v1` Merkle bundle."""
    policy_dict = (
        policy_snapshot.to_dict() if isinstance(policy_snapshot, PolicySnapshot) else dict(policy_snapshot)
    )
    policy_epoch = int(policy_dict["policy_epoch"])
    policy_hash = str(policy_dict["policy_hash"])

    serialized_entries = audit_chain.to_list()
    entry_count = len(serialized_entries)
    genesis_hash = AuditChain.GENESIS_HASH
    head_record_hash = (
        str(serialized_entries[-1]["record_hash"]) if serialized_entries else genesis_hash
    )
    merkle_root = compute_sub_ledger_merkle_root(
        [str(entry["record_hash"]) for entry in serialized_entries]
    )
    resolved_bundle_id = bundle_id or f"gov-{policy_epoch}-{head_record_hash[:8]}"
    bundle_digest = compute_governance_bundle_digest(
        bundle_id=resolved_bundle_id,
        contract=GOVERNANCE_ANCHOR_CONTRACT,
        entry_count=entry_count,
        genesis_hash=genesis_hash,
        head_record_hash=head_record_hash,
        node_id=node_id,
        policy_epoch=policy_epoch,
        policy_hash=policy_hash,
        sub_ledger_merkle_root=merkle_root,
    )

    return {
        "contract": GOVERNANCE_ANCHOR_CONTRACT,
        "bundle_id": resolved_bundle_id,
        "node_id": node_id,
        "exported_at_utc": datetime.now(timezone.utc).isoformat(),
        "genesis_hash": genesis_hash,
        "entry_count": entry_count,
        "head_record_hash": head_record_hash,
        "sub_ledger_merkle_root": merkle_root,
        "policy_snapshot": policy_dict,
        "entries": serialized_entries,
        "bundle_digest": bundle_digest,
    }


def _verify_policy_snapshot(policy_snapshot: Any, errors: List[str]) -> tuple[int, str, set[str]]:
    if not isinstance(policy_snapshot, dict):
        errors.append("policy_snapshot must be an object.")
        return -1, "", set()

    epoch = policy_snapshot.get("policy_epoch")
    if not isinstance(epoch, int) or isinstance(epoch, bool) or epoch < 1:
        errors.append("policy_snapshot.policy_epoch must be an integer >= 1.")
        epoch_val = -1
    else:
        epoch_val = epoch

    policy_hash = str(policy_snapshot.get("policy_hash") or "")
    if not _is_hex64(policy_hash):
        errors.append("policy_snapshot.policy_hash must be a 64-character lowercase hex digest.")

    ratio = policy_snapshot.get("max_nazhir_share_ratio")
    if not isinstance(ratio, (int, float)) or isinstance(ratio, bool) or not (0.0 <= float(ratio) <= 0.10 + 1e-9):
        errors.append("policy_snapshot.max_nazhir_share_ratio violates UU 41/2004 Pasal 12 (must be <= 0.10).")

    if policy_snapshot.get("require_full_mdr_subsidy") is not True:
        errors.append("policy_snapshot.require_full_mdr_subsidy must be true to preserve 100% waqf principal.")

    raw_frozen = policy_snapshot.get("frozen_stages", [])
    if not isinstance(raw_frozen, list):
        errors.append("policy_snapshot.frozen_stages must be a list.")
        return epoch_val, policy_hash, set()
    frozen = {str(s).strip().lower() for s in raw_frozen if str(s).strip()}
    return epoch_val, policy_hash, frozen


def verify_governance_anchor_bundle(bundle: Dict[str, Any]) -> Dict[str, Any]:
    """Cryptographically and policy-verify a `waqf-governance-anchor-v1` bundle."""
    errors: List[str] = []
    if not isinstance(bundle, dict):
        return {"valid": False, "errors": ["Bundle payload must be a JSON object."]}

    contract = bundle.get("contract")
    if contract != GOVERNANCE_ANCHOR_CONTRACT:
        errors.append(f"Invalid contract '{contract}'; expected '{GOVERNANCE_ANCHOR_CONTRACT}'.")

    bundle_id = bundle.get("bundle_id")
    if not isinstance(bundle_id, str) or not bundle_id.strip():
        errors.append("bundle_id must be a non-empty string.")
        bundle_id_str = ""
    else:
        bundle_id_str = bundle_id

    node_id = bundle.get("node_id")
    if not isinstance(node_id, str) or not node_id.strip():
        errors.append("node_id must be a non-empty string.")
        node_id_str = ""
    else:
        node_id_str = node_id

    genesis_hash = bundle.get("genesis_hash")
    if genesis_hash != AuditChain.GENESIS_HASH:
        errors.append(f"genesis_hash must equal '{AuditChain.GENESIS_HASH}'.")

    entries = bundle.get("entries")
    if not isinstance(entries, list):
        errors.append("entries must be a list.")
        entries = []

    entry_count = bundle.get("entry_count")
    if not isinstance(entry_count, int) or isinstance(entry_count, bool) or entry_count != len(entries):
        errors.append(f"entry_count ({entry_count}) does not match entries length ({len(entries)}).")

    policy_epoch, policy_hash, frozen_stages = _verify_policy_snapshot(bundle.get("policy_snapshot"), errors)

    expected_prev = AuditChain.GENESIS_HASH
    record_hashes: List[str] = []
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            errors.append(f"Entry {idx} must be an object.")
            continue
        if entry.get("index") != idx:
            errors.append(f"Entry {idx} has non-sequential index {entry.get('index')}.")
        if entry.get("prev_hash") != expected_prev:
            errors.append(f"Entry {idx} prev_hash mismatch.")
        payload_hash = entry.get("payload_hash")
        if not _is_hex64(payload_hash):
            errors.append(f"Entry {idx} payload_hash must be a 64-char hex digest.")
        record_hash = entry.get("record_hash")
        if not _is_hex64(record_hash):
            errors.append(f"Entry {idx} record_hash must be a 64-char hex digest.")
        else:
            body = AuditChain._build_hash_body(
                index=entry.get("index"),
                timestamp_utc=entry.get("timestamp_utc"),
                stage=entry.get("stage"),
                node=entry.get("node"),
                schemes=entry.get("schemes"),
                status=entry.get("status"),
                payload_hash=payload_hash,
                prev_hash=entry.get("prev_hash"),
                policy_epoch=entry.get("policy_epoch"),
                grant_id=entry.get("grant_id"),
                decision=entry.get("decision"),
            )
            recomputed = AuditChain._hash_data(body)
            if recomputed != record_hash:
                errors.append(f"Entry {idx} record_hash failed cryptographic verification.")
            record_hashes.append(record_hash)
            expected_prev = record_hash

        entry_stage = str(entry.get("stage") or "").strip().lower()
        entry_status = str(entry.get("status") or "").strip().lower()
        entry_epoch = entry.get("policy_epoch")
        if (
            frozen_stages
            and entry_epoch == policy_epoch
            and entry_stage in frozen_stages
            and entry_status in {"ok", "completed"}
        ):
            errors.append(
                f"Entry {idx} executed frozen stage '{entry_stage}' with status '{entry_status}' at policy_epoch {policy_epoch}."
            )

    expected_head = record_hashes[-1] if (record_hashes and len(record_hashes) == len(entries)) else AuditChain.GENESIS_HASH
    head_record_hash = bundle.get("head_record_hash")
    if not _is_hex64(head_record_hash) or head_record_hash != expected_head:
        errors.append("head_record_hash does not match chain head.")

    expected_merkle = compute_sub_ledger_merkle_root(record_hashes) if len(record_hashes) == len(entries) else ""
    actual_merkle = bundle.get("sub_ledger_merkle_root")
    if not _is_hex64(actual_merkle) or actual_merkle != expected_merkle:
        errors.append("sub_ledger_merkle_root does not match computed sorted-pair Merkle root.")

    if isinstance(entry_count, int) and policy_epoch >= 1 and _is_hex64(policy_hash) and _is_hex64(head_record_hash) and _is_hex64(actual_merkle):
        expected_digest = compute_governance_bundle_digest(
            bundle_id=bundle_id_str,
            contract=str(contract or ""),
            entry_count=entry_count,
            genesis_hash=str(genesis_hash or ""),
            head_record_hash=str(head_record_hash),
            node_id=node_id_str,
            policy_epoch=policy_epoch,
            policy_hash=policy_hash,
            sub_ledger_merkle_root=str(actual_merkle),
        )
        if bundle.get("bundle_digest") != expected_digest:
            errors.append("bundle_digest failed canonical digest verification.")
    else:
        errors.append("bundle_digest could not be verified due to malformed header fields.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "contract": contract,
        "bundle_id": bundle.get("bundle_id"),
        "node_id": bundle.get("node_id"),
        "entry_count": len(entries),
        "policy_epoch": policy_epoch if policy_epoch >= 0 else None,
        "head_record_hash": head_record_hash,
        "sub_ledger_merkle_root": actual_merkle,
        "bundle_digest": bundle.get("bundle_digest"),
    }
