"""Drift detection engine — compares current agent config vs last recorded AIBOM."""

import logging
from datetime import datetime, timezone
from typing import Any

from app.schemas.drift import DriftChange

logger = logging.getLogger(__name__)


def detect_drift(
    current_config: dict[str, Any],
    last_bom_canonical: dict[str, Any],
) -> list[DriftChange]:
    """Compare an agent's current configuration against its last recorded AIBOM.

    Returns a list of detected changes (drift events).
    """
    changes: list[DriftChange] = []

    current_tools = _normalize_tools(current_config.get("tool_bindings", []))
    last_tools = _normalize_tools(last_bom_canonical.get("tool_bindings", []))

    current_tool_names = {t["name"] for t in current_tools}
    last_tool_names = {t["name"] for t in last_tools}

    added = current_tool_names - last_tool_names
    removed = last_tool_names - current_tool_names

    for name in sorted(added):
        changes.append(DriftChange(
            field=f"tool_bindings.{name}",
            change_type="added",
            new_value=name,
        ))

    for name in sorted(removed):
        changes.append(DriftChange(
            field=f"tool_bindings.{name}",
            change_type="removed",
            old_value=name,
        ))

    # Check permission changes on existing tools
    for curr_tool in current_tools:
        name = curr_tool["name"]
        if name in last_tool_names:
            last_tool = next(t for t in last_tools if t["name"] == name)
            curr_perms = set(curr_tool.get("permissions", []))
            last_perms = set(last_tool.get("permissions", []))
            if curr_perms != last_perms:
                changes.append(DriftChange(
                    field=f"tool_bindings.{name}.permissions",
                    change_type="modified",
                    old_value=str(list(last_perms)),
                    new_value=str(list(curr_perms)),
                ))

    # Model drift
    current_model = current_config.get("model", {}) or {}
    last_model = last_bom_canonical.get("model", {}) or {}

    if current_model.get("name") != last_model.get("name"):
        changes.append(DriftChange(
            field="model.name",
            change_type="modified",
            old_value=last_model.get("name"),
            new_value=current_model.get("name"),
        ))

    if current_model.get("version") != last_model.get("version"):
        changes.append(DriftChange(
            field="model.version",
            change_type="modified",
            old_value=last_model.get("version"),
            new_value=current_model.get("version"),
        ))

    # Framework drift
    if current_config.get("framework") != last_bom_canonical.get("agent", {}).get("framework"):
        changes.append(DriftChange(
            field="framework",
            change_type="modified",
            old_value=last_bom_canonical.get("agent", {}).get("framework"),
            new_value=current_config.get("framework"),
        ))

    # Dataset drift
    current_datasets = _normalize_datasets(current_config.get("datasets", []))
    last_datasets = _normalize_datasets(last_bom_canonical.get("datasets", []))

    current_ds_names = {d["name"] for d in current_datasets}
    last_ds_names = {d["name"] for d in last_datasets}

    for name in sorted(current_ds_names - last_ds_names):
        changes.append(DriftChange(
            field=f"datasets.{name}",
            change_type="added",
            new_value=name,
        ))

    for name in sorted(last_ds_names - current_ds_names):
        changes.append(DriftChange(
            field=f"datasets.{name}",
            change_type="removed",
            old_value=name,
        ))

    return changes


def _normalize_tools(tools: Any) -> list[dict]:
    if not tools:
        return []
    if isinstance(tools, list):
        return [
            t if isinstance(t, dict) else {"name": str(t)}
            for t in tools
        ]
    return []


def _normalize_datasets(datasets: Any) -> list[dict]:
    if not datasets:
        return []
    if isinstance(datasets, list):
        return [
            d if isinstance(d, dict) else {"name": str(d)}
            for d in datasets
        ]
    return []
