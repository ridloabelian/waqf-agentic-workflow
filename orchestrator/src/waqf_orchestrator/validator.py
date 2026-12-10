"""Repository-wide validator for Docker Compose mounts, YAML/JSON configs, and agent profiles."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List

import yaml

from .schemes import CLUSTER_NODES, LSP_BWI_SCHEMES


@dataclass
class ValidationReport:
    """Aggregated structural and syntax validation results across the repository."""

    passed: bool
    checked_files: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _extract_host_mount(volume_spec: Any) -> str | None:
    if isinstance(volume_spec, str):
        parts = volume_spec.split(":")
        if len(parts) >= 2:
            return parts[0]
        return None
    if isinstance(volume_spec, dict):
        if volume_spec.get("type") == "bind" and volume_spec.get("source"):
            return str(volume_spec["source"])
    return None


def _is_relative_bind_path(source: str) -> bool:
    return source.startswith("./") or source.startswith("../")


def validate_compose_file(compose_path: Path, errors: List[str], warnings: List[str]) -> None:
    """Validate compose YAML structure, deprecated keys, and relative bind mount targets."""
    data = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        errors.append(f"{compose_path}: compose root must be a YAML mapping")
        return

    if "version" in data:
        errors.append(f"{compose_path}: remove deprecated top-level 'version' key")

    services = data.get("services")
    if not isinstance(services, dict) or not services:
        errors.append(f"{compose_path}: missing or empty 'services' mapping")
        return

    for svc_name, svc_cfg in services.items():
        if not isinstance(svc_cfg, dict):
            errors.append(f"{compose_path}: service '{svc_name}' must be a mapping")
            continue
        for vol in svc_cfg.get("volumes") or []:
            src = _extract_host_mount(vol)
            if src and _is_relative_bind_path(src):
                resolved = (compose_path.parent / src).resolve()
                if not resolved.exists():
                    errors.append(
                        f"{compose_path}: service '{svc_name}' mounts missing local path '{src}' ({resolved})"
                    )


def validate_agent_profile(agent_yml: Path, errors: List[str]) -> None:
    """Validate Hermes agent YAML config against LSP BWI scheme and node invariants."""
    data = yaml.safe_load(agent_yml.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        errors.append(f"{agent_yml}: agent profile must be a YAML mapping")
        return

    for required_key in ("node", "role", "schemes", "system_prompt"):
        if required_key not in data:
            errors.append(f"{agent_yml}: missing required field '{required_key}'")

    node_id = str(data.get("node", "")).strip()
    if node_id not in CLUSTER_NODES:
        errors.append(f"{agent_yml}: unknown node '{node_id}'")
        return

    node_spec = CLUSTER_NODES[node_id]
    if data.get("role") != node_spec.role:
        errors.append(f"{agent_yml}: role '{data.get('role')}' does not match node role '{node_spec.role}'")

    schemes = data.get("schemes") or []
    if not isinstance(schemes, list) or not schemes:
        errors.append(f"{agent_yml}: 'schemes' must be a non-empty list")
    else:
        for code in schemes:
            if code not in LSP_BWI_SCHEMES:
                errors.append(f"{agent_yml}: unknown LSP BWI scheme '{code}'")
            elif LSP_BWI_SCHEMES[code].node != node_id:
                errors.append(f"{agent_yml}: scheme '{code}' belongs to '{LSP_BWI_SCHEMES[code].node}', not '{node_id}'")

    if node_spec.lightweight_only:
        features = data.get("features") or {}
        if isinstance(features, dict) and features.get("embeddings") is True:
            errors.append(f"{agent_yml}: node '{node_id}' is lightweight_only and cannot enable embeddings")


def validate_repository(repo_root: Path) -> ValidationReport:
    """Validate all compose files, YAML configs, agent profiles, and JSON files under repo_root."""
    checked: List[str] = []
    errors: List[str] = []
    warnings: List[str] = []

    compose_files = sorted(repo_root.glob("node-*/docker-compose.yml"))
    if not compose_files:
        errors.append(f"No node-*/docker-compose.yml files found under {repo_root}")

    for compose_file in compose_files:
        checked.append(str(compose_file.relative_to(repo_root)))
        try:
            validate_compose_file(compose_file, errors, warnings)
        except Exception as exc:
            errors.append(f"{compose_file}: YAML error: {exc}")

    # Validate all other YAML/YML files across config directories and workflows
    yaml_globs = [
        "node-*/**/*.yml",
        "node-*/**/*.yaml",
        ".github/workflows/*.yml",
    ]
    seen_yaml: set[Path] = set(compose_files)
    for pattern in yaml_globs:
        for yml_path in sorted(repo_root.glob(pattern)):
            if yml_path in seen_yaml:
                continue
            seen_yaml.add(yml_path)
            rel = str(yml_path.relative_to(repo_root))
            checked.append(rel)
            try:
                yaml.safe_load(yml_path.read_text(encoding="utf-8"))
                if yml_path.name == "agent.yml":
                    validate_agent_profile(yml_path, errors)
            except Exception as exc:
                errors.append(f"{rel}: YAML parse error: {exc}")

    # Validate JSON artifacts (Grafana dashboards, n8n workflows, manifests)
    for json_path in sorted(repo_root.glob("node-*/**/*.json")) + sorted(repo_root.glob("docs/*.json")):
        rel = str(json_path.relative_to(repo_root))
        checked.append(rel)
        try:
            json.loads(json_path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"{rel}: JSON parse error: {exc}")

    return ValidationReport(
        passed=len(errors) == 0,
        checked_files=checked,
        errors=errors,
        warnings=warnings,
    )
