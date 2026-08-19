"""Tests for the compliance crosswalk engine."""

from app.services.compliance import generate_crosswalk, _get_nested_field


class TestGetNestedField:
    def test_simple_key(self):
        data = {"a": {"b": "c"}}
        assert _get_nested_field(data, "a.b") == "c"

    def test_missing_key(self):
        data = {"a": {"b": "c"}}
        assert _get_nested_field(data, "a.x") is None

    def test_list_access(self):
        data = {"items": [{"name": "a"}, {"name": "b"}]}
        result = _get_nested_field(data, "items[].name")
        assert result == ["a", "b"]

    def test_none_on_none_data(self):
        data = {"a": None}
        assert _get_nested_field(data, "a.b") is None


class TestComplianceCrosswalk:
    def test_full_compliance(self):
        canonical = {
            "agent": {
                "agent_name": "TestAgent",
                "agent_version": "1.0.0",
                "description": "A test agent for compliance verification",
                "framework": "CrewAI",
            },
            "model": {
                "type_of_model": "transformer",
                "metrics": [{"name": "accuracy", "value": 0.95}],
                "safety_risk_assessment": "medium",
                "limitations": "May produce inaccurate information",
                "autonomy_type": "semiAutonomous",
                "energy_consumption": {"value": 0.5, "unit": "kWh"},
                "use_sensitive_personal_information": "no",
                "supplier": "TestOrg",
            },
            "tool_bindings": [{"name": "web_search", "permissions": ["read"]}],
            "datasets": [{"name": "test-ds", "sensitive_data": []}],
            "discovery_source": "manual",
        }
        result = generate_crosswalk("agent-1", "bom-1", canonical)
        assert result.overall_compliance_pct == 100.0
        assert all(
            r.status == "present"
            for reqs in [result.eu_ai_act, result.nist_ai_rmf, result.iso_42001]
            for r in reqs
        )

    def test_no_compliance_with_empty_data(self):
        canonical = {
            "agent": {},
            "model": None,
            "tool_bindings": [],
            "datasets": [],
            "discovery_source": None,
        }
        result = generate_crosswalk("agent-1", "bom-1", canonical)
        assert result.overall_compliance_pct < 100.0
        assert all(
            r.status == "absent"
            for reqs in [result.eu_ai_act, result.nist_ai_rmf, result.iso_42001]
            for r in reqs
        )

    def test_partial_compliance(self):
        canonical = {
            "agent": {"agent_version": "1.0", "description": "test agent"},
            "model": {
                "type_of_model": "transformer",
                "metrics": [{"name": "accuracy", "value": 0.9}],
                "limitations": "none documented",
            },
            "tool_bindings": [{"name": "tool_a", "permissions": ["read"]}],
            "datasets": [],
            "discovery_source": "manual",
        }
        result = generate_crosswalk("agent-1", "bom-1", canonical)
        assert 0 < result.overall_compliance_pct < 100

    def test_three_frameworks_present(self):
        canonical = {
            "agent": {"agent_version": "1.0", "description": "test", "framework": "CrewAI"},
            "model": {
                "type_of_model": "transformer",
                "metrics": [{"name": "accuracy", "value": 0.9}],
                "safety_risk_assessment": "medium",
                "limitations": "some",
                "autonomy_type": "semiAutonomous",
                "energy_consumption": {"value": 0.5, "unit": "kWh"},
                "use_sensitive_personal_information": "no",
                "supplier": "TestOrg",
            },
            "tool_bindings": [{"name": "web_search", "permissions": ["read"]}],
            "datasets": [{"name": "ds1"}],
            "discovery_source": "manual",
        }
        result = generate_crosswalk("agent-1", "bom-1", canonical)
        assert len(result.eu_ai_act) == 10
        assert len(result.nist_ai_rmf) == 9
        assert len(result.iso_42001) == 8
