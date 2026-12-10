"""LLM routing, Odoo 19 JSON-RPC client, and Node C MQTT telemetry adapters."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol

from .schemes import CLUSTER_NODES


@dataclass
class LLMResponse:
    """Standardized response payload from any LLM backend."""

    content: str
    model: str
    provider: str
    node_used: str
    latency_ms: float
    raw: Dict[str, Any] = field(default_factory=dict)


class LLMProvider(Protocol):
    """Protocol implemented by mock and live LLM inference backends."""

    def generate(
        self,
        role: str,
        system_prompt: str,
        user_payload: Dict[str, Any],
        model: Optional[str] = None,
    ) -> LLMResponse:
        ...


class MockLLMProvider:
    """Deterministic offline provider for CI, tests, and local smoke runs."""

    def generate(
        self,
        role: str,
        system_prompt: str,
        user_payload: Dict[str, Any],
        model: Optional[str] = None,
    ) -> LLMResponse:
        started = time.perf_counter()
        normalized = role.strip().lower()
        chosen_model = model or "qwen2.5:7b-mock"

        templates = {
            "penerimaan": {
                "summary": "Verifikasi wakif, kelengkapan AIW/APAIW, dan keutuhan pokok wakaf selesai.",
                "risk_score": "low",
                "recommended_action": "Catat ikrar ke model Odoo waqf.pledge.",
            },
            "penjagaan": {
                "summary": "Evaluasi telemetri dan inspeksi penjagaan aset dalam mode ringan.",
                "risk_score": str(user_payload.get("risk_level", "low")),
                "recommended_action": "Jadwalkan inspeksi rutin pada model waqf.asset.inspection.",
            },
            "pengembangan": {
                "summary": "Analisis kelayakan investasi produktif dan optimasi portofolio selesai.",
                "projected_roi_pct": float(user_payload.get("projected_yield_pct", 8.5)),
                "recommended_action": "Lanjutkan eksekusi pengelolaan pada model waqf.asset.",
            },
            "penyaluran": {
                "summary": "Perencanaan dan validasi penerima manfaat (mauquf 'alaih) sesuai akad.",
                "beneficiary_count": len(user_payload.get("beneficiaries", [])) or int(user_payload.get("beneficiary_count", 1)),
                "recommended_action": "Realisasikan penyaluran via model waqf.distribution.",
            },
            "keuangan": {
                "summary": "Penyusunan kinerja keuangan Level 9 dan draf laporan PSAK 112/412 selesai.",
                "compliance_standard": "PSAK 112 / PSAK 412 / UU 41-2004",
                "recommended_action": "Terbitkan laporan pada waqf.psak112.report.wizard & kunci audit trail.",
            },
        }
        body = {
            "role": normalized,
            "assessment": templates.get(normalized, {"summary": f"Stage {normalized} selesai."}),
            "prompt_excerpt": system_prompt[:120],
        }
        elapsed = round((time.perf_counter() - started) * 1000.0, 3)
        return LLMResponse(
            content=json.dumps(body, ensure_ascii=False),
            model=chosen_model,
            provider="mock",
            node_used="local-mock",
            latency_ms=elapsed,
            raw=body,
        )


class OllamaAnd9RouterClient:
    """Routes prompts via 9Router -> Node E -> Node D -> Node B -> OpenRouter."""

    def __init__(self, timeout_seconds: int = 20) -> None:
        self.timeout_seconds = timeout_seconds
        self.ninerouter_url = os.environ.get(
            "NINEROUTER_URL", f"http://{CLUSTER_NODES['node-e'].host}:4000"
        ).rstrip("/")
        self.ollama_primary_url = os.environ.get(
            "OLLAMA_PRIMARY_URL", f"http://{CLUSTER_NODES['node-e'].host}:11434"
        ).rstrip("/")
        self.ollama_secondary_url = os.environ.get(
            "OLLAMA_SECONDARY_URL", f"http://{CLUSTER_NODES['node-d'].host}:11434"
        ).rstrip("/")
        self.ollama_light_url = os.environ.get(
            "OLLAMA_LIGHT_URL", f"http://{CLUSTER_NODES['node-b'].host}:11434"
        ).rstrip("/")
        self.openrouter_api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()

    def _post_json(
        self, url: str, payload: Dict[str, Any], headers: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        req_headers = {"Content-Type": "application/json"}
        if headers:
            req_headers.update(headers)
        data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(url, data=data, headers=req_headers, method="POST")
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def generate(
        self,
        role: str,
        system_prompt: str,
        user_payload: Dict[str, Any],
        model: Optional[str] = None,
    ) -> LLMResponse:
        chosen_model = model or os.environ.get("DEFAULT_LLM_MODEL", "qwen2.5:7b")
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
        ]
        errors: List[str] = []

        # 1. Try 9Router OpenAI-compatible gateway first
        started = time.perf_counter()
        try:
            raw = self._post_json(
                f"{self.ninerouter_url}/v1/chat/completions",
                {"model": chosen_model, "messages": messages, "temperature": 0.1},
            )
            content = raw["choices"][0]["message"]["content"]
            return LLMResponse(
                content=content,
                model=chosen_model,
                provider="9router",
                node_used="node-e",
                latency_ms=round((time.perf_counter() - started) * 1000.0, 2),
                raw=raw,
            )
        except Exception as exc:
            errors.append(f"9router: {exc}")

        # 2. Fallback through Ollama cluster endpoints (Node E -> Node D -> Node B)
        ollama_chain = [
            ("node-e", self.ollama_primary_url),
            ("node-d", self.ollama_secondary_url),
            ("node-b", self.ollama_light_url),
        ]
        for node_name, base_url in ollama_chain:
            started = time.perf_counter()
            try:
                raw = self._post_json(
                    f"{base_url}/api/chat",
                    {"model": chosen_model, "messages": messages, "stream": False},
                )
                content = raw.get("message", {}).get("content", "")
                return LLMResponse(
                    content=content,
                    model=chosen_model,
                    provider="ollama",
                    node_used=node_name,
                    latency_ms=round((time.perf_counter() - started) * 1000.0, 2),
                    raw=raw,
                )
            except Exception as exc:
                errors.append(f"ollama-{node_name}: {exc}")

        # 3. Optional OpenRouter cloud fallback
        if self.openrouter_api_key:
            started = time.perf_counter()
            try:
                or_model = os.environ.get("OPENROUTER_MODEL", "qwen/qwen-2.5-72b-instruct")
                raw = self._post_json(
                    "https://openrouter.ai/api/v1/chat/completions",
                    {"model": or_model, "messages": messages, "temperature": 0.1},
                    headers={"Authorization": f"Bearer {self.openrouter_api_key}"},
                )
                content = raw["choices"][0]["message"]["content"]
                return LLMResponse(
                    content=content,
                    model=or_model,
                    provider="openrouter",
                    node_used="cloud-openrouter",
                    latency_ms=round((time.perf_counter() - started) * 1000.0, 2),
                    raw=raw,
                )
            except Exception as exc:
                errors.append(f"openrouter: {exc}")

        raise RuntimeError("All LLM backends failed: " + "; ".join(errors))


class OdooClient(Protocol):
    """Protocol for persisting LSP BWI workflow state to Odoo 19 models."""

    def create_record(self, model: str, values: Dict[str, Any]) -> Dict[str, Any]:
        ...


class MockOdooClient:
    """In-memory Odoo client recording calls against waqf-odoo-modules models."""

    def __init__(self) -> None:
        self.created_records: List[Dict[str, Any]] = []
        self._counter = 1

    def create_record(self, model: str, values: Dict[str, Any]) -> Dict[str, Any]:
        record = {"id": self._counter, "model": model, "values": dict(values), "mode": "mock"}
        self._counter += 1
        self.created_records.append(record)
        return record


class OdooJSONRPCClient:
    """Lightweight JSON-RPC 2.0 client for Odoo 19 on Node A."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        db: Optional[str] = None,
        username: Optional[str] = None,
        password_or_key: Optional[str] = None,
        timeout_seconds: int = 15,
    ) -> None:
        self.base_url = (
            base_url or os.environ.get("ODOO_URL") or f"http://{CLUSTER_NODES['node-a'].host}:8069"
        ).rstrip("/")
        self.db = db or os.environ.get("ODOO_DB", "waqf_erp")
        self.username = username or os.environ.get("ODOO_API_USER", "waqf-agent@fwp.or.id")
        self.password_or_key = password_or_key or os.environ.get("ODOO_API_KEY", "")
        self.timeout_seconds = timeout_seconds
        self._uid: Optional[int] = None

    def _rpc(self, service: str, method: str, args: List[Any]) -> Any:
        payload = {
            "jsonrpc": "2.0",
            "method": "call",
            "params": {"service": service, "method": method, "args": args},
            "id": 1,
        }
        req = urllib.request.Request(
            f"{self.base_url}/jsonrpc",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        if "error" in body:
            raise RuntimeError(f"Odoo JSON-RPC error: {body['error']}")
        return body.get("result")

    def authenticate(self) -> int:
        if self._uid is None:
            uid = self._rpc("common", "authenticate", [self.db, self.username, self.password_or_key, {}])
            if not uid:
                raise RuntimeError("Odoo JSON-RPC authentication failed.")
            self._uid = int(uid)
        return self._uid

    def create_record(self, model: str, values: Dict[str, Any]) -> Dict[str, Any]:
        uid = self.authenticate()
        record_id = self._rpc(
            "object",
            "execute_kw",
            [self.db, uid, self.password_or_key, model, "create", [values]],
        )
        return {"id": record_id, "model": model, "values": values, "mode": "odoo-jsonrpc"}


class MQTTAlertNormalizer:
    """Normalizes Node C Mosquitto telemetry payloads into waqf.asset.inspection events."""

    SEVERITY_LEVELS = {"info", "low", "medium", "high", "critical"}

    @classmethod
    def normalize(cls, topic: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        parts = [p for p in topic.strip("/").split("/") if p]
        asset_id = str(payload.get("asset_id") or (parts[2] if len(parts) >= 3 else "unknown-asset"))
        severity = str(payload.get("severity") or "low").lower()
        if severity not in cls.SEVERITY_LEVELS:
            severity = "medium"

        event_type = str(payload.get("event_type") or (parts[-1] if parts else "telemetry"))
        requires_dispatch = severity in {"high", "critical"} or bool(payload.get("tamper_detected", False))
        return {
            "topic": topic,
            "asset_id": asset_id,
            "event_type": event_type,
            "severity": severity,
            "requires_dispatch": requires_dispatch,
            "notes": str(payload.get("message") or payload.get("notes") or "Routine MQTT telemetry check"),
            "odoo_model": "waqf.asset.inspection",
        }


def build_llm_provider(mode: Optional[str] = None) -> LLMProvider:
    """Create the configured LLM provider ('mock' or 'auto')."""
    selected = (mode or os.environ.get("LLM_PROVIDER", "mock")).strip().lower()
    if selected == "mock":
        return MockLLMProvider()
    return OllamaAnd9RouterClient()


def build_odoo_client(mode: Optional[str] = None) -> OdooClient:
    """Create either MockOdooClient or live OdooJSONRPCClient based on config."""
    selected = (mode or os.environ.get("ODOO_MODE", "mock")).strip().lower()
    if selected in {"live", "jsonrpc"} and os.environ.get("ODOO_API_KEY"):
        return OdooJSONRPCClient()
    return MockOdooClient()
