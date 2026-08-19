"""Tests for the drift detection engine."""

from app.services.drift_detector import detect_drift


class TestDriftDetection:
    def test_no_drift_when_identical(self):
        current = {
            "tool_bindings": [{"name": "tool_a", "permissions": ["read"]}],
            "framework": "CrewAI",
            "model": {"name": "gpt-4", "version": "1.0"},
            "datasets": [{"name": "ds1"}],
        }
        last = {
            "tool_bindings": [{"name": "tool_a", "permissions": ["read"]}],
            "agent": {"framework": "CrewAI"},
            "model": {"name": "gpt-4", "version": "1.0"},
            "datasets": [{"name": "ds1"}],
        }
        changes = detect_drift(current, last)
        assert len(changes) == 0

    def test_detects_added_tool(self):
        current = {
            "tool_bindings": [
                {"name": "tool_a", "permissions": ["read"]},
                {"name": "tool_b", "permissions": ["write"]},
            ],
            "framework": "CrewAI",
            "model": {},
            "datasets": [],
        }
        last = {
            "tool_bindings": [{"name": "tool_a", "permissions": ["read"]}],
            "agent": {"framework": "CrewAI"},
            "model": {},
            "datasets": [],
        }
        changes = detect_drift(current, last)
        assert any(c.field == "tool_bindings.tool_b" for c in changes)

    def test_detects_removed_tool(self):
        current = {
            "tool_bindings": [{"name": "tool_a", "permissions": ["read"]}],
            "framework": "CrewAI",
            "model": {},
            "datasets": [],
        }
        last = {
            "tool_bindings": [
                {"name": "tool_a", "permissions": ["read"]},
                {"name": "tool_b", "permissions": ["write"]},
            ],
            "agent": {"framework": "CrewAI"},
            "model": {},
            "datasets": [],
        }
        changes = detect_drift(current, last)
        assert any(c.field == "tool_bindings.tool_b" for c in changes)

    def test_detects_permission_change(self):
        current = {
            "tool_bindings": [{"name": "tool_a", "permissions": ["read", "write"]}],
            "framework": "CrewAI",
            "model": {},
            "datasets": [],
        }
        last = {
            "tool_bindings": [{"name": "tool_a", "permissions": ["read"]}],
            "agent": {"framework": "CrewAI"},
            "model": {},
            "datasets": [],
        }
        changes = detect_drift(current, last)
        assert any("permissions" in c.field for c in changes)

    def test_detects_model_swap(self):
        current = {
            "tool_bindings": [],
            "framework": "CrewAI",
            "model": {"name": "gpt-4o", "version": "2024-08-06"},
            "datasets": [],
        }
        last = {
            "tool_bindings": [],
            "agent": {"framework": "CrewAI"},
            "model": {"name": "gpt-4", "version": "2024-01-01"},
            "datasets": [],
        }
        changes = detect_drift(current, last)
        assert any(c.field == "model.name" for c in changes)
        assert any(c.field == "model.version" for c in changes)

    def test_detects_framework_drift(self):
        current = {
            "tool_bindings": [],
            "framework": "AutoGen",
            "model": {},
            "datasets": [],
        }
        last = {
            "tool_bindings": [],
            "agent": {"framework": "CrewAI"},
            "model": {},
            "datasets": [],
        }
        changes = detect_drift(current, last)
        assert any(c.field == "framework" for c in changes)

    def test_detects_dataset_changes(self):
        current = {
            "tool_bindings": [],
            "framework": "CrewAI",
            "model": {},
            "datasets": [{"name": "ds1"}],
        }
        last = {
            "tool_bindings": [],
            "agent": {"framework": "CrewAI"},
            "model": {},
            "datasets": [{"name": "ds1"}, {"name": "ds2"}],
        }
        changes = detect_drift(current, last)
        assert any(c.field == "datasets.ds2" for c in changes)
